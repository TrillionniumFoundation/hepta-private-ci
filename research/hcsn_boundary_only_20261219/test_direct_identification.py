"""Direct recovery from observed states, identifiability and model rejection."""

import copy
import unittest

import numpy as np

import boundary_only as flow
import direct_identification as inverse
from test_boundary_only import fixture


def observations(config, seed=20261219, count=4, steps=24):
    """Expose only u/x/b; internal rates and teacher weights are never inputs."""
    rng = np.random.default_rng(seed)
    layout = flow.describe(config)["layout"]
    rows = []
    for _ in range(count):
        pieces = [rng.uniform(0.5, 1.5, int(row[3] - row[0])) for row in layout]
        x0 = np.concatenate([piece / piece.sum() for piece in pieces])
        b0 = rng.uniform(-0.1, 0.1, 2)
        u = rng.normal(0, 0.2, (steps, 2))
        trace = flow.forward(config, u, x0, b0)
        rows.append({name: trace[name].copy() for name in ("u", "x", "b")})
    return rows


def with_unknowns_removed(config):
    known = copy.deepcopy(config)
    for name in ("W", "Z", "H", "beta"):
        known[name] = np.zeros_like(known[name])
    for cell in known["cells"]:
        cell["weight_call"] = cell["weight_risk"] = 0.0
    return known


class DirectIdentificationTests(unittest.TestCase):
    def test_recovers_unknown_parameters_and_new_trajectories(self):
        teacher = fixture()[0]
        training = observations(teacher)
        known = with_unknowns_removed(teacher)
        recovered = inverse.identify(known, training)["config"]
        for name in ("W", "Z", "H", "beta"):
            np.testing.assert_allclose(recovered[name], teacher[name], atol=2e-9, rtol=0)
            np.testing.assert_array_equal(known[name], 0)
        for actual, expected in zip(recovered["cells"], teacher["cells"]):
            np.testing.assert_allclose([actual["weight_call"], actual["weight_risk"]],
                                       [expected["weight_call"], expected["weight_risk"]],
                                       atol=2e-9, rtol=0)
        for row in observations(teacher, seed=20270102, count=2, steps=37):
            replay = flow.forward(recovered, row["u"], row["x"][0], row["b"][0])
            np.testing.assert_allclose(replay["x"], row["x"], atol=2e-11, rtol=0)
            np.testing.assert_allclose(replay["b"], row["b"], atol=2e-11, rtol=0)

    def test_rank_deficient_local_observations_are_rejected(self):
        teacher = fixture()[0]
        teacher["L"][1] = teacher["L"][0]
        teacher["L"][3] = teacher["L"][2]
        training = observations(teacher)
        with self.assertRaisesRegex(inverse.IdentificationError, "rank|identifiable"):
            inverse.identify(with_unknowns_removed(teacher), training)

    def test_saturated_drive_and_boundary_inverse_are_rejected(self):
        teacher, _, x0, b0 = fixture()
        saturated = flow.forward(teacher, np.full((8, 2), 100.0), x0, b0)
        row = {name: saturated[name].copy() for name in ("u", "x", "b")}
        with self.assertRaisesRegex(inverse.IdentificationError, "sigmoid interior"):
            inverse.identify(with_unknowns_removed(teacher), [row])

        rows = observations(teacher, count=1)
        rows[0]["b"][1, 0] = ((1 - teacher["alpha"]) * rows[0]["b"][0, 0]
                                  + teacher["alpha"] * teacher["B"][0, 0])
        with self.assertRaisesRegex(inverse.IdentificationError, "filter inverse is saturated"):
            inverse.identify(with_unknowns_removed(teacher), rows)

    def test_zero_active_occupancy_is_not_treated_as_observed_rate(self):
        teacher, u, x0, b0 = fixture()
        x0[1] += x0[0]
        x0[0] = 0.0
        trace = flow.forward(teacher, u, x0, b0)
        row = {name: trace[name].copy() for name in ("u", "x", "b")}
        with self.assertRaisesRegex(inverse.IdentificationError, "occupancy"):
            inverse.identify(with_unknowns_removed(teacher), [row])

    def test_inconsistent_refractory_queue_is_rejected(self):
        teacher = fixture()[0]
        rows = observations(teacher, count=1)
        # Corrupt only the final queue output, so later rate reconstruction
        # cannot reject the data before the queue consistency check is reached.
        rows[0]["x"][-1, 9] += 0.005
        with self.assertRaisesRegex(inverse.IdentificationError, "refractory queue"):
            inverse.identify(with_unknowns_removed(teacher), rows)

    def test_wrong_physical_model_is_detected(self):
        teacher = fixture()[0]
        rows = observations(teacher)
        known = with_unknowns_removed(teacher)
        known["cells"][0]["diffusion"] = 0.301
        # The changed model remains inside the forward domain. Detection comes
        # from incompatible observed transitions, not an invalid grid or shape.
        flow.checked(known)
        with self.assertRaisesRegex(inverse.IdentificationError, "do not fit the declared model"):
            inverse.identify(known, rows)

    def test_known_diffusion_underflow_matches_forward_rejection(self):
        teacher = fixture()[0]
        for cell in teacher["cells"]:
            cell["diffusion"] = 1e-150
        rows = observations(teacher, count=3, steps=20)
        known = with_unknowns_removed(teacher)
        for cell in known["cells"]:
            cell["diffusion"] = 1e-200
        # A zero-underflow diffusion used to fit these records at ~5e-14
        # residual, then return a configuration the forward model rejected.
        with self.assertRaisesRegex(inverse.IdentificationError, "known boundary-only geometry"):
            inverse.identify(known, rows)

    def test_known_readout_ownership_must_match_actual_support(self):
        teacher = fixture()[0]
        rows = observations(teacher, count=3, steps=20)
        known = with_unknowns_removed(teacher)
        known["readout_owners"] = [1, 1, 0, 0]
        with self.assertRaisesRegex(inverse.IdentificationError, "known boundary-only geometry"):
            inverse.identify(known, rows)

    def test_finite_extreme_wrong_inputs_do_not_pass_with_nan_residual(self):
        teacher = fixture()[0]
        rows = observations(teacher, count=3, steps=20)
        for row in rows:
            row["u"][:] = 1e308
        with np.errstate(over="ignore", invalid="ignore"):
            with self.assertRaises(inverse.IdentificationError):
                inverse.identify(with_unknowns_removed(teacher), rows)


if __name__ == "__main__":
    unittest.main()
