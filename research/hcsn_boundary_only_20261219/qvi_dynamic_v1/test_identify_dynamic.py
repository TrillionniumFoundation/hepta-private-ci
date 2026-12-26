"""Full-state recovery and explicit non-identifiability development checks."""

import copy
import json
import os
from pathlib import Path
import time
import unittest

import numpy as np

from identify_dynamic import identify, IdentificationError
import qvi_dynamic as model
from test_qvi_dynamic import fixture, serializable


class DynamicIdentificationTests(unittest.TestCase):
    evidence = {}

    @classmethod
    def tearDownClass(cls):
        path = os.environ.get("HCSN_DYNAMIC_ID_EVIDENCE")
        if path:
            with Path(path).open("x") as stream:
                json.dump(serializable({"schema": "hcsn.qvi-dynamic.direct-id.development.v1",
                                        "cases": cls.evidence}), stream, indent=2, allow_nan=False)
                stream.write("\n")

    def test_thirty_parameters_and_heldout_rollout(self):
        p, _, _, _ = fixture()
        p["W"] = np.array([[.1, -.2, .3], [.5, .1, -.15], [.2, -.1, .4]])
        rng = np.random.default_rng(9412)
        observations = []
        start = time.perf_counter()
        for _ in range(6):
            u = rng.uniform(-.7, .7, (12, 3))
            x0 = np.concatenate([rng.dirichlet(np.full(6 + i, 3.)) for i in range(3)])
            b0 = rng.uniform(.25, .9, 3)
            trace = model.forward(p, u, x0, b0)
            observations.append({"u": u, "x": trace["x"], "b": trace["b"]})
        generation_seconds = time.perf_counter() - start
        # Invalid unknown entries verify that they cannot influence validation.
        known = copy.deepcopy(p)
        for name in ("W", "Z", "H", "beta"):
            known[name][:] = np.nan
        for cell in known["cells"]:
            cell["weight_call"] = cell["weight_risk"] = np.nan
        start = time.perf_counter()
        result = identify(known, observations)
        solve_seconds = time.perf_counter() - start
        errors = {name: float(np.max(np.abs(result["config"][name] - p[name])))
                  for name in ("W", "Z", "H", "beta")}
        errors["channels"] = max(abs(result["config"]["cells"][i][name] - p["cells"][i][name])
                                for i in range(3) for name in ("weight_call", "weight_risk"))
        self.assertLess(max(errors.values()), 1e-9)
        u = rng.uniform(-.8, .8, (36, 3))
        x0 = np.concatenate([rng.dirichlet(np.full(6 + i, 3.)) for i in range(3)])
        b0 = rng.uniform(.25, .9, 3)
        start = time.perf_counter()
        expected = model.forward(p, u, x0, b0)
        actual = model.forward(result["config"], u, x0, b0)
        verify_seconds = time.perf_counter() - start
        prediction_errors = {key: float(np.max(np.abs(actual[key] - expected[key]))) for key in ("x", "b", "e")}
        self.assertLess(max(prediction_errors.values()), 1e-10)
        self.evidence["thirty_parameter_recovery"] = {"teacher": p, "observations": observations,
            "identified": result, "parameter_errors": errors, "heldout_u": u,
            "heldout_x0": x0, "heldout_b0": b0,
            "heldout_expected": {key: expected[key] for key in ("x", "b", "e")},
            "heldout_actual": {key: actual[key] for key in ("x", "b", "e")},
            "prediction_errors": prediction_errors,
            "seconds": {"generation": generation_seconds, "identification": solve_seconds,
                        "heldout_verification": verify_seconds}}

    def test_rank_failure_is_rejected(self):
        p, u, x0, _ = fixture(steps=8)
        p["H"][:] = 0.
        layer, _ = model.modules()
        b0 = np.array([layer.boundary_map(physical, center)["boundary"]
                        for physical, center in zip(p["physics"], p["beta"])])
        trace = model.forward(p, u, x0, b0)
        with self.assertRaises(IdentificationError) as error:
            identify(p, [{"u": u, "x": trace["x"], "b": trace["b"]}])
        self.evidence["rank_rejection"] = {"message": str(error.exception), "u": u,
                                            "x": trace["x"], "b": trace["b"]}

    def test_zero_occupancy_and_queue_inconsistency_are_rejected(self):
        p, u, x0, b0 = fixture(steps=8)
        trace = model.forward(p, u, x0, b0)
        record = {"u": u, "x": trace["x"].copy(), "b": trace["b"]}
        record["x"][0, 1] += record["x"][0, 0]
        record["x"][0, 0] = 0.
        with self.assertRaises(IdentificationError):
            identify(p, [record])
        record["x"] = trace["x"].copy()
        record["x"][1, 4] += .001
        record["x"][1, 5] -= .001
        with self.assertRaises(IdentificationError):
            identify(p, [record])


if __name__ == "__main__":
    unittest.main()
