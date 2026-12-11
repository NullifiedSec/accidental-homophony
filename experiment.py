#!/usr/bin/env python3
"""Reproduce the exploratory accidental homophony pilot."""
import argparse
import collections
import concurrent.futures
import csv
import hashlib
import json
from pathlib import Path
import unicodedata as ud
import urllib.request

ROOT = Path(__file__).resolve().parent
WIKI = "https://raw.githubusercontent.com/CUNY-CL/wikipron/d282e848a211ea31cfd730f0ced8bc8cdab9e83d/data/scrape/tsv/"
FREQ = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/525f9b560de45753a5ea01069454e72e9aa541c6/content/2018/"
URLS = {
    "bn": WIKI + "ben_beng_dhaka_broad.tsv",
    "en": WIKI + "eng_latn_us_broad.tsv",
    "ja": WIKI + "jpn_hani_narrow.tsv",
    "jh": WIKI + "jpn_hira_narrow.tsv",
    "fb": FREQ + "bn/bn_50k.txt",
    "fe": FREQ + "en/en_50k.txt",
}
MODES = ("literal", "canonical", "relaxed")
RELAXED = str.maketrans({
    "ɑ": "a", "ɐ": "a", "ɪ": "i", "ɛ": "e", "ʊ": "u",
    "ɯ": "u", "ɨ": "u", "ɹ": "ɾ", "r": "ɾ", "β": "b",
    "ɸ": "f", "ɕ": "ʃ", "ʑ": "ʒ",
})
VOWELS = "aeiouɑɐɒæɛɪʊɯɨɜɞəɚɝɔøœyɶɤʌɘɵ"

def word_key(word):
    return ud.normalize("NFC", word).casefold()

def normalize(ipa, mode):
    if mode not in MODES:
        raise ValueError(mode)
    ipa = "".join(ipa.split()).translate(str.maketrans("", "", "ˈˌ͜͡"))
    if mode == "literal":
        return ud.normalize("NFC", ipa)
    ipa = "".join(c for c in ud.normalize("NFD", ipa)
                  if not ud.combining(c) or c in "\u0303\u0329\u032f")
    ipa = ipa.translate(str.maketrans({"ɡ": "g", "ɴ": "n", "ɫ": "l"}))
    if mode == "relaxed":
        ipa = ipa.translate(RELAXED)
    return ud.normalize("NFC", ipa)

def parse_lexicon(text):
    result = collections.defaultdict(set)
    for line in text.splitlines():
        fields = line.split("\t")
        if len(fields) == 2 and fields[0] and fields[1].strip():
            result[word_key(fields[0])].add(fields[1].strip())
    return result

def ranked_words(text, lexicon):
    seen = set()
    result = []
    for rank, line in enumerate(text.splitlines(), 1):
        fields = line.rsplit(" ", 1)
        if len(fields) != 2 or not fields[1].isdigit():
            continue
        word = word_key(fields[0])
        if word in seen or not any(ud.category(c).startswith("L") for c in word):
            continue
        seen.add(word)
        if word in lexicon:
            result.append((word, rank, lexicon[word]))
    return result

def target_index(lexicon, mode):
    result = collections.defaultdict(set)
    for word, pronunciations in lexicon.items():
        for ipa in pronunciations:
            key = normalize(ipa, mode)
            if key:
                result[key].add(word)
    return result

def vowel_segments(ipa):
    return sum(c in VOWELS for c in ud.normalize("NFD", ipa))

def measure(rows, index, mode):
    matched = []
    strata = collections.defaultdict(lambda: {"n": 0, "hits": 0})
    first_hits = 0
    for word, rank, pronunciations in rows:
        first = min(pronunciations)
        first_hits += normalize(first, mode) in index
        keys = sorted({normalize(p, mode) for p in pronunciations} & index.keys())
        strata[vowel_segments(first)]["n"] += 1
        if keys:
            strata[vowel_segments(first)]["hits"] += 1
            matched.append((word, rank, keys))
    n = len(rows)
    return {
        "n": n,
        "hits": len(matched),
        "rate": len(matched) / n if n else None,
        "max_raw_rank": rows[-1][1] if n else None,
        "first_variant_hits": first_hits,
        "mean_variants": sum(len(p) for _, _, p in rows) / n if n else None,
        "vowel_segment_strata": dict(sorted(strata.items())),
    }, matched

def get_sources(offline, initialize):
    lock_path = ROOT / "sources.json"
    lock = json.loads(lock_path.read_text()) if lock_path.exists() else {}
    if not initialize and set(lock) != set(URLS):
        raise RuntimeError("Missing or incomplete source lock")
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    def get(item):
        name, url = item
        path = cache / (name + ".txt")
        if path.exists():
            raw = path.read_bytes()
        elif offline:
            raise RuntimeError(f"Missing cached source: {name}")
        else:
            with urllib.request.urlopen(url, timeout=40) as response:
                raw = response.read()
        entry = {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}
        if name in lock and entry != lock[name]:
            raise RuntimeError(f"Source hash or URL mismatch: {name}")
        if not path.exists():
            path.write_bytes(raw)
        return name, raw.decode("utf-8-sig"), entry
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        fetched = list(executor.map(get, URLS.items()))
    if initialize and not lock:
        lock_path.write_text(json.dumps({k: e for k, _, e in fetched}, indent=2) + "\n")
    return {k: s for k, s, _ in fetched}

def run(data, n, raw_rank, outdir):
    bn, en, ja, jh = (parse_lexicon(data[k]) for k in ("bn", "en", "ja", "jh"))
    for word, pronunciations in jh.items():
        ja[word].update(pronunciations)
    all_rows = {"bn": ranked_words(data["fb"], bn), "en": ranked_words(data["fe"], en)}
    n = min(n, *(len(r) for r in all_rows.values()))
    if not n:
        raise RuntimeError("Empty joined sample")
    report = {
        "equal_sample_size": n, "raw_rank_cutoff": raw_rank,
        "lexicon_words": {"bn": len(bn), "en": len(en), "ja": len(ja)},
        "frequency_covered_words": {k: len(v) for k, v in all_rows.items()},
        "modes": {},
    }
    outdir.mkdir(parents=True, exist_ok=True)
    for mode in MODES:
        index = target_index(ja, mode)
        record = {"target_keys": len(index), "equal_covered": {}, "fixed_raw_rank": {}}
        for lang, rows in all_rows.items():
            metrics, matched = measure(rows[:n], index, mode)
            record["equal_covered"][lang] = metrics
            record["fixed_raw_rank"][lang], _ = measure(
                [row for row in rows if row[1] <= raw_rank], index, mode)
            with (outdir / f"matches-{mode}-{lang}.csv").open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["source_word", "raw_rank", "pronunciation_key", "japanese_spellings_json"])
                for word, rank, keys in matched:
                    for key in keys:
                        writer.writerow([word, rank, key, json.dumps(sorted(index[key]), ensure_ascii=False)])
        report["modes"][mode] = record
    (outdir / "pilot.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=2000)
    parser.add_argument("--raw-rank", type=int, default=2000)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--initialize-lock", action="store_true", help="Maintainer-only initial source lock")
    args = parser.parse_args()
    if min(args.n, args.raw_rank) < 1:
        parser.error("sample sizes must be positive")
    report = run(get_sources(args.offline, args.initialize_lock), args.n, args.raw_rank, ROOT / "results")
    for mode, record in report["modes"].items():
        print(mode, {k: (v["hits"], v["n"]) for k, v in record["equal_covered"].items()})

if __name__ == "__main__":
    main()
