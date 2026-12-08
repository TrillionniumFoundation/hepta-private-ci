"""Population, paired innovation streams and held-out source separation."""

import unittest

from .proper_fitting_plan_v4 import (
    ARMS, SUBSETS, UPDATES, all_runs, development_case, protocol, training_cases,
)


class ProperFittingPlanTests(unittest.TestCase):
    def test_complete_counts_and_all_sources_are_explicit(self):
        plan = protocol()
        self.assertEqual(len(all_runs()), 20)
        self.assertEqual(plan["counts"]["training_latent_particle_paths"], 215040)
        self.assertEqual(plan["counts"]["DEV_actual_media_files"], 92160)
        for arm in ARMS:
            population = [case for update in range(UPDATES) for case in training_cases(update, arm)]
            self.assertEqual(len(population), 3840)
            self.assertEqual({c["source_id"] for c in population}, set(range(256)))
            self.assertEqual({(c["source_id"], c["subset"]) for c in population},
                             {(source, mask) for source in range(256) for mask in SUBSETS})

    def test_all_arms_share_sources_and_nested_core_streams_but_roles_are_disjoint(self):
        role_streams = []
        for qualification in (False, True):
            core, emission = set(), set()
            for update in range(2 if qualification else UPDATES):
                reference = training_cases(update, "kernel_cv_k4", qualification=qualification)
                for arm in ARMS:
                    actual = training_cases(update, arm, qualification=qualification)
                    for left, right in zip(reference, actual, strict=True):
                        self.assertEqual((left["source_id"], left["subset"], left["namespace"]),
                                         (right["source_id"], right["subset"], right["namespace"]))
                        self.assertEqual(left["seeds"][:len(right["seeds"])], right["seeds"])
                for case in reference:
                    self.assertFalse(core.intersection(case["seeds"]))
                    self.assertFalse(emission.intersection(case["emission_seeds"]))
                    core.update(case["seeds"]); emission.update(case["emission_seeds"])
            self.assertFalse(core.intersection(emission)); role_streams.append(core | emission)
        dev = [development_case(source, mask) for source in range(16) for mask in SUBSETS]
        dev_streams = [seed for c in dev for seed in c["core_seeds"] + c["emission_seeds"]]
        self.assertEqual(len(dev_streams), len(set(dev_streams)))
        self.assertFalse(role_streams[0].intersection(role_streams[1]))
        self.assertFalse(set(dev_streams).intersection(role_streams[0] | role_streams[1]))

    def test_outside_the_declared_population_is_rejected(self):
        for args in ((256, ARMS[0]), (-1, ARMS[0]), (0, "unregistered")):
            with self.assertRaises(ValueError):
                training_cases(*args)
        with self.assertRaises(ValueError):
            training_cases(2, ARMS[0], qualification=True)
        for args in ((16, 1), (0, 0), (0, 16)):
            with self.assertRaises(ValueError):
                development_case(*args)


if __name__ == "__main__":
    unittest.main()
