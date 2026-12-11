import unittest
from experiment import normalize, parse_lexicon, ranked_words, target_index, measure

class PilotTests(unittest.TestCase):
    def test_normalization(self):
        self.assertNotEqual(normalize("t̪ o", "literal"), normalize("t o̞", "literal"))
        self.assertEqual(normalize("t̪ o", "canonical"), normalize("t o̞", "canonical"))
        self.assertEqual(normalize("t̪ a ɹ a", "relaxed"), normalize("t a̠ ɾ a̠", "relaxed"))
        self.assertNotEqual(normalize("a", "canonical"), normalize("aː", "canonical"))
        self.assertNotEqual(normalize("a", "canonical"), normalize("ã", "canonical"))
    def test_join_and_dedup(self):
        lex = parse_lexicon("Word\tw ə d\nword\tw ɜ d\nword\tw ə d\nother\to")
        rows = ranked_words("missing 100\nWORD 80\nword 50\nother 20", lex)
        self.assertEqual([(w, r, len(p)) for w, r, p in rows], [("word", 2, 2), ("other", 4, 1)])
    def test_any_variant_word_count(self):
        index = target_index(parse_lexicon("竹\tt a̠ k e̞\n他家\tt a̠ k e̞"), "canonical")
        rows = [("তাকে", 43, {"t̪ ä k e", "x"}), ("no", 44, {"x"})]
        metrics, matches = measure(rows, index, "canonical")
        self.assertEqual((metrics["hits"], metrics["n"], metrics["rate"]), (1, 2, 0.5))
        self.assertEqual(len(index["take"]), 2)
        self.assertEqual(len(matches), 1)
    def test_empty_rows(self):
        metrics, _ = measure([], {}, "literal")
        self.assertIsNone(metrics["rate"])

if __name__ == "__main__":
    unittest.main()
