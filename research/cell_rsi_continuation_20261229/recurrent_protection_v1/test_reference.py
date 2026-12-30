"""Fresh bounded experiments; no saved scientific result is reused."""
import copy
import unittest
import numpy as np
from tools.hcsn.direct_stem_20261227.qualification_reference import (
    block_reference, protected_head_candidate,
)
from .reference import SOURCE_PINS, assess_delta, compile_continuation, rollout

OBSERVATIONS = {}
COUNTS = dict(matrix_compilations=0, existing_head_solves=0,
              independent_rk4_token_steps=0, actual_torch_forwards=0,
              actual_torch_token_steps=0)

def fixture(low_rank=False, horizon=32):
    x = np.array([.6, -.4, .3, -.2], dtype=np.float64)
    weights = {
        "drive.weight": np.diag([.25, -.2, .1, .15]),
        "drive.bias": np.array([-1., 0., .8, 1.3]),
        "time.weight": .1*np.eye(4), "time.bias": np.array([-2., -.5, .5, 2.]),
        "gate.weight": np.diag([.1, .2, -.1, .2]),
        "gate.bias": np.array([-.4, .2, .6, -.3]),
        "out.weight": np.array([[.35, .1, -.05, .04], [.1, -.3, .07, .02],
                                [.04, .08, .4, -.1], [-.06, .03, .09, .25]]),
        "out.bias": np.array([-.03, .02, .01, -.02]),
    }
    if low_rank:
        weights["out.weight"] = np.outer([.25, -.125, .1875, .125], [1., -.5, .25, .125])
    return dict(width=4, layers=1, rms_eps=1e-6, dt_min=.05, dt_max=1.8,
                residual_scale=.7, weights=weights,
                inputs=np.broadcast_to(x, (1, horizon, 4)).copy(),
                initial_boundary=np.array([[.2, .7, .4, .9]]),
                initial_ready=np.array([[.85, .3, .65, .1]]))

def compile_fixture(value):
    COUNTS["matrix_compilations"] += 1
    return compile_continuation(value, source_pins=SOURCE_PINS)

def old_head():
    return (np.array([[.1, -.2, .3, -.1], [.2, .1, -.1, .25]], dtype=np.float32),
            np.array([.01, -.02], dtype=np.float32))

def candidate(space, target, use_closure):
    weight, bias = old_head()
    old = space.krylov_keys[:, :-1] if use_closure else space.krylov_keys[:1, :-1]
    COUNTS["existing_head_solves"] += 1
    return protected_head_candidate(weight, bias, old, target, requested_delta=.03125)

def delta(value):
    return (value["weight"].astype(np.float64)-value["old_weight"].astype(np.float64),
            value["bias"].astype(np.float64)-value["old_bias"].astype(np.float64))

def alternate_target(value):
    other = copy.deepcopy(value)
    other["inputs"][:] = np.array([-.2, .7, -.5, .4])
    return compile_fixture(other).krylov_keys[0, :-1]

def torch_forward(value, weight=None, bias=None):
    import torch
    from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig
    from tools.hcsn.direct_stem_20261227.upstream.model import HCSNStem, SOURCE
    if SOURCE["profile"] != "input_conditioned_frozen_erlang_v1":
        raise AssertionError("actual consumer profile changed")
    config = HCSNConfig(width=value["width"], layers=1, input_dim=value["width"],
                       heads={"value": dict(dim=2, kind="mse")},
                       **{key: value[key] for key in ("rms_eps", "dt_min", "dt_max", "residual_scale")})
    model = HCSNStem(config, device="cpu", dtype=torch.float64)
    weight, bias = old_head() if weight is None else (weight, bias)
    with torch.no_grad():
        model.input_projection.weight.copy_(torch.eye(value["width"], dtype=torch.float64))
        model.input_projection.bias.zero_()
        for name, array in value["weights"].items():
            site, field = name.split(".")
            getattr(getattr(model.blocks[0], site), field).copy_(torch.from_numpy(array.copy()))
        model.heads["value"].weight.copy_(torch.from_numpy(weight.copy()))
        model.heads["value"].bias.copy_(torch.from_numpy(bias.copy()))
        state = [(torch.from_numpy(value["initial_boundary"].copy()),
                  torch.from_numpy(value["initial_ready"].copy()))]
        result = model(torch.from_numpy(value["inputs"].copy()), state=state,
                       return_edit_cache=True)
    COUNTS["actual_torch_forwards"] += 1
    COUNTS["actual_torch_token_steps"] += value["inputs"].shape[1]
    cache = result["cache"]["blocks"][0]
    return {"hidden": result["hidden"].numpy()[0], "head": result["heads"]["value"].numpy()[0],
            "boundary": cache["b"].numpy()[0], "ready": cache["ready"].numpy()[0]}

class NumericalTests(unittest.TestCase):
    def test_matrix_exponential_matches_existing_independent_rk4(self):
        value = fixture(horizon=16)
        states, keys = rollout(compile_fixture(value), 16)
        oracle = block_reference(value, substeps=512)
        COUNTS["independent_rk4_token_steps"] += 16
        for actual, expected in ((keys[:, :-1], oracle["hidden"][0]),
                                 (states[:, :4], oracle["boundary"][0]),
                                 (states[:, 4:8], oracle["ready"][0])):
            np.testing.assert_allclose(actual, expected, rtol=0., atol=2e-12)
        OBSERVATIONS["rk4_max_hidden_gap"] = float(np.max(np.abs(keys[:, :-1]-oracle["hidden"][0])))

    def test_existing_single_anchor_edit_does_not_protect_continuation(self):
        space = compile_fixture(fixture())
        edit = candidate(space, space.krylov_keys[1, :-1], False)
        self.assertTrue(edit["accepted"])
        assessment = assess_delta(space, *delta(edit), bound_identity=space.identity)
        self.assertLessEqual(float(np.max(np.abs(edit["actual_anchor_shifts"]))), 2e-5)
        self.assertGreater(assessment["replay_max_abs_shift"], .02)
        self.assertFalse(assessment["accepted"])
        OBSERVATIONS["single_anchor_counterexample"] = assessment
        OBSERVATIONS["single_anchor_first_shift"] = float(edit["actual_anchor_shifts"][0])

    def test_full_observable_head_space_has_no_edit_capacity(self):
        value = fixture()
        space = compile_fixture(value)
        edit = candidate(space, alternate_target(value), True)
        self.assertFalse(edit["accepted"])
        assessment = assess_delta(space, np.zeros((2, 4)), np.zeros(2), bound_identity=space.identity)
        self.assertEqual(assessment["numeric_rank"], 5)
        OBSERVATIONS["capacity_exhaustion"] = dict(
            accepted=edit["accepted"], reason=edit["reason"],
            numeric_rank=assessment["numeric_rank"], singular_values=assessment["singular_values"])

    def test_rank_deficient_closure_retains_nonzero_target_direction(self):
        value = fixture(low_rank=True)
        space = compile_fixture(value)
        target = alternate_target(value)
        edit = candidate(space, target, True)
        self.assertTrue(edit["accepted"])
        dw, db = delta(edit)
        assessment = assess_delta(space, dw, db, bound_identity=space.identity)
        self.assertTrue(assessment["accepted"])
        self.assertEqual(assessment["numeric_rank"], 2)
        self.assertGreater(float(np.linalg.norm(dw)), 1e-3)
        self.assertAlmostEqual(float((dw @ target+db)[0]), .03125, delta=2e-4)
        self.assertFalse(assessment["unbounded_float_protection_established"])
        OBSERVATIONS["nonzero_closure_edit"] = assessment
        OBSERVATIONS["nonzero_target_shift"] = float((dw @ target+db)[0])

    def test_readiness_is_part_of_the_continuation_identity(self):
        value = fixture()
        first = compile_fixture(value)
        value["initial_ready"][:] = .2
        other = compile_fixture(value)
        self.assertNotEqual(first.identity, other.identity)
        self.assertGreater(float(np.max(np.abs(first.krylov_keys-other.krylov_keys))), 1e-3)
        with self.assertRaisesRegex(ValueError, "identity"):
            assess_delta(other, np.zeros((2, 4)), np.zeros(2), bound_identity=first.identity)

    def test_unsupported_processes_and_changed_sources_are_rejected(self):
        for change in ("multilayer", "bool_layers", "variable_input", "feedback_edit", "source"):
            value, pins, site = fixture(), SOURCE_PINS.copy(), "head"
            if change == "multilayer": value["layers"] = 2
            if change == "bool_layers": value["layers"] = True
            if change == "variable_input": value["inputs"][0, 1, 0] += .01
            if change == "feedback_edit": site = "drive"
            if change == "source": pins[next(iter(pins))] = "0"*64
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_continuation(value, edit_site=site, source_pins=pins)

    def test_numeric_types_shapes_and_budgets_are_rejected_before_coercion(self):
        for change in ("float32", "complex", "nan", "too_long", "too_wide", "bool_width", "rate"):
            value = fixture()
            if change == "float32": value["inputs"] = value["inputs"].astype(np.float32)
            if change == "complex": value["inputs"] = value["inputs"].astype(np.complex128)
            if change == "nan": value["initial_ready"][0, 0] = np.nan
            if change == "too_long": value["inputs"] = np.zeros((1, 257, 4))
            if change == "too_wide": value["width"] = 129
            if change == "bool_width": value["width"] = True
            if change == "rate": value["dt_max"] = float("inf")
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_continuation(value, source_pins=SOURCE_PINS)

    def test_zero_delta_and_mutated_inputs_keep_scope_explicit(self):
        value = fixture()
        space = compile_fixture(value)
        before = space.krylov_keys.copy()
        value["weights"]["out.weight"][0, 0] += .1
        value["inputs"][:] += .01
        np.testing.assert_array_equal(space.krylov_keys, before)
        self.assertNotEqual(compile_fixture(value).identity, space.identity)
        result = assess_delta(space, np.zeros((2, 4)), np.zeros(2), bound_identity=space.identity)
        self.assertTrue(result["accepted"])
        self.assertFalse(result["quality_improvement_claimed"])
        for horizon in (True, 0, 257):
            with self.assertRaises(ValueError): rollout(space, horizon)
        with self.assertRaises(ValueError):
            assess_delta(space, np.full((2, 4), np.nan), np.zeros(2), bound_identity=space.identity)

class ActualModelTests(unittest.TestCase):
    def test_existing_torch_model_matches_compiled_feature_and_complete_state(self):
        worst = 0.
        for low_rank in (False, True):
            value = fixture(low_rank=low_rank)
            states, keys = rollout(compile_fixture(value), 32)
            actual = torch_forward(value)
            for expected, observed in ((keys[:, :-1], actual["hidden"]),
                                       (states[:, :4], actual["boundary"]),
                                       (states[:, 4:8], actual["ready"])):
                np.testing.assert_allclose(observed, expected, rtol=0., atol=2e-12)
                worst = max(worst, float(np.max(np.abs(expected-observed))))
        OBSERVATIONS["actual_torch_state_feature_max_gap"] = worst

    def test_actual_head_single_anchor_passes_then_later_output_drifts(self):
        value = fixture()
        space = compile_fixture(value)
        edit = candidate(space, space.krylov_keys[1, :-1], False)
        self.assertTrue(edit["accepted"])
        old, new = torch_forward(value), torch_forward(value, edit["weight"], edit["bias"])
        np.testing.assert_array_equal(old["hidden"], new["hidden"])
        np.testing.assert_array_equal(old["boundary"], new["boundary"])
        np.testing.assert_array_equal(old["ready"], new["ready"])
        shifts = new["head"]-old["head"]
        self.assertLessEqual(float(np.max(np.abs(shifts[0]))), 2e-5)
        self.assertGreater(abs(float(shifts[1, 0])), .02)
        OBSERVATIONS["actual_single_anchor_head_shifts"] = shifts[:4].tolist()

    def test_actual_nonzero_closure_edit_protects_256_token_continuation(self):
        value = fixture(low_rank=True, horizon=256)
        space = compile_fixture(value)
        edit = candidate(space, alternate_target(value), True)
        self.assertTrue(edit["accepted"])
        old, new = torch_forward(value), torch_forward(value, edit["weight"], edit["bias"])
        np.testing.assert_array_equal(old["boundary"], new["boundary"])
        np.testing.assert_array_equal(old["ready"], new["ready"])
        gap = float(np.max(np.abs(new["head"]-old["head"])))
        self.assertLessEqual(gap, 2e-5)
        OBSERVATIONS["actual_nonzero_256_token_max_head_gap"] = gap

    def test_actual_continuation_needs_both_renewal_state_components(self):
        value = fixture(horizon=16)
        full = torch_forward(value)
        prefix = copy.deepcopy(value)
        prefix["inputs"] = prefix["inputs"][:, :7].copy()
        first = torch_forward(prefix)
        suffix = copy.deepcopy(value)
        suffix["inputs"] = suffix["inputs"][:, 7:].copy()
        suffix["initial_boundary"] = first["boundary"][-1:]
        suffix["initial_ready"] = first["ready"][-1:]
        resumed = torch_forward(suffix)
        np.testing.assert_allclose(resumed["hidden"], full["hidden"][7:], rtol=0., atol=2e-12)
        suffix["initial_ready"] = np.full((1, 4), .5)
        incomplete = torch_forward(suffix)
        gap = float(np.max(np.abs(incomplete["hidden"]-full["hidden"][7:])))
        self.assertGreater(gap, 1e-3)
        OBSERVATIONS["actual_missing_readiness_max_hidden_gap"] = gap

if __name__ == "__main__":
    unittest.main()
