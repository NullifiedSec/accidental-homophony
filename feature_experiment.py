#!/usr/bin/env python3
"""Bounded segment-level feature edit distance using a pinned PanPhon table."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import unicodedata as ud
import urllib.request

from audit_experiment import load_filtered, merge_target
from experiment import ROOT, get_sources, parse_lexicon, ranked_words
from language_experiment import MAX_SOURCE_BYTES, read_verified
from matched_experiment import RANK_BOUNDS, compare

FEATURE_URL = "https://raw.githubusercontent.com/dmort27/panphon/c963ab8870e4434432839b99329a36a572bf22e7/panphon/data/ipa_all.csv"
FEATURE_HASH = "bb21483e005e5031fafad64af0ca8a7ae7c054d0a186e6cc4b9945ce57c148d8"
FEATURE_COUNT = 24
GAP_COST = FEATURE_COUNT * 2
THRESHOLDS = (0, 6, 12, 24, 48)
DEFAULT_MAX_RANK = 2000
# Only used when the exact segment is absent. Preserve aspiration, nasalization and length.
APPROXIMATE_MARKS = str.maketrans("", "", "\u031e\u0320\u031a")
ALIASES = {"ɚ": "ə˞", "ɝ": "ɜ˞"}


def load_feature_table(offline):
    path = ROOT / ".cache" / "ipa_all.csv"
    path.parent.mkdir(exist_ok=True)
    if not path.exists() and not offline:
        with urllib.request.urlopen(FEATURE_URL, timeout=40) as response:
            raw = response.read(MAX_SOURCE_BYTES + 1)
        if len(raw) > MAX_SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != FEATURE_HASH:
            raise ValueError("Invalid downloaded feature table")
        path.write_bytes(raw)
    return parse_features(read_verified(path, {"sha256": FEATURE_HASH}))


def parse_features(text):
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    if header[0] != "ipa" or len(header) != FEATURE_COUNT + 1:
        raise ValueError("Unexpected PanPhon feature header")
    values = {"-": -1, "0": 0, "+": 1}
    table = {}
    for row in reader:
        if len(row) != len(header):
            raise ValueError("Malformed feature row")
        token = ud.normalize("NFD", row[0])
        vector = tuple(values[v] for v in row[1:])
        if token in table and table[token] != vector:
            raise ValueError(f"Conflicting feature vectors: {token}")
        table[token] = vector
    return table


def encode(ipa, table, missing, approximated):
    result = []
    for token in ud.normalize("NFD", ipa).split():
        key = token
        if key not in table:
            key = ALIASES.get(token, token).translate(APPROXIMATE_MARKS)
            if key not in table:
                missing[token] += 1
                continue
            approximated[token] += 1
        result.append(table[key])
    # Reject the whole pronunciation rather than silently deleting unknown segments.
    if len(result) != len(ipa.split()) or not result:
        return None
    return tuple(result)


def encode_lexicon(lexicon, table):
    missing = Counter()
    approximated = Counter()
    encoded = {}
    complete = set()
    variants_total = variants_encoded = 0
    for word, variants in lexicon.items():
        sequences = set()
        valid = 0
        for ipa in variants:
            sequence = encode(ipa, table, missing, approximated)
            if sequence is not None:
                sequences.add(sequence)
                valid += 1
        variants_total += len(variants)
        variants_encoded += valid
        if valid:
            encoded[word] = sequences
        if valid == len(variants) and valid:
            complete.add(word)
    coverage = {
        "words_total": len(lexicon), "words_any_encoded": len(encoded),
        "words_all_encoded": len(complete), "variants_total": variants_total,
        "variants_encoded": variants_encoded,
        "unsupported_token_counts": dict(sorted(missing.items())),
        "approximated_token_counts": dict(sorted(approximated.items())),
    }
    return encoded, complete, coverage


def substitution_cost(a, b):
    return sum(abs(x - y) for x, y in zip(a, b))


class BoundedIndex:
    """Exact nearest distance at or below one gap; larger distances are censored."""

    def __init__(self, sequences):
        self.sequences = set(sequences)
        self.roots = defaultdict(dict)
        self.deleted = set()
        self.phones = set()
        for sequence in self.sequences:
            node = self.roots[len(sequence)]
            for phone in sequence:
                self.phones.add(phone)
                node = node.setdefault(phone, {})
            for i in range(len(sequence)):
                self.deleted.add(sequence[:i] + sequence[i + 1:])
        self.costs = {}

    def costs_for(self, phone):
        if phone not in self.costs:
            self.costs[phone] = {p: substitution_cost(phone, p) for p in self.phones}
        return self.costs[phone]

    def nearest(self, sequence):
        if sequence in self.sequences:
            return 0
        best = GAP_COST + 1
        costs = [self.costs_for(phone) for phone in sequence]
        root = self.roots.get(len(sequence))
        if root is not None:
            def search(node, pos, cost):
                nonlocal best
                if pos == len(sequence):
                    best = min(best, cost)
                    return
                # Nonnegative costs permit exact branch-and-bound pruning.
                options = sorted((costs[pos][phone], phone) for phone in node)
                for delta, phone in options:
                    new_cost = cost + delta
                    if new_cost >= best:
                        break
                    search(node[phone], pos + 1, new_cost)
            search(root, 0, 0)
        # At this bound any indel consumes the entire budget; remaining substitutions
        # must cost zero. Feature-vector equality therefore makes a deletion index exact.
        if best > GAP_COST and (sequence in self.deleted or any(
                sequence[:i] + sequence[i + 1:] in self.sequences for i in range(len(sequence)))):
            best = GAP_COST
        return best if best <= GAP_COST else None


def run(data, filtered, table, max_rank):
    target = merge_target(parse_lexicon(filtered["ja"]), parse_lexicon(filtered["jh"]))
    target_enc, _, target_coverage = encode_lexicon(target, table)
    target_sequences = set().union(*target_enc.values())
    if not target_sequences:
        raise ValueError("No encodable Japanese pronunciations")
    index = BoundedIndex(target_sequences)
    rows_by_lang = {}
    distances = {}
    coverage = {}
    memo = {}
    for lang, freq in (("bn", "fb"), ("en", "fe")):
        rows = [row for row in ranked_words(data[freq], parse_lexicon(filtered[lang]))
                if row[1] <= max_rank]
        encoded, complete, coverage[lang] = encode_lexicon(
            {word: variants for word, _, variants in rows}, table)
        rows_by_lang[lang] = {"complete": [r for r in rows if r[0] in complete],
                              "any": [r for r in rows if r[0] in encoded]}
        distances[lang] = {}
        for word, sequences in encoded.items():
            closest = GAP_COST + 1
            for seq in sorted(sequences):
                if seq not in memo:
                    memo[seq] = index.nearest(seq)
                distance = memo[seq]
                if distance is not None:
                    closest = min(closest, distance)
                if closest == 0:
                    break
            distances[lang][word] = closest
    report = {
        "max_raw_rank": max_rank, "feature_count": FEATURE_COUNT,
        "feature_source": {"url": FEATURE_URL, "sha256": FEATURE_HASH},
        "gap_cost_units": GAP_COST, "distance_divisor": GAP_COST,
        "threshold_units": list(THRESHOLDS), "primary_coverage": "complete",
        "design": "rank_length", "rank_band_upper_bounds": list(RANK_BOUNDS),
        "target_coverage": target_coverage, "target_unique_feature_sequences": len(target_sequences),
        "source_coverage": coverage, "analyses": {},
    }
    for policy in ("complete", "any"):
        rows = {lang: choices[policy] for lang, choices in rows_by_lang.items()}
        if not all(rows.values()):
            raise ValueError(f"Empty source cohort: {policy}")
        report["analyses"][policy] = {}
        for threshold in THRESHOLDS:
            result = compare(rows, {}, "canonical", "rank_length",
                             hit_test=lambda lang, row: distances[lang][row[0]] <= threshold)
            report["analyses"][policy][str(threshold)] = result
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--max-rank", type=int, default=DEFAULT_MAX_RANK)
    args = parser.parse_args()
    if not 1 <= args.max_rank <= RANK_BOUNDS[-1]:
        parser.error("max rank must be between 1 and 50000")
    report = run(get_sources(args.offline, False), load_filtered(args.offline),
                 load_feature_table(args.offline), args.max_rank)
    filename = ("feature-distance.json" if args.max_rank == DEFAULT_MAX_RANK
                else f"feature-distance-rank-{args.max_rank}.json")
    path = ROOT / "results" / filename
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")
    for policy, analyses in report["analyses"].items():
        for threshold, result in analyses.items():
            rates = {lang: (v["raw_hits"], v["eligible_words"], v["standardized_rate"])
                     for lang, v in result["languages"].items()}
            print(policy, threshold, rates, "ratio", result["rate_ratio"])


if __name__ == "__main__":
    main()
