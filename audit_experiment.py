#!/usr/bin/env python3
"""Measure sensitivity to upstream phone-inventory and short-IPA filtering."""
import argparse
import hashlib
import json
import urllib.request

from experiment import ROOT, WIKI, MODES, get_sources, parse_lexicon, ranked_words, target_index
from language_experiment import MAX_SOURCE_BYTES, read_verified
from matched_experiment import RANK_BOUNDS, compare

FILTERED_FILES = {
    "bn": "ben_beng_dhaka_broad_filtered.tsv",
    "en": "eng_latn_us_broad_filtered.tsv",
    "ja": "jpn_hani_narrow_filtered.tsv",
    "jh": "jpn_hira_narrow_filtered.tsv",
}
SCENARIOS = {
    "unfiltered": (False, False, False),
    "source_filtered": (True, False, False),
    "target_filtered": (False, True, False),
    "both_filtered": (True, True, False),
    "both_filtered_min_two_tokens": (True, True, True),
}


def load_filtered(offline):
    lock = json.loads((ROOT / "filtered-sources.json").read_text(encoding="utf-8"))
    if set(lock) != set(FILTERED_FILES):
        raise ValueError("Incomplete filtered source lock")
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    result = {}
    for key, filename in FILTERED_FILES.items():
        source = lock[key]
        url = WIKI + filename
        if source["url"] != url:
            raise ValueError(f"Unexpected filtered source URL: {key}")
        path = cache / f"filtered-{key}.txt"
        if not path.exists() and not offline:
            with urllib.request.urlopen(url, timeout=40) as response:
                raw = response.read(MAX_SOURCE_BYTES + 1)
            if len(raw) > MAX_SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError(f"Invalid downloaded filtered source: {key}")
            path.write_bytes(raw)
        result[key] = read_verified(path, source)
    return result


def pair_count(lexicon):
    return sum(len(variants) for variants in lexicon.values())


def subset_stats(original, filtered):
    if any(not variants <= original.get(word, set()) for word, variants in filtered.items()):
        raise ValueError("Filtered lexicon contains pairs not in original lexicon")
    return {
        "original_words": len(original), "filtered_words": len(filtered),
        "original_pairs": pair_count(original), "filtered_pairs": pair_count(filtered),
    }


def min_two_tokens(lexicon):
    result = {}
    for word, variants in lexicon.items():
        retained = {p for p in variants if len(p.split()) >= 2}
        if retained:
            result[word] = retained
    return result


def merge_target(kanji, hiragana):
    target = {word: set(variants) for word, variants in kanji.items()}
    for word, variants in hiragana.items():
        target.setdefault(word, set()).update(variants)
    return target


def run(data, filtered_data):
    original = {k: parse_lexicon(data[k]) for k in FILTERED_FILES}
    filtered = {k: parse_lexicon(filtered_data[k]) for k in FILTERED_FILES}
    report = {
        "max_raw_rank": RANK_BOUNDS[-1],
        "design": "rank_length",
        "rank_band_upper_bounds": list(RANK_BOUNDS),
        "source_retention": {k: subset_stats(original[k], filtered[k]) for k in FILTERED_FILES},
        "scenarios": {},
    }
    for name, (source_filter, target_filter, short_filter) in SCENARIOS.items():
        sources = filtered if source_filter else original
        target_sources = filtered if target_filter else original
        target = merge_target(target_sources["ja"], target_sources["jh"])
        if short_filter:
            target = min_two_tokens(target)
        rows = {}
        for lang, frequency in (("bn", "fb"), ("en", "fe")):
            lexicon = min_two_tokens(sources[lang]) if short_filter else sources[lang]
            rows[lang] = [r for r in ranked_words(data[frequency], lexicon)
                          if r[1] <= RANK_BOUNDS[-1]]
        if not target or not all(rows.values()):
            raise ValueError(f"Empty comparison in scenario {name}")
        report["scenarios"][name] = {
            "target_words": len(target),
            "target_pairs": pair_count(target),
            "modes": {},
        }
        for mode in MODES:
            index = target_index(target, mode)
            result = compare(rows, index, mode, "rank_length")
            report["scenarios"][name]["modes"][mode] = {"target_keys": len(index), **result}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    report = run(get_sources(args.offline, False), load_filtered(args.offline))
    path = ROOT / "results" / "filtered-audit.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")
    for name, scenario in report["scenarios"].items():
        for mode, result in scenario["modes"].items():
            rates = {k: v["standardized_rate"] for k, v in result["languages"].items()}
            print(name, mode, rates, "ratio", result["rate_ratio"])


if __name__ == "__main__":
    main()
