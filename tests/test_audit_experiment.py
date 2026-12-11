import unittest

from audit_experiment import min_two_tokens, merge_target, run, subset_stats


class AuditTests(unittest.TestCase):
    def test_subset(self):
        original = {"a": {"a", "a b"}, "b": {"b"}}
        self.assertEqual(subset_stats(original, {"a": {"a"}})["filtered_pairs"], 1)
        with self.assertRaises(ValueError):
            subset_stats(original, {"a": {"c"}})

    def test_short_variants_and_merge_do_not_mutate(self):
        original = {"a": {"a", "a b"}, "b": {"b"}}
        self.assertEqual(min_two_tokens(original), {"a": {"a b"}})
        self.assertEqual(merge_target(original, {"a": {"a c"}})["a"],
                         {"a", "a b", "a c"})
        self.assertEqual(original["a"], {"a", "a b"})

    def test_source_and_target_filter_independent(self):
        data = {
            "bn": "a\ta b\na\ta d\nb\ta c",
            "en": "x\ta b\ny\ta c",
            "ja": "あ\ta b\nい\ta d",
            "jh": "う\ta c",
            "fb": "a 10\nb 9", "fe": "x 10\ny 9",
        }
        filtered = {"bn": "a\ta d\nb\ta c", "en": data["en"],
                    "ja": "あ\ta b", "jh": data["jh"]}
        scenarios = run(data, filtered)["scenarios"]
        def hits(scenario):
            return scenarios[scenario]["modes"]["literal"]["languages"]["bn"]["raw_hits"]
        self.assertEqual(hits("unfiltered"), 2)
        self.assertEqual(hits("source_filtered"), 2)
        self.assertEqual(hits("target_filtered"), 2)
        self.assertEqual(hits("both_filtered"), 1)


if __name__ == "__main__":
    unittest.main()
