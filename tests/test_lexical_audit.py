import io
import json
import unittest
from unittest.mock import patch

from lexical_audit import accepted, classify, fetch_snapshot, run, required_words
from experiment import target_index


class LexicalAuditTests(unittest.TestCase):
    def test_language_specific_flags(self):
        categories = ["Category:English terms borrowed from French",
                      "Category:Japanese proper nouns",
                      "Category:English terms inherited from Old English"]
        meta = classify("en", categories)
        self.assertEqual(meta["flags"], ["borrowing", "inherited"])
        self.assertEqual(classify("ja", categories)["flags"], ["proper_name"])
        self.assertFalse(accepted(meta, "exclude_flagged"))

    def test_missing_metadata_is_not_inheritance(self):
        meta = classify("bn", ["Category:English nouns"])
        self.assertEqual(meta, {"language_metadata": False, "flags": []})
        self.assertTrue(accepted(meta, "exclude_flagged"))
        self.assertFalse(accepted(meta, "require_language_metadata"))

    def test_fixed_denominator_and_alternative_target(self):
        rows = {"bn": [("b", 1, {"a"}), ("c", 2, {"u"})],
                "en": [("e", 1, {"a"}), ("f", 2, {"u"})]}
        edges = {"bn": {"b": {"J", "K"}}, "en": {"e": {"J"}}}
        index = target_index({"J": {"a"}, "K": {"a"}}, "canonical")
        clean = {"language_metadata": True, "flags": []}
        flagged = {"language_metadata": True, "flags": ["proper_name"]}
        snapshot = {"words": {"bn": {"b": clean}, "en": {"e": clean},
                              "ja": {"J": flagged, "K": clean}}}
        report = run(rows, edges, index, snapshot)
        baseline = report["policies"]["all"]["languages"]
        self.assertEqual(baseline["bn"]["standardized_rate"], 0.5)
        self.assertEqual(baseline["en"]["standardized_rate"], 0.5)
        after = report["policies"]["exclude_flagged"]["languages"]
        self.assertEqual(after["bn"]["n"], 2)
        self.assertEqual(after["bn"]["hits"], 1)
        self.assertEqual(after["en"]["n"], 2)
        self.assertEqual(after["en"]["hits"], 0)
        self.assertIsNone(report["policies"]["exclude_flagged"]["rate_ratio"])
        del snapshot["words"]["ja"]["K"]
        with self.assertRaises(ValueError):
            run(rows, edges, index, snapshot)

    def test_category_pagination_keeps_revision_and_flags(self):
        pages = [
            {"query": {"pages": [{"title": "a", "lastrevid": 123,
                                  "categories": [{"title": "Category:English nouns"}]}]},
             "continue": {"clcontinue": "next", "continue": "||"}},
            {"query": {"pages": [{"title": "a", "categories": [
                {"title": "Category:English terms borrowed from French"}]}]}},
        ]
        with patch("lexical_audit.urllib.request.urlopen",
                   side_effect=[io.BytesIO(json.dumps(page).encode()) for page in pages]), \
                patch("lexical_audit.time.sleep"):
            snapshot = fetch_snapshot({"en": ["a"]})
        self.assertEqual(snapshot["words"]["en"]["a"],
                         {"language_metadata": True, "flags": ["borrowing"], "revision": 123})

    def test_required_spellings_deduplicated(self):
        self.assertEqual(required_words({"bn": {"a": {"J", "K"}}, "en": {"b": {"J"}}}),
                         {"bn": ["a"], "en": ["b"], "ja": ["J", "K"]})


if __name__ == "__main__":
    unittest.main()
