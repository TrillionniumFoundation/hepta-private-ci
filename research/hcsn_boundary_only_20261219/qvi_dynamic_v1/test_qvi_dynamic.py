"""Development checks with raw inputs and outputs retained when requested."""

import copy
import json
import os
from pathlib import Path
import unittest

import numpy as np

import qvi_dynamic as model


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {k: serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    return value


def fixture(count=3, steps=12):
    layer, _ = model.modules()
    physics, cells, initial, layout = [], [], [], []
    offset = 0
    for i in range(count):
        queue = 2 + i % 3
        physical = {"drift": .1 - .02 * (i % 3), "diffusion": .3,
                    "discount": .8, "refractory": queue * .04,
                    "reset_level": .7 + .1 * (i % 3),
                    "reward_slope": 1.2, "event_cost": .015}
        _, g = layer._physics(physical)
        cells.append({"nodes": 4, "queue_length": queue, "spacing": .25,
                      "step": .04, "diffusion": physical["diffusion"],
                      "minimum_speed": .2, "maximum_speed": .8,
                      "feature_decay": g["lambda"], "feature_gain": 1.5,
                      "weight_call": .4, "weight_risk": .7,
                      "reset_distribution": [0., 1., 0., 0.]})
        physics.append(physical)
        values = np.arange(1, 5 + queue, dtype=float)
        initial.extend(values / values.sum())
        layout.append((offset, offset + 4, offset + 4 + queue))
        offset += 4 + queue
    L = np.zeros((2 * count, offset))
    H = np.zeros((count, 2 * count))
    Z = H.copy()
    for i, (start, end, stop) in enumerate(layout):
        L[2 * i, start:end] = np.arange(1, 5) * .25
        L[2 * i + 1, end:stop] = 1.
        H[i, 2 * i:2 * i + 2] = (.8, -.2)
        Z[i, 2 * i:2 * i + 2] = (.1, -.1)
    x0 = np.array(initial)
    b0 = np.array([p["reset_level"] - .12 for p in physics])
    center = np.array([layer.inverse_boundary(p, b)["center"] for p, b in zip(physics, b0)])
    W = np.zeros((count, count))
    for i in range(1, count):
        W[i, i - 1] = .7 - .1 * i
    config = {"cells": cells, "physics": physics, "L": L,
              "readout_owners": np.repeat(np.arange(count), 2).tolist(),
              "W": W, "Z": Z, "H": H, "beta": center - H @ (L @ x0),
              "center_limit": 20.}
    u = .3 * np.sin(np.arange(steps)[:, None] / 4. + np.arange(count)[None, :])
    return config, u, x0, b0


class DynamicQviTests(unittest.TestCase):
    evidence = {}

    @classmethod
    def tearDownClass(cls):
        destination = os.environ.get("HCSN_DYNAMIC_TEST_EVIDENCE")
        if destination:
            with Path(destination).open("x") as stream:
                json.dump(serializable({"schema": "hcsn.qvi-dynamic.tests.v1",
                                        "cases": cls.evidence}), stream, indent=2, allow_nan=False)
                stream.write("\n")

    def test_locality_is_enforced_in_value_and_tangent(self):
        p, u, x0, b0 = fixture()
        for name, index in (("L", (0, 6)), ("Z", (0, 2)), ("H", (2, 0))):
            altered = copy.deepcopy(p)
            altered[name][index] = 1e-16
            with self.assertRaises(model.DomainError):
                model.forward(altered, u, x0, b0)
        trace = model.forward(p, u, x0, b0)
        direction = np.zeros_like(p["H"])
        direction[0, 2] = 1e-16
        with self.assertRaises(model.DomainError):
            model.jvp(trace, {"H": direction})
        incoherent = copy.deepcopy(p)
        incoherent["cells"][0]["feature_gain"] += .1
        with self.assertRaises(model.DomainError):
            model.forward(incoherent, u, x0, b0)

    def test_three_cell_chain_causality_and_cut(self):
        p, u, x0, b0 = fixture()
        changed = x0.copy()
        changed[0] += .03
        changed[3] -= .03
        rows = {}
        for case in ("connected", "cut_first_edge", "constant_sender_boundary"):
            config = copy.deepcopy(p)
            if case == "cut_first_edge":
                config["W"][1, 0] = 0.
            if case == "constant_sender_boundary":
                config["H"][0] = 0.
            left, right = [model.forward(config, u, x, b0) for x in (x0, changed)]
            dx = np.column_stack([np.max(np.abs(left["x"][:, s:t] - right["x"][:, s:t]), axis=1)
                                  for s, _, t in left["layout"]])
            db = np.abs(left["b"] - right["b"])
            rows[case] = {"state_difference": dx, "boundary_difference": db,
                          "left_x": left["x"], "right_x": right["x"],
                          "left_b": left["b"], "right_b": right["b"]}
            if case == "connected":
                for receiver in (1, 2):
                    np.testing.assert_array_equal(dx[:2 * receiver, receiver], 0.)
                    np.testing.assert_array_equal(db[:2 * receiver + 1, receiver], 0.)
                    self.assertGreater(dx[2 * receiver, receiver], 1e-14)
                    self.assertGreater(db[2 * receiver + 1, receiver], 1e-15)
            else:
                np.testing.assert_array_equal(dx[:, 1:], 0.)
                np.testing.assert_array_equal(db[:, 1:], 0.)
        self.evidence["causality"] = {"config": p, "u": u, "x0": x0,
                                       "perturbed_x0": changed, "b0": b0, "cases": rows}

    def test_mass_queue_update_order_and_restart(self):
        p, u, x0, b0 = fixture(steps=80)
        full = model.forward(p, u, x0, b0)
        reordered = model.forward(p, u, x0, b0, cell_order=(2, 0, 1))
        first = model.forward(p, u[:7], x0, b0)
        second = model.forward(p, u[7:], first["x"][-1], first["b"][-1])
        for key in ("x", "b"):
            np.testing.assert_array_equal(full[key], reordered[key])
            np.testing.assert_array_equal(full[key], np.concatenate((first[key][:-1], second[key])))
        np.testing.assert_allclose(full["mass"], 1., rtol=0., atol=3e-14)
        self.assertGreaterEqual(full["x"].min(), 0.)
        for i, (start, end, stop) in enumerate(full["layout"]):
            np.testing.assert_array_equal(full["x"][1:, stop - 1], full["e"][:, i])
            np.testing.assert_array_equal(full["releases"][:, i], full["x"][:-1, end])
        self.evidence["conservation"] = {"config": p, "u": u, "x": full["x"],
                                          "b": full["b"], "e": full["e"],
                                          "mass": full["mass"], "counts": full["counts"]}

    def test_actual_qvi_roots_both_regimes_and_arbitrary_width(self):
        layer, _ = model.modules()
        p, u, x0, b0 = fixture(count=16, steps=3)
        p["H"][:] = 0.
        desired = np.array([physical["reset_level"] + (-.2 if i % 2 else .2)
                            for i, physical in enumerate(p["physics"])])
        p["beta"] = np.array([layer.inverse_boundary(physical, b)["center"]
                               for physical, b in zip(p["physics"], desired)])
        trace = model.forward(p, u, x0, b0)
        np.testing.assert_allclose(trace["b"][1:], np.tile(desired, (3, 1)), atol=3e-12, rtol=0.)
        self.assertEqual({r["regime"] for row in trace["qvi"] for r in row},
                         {"positive_gap", "immediate_cycle"})
        np.testing.assert_allclose(trace["mass"], 1., atol=2e-14, rtol=0.)
        self.evidence["width_and_regimes"] = {"cell_count": 16, "desired": desired,
                                              "boundary": trace["b"], "qvi": trace["qvi"]}

    def test_vjp_jvp_and_full_parameter_finite_differences(self):
        p, u, x0, b0 = fixture(steps=9)
        trace = model.forward(p, u, x0, b0)
        rng = np.random.default_rng(410)
        xseed, bseed, eseed = rng.normal(size=x0.shape), rng.normal(size=b0.shape), rng.normal(size=trace["e"].shape)
        shapes = {name: p[name].shape for name in ("W", "Z", "H", "beta")}
        shapes.update({"channels": (3, 2), "u": u.shape, "x0": x0.shape, "b0": b0.shape})
        directions = {name: rng.normal(size=shape) * .1 for name, shape in shapes.items()}
        for name in ("Z", "H"):
            directions[name][~trace["mask"]] = 0.
        for start, _, stop in trace["layout"]:
            directions["x0"][start:stop] -= directions["x0"][start:stop].mean()
        reverse = model.reverse(trace, xseed, bseed, eseed)
        tangent = model.jvp(trace, directions)
        lhs = float(xseed @ tangent["dx"][-1] + bseed @ tangent["db"][-1] + np.sum(eseed * tangent["de"]))
        rhs = float(sum(np.sum(reverse[name] * directions[name]) for name in directions))
        self.assertAlmostEqual(lhs, rhs, delta=4e-13)
        differences = {}
        step = 2e-5
        for active in directions:
            values = []
            for sign in (-1, 1):
                config = copy.deepcopy(p)
                local_u, local_x, local_b = u.copy(), x0.copy(), b0.copy()
                direction = sign * step * directions[active]
                if active in ("W", "Z", "H", "beta"):
                    config[active] += direction
                elif active == "channels":
                    for i, cell in enumerate(config["cells"]):
                        cell["weight_call"] += direction[i, 0]
                        cell["weight_risk"] += direction[i, 1]
                elif active == "u":
                    local_u += direction
                elif active == "x0":
                    local_x += direction
                else:
                    local_b += direction
                output = model.forward(config, local_u, local_x, local_b)
                values.append(float(xseed @ output["x"][-1] + bseed @ output["b"][-1] + np.sum(eseed * output["e"])))
            difference = (values[1] - values[0]) / (2 * step)
            analytic = float(np.sum(reverse[active] * directions[active]))
            differences[active] = {"analytic": analytic, "finite_difference": difference,
                                    "absolute_error": abs(analytic - difference)}
            self.assertAlmostEqual(analytic, difference, delta=3e-9)
        for name in ("Z", "H"):
            np.testing.assert_array_equal(reverse[name][~trace["mask"]], 0.)
        self.evidence["derivatives"] = {"config": p, "u": u, "x0": x0, "b0": b0,
                                        "directions": directions, "xseed": xseed,
                                        "bseed": bseed, "eseed": eseed, "pairing": [lhs, rhs],
                                        "finite_difference_groups": differences,
                                        "reverse": reverse, "tangent": tangent}

    def test_inadmissible_probability_and_partial_failure(self):
        p, u, x0, b0 = fixture()
        with self.assertRaises(model.DomainError):
            model.forward(p, u, x0 * .9, b0)
        p["beta"][0] = 21.
        with self.assertRaises(model.DomainError) as capture:
            model.forward(p, u, x0, b0)
        self.assertEqual(capture.exception.partial_trace["completed_steps"], 0)
        self.evidence["partial_failure"] = capture.exception.partial_trace


if __name__ == "__main__":
    unittest.main()
