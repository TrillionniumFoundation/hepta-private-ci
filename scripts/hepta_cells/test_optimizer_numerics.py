"""Actual recurrent Adam updates at finite floating-point range boundaries."""

import math
import unittest

import numpy as np

from hepta_pred1.models import Model

from .cfc import CfCModel


# A research harness may retain these actual before/after arrays without
# replacing model methods. Ordinary unittest execution leaves them in memory.
CAPTURES = []
KINDS = ("diag_ssm", "gru", "cfc")


def snapshot(model):
    return {
        "steps": model.steps,
        "arrays": {
            prefix + name: value.copy()
            for prefix, group in (
                ("p_", model.params),
                ("m_", model.m),
                ("v_", model.v),
            )
            for name, value in group.items()
        },
    }


def model_for(kind, *, tail=False):
    factory = CfCModel if kind == "cfc" else Model
    model = factory(kind, 1, 1, 2, 1, 53)
    for parameter in model.params.values():
        parameter.fill(0.0)
    if tail:
        model.params["by"][:] = [400.0, 0.0]
    else:
        model.params["Wy"][0] = [1.0, -1.0]
    return model


def captured_fit(label, model, action, allowed, *, clip=5.0):
    record = {
        "case": label,
        "kind": model.kind,
        "action": action,
        "allowed": list(allowed),
        "clip": clip,
        "before": snapshot(model),
        "loss": None,
        "error": None,
    }
    try:
        record["loss"] = model.fit_step(
            np.zeros((1, 1, 1)),
            np.array([[action]], dtype=np.float64),
            np.array([allowed], dtype=bool),
            clip=clip,
        )
        return record["loss"]
    except BaseException as error:
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        record["after"] = snapshot(model)
        CAPTURES.append(record)


class OptimizerNumericsTests(unittest.TestCase):
    def test_representable_tail_gradient_reaches_adam(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                model = model_for(kind, tail=True)
                loss = captured_fit("tail_400", model, 0.0, [True, False])
                expected = math.exp(-400.0)
                self.assertTrue(math.isclose(loss, expected, rel_tol=1e-13))
                self.assertEqual(model.steps, 1)
                np.testing.assert_allclose(
                    model.m["by"], [-0.1 * expected, 0.1 * expected], rtol=1e-13, atol=0
                )
                self.assertLess(model.params["by"][1], 0.0)

    def test_finite_large_gradient_is_clipped_before_squaring(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                model = model_for(kind)
                loss = captured_fit("large_finite", model, 1e200, [True, False])
                self.assertTrue(math.isclose(loss, math.log(2.0), rel_tol=1e-13))
                self.assertEqual(model.steps, 1)
                self.assertTrue(math.isclose(model.m["Wh"][-1, 0], -0.5, rel_tol=1e-13))
                gradient_norm = math.hypot(
                    *(
                        float(value) / 0.1
                        for array in model.m.values()
                        for value in array.flat
                    )
                )
                self.assertTrue(math.isclose(gradient_norm, 5.0, rel_tol=1e-13))
                self.assertTrue(
                    all(
                        np.isfinite(a).all() for a in snapshot(model)["arrays"].values()
                    )
                )

    def test_representable_clipped_gradient_survives_tiny_scale_ratio(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                model = model_for(kind)
                captured_fit(
                    "tiny_clip_ratio", model, 1e100, [True, False], clip=1e-250
                )
                self.assertEqual(model.steps, 1)
                self.assertTrue(
                    math.isclose(
                        model.m["Wh"][-1, 0], -1e-251, rel_tol=1e-13, abs_tol=0
                    )
                )
                self.assertGreater(model.params["Wh"][-1, 0], 0.0)
                gradient_norm = math.hypot(
                    *(
                        float(value) / 0.1
                        for array in model.m.values()
                        for value in array.flat
                    )
                )
                self.assertTrue(
                    math.isclose(gradient_norm, 1e-250, rel_tol=1e-13, abs_tol=0)
                )

    def test_small_gradient_clip_has_no_fixed_norm_floor(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                model = model_for(kind, tail=True)
                model.params["by"][:] = [math.log(1e20), 0.0]
                captured_fit("small_norm_clip", model, 0.0, [True, False], clip=1e-21)
                self.assertEqual(model.steps, 1)
                expected = 0.1e-21 / math.sqrt(2.0)
                np.testing.assert_allclose(
                    model.m["by"], [-expected, expected], rtol=1e-13, atol=0
                )
                gradient_norm = math.hypot(
                    *(
                        float(value) / 0.1
                        for array in model.m.values()
                        for value in array.flat
                    )
                )
                self.assertTrue(
                    math.isclose(gradient_norm, 1e-21, rel_tol=1e-13, abs_tol=0)
                )

    def test_unknown_labels_leave_existing_adam_state_unchanged(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                model = model_for(kind)
                captured_fit("warmup_for_unknown", model, 1.0, [True, False])
                before = snapshot(model)
                self.assertEqual(before["steps"], 1)
                self.assertTrue(any(np.count_nonzero(a) for a in model.m.values()))
                loss = captured_fit("unknown_after_warmup", model, 1.0, [True, True])
                self.assertEqual(loss, 0.0)
                self.assertEqual(model.steps, before["steps"])
                for name, actual in snapshot(model)["arrays"].items():
                    np.testing.assert_array_equal(actual, before["arrays"][name])


if __name__ == "__main__":
    unittest.main()
