import itertools
import random
import unittest

from feature_experiment import (
    BoundedIndex, FEATURE_COUNT, GAP_COST, encode_lexicon, parse_features,
    substitution_cost, run,
)


def vector(*values):
    return tuple(values) + (0,) * (FEATURE_COUNT - len(values))


def reference_distance(a, b):
    previous = [i * GAP_COST for i in range(len(b) + 1)]
    for i, left in enumerate(a, 1):
        current = [i * GAP_COST]
        for j, right in enumerate(b, 1):
            current.append(min(previous[j] + GAP_COST,
                               current[j - 1] + GAP_COST,
                               previous[j - 1] + substitution_cost(left, right)))
        previous = current
    return previous[-1]


class FeatureTests(unittest.TestCase):
    def test_exact_and_gap_boundaries(self):
        a, b = vector(1), vector(-1)
        index = BoundedIndex([(a, b)])
        self.assertEqual(index.nearest((a, b)), 0)
        self.assertEqual(index.nearest((b, b)), 2)
        self.assertEqual(index.nearest((a,)), GAP_COST)
        self.assertEqual(index.nearest((a, b, b)), GAP_COST)
        self.assertIsNone(index.nearest((a, b, b, b)))

    def test_search_against_reference(self):
        rng = random.Random(42)
        phones = [tuple(rng.choice((-1, 0, 1)) for _ in range(FEATURE_COUNT))
                  for _ in range(5)]
        targets = [tuple(rng.choices(phones, k=rng.randint(1, 4))) for _ in range(25)]
        index = BoundedIndex(targets)
        for length in range(1, 5):
            for query in itertools.product(phones, repeat=length):
                distance = min(reference_distance(query, t) for t in targets)
                self.assertEqual(index.nearest(query), distance if distance <= GAP_COST else None)

    def test_feature_table_validation(self):
        header = "ipa," + ",".join(f"f{i}" for i in range(FEATURE_COUNT))
        row = "a," + ",".join(["+"] * FEATURE_COUNT)
        self.assertEqual(parse_features(header + "\n" + row)["a"], (1,) * FEATURE_COUNT)
        with self.assertRaises(ValueError):
            parse_features(header + "\na,+")
        with self.assertRaises(ValueError):
            parse_features(header + "\n" + row + "\n" + row.replace("+", "-"))

    def test_coverage_and_fallback(self):
        table = {"a": vector(1), "ə˞": vector(-1), "aː": vector(1, 1)}
        encoded, complete, coverage = encode_lexicon(
            {"x": {"a̠", "aː"}, "y": {"ɚ", "bʱ"}, "z": {"bʱ"}}, table)
        self.assertEqual(complete, {"x"})
        self.assertEqual(set(encoded), {"x", "y"})
        self.assertEqual(coverage["words_any_encoded"], 2)
        self.assertEqual(coverage["variants_encoded"], 3)
        self.assertEqual(coverage["unsupported_token_counts"], {"bʱ": 2})
        self.assertEqual(coverage["approximated_token_counts"], {"a̠": 1, "ɚ": 1})
        self.assertIn((table["aː"],), encoded["x"])

    def test_fixed_cohort_thresholds(self):
        a, b = vector(1), vector(-1)
        data = {"fb": "x 10\ny 9", "fe": "e 10\nf 9"}
        filtered = {"bn": "x\ta\ny\ta\ny\tunknown",
                    "en": "e\tb\nf\tb", "ja": "あ\ta", "jh": ""}
        report = run(data, filtered, {"a": a, "b": b}, 100)
        for threshold, result in report["analyses"]["complete"].items():
            self.assertEqual(result["languages"]["bn"]["eligible_words"], 1)
            self.assertEqual(result["languages"]["en"]["raw_hits"], 2 if int(threshold) >= 2 else 0)
        self.assertEqual(report["analyses"]["any"]["0"]["languages"]["bn"]["raw_hits"], 2)


if __name__ == "__main__":
    unittest.main()
