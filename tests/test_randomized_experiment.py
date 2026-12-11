import random
import unittest
from collections import Counter

from randomized_experiment import (
    make_groups, prepare_groups, randomize_columns, run, summarize, token_key,
)
from matched_experiment import compare


class RandomizedTests(unittest.TestCase):
    def test_column_multisets_preserved(self):
        columns = (("a", "b", "c"), ("x", "y", "z"))
        words = list(randomize_columns(columns, random.Random(42)))
        for old, new in zip(columns, zip(*words)):
            self.assertEqual(Counter(old), Counter(new))

    def test_shape_partition_and_weights(self):
        rows = {"bn": [("x", 1, {"a b"}), ("y", 2, {"b a"})],
                "en": [("p", 1, {"a b"}), ("q", 2, {"b a"})]}
        baseline = compare(rows, {"ab": {"J"}}, "canonical", "rank_length")
        position = make_groups(rows["bn"], baseline, "bn", "position")
        shape = make_groups(rows["bn"], baseline, "bn", "vowel_shape")
        self.assertEqual(len(position), 1)
        self.assertEqual(len(shape), 2)
        self.assertEqual(prepare_groups(position, {"ab"})[2]["words_in_variable_groups"], 2)
        self.assertEqual(prepare_groups(shape, {"ab"})[2]["words_in_variable_groups"], 0)

    def test_single_variable_column_invariant(self):
        group = [(0.5, (("a", "a"), ("b", "c")))]
        fixed, variable, stats = prepare_groups(group, {"ab"})
        self.assertEqual(fixed, 0.5)
        self.assertEqual(variable, [])
        self.assertEqual(stats["words_in_variable_groups"], 0)

    def test_monte_carlo_tail_with_ties(self):
        result = summarize([0.0, 0.5, 1.0], 0.5)
        self.assertEqual(result["upper_tail_p"], 0.75)
        self.assertEqual(result["lower_tail_p"], 0.75)
        self.assertEqual(result["null_quantiles"][1], 0.5)

    def test_deterministic_run_and_fixed_baseline(self):
        data = {"fb": "x 10\ny 9", "fe": "p 10\nq 9"}
        filtered = {"bn": "x\ta b\ny\ti d", "en": "p\ta b\nq\ti d",
                    "ja": "あ\ta b", "jh": ""}
        a = run(data, filtered, 100, 9, 42)
        b = run(data, filtered, 100, 9, 42)
        self.assertEqual(a, b)
        for model in a["models"].values():
            self.assertEqual(model["summaries"]["bn"]["observed"], 0.5)
            self.assertEqual(len(model["samples"]["gap"]), 9)

    def test_token_key_normalizes_boundary(self):
        self.assertEqual(token_key(("a", "\u0303")), "ã")


if __name__ == "__main__":
    unittest.main()
