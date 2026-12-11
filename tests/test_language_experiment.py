import copy
import hashlib
from pathlib import Path
import tempfile
import unittest

from language_experiment import read_verified, run, validate_manifest


def fixture_manifest():
    source = {"url": "https://example.org/data", "revision": "fixture-v1",
              "sha256": "a" * 64, "license": "Fixture"}
    return {"id": "xyz-test", "name": "Test language", "dialect": "Fixture",
            "transcription": "broad", "notes": "Synthetic test data",
            "pronunciations": dict(source), "frequencies": dict(source)}


class LanguageTests(unittest.TestCase):
    def test_validation(self):
        manifest = fixture_manifest()
        self.assertEqual(validate_manifest(manifest)["id"], "xyz-test")
        for field, value in (("id", "../x"), ("id", "en"), ("notes", ""), ("transcription", "unknown")):
            bad = dict(manifest, **{field: value})
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_manifest(bad)
        bad = copy.deepcopy(manifest)
        bad["pronunciations"]["sha256"] = "wrong"
        with self.assertRaises(ValueError):
            validate_manifest(bad)
        bad = copy.deepcopy(manifest)
        bad["pronunciations"]["path"] = "/etc/passwd"
        with self.assertRaises(ValueError):
            validate_manifest(bad)

    def test_hash_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.txt"
            path.write_bytes(b"abc")
            source = {"sha256": hashlib.sha256(b"abc").hexdigest()}
            self.assertEqual(read_verified(path, source), "abc")
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                read_verified(path, source)

    def test_generic_comparison_and_labels(self):
        data = {"en": "x\tb", "fe": "x 100",
                "ja": "あ\ta", "jh": "あ\ta"}
        report = run(data, fixture_manifest(), "y\ta", "y 100", 100)
        result = report["modes"]["literal"]["rank_length"]
        self.assertEqual(result["languages"]["xyz-test"]["standardized_rate"], None)
        self.assertIsNone(result["languages"]["en"]["standardized_rate"])
        rank = report["modes"]["literal"]["rank"]
        self.assertEqual(rank["languages"]["xyz-test"]["standardized_rate"], 1)
        self.assertEqual(rank["stratum_columns"], ["key", "xyz-test_n", "xyz-test_hits", "en_n", "en_hits", "weight"])
        self.assertIsNone(rank["rate_ratio"])

    def test_empty_join(self):
        data = {"en": "x\ta", "fe": "x 100", "ja": "あ\ta", "jh": ""}
        with self.assertRaisesRegex(ValueError, "Empty"):
            run(data, fixture_manifest(), "y\ta", "z 100", 100)


if __name__ == "__main__":
    unittest.main()
