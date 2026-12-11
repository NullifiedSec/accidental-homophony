#!/usr/bin/env python3
"""Compare match rates on shared frequency and pronunciation strata."""
import argparse
from bisect import bisect_left
from collections import defaultdict
import json

from experiment import (
    ROOT, MODES, get_sources, normalize, parse_lexicon,
    ranked_words, target_index, vowel_segments,
)

RANK_BOUNDS = (100, 500, 1000, 2000, 5000, 10000, 20000, 50000)
DESIGNS = ("rank", "rank_length", "rank_length_variants")
LANGUAGES = ("bn", "en")


def stratum(row, design):
    _, rank, variants = row
    rank_band = bisect_left(RANK_BOUNDS, rank)
    if design == "rank":
        return (rank_band,)
    # WikiPron supplies space-delimited IPA segments; length is a proxy, not syllables.
    first = min(variants)
    length = (len(first.split()), vowel_segments(first))
    if design == "rank_length":
        return (rank_band, *length)
    if design == "rank_length_variants":
        return (rank_band, *length, len(variants))
    raise ValueError(design)


def compare(rows_by_language, index, mode, design):
    groups = defaultdict(lambda: {lang: [0, 0] for lang in LANGUAGES})
    for lang in LANGUAGES:
        for row in rows_by_language[lang]:
            _, _, variants = row
            hit = any(normalize(p, mode) in index for p in variants)
            counts = groups[stratum(row, design)][lang]
            counts[0] += 1
            counts[1] += hit

    total_weight = 0
    supported = {lang: [0, 0] for lang in LANGUAGES}
    weighted_hits = {lang: 0.0 for lang in LANGUAGES}
    strata = []
    for key, counts in sorted(groups.items()):
        weight = min(counts[lang][0] for lang in LANGUAGES)
        strata.append([list(key), *counts["bn"], *counts["en"], weight])
        if not weight:
            continue
        total_weight += weight
        for lang in LANGUAGES:
            n, hits = counts[lang]
            supported[lang][0] += n
            supported[lang][1] += hits
            weighted_hits[lang] += weight * hits / n

    metrics = {}
    for lang in LANGUAGES:
        n = len(rows_by_language[lang])
        raw_hits = sum(counts[lang][1] for counts in groups.values())
        supported_n, supported_hits = supported[lang]
        metrics[lang] = {
            "eligible_words": n,
            "raw_hits": raw_hits,
            "raw_rate": raw_hits / n if n else None,
            "supported_words": supported_n,
            "supported_hits": supported_hits,
            "support_fraction": supported_n / n if n else None,
            "standardized_rate": weighted_hits[lang] / total_weight if total_weight else None,
        }
    bn = metrics["bn"]["standardized_rate"]
    en = metrics["en"]["standardized_rate"]
    return {
        "shared_strata": sum(row[-1] > 0 for row in strata),
        "total_strata": len(strata),
        "total_overlap_weight": total_weight,
        "languages": metrics,
        "rate_difference": bn - en if total_weight else None,
        "rate_ratio": bn / en if total_weight and en else None,
        "stratum_columns": ["key", "bn_n", "bn_hits", "en_n", "en_hits", "weight"],
        "strata": strata,
    }


def run(data, max_rank):
    bn, en, ja, jh = (parse_lexicon(data[k]) for k in ("bn", "en", "ja", "jh"))
    for word, variants in jh.items():
        ja[word].update(variants)
    rows = {
        lang: [row for row in ranked_words(data[freq], lexicon) if row[1] <= max_rank]
        for lang, freq, lexicon in (("bn", "fb", bn), ("en", "fe", en))
    }
    report = {
        "max_raw_rank": max_rank,
        "rank_band_upper_bounds": list(RANK_BOUNDS),
        "weighting": "minimum source count per shared stratum",
        "primary_design": "rank_length",
        "modes": {},
    }
    for mode in MODES:
        index = target_index(ja, mode)
        report["modes"][mode] = {
            design: compare(rows, index, mode, design) for design in DESIGNS
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--max-rank", type=int, default=50000)
    args = parser.parse_args()
    if not 1 <= args.max_rank <= RANK_BOUNDS[-1]:
        parser.error("max rank must be between 1 and 50000")
    report = run(get_sources(args.offline, False), args.max_rank)
    path = ROOT / "results" / "matched.json"
    path.parent.mkdir(exist_ok=True)
    # Keep individual strata compact while retaining every aggregate for auditability.
    path.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")
    for mode, designs in report["modes"].items():
        for design, result in designs.items():
            rates = {lang: result["languages"][lang]["standardized_rate"] for lang in LANGUAGES}
            print(mode, design, rates, "ratio", result["rate_ratio"],
                  "overlap weight", result["total_overlap_weight"])


if __name__ == "__main__":
    main()
