#!/usr/bin/env python3
"""Conditional randomization baselines for canonical pronunciation matches."""
import argparse
from collections import defaultdict
import json
import math
import random
import statistics
import unicodedata as ud

from audit_experiment import load_filtered, merge_target
from experiment import ROOT, get_sources, normalize, parse_lexicon, ranked_words, target_index, vowel_segments
from matched_experiment import RANK_BOUNDS, compare, stratum

MODE = "canonical"
DESIGN = "rank_length"
LANGUAGES = ("bn", "en")
MODELS = ("position", "vowel_shape")
DEFAULT_TRIALS = 499
DEFAULT_SEED = 20261211


def token_key(tokens):
    return ud.normalize("NFC", "".join(tokens))


def make_groups(rows, baseline, lang, model):
    """Group supported words by observed stratum and optionally vowel-token shape."""
    if model not in MODELS:
        raise ValueError(f"Unknown null model: {model}")
    offset = 1 if lang == "bn" else 3
    total = baseline["total_overlap_weight"]
    weights = {tuple(s[0]): s[-1] / s[offset] / total
               for s in baseline["strata"] if s[-1]}
    groups = defaultdict(list)
    for row in rows:
        key = stratum(row, DESIGN)
        if key not in weights:
            continue
        raw = min(row[2]).split()
        tokens = tuple(normalize(token, MODE) for token in raw)
        if token_key(tokens) != normalize(min(row[2]), MODE):
            raise ValueError("Tokenwise canonical key differs from baseline")
        shape = tuple(vowel_segments(token) for token in raw) if model == "vowel_shape" else ()
        groups[(key, shape)].append(tokens)
    result = []
    for (key, _), words in sorted(groups.items()):
        columns = tuple(tuple(col) for col in zip(*words))
        result.append((weights[key], columns))
    return result


def randomize_columns(columns, rng):
    shuffled = []
    for col in columns:
        values = list(col)
        if len(set(values)) > 1:
            rng.shuffle(values)
        shuffled.append(values)
    return zip(*shuffled)


def prepare_groups(groups, target):
    """Precompute invariant contributions; skip groups with no permutable columns."""
    fixed = 0.0
    movable = 0
    variable = []
    total_words = 0
    for weight, columns in groups:
        n = len(columns[0])
        total_words += n
        # A group can be invariant even when all words are not identical if only
        # one column varies: the multiset of complete words then cannot change.
        if sum(len(set(col)) > 1 for col in columns) < 2:
            fixed += weight * sum(token_key(word) in target for word in zip(*columns))
        else:
            movable += n
            variable.append((weight, columns))
    return fixed, variable, {"supported_words": total_words,
                             "words_in_variable_groups": movable,
                             "groups": len(groups), "variable_groups": len(variable)}


def simulate(prepared, target, rng):
    fixed, groups, _ = prepared
    return math.fsum([fixed, *(weight * sum(token_key(word) in target
                                          for word in randomize_columns(columns, rng))
                              for weight, columns in groups)])


def quantile(values, p):
    """Linear interpolation between sorted order statistics."""
    ordered = sorted(values)
    position = p * (len(ordered) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def summarize(values, observed):
    mean = statistics.fmean(values)
    n = len(values)
    # Tolerance avoids classifying floating-point roundoff as a strict inequality.
    above = sum(v >= observed - 1e-12 for v in values)
    below = sum(v <= observed + 1e-12 for v in values)
    return {"observed": observed, "null_mean": mean,
            "null_sd": statistics.stdev(values) if n > 1 else 0.0,
            "null_quantiles": [quantile(values, p) for p in (0.025, 0.5, 0.975)],
            "observed_minus_null_mean": observed - mean,
            "upper_tail_count": above, "lower_tail_count": below,
            "upper_tail_p": (above + 1) / (n + 1),
            "lower_tail_p": (below + 1) / (n + 1)}


def run(data, filtered, max_rank, trials, seed):
    if not 1 <= max_rank <= RANK_BOUNDS[-1] or trials < 1:
        raise ValueError("Invalid rank cutoff or trial count")
    target = target_index(merge_target(parse_lexicon(filtered["ja"]),
                                       parse_lexicon(filtered["jh"])), MODE)
    rows = {}
    for lang, freq in (("bn", "fb"), ("en", "fe")):
        rows[lang] = [(word, rank, {min(variants)})
                      for word, rank, variants in ranked_words(data[freq], parse_lexicon(filtered[lang]))
                      if rank <= max_rank]
    if not target or not all(rows.values()):
        raise ValueError("Empty source cohort or target")
    baseline = compare(rows, target, MODE, DESIGN)
    if not baseline["total_overlap_weight"]:
        raise ValueError("No shared strata")
    observed = {lang: baseline["languages"][lang]["standardized_rate"] for lang in LANGUAGES}
    observed["gap"] = observed["bn"] - observed["en"]
    report = {"max_raw_rank": max_rank, "trials": trials, "seed": seed,
              "mode": MODE, "design": DESIGN, "variant_policy": "lexicographically first IPA",
              "rank_band_upper_bounds": list(RANK_BOUNDS), "target_keys": len(target),
              "baseline": baseline, "primary_model": "vowel_shape", "models": {}}
    for model_index, model in enumerate(MODELS):
        prepared = {lang: prepare_groups(make_groups(rows[lang], baseline, lang, model), target)
                    for lang in LANGUAGES}
        rng = random.Random(seed + model_index)
        samples = {lang: [] for lang in (*LANGUAGES, "gap")}
        for _ in range(trials):
            rates = {lang: simulate(prepared[lang], target, rng) for lang in LANGUAGES}
            for lang in LANGUAGES:
                samples[lang].append(rates[lang])
            samples["gap"].append(rates["bn"] - rates["en"])
        report["models"][model] = {
            "group_stats": {lang: prepared[lang][2] for lang in LANGUAGES},
            "summaries": {key: summarize(values, observed[key]) for key, values in samples.items()},
            "samples": samples,
        }
        print(model, {key: {"observed": s["observed"], "null": s["null_mean"],
                           "p_upper": s["upper_tail_p"]}
                      for key, s in report["models"][model]["summaries"].items()}, flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--max-rank", type=int, default=50000)
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    if not 1 <= args.max_rank <= RANK_BOUNDS[-1] or args.trials < 1:
        parser.error("rank cutoff must be between 1 and 50000; trials must be positive")
    report = run(get_sources(args.offline, False), load_filtered(args.offline),
                 args.max_rank, args.trials, args.seed)
    filename = (f"randomized-rank-{args.max_rank}.json"
                if args.trials == DEFAULT_TRIALS and args.seed == DEFAULT_SEED
                else f"randomized-rank-{args.max_rank}-trials-{args.trials}-seed-{args.seed}.json")
    path = ROOT / "results" / filename
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")


if __name__ == "__main__":
    main()
