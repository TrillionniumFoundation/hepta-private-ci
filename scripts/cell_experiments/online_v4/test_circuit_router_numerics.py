"""Numerical admission and public prediction checks with scripted Cells."""

from contextlib import closing
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from . import circuit_bundle as circuit, circuit_router
from .circuit_contract import digest
from .test_circuit_bundle import training_task
from .test_circuit_bundle_online import fixture_materials, scripted_provider


class CircuitRouterNumericsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.materials = self.root / "materials"
        models, graphs, budget = fixture_materials(self.materials)
        self.provider = self.enterContext(scripted_provider(models, self.materials))
        self.bundle = circuit.fit_bundle(
            [training_task(73001, "train")],
            models,
            graphs,
            budget,
            self.materials,
            self.root / "fit",
        )
        self.visible = {"record_id": "visible", "task": {"input": "blue red"}}
        self.features, _ = circuit_router.prompt_features(
            self.visible, self.bundle["router"]["plan"]["feature_dimensions"]
        )

    def test_public_predictor_refuses_overflow_before_any_cell_generation(self):
        for sign in (1, -1):
            with self.subTest(sign=sign):
                bundle = deepcopy(self.bundle)
                bundle["router"]["weights"][0] = [
                    math.copysign(1.7e308, value) * sign if value else 0.0
                    for value in self.features
                ]
                bundle["router_sha256"] = digest(bundle["router"])
                calls_before = deepcopy(self.provider.calls)
                with closing(circuit.load_predictor(bundle, self.materials)) as owner:
                    with self.assertRaisesRegex(ValueError, "nonfinite router scores"):
                        owner.predict(self.visible)
                self.assertEqual(self.provider.calls, calls_before)

    def test_cold_loader_refuses_coerced_and_unrepresentable_coefficients(self):
        for value in (True, "1.0", 10**309):
            with self.subTest(value_type=type(value).__name__):
                bundle = deepcopy(self.bundle)
                bundle["router"]["weights"][0][0] = value
                bundle["router_sha256"] = digest(bundle["router"])
                loads_before = deepcopy(self.provider.loads)
                with self.assertRaisesRegex(
                    ValueError, "invalid frozen router parameters"
                ):
                    circuit.load_predictor(bundle, self.materials)
                self.assertEqual(self.provider.loads, loads_before)

    def test_finite_large_scores_and_numeric_integer_weights_remain_usable(self):
        record = deepcopy(self.bundle["router"])
        for magnitude in (1, 10**150):
            with self.subTest(magnitude=magnitude):
                weights = [magnitude] * len(self.features)
                record["weights"] = [list(weights) for _ in record["graphs"]]
                owner = circuit_router.FrozenRouter(record, digest(record))
                graph, trace = owner.route(self.visible)
                expected = math.fsum(
                    float(weight) * feature
                    for weight, feature in zip(weights, self.features, strict=True)
                )
                np.testing.assert_allclose(trace["scores"], expected, rtol=1e-15)
                self.assertEqual(
                    graph.graph_id, min(row["graph_id"] for row in record["graphs"])
                )
                self.assertEqual(
                    json.loads(json.dumps(trace, allow_nan=False))["scores"],
                    trace["scores"],
                )


if __name__ == "__main__":
    unittest.main()
