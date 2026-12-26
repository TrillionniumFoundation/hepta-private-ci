"""Reject impossible persisted moments before executing new graph requests.

These are necessary numeric consistency checks, not authentication of the
historical samples. Graph providers remain explicitly scripted controls.
"""

import copy
from dataclasses import replace
import json
import unittest

import numpy as np

from .. import data
from .circuit_contract import digest
from .circuit_router import prompt_features
from .circuit_router_online import (
    _numerically_consistent,
    _restore,
    _validate_moments,
    fit_incremental_router,
)
from . import test_circuit_router_online as fixtures
from .test_circuit_runtime import ScriptedCells


class RouterMomentTests(unittest.TestCase):
    setUp = fixtures.IncrementalRouterTests.setUp
    append = fixtures.IncrementalRouterTests.append

    def replace_moments(self, state, gram, rhs, target_gram):
        changed = copy.deepcopy(state)
        hessian = gram + self.plan.ridge * np.eye(gram.shape[0])
        changed.update(
            gram=gram.tolist(),
            rhs=rhs.tolist(),
            yty=target_gram.tolist(),
            inverse=np.linalg.solve(hessian, np.eye(gram.shape[0])).tolist(),
            weights=np.linalg.solve(hessian, rhs).T.tolist(),
        )
        return changed

    def reject(self, state, name):
        generated = ScriptedCells(self.cells)
        before = digest(state)
        with self.assertRaises(ValueError):
            fit_incremental_router(
                self.records[1:2],
                self.graphs,
                self.cells,
                self.budget,
                generated,
                data.verify_answer,
                self.root / name,
                plan=self.plan,
                previous_state=state,
                expected_state_digest=before,
            )
        self.assertEqual(generated.requests, [])
        self.assertFalse((self.root / name).exists())
        self.assertEqual(digest(state), before)

    def test_rehashed_rank_exceeds_declared_sample_count(self):
        _, _, _, state = self.append(self.records[:1], "first")
        gram = np.zeros((9, 9))
        gram[0, 0] = gram[1, 1] = 0.5
        gram[-1, -1] = 1.0
        changed = self.replace_moments(state, gram, np.zeros((9, 2)), np.zeros((2, 2)))
        self.reject(changed, "rank-three-for-one-row")

    def test_small_output_energy_cannot_hide_impossible_cross_moments(self):
        _, _, _, state = self.append(self.records[:1], "first")
        x = prompt_features(self.records[0], self.plan.feature_dimensions)[0]
        for index, energy in enumerate((0.0, 2.5e-25)):
            changed = self.replace_moments(
                state,
                np.outer(x, x),
                np.outer(x, [1e-12, 1e-12]),
                np.full((2, 2), energy),
            )
            with self.subTest(energy=energy):
                self.reject(changed, f"impossible-small-energy-{index}")

    def test_bias_and_feature_energy_agree_with_declared_rows(self):
        _, _, _, state = self.append(self.records[:1], "first")
        for index, x in enumerate(
            (
                np.asarray([1.0] + [0.0] * 7 + [2.0]),
                np.asarray([0.5] + [0.0] * 7 + [1.0]),
            )
        ):
            changed = self.replace_moments(
                state,
                np.outer(x, x),
                np.zeros((9, 2)),
                np.zeros((2, 2)),
            )
            with self.subTest(case=index):
                self.reject(changed, f"impossible-feature-{index}")

    def test_serialized_matrices_do_not_coerce_strings_or_booleans(self):
        _, _, _, state = self.append(self.records[:1], "first")
        for index, scalar in enumerate(("1.0", True)):
            changed = copy.deepcopy(state)
            changed["gram"][-1][-1] = scalar
            with self.subTest(scalar=scalar):
                self.reject(changed, f"coerced-{index}")

    def test_feasible_moments_keep_tiny_large_and_zero_utilities(self):
        _, _, _, state = self.append(self.records[:1], "first")
        x = prompt_features(self.records[0], self.plan.feature_dimensions)[0]
        for scale in (0.0, 1e-120, 1.0, 1e120):
            y = np.asarray([scale, -scale])
            changed = self.replace_moments(
                state,
                np.outer(x, x),
                np.outer(x, y),
                np.outer(y, y),
            )
            with self.subTest(scale=scale):
                restored = _restore(changed, digest(changed), changed["binding"], 9, 2)
                np.testing.assert_array_equal(restored["rhs"], np.outer(x, y))

    def test_overflowed_residual_is_not_a_consistent_solution(self):
        with np.errstate(over="ignore", invalid="ignore"):
            accepted = _numerically_consistent(
                np.zeros((2, 2)),
                np.zeros((2, 2)),
                np.eye(2) * 1e-200,
                np.ones((2, 2)) * 1e200,
                1e200,
            )
        self.assertFalse(accepted)

    def test_real_moments_accept_bounded_rank_and_different_coordinate_scales(self):
        rng = np.random.default_rng(391)
        for count in (1, 2, 7, 4096):
            features = rng.standard_normal((count, 64))
            features /= np.linalg.norm(features, axis=1, keepdims=True)
            if count > 1:
                features[0] = 0
            x = np.column_stack((features, np.ones(count)))
            y = rng.standard_normal((count, 32))
            y[:, 0] = 0
            y[:, 1] = y[:, 2]
            for scale in (1e-120, 1.0, 1e120):
                targets = y * scale
                with self.subTest(count=count, scale=scale):
                    _validate_moments(
                        x.T @ x, x.T @ targets, targets.T @ targets, count
                    )

    def test_underflowed_energy_keeps_search_without_publishing_unrestorable_state(
        self,
    ):
        self.plan = replace(
            self.plan, output_token_penalty=0, model_call_penalty=1e-156
        )
        generated = ScriptedCells(self.cells)
        output = self.root / "subnormal"
        with self.assertRaisesRegex(ValueError, "subnormal moment energy"):
            fit_incremental_router(
                self.records[:1],
                self.graphs,
                self.cells,
                self.budget,
                generated,
                data.verify_answer,
                output,
                plan=self.plan,
            )
        self.assertEqual(len(generated.requests), 4)
        search = json.loads((output / "batch/SEARCH.json").read_text())
        self.assertTrue(
            all(row["utility"] == -1e-156 for row in search["observations"])
        )
        for name in ("STATE.json", "ONLINE_ROUTER.json", "ONLINE_SEARCH.json"):
            self.assertFalse((output / name).exists())


if __name__ == "__main__":
    unittest.main()
