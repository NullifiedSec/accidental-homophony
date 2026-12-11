#!/usr/bin/env python3
"""Audit canonical match candidates using language-specific Wiktionary category flags."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import time
import urllib.parse
import urllib.request

from experiment import ROOT, get_sources, normalize, parse_lexicon, ranked_words, target_index
from audit_experiment import load_filtered, merge_target
from matched_experiment import RANK_BOUNDS, compare, stratum

API = "https://en.wiktionary.org/w/api.php"
LANG_NAMES = {"bn": "Bengali", "en": "English", "ja": "Japanese"}
MODE = "canonical"
DESIGN = "rank_length"
POLICIES = ("all", "exclude_flagged", "require_language_metadata")
SNAPSHOT = ROOT / ".cache" / "lexical-metadata.json"


def candidates(data, filtered):
    target = merge_target(parse_lexicon(filtered["ja"]), parse_lexicon(filtered["jh"]))
    index = target_index(target, MODE)
    rows = {}
    edges = {}
    for lang, frequency in (("bn", "fb"), ("en", "fe")):
        rows[lang] = [r for r in ranked_words(data[frequency], parse_lexicon(filtered[lang]))
                      if r[1] <= RANK_BOUNDS[-1]]
        edges[lang] = {}
        for word, _, variants in rows[lang]:
            targets = set().union(*(index.get(normalize(p, MODE), set()) for p in variants))
            if targets:
                edges[lang][word] = targets
    return rows, edges, index


def required_words(edges):
    return {lang: sorted(edges[lang]) for lang in ("bn", "en")} | {
        "ja": sorted(set().union(*(targets for group in edges.values() for targets in group.values())))
    }


def classify(lang, categories):
    prefix = LANG_NAMES[lang] + " "
    own = [c.removeprefix("Category:")[len(prefix):] for c in categories
           if c.removeprefix("Category:").startswith(prefix)]
    flags = set()
    if any(c.startswith(("terms borrowed from ", "terms learnedly borrowed from ",
                         "terms semi-learnedly borrowed from ", "terms orthographically borrowed from ",
                         "terms transliterated from ", "terms calqued from ",
                         "terms partially calqued from ", "terms borrowed back from "))
           or "borrowings from " in c for c in own):
        flags.add("borrowing")
    if any(c == "proper nouns" or c.endswith(" proper nouns") or c in
           ("given names", "surnames", "place names") for c in own):
        flags.add("proper_name")
    if any(c in ("letters", "symbols", "romanizations", "initialisms", "abbreviations")
           for c in own):
        flags.add("nonlexical_proxy")
    if any(c.startswith("terms inherited from ") for c in own):
        flags.add("inherited")
    return {"language_metadata": bool(own), "flags": sorted(flags)}


def fetch_snapshot(words):
    pages = {}
    titles = sorted(set().union(*map(set, words.values())))
    for start in range(0, len(titles), 20):
        params = {"action": "query", "format": "json", "formatversion": 2,
                  "prop": "categories|info", "cllimit": "max", "maxlag": 5,
                  "titles": "|".join(titles[start:start + 20])}
        continuation = {}
        aliases = {}
        while True:
            url = API + "?" + urllib.parse.urlencode(params | continuation)
            request = urllib.request.Request(url, headers={
                "User-Agent": "AccidentalHomophonyResearch/0.1 (https://github.com/NullifiedSec/accidental-homophony)"})
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
            if "error" in payload:
                raise RuntimeError(str(payload["error"]))
            query = payload["query"]
            aliases.update((a["from"], a["to"]) for a in query.get("normalized", []))
            for page in query["pages"]:
                entry = pages.setdefault(page["title"], {"categories": set(), "revision": page.get("lastrevid")})
                revision = page.get("lastrevid")
                if revision is not None:
                    if entry["revision"] not in (None, revision):
                        raise RuntimeError("Page changed during category pagination")
                    entry["revision"] = revision
                entry["categories"].update(c["title"] for c in page.get("categories", []))
            if "continue" not in payload:
                break
            continuation = payload["continue"]
            time.sleep(0.2)
        for before, after in aliases.items():
            if after in pages:
                pages[before] = pages[after]
        print(f"Fetched metadata for {min(start + 20, len(titles))}/{len(titles)} spellings", flush=True)
        time.sleep(0.2)
    result = {}
    for lang, spellings in words.items():
        result[lang] = {}
        for word in spellings:
            page = pages.get(word, {"categories": set(), "revision": None})
            result[lang][word] = classify(lang, page["categories"]) | {"revision": page["revision"]}
    return {"api": API, "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "words": result}


def accepted(meta, policy):
    if policy == "all":
        return True
    excluded = {"borrowing", "proper_name", "nonlexical_proxy"}
    return not excluded.intersection(meta["flags"]) and (
        policy != "require_language_metadata" or meta["language_metadata"])


def run(rows, edges, index, snapshot):
    metadata = snapshot["words"]
    expected = required_words(edges)
    if any(set(metadata[lang]) != set(expected[lang]) for lang in expected):
        raise ValueError("Snapshot does not cover exactly the canonical candidate spellings")
    baseline = compare(rows, index, MODE, DESIGN)
    weights = {tuple(key): (bn_n, en_n, weight)
               for key, bn_n, _, en_n, _, weight in baseline["strata"]}
    report = {"mode": MODE, "design": DESIGN, "denominator": "all frequency-covered filtered source words",
              "metadata_counts": {}, "policies": {}}
    for lang, entries in metadata.items():
        counts = Counter(flag for m in entries.values() for flag in m["flags"])
        report["metadata_counts"][lang] = {"spellings": len(entries),
            "with_language_metadata": sum(m["language_metadata"] for m in entries.values()),
            "flag_counts": dict(sorted(counts.items()))}
    for policy in POLICIES:
        result = {}
        for lang, offset in (("bn", 0), ("en", 1)):
            hits = defaultdict(int)
            raw_hits = 0
            for row in rows[lang]:
                word = row[0]
                if word not in edges[lang] or not accepted(metadata[lang][word], policy):
                    continue
                if any(accepted(metadata["ja"][target], policy) for target in edges[lang][word]):
                    hits[stratum(row, DESIGN)] += 1
                    raw_hits += 1
            weighted = sum(weight * hits[key] / counts[offset] for key, counts in weights.items()
                           if (weight := counts[2]))
            total = baseline["total_overlap_weight"]
            result[lang] = {"n": len(rows[lang]), "hits": raw_hits,
                            "standardized_rate": weighted / total if total else None}
        bn, en = (result[l]["standardized_rate"] for l in ("bn", "en"))
        report["policies"][policy] = {"languages": result, "rate_ratio": bn / en if en else None}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use local metadata snapshot and cached dictionaries")
    args = parser.parse_args()
    rows, edges, index = candidates(get_sources(args.offline, False), load_filtered(args.offline))
    if not SNAPSHOT.exists() and not args.offline:
        snapshot = fetch_snapshot(required_words(edges))
        SNAPSHOT.parent.mkdir(exist_ok=True)
        SNAPSHOT.write_text(json.dumps(snapshot, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    raw = SNAPSHOT.read_bytes()
    snapshot = json.loads(raw)
    report = run(rows, edges, index, snapshot)
    report["snapshot"] = {"api": snapshot["api"], "retrieved_at": snapshot["retrieved_at"],
                          "sha256": hashlib.sha256(raw).hexdigest()}
    path = ROOT / "results" / "lexical-audit.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
