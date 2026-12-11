import itertools
import math
import unittest

from matrix_experiment import analyze, key_distributions, no_hit_probability, prepare_cohorts, shared_budget


class MatrixTests(unittest.TestCase):
    def test_hypergeometric_against_enumeration(self):
        for n in range(1, 8):
            for matches in range(n + 1):
                for draws in range(n + 1):
                    samples = list(itertools.combinations(range(n), draws))
                    expected = sum(all(i >= matches for i in s) for s in samples) / len(samples)
                    self.assertAlmostEqual(no_hit_probability(n, matches, draws), expected)

    def test_cross_stratum_inclusion(self):
        groups = {(1, 1): ["a", "b"], (2, 1): ["a", "c"]}
        mass, inclusion = key_distributions(groups, {(1, 1): 1, (2, 1): 1}, "canonical")
        self.assertAlmostEqual(mass["a"], 0.5)
        self.assertAlmostEqual(inclusion["a"], 0.75)
        self.assertAlmostEqual(math.fsum(mass.values()), 1)

    def test_direction_and_equal_budget(self):
        data = {"x": ({"a": {"a"}}, None),
                "y": ({"a": {"a"}, "b": {"a"}, "c": {"i"}}, None),
                "z": ({"a": {"a"}, "b": {"i"}}, None)}
        result = analyze(data, "dictionary")
        self.assertEqual(result["target_sample_size"], 1)
        matrix = result["modes"]["canonical"]
        self.assertAlmostEqual(matrix["x"]["y"], 2/3)
        self.assertAlmostEqual(matrix["y"]["x"], 2/3)
        self.assertIsNone(matrix["x"]["x"])
        # Different key multiplicities make rates directional for a larger draw budget.
        data["x"][0]["b"] = {"a"}
        result = analyze(data, "dictionary")["modes"]["canonical"]
        self.assertAlmostEqual(result["x"]["y"], 1)
        self.assertAlmostEqual(result["y"]["x"], 2/3)

    def test_frequency_missing_and_no_shared_support(self):
        data = {"x": ({"a": {"a"}}, "a 10"),
                "y": ({"b": {"b"}}, "b 10"),
                "z": ({"a": {"a"}}, None)}
        cohorts = prepare_cohorts(data, "frequency")
        self.assertEqual(set(cohorts), {"x", "y"})
        with self.assertRaisesRegex(ValueError, "No strata"):
            shared_budget(cohorts)

    def test_segmental_recomputes_strata(self):
        data = {"x": ({"a": {"a ˧˥"}}, None), "y": ({"b": {"a"}}, None)}
        with self.assertRaisesRegex(ValueError, "No strata"):
            analyze(data, "dictionary")
        result = analyze(data, "dictionary_segmental")
        self.assertEqual(result["strata"][0]["key"], [1, 1])
        self.assertEqual(result["modes"]["canonical"]["x"]["y"], 1)

    def test_first_variant_and_empty_keys(self):
        data = {"x": ({"a": {"i", "a"}}, None), "y": ({"b": {"a"}}, None)}
        self.assertEqual(analyze(data, "dictionary")["modes"]["canonical"]["x"]["y"], 1)
        mass, inclusion = key_distributions({(1, 0): ["ˈ"]}, {(1, 0): 1}, "canonical")
        self.assertEqual(mass, {})
        self.assertEqual(inclusion, {})


if __name__ == "__main__":
    unittest.main()
