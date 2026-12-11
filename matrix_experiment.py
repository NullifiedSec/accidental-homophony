#!/usr/bin/env python3
"""Directional expected match rates with a common stratified target budget."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import re
import urllib.request

from experiment import ROOT, WIKI, FREQ, MODES, normalize, parse_lexicon, ranked_words, vowel_segments
from language_experiment import MAX_SOURCE_BYTES, read_verified
from matched_experiment import RANK_BOUNDS, stratum

DESIGNS = ("dictionary", "frequency", "dictionary_segmental", "frequency_segmental")
TONE_LETTERS = str.maketrans("", "", "˥˦˧˨˩")


def load_sources(offline):
    lock = json.loads((ROOT / "matrix-sources.json").read_text(encoding="utf-8"))
    cache = ROOT / ".cache" / "matrix"
    cache.mkdir(parents=True, exist_ok=True)
    data = {}
    for lang, entry in sorted(lock.items()):
        if not re.fullmatch(r"[a-z]{2,3}", lang):
            raise ValueError("Invalid matrix language ID")
        sources = entry["pronunciations"] + ([entry["frequencies"]] if entry["frequencies"] else [])
        if not entry["pronunciations"]:
            raise ValueError(f"Missing pronunciations for {lang}")
        texts = []
        for i, source in enumerate(sources):
            url = source["url"]
            # Restrict network access to the pinned upstream datasets, not contributor URLs.
            if i < len(entry["pronunciations"]):
                allowed = url.startswith(WIKI) and re.fullmatch(r"[a-z0-9_]+_filtered\.tsv", url[len(WIKI):])
            else:
                allowed = url == FREQ + f"{lang}/{lang}_50k.txt"
            if not allowed or not re.fullmatch(r"[0-9a-f]{64}", source["sha256"]):
                raise ValueError(f"Invalid source lock for {lang}")
            path = cache / f"{lang}-{i}.txt"
            if not path.exists() and not offline:
                with urllib.request.urlopen(url, timeout=40) as response:
                    raw = response.read(MAX_SOURCE_BYTES + 1)
                if len(raw) > MAX_SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != source["sha256"]:
                    raise ValueError(f"Invalid downloaded source: {lang}-{i}")
                path.write_bytes(raw)
            texts.append(read_verified(path, source))
        lexicon = defaultdict(set)
        for text in texts[:len(entry["pronunciations"])]:
            for word, variants in parse_lexicon(text).items():
                lexicon[word].update(variants)
        data[lang] = (lexicon, texts[-1] if entry["frequencies"] else None)
    return lock, data


def prepare_cohorts(data, design):
    if design not in DESIGNS:
        raise ValueError(f"Unknown design: {design}")
    frequency_control = design.startswith("frequency")
    strip_tone = design.endswith("_segmental")
    cohorts = {}
    for lang, (lexicon, frequencies) in sorted(data.items()):
        if frequency_control and frequencies is None:
            continue
        rows = (ranked_words(frequencies, lexicon) if frequency_control
                else [(word, 0, variants) for word, variants in lexicon.items()])
        groups = defaultdict(list)
        for row in rows:
            if frequency_control and row[1] > RANK_BOUNDS[-1]:
                continue
            first = min(row[2])
            if strip_tone:
                first = " ".join(first.translate(TONE_LETTERS).split())
            if not first:
                continue
            key = (stratum((row[0], row[1], {first}), "rank_length") if frequency_control
                   else (len(first.split()), vowel_segments(first)))
            groups[key].append(first)
        if not groups:
            raise ValueError(f"Empty cohort: {lang}")
        cohorts[lang] = groups
    if len(cohorts) < 2:
        raise ValueError("Need at least two nonempty language cohorts")
    return cohorts


def shared_budget(cohorts):
    shared = set.intersection(*(set(groups) for groups in cohorts.values()))
    if not shared:
        raise ValueError("No strata shared by every language")
    return {key: min(len(groups[key]) for groups in cohorts.values()) for key in sorted(shared)}


def no_hit_probability(n, matches, draws):
    """Hypergeometric probability of drawing zero matches without replacement."""
    if not 0 <= matches <= n or not 0 <= draws <= n:
        raise ValueError("Invalid hypergeometric counts")
    if matches > n - draws:
        return 0.0
    # Use the shorter equivalent product, avoiding huge integer binomial coefficients.
    if matches < draws:
        return math.prod((n - draws - j) / (n - j) for j in range(matches))
    return math.prod((n - matches - j) / (n - j) for j in range(draws))


def key_distributions(groups, budget, mode):
    """Return source probability masses and target inclusion probabilities."""
    total = sum(budget.values())
    source_mass = defaultdict(float)
    target_absence = {}
    for key, draws in budget.items():
        counts = Counter(normalize(ipa, mode) for ipa in groups[key])
        n = len(groups[key])
        for pronunciation, count in sorted(counts.items()):
            # Empty normalized keys are misses, not phonetic matches.
            if not pronunciation:
                continue
            source_mass[pronunciation] += draws / total * count / n
            absent = no_hit_probability(n, count, draws)
            target_absence[pronunciation] = target_absence.get(pronunciation, 1.0) * absent
    return dict(source_mass), {key: 1 - p for key, p in target_absence.items()}


def analyze(data, design):
    cohorts = prepare_cohorts(data, design)
    budget = shared_budget(cohorts)
    languages = list(cohorts)
    report = {
        "languages": languages, "target_sample_size": sum(budget.values()),
        "shared_strata": len(budget),
        "coverage": {lang: {"eligible_words": sum(map(len, groups.values())),
                            "supported_words": sum(len(groups[key]) for key in budget)}
                     for lang, groups in cohorts.items()},
        "strata": [{"key": list(key), "draws": draws,
                    "counts": {lang: len(groups[key]) for lang, groups in cohorts.items()}}
                   for key, draws in budget.items()],
        "modes": {},
    }
    for mode in MODES:
        distributions = {lang: key_distributions(groups, budget, mode)
                         for lang, groups in cohorts.items()}
        matrix = {}
        for source in languages:
            mass = distributions[source][0]
            matrix[source] = {}
            for target in languages:
                if source == target:
                    # Same-dictionary overlap includes self-matches; omit it.
                    matrix[source][target] = None
                    continue
                probabilities = distributions[target][1]
                matrix[source][target] = math.fsum(
                    weight * probabilities.get(key, 0.0) for key, weight in mass.items())
        report["modes"][mode] = matrix
    return report


def run(data, lock):
    return {"variant_policy": "lexicographically first IPA",
            "weighting": "minimum count in every language per shared stratum",
            "target_sampling": "independent uniform samples without replacement within shared strata",
            "rank_band_upper_bounds": list(RANK_BOUNDS),
            "max_raw_rank": RANK_BOUNDS[-1],
            "source_labels": {lang: entry["label"] for lang, entry in sorted(lock.items())},
            "designs": {design: analyze(data, design) for design in DESIGNS}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    lock, data = load_sources(args.offline)
    report = run(data, lock)
    path = ROOT / "results" / "multilingual-matrix.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for design, result in report["designs"].items():
        print(design, "languages", len(result["languages"]), "target size", result["target_sample_size"])
        for mode, matrix in result["modes"].items():
            pairs = sorted(((rate, source, target)
                            for source, row in matrix.items() for target, rate in row.items()
                            if rate is not None), reverse=True)
            print(mode, pairs[:5])


if __name__ == "__main__":
    main()
