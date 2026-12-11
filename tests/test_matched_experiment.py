import unittest

from matched_experiment import compare, stratum


class MatchedTests(unittest.TestCase):
    def test_rank_boundaries(self):
        self.assertEqual(stratum(("a", 100, {"a"}), "rank"), (0,))
        self.assertEqual(stratum(("a", 101, {"a"}), "rank"), (1,))
        self.assertEqual(stratum(("a", 50000, {"a"}), "rank"), (7,))

    def test_standardization_and_support(self):
        rows = {
            "bn": [("a", 1, {"a"}), ("b", 2, {"b"}), ("c", 101, {"a"}),
                   ("d", 501, {"a"})],
            "en": [("x", 1, {"a"}), ("y", 101, {"b"}), ("z", 102, {"b"})],
        }
        result = compare(rows, {"a": {"あ"}}, "literal", "rank")
        self.assertEqual(result["total_overlap_weight"], 2)
        self.assertEqual(result["shared_strata"], 2)
        self.assertEqual(result["languages"]["bn"]["supported_words"], 3)
        self.assertEqual(result["languages"]["bn"]["standardized_rate"], 0.75)
        self.assertEqual(result["languages"]["en"]["standardized_rate"], 0.5)
        self.assertEqual(result["rate_ratio"], 1.5)

    def test_length_and_variant_controls(self):
        row = ("a", 1, {"a", "a b"})
        self.assertEqual(stratum(row, "rank_length"), (0, 1, 1))
        self.assertEqual(stratum(row, "rank_length_variants"), (0, 1, 1, 2))
        result = compare({"bn": [row], "en": [("x", 1, {"a"})]},
                         {"a": {"あ"}}, "literal", "rank_length_variants")
        self.assertEqual(result["total_overlap_weight"], 0)
        self.assertIsNone(result["rate_difference"])
        self.assertIsNone(result["rate_ratio"])

    def test_zero_reference_rate(self):
        result = compare({"bn": [("a", 1, {"a"})], "en": [("x", 1, {"b"})]},
                         {"a": {"あ"}}, "literal", "rank")
        self.assertEqual(result["rate_difference"], 1)
        self.assertIsNone(result["rate_ratio"])

    def test_any_variant_hit(self):
        result = compare({"bn": [("a", 1, {"a", "b"})], "en": [("x", 1, {"a", "c"})]},
                         {"b": {"ぶ"}}, "literal", "rank_length_variants")
        self.assertEqual(result["languages"]["bn"]["standardized_rate"], 1)
        self.assertEqual(result["languages"]["en"]["standardized_rate"], 0)


if __name__ == "__main__":
    unittest.main()
