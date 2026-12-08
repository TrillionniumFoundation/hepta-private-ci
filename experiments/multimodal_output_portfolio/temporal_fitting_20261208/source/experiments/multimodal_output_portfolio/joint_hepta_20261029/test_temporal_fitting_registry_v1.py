"""Real checkpoint I/O contracts, with no generated tasks or media.

One test takes a manual tensor-gradient Adam step on a small fixture. It is
not a registered training update and is never counted as a scientific case.
"""

import copy
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .model import tensor_digest
from .proper_fitting_worker_v4 import completed_history, sha, write_json
from .temporal_fitting_plan_v1 import SUBSETS
from .temporal_fitting_registry_v1 import SCIENTIFIC_COMPONENTS, read_checkpoint
from .temporal_fitting_worker_v1 import save_checkpoint
from .test_temporal_fitting_v1 import fixture


class TemporalRegistryCheckpointContracts(unittest.TestCase):
    def setUp(self):
        retained = os.environ.get("HEPTA_TEMPORAL_TEST_ARTIFACTS")
        self.temporary = None if retained else tempfile.TemporaryDirectory()
        self.root = (
            Path(retained) / "registry" / self._testMethodName
            if retained
            else Path(self.temporary.name)
        )
        if retained:
            self.root.mkdir(parents=True, exist_ok=False)
        self.model, self.optimizer, self.history = fixture()
        self.binding = {
            "unit_fixture": "manual read-only checkpoint contract; no generated task",
            "condition": "H1-U24",
            "environment": {
                "torch": str(torch.__version__),
                "torch_threads": torch.get_num_threads(),
                "torch_interop_threads": torch.get_num_interop_threads(),
                "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            },
        }

    def tearDown(self):
        if self.temporary:
            self.temporary.cleanup()

    def saved(self, name, completed):
        path = self.root / name
        receipt = save_checkpoint(
            self.model,
            self.optimizer,
            self.history,
            completed,
            path,
            bindings=self.binding,
        )
        payload = torch.load(path, map_location="cpu", weights_only=True)
        scientific = {key: payload[key] for key in SCIENTIFIC_COMPONENTS}
        item = {
            "path": path.name,
            "receipt_path": path.name + ".json",
            "receipt": receipt,
            "scientific_payload_sha256": tensor_digest(scientific),
            "scientific_component_sha256": {
                key: tensor_digest(payload[key]) for key in SCIENTIFIC_COMPONENTS
            },
            "registered_checkpoint": completed == 0,
        }
        return item, payload

    def changed(self, source_item, payload, name):
        # Rehash the outer envelope so a rejection must arise from the inner
        # scientific-state relationship, not just the previous file digest.
        path = self.root / name
        with path.open("xb") as stream:
            torch.save(payload, stream)
        item = copy.deepcopy(source_item)
        item.update(path=name, receipt_path=name + ".json")
        item["receipt"].update(
            file_sha256=sha(path),
            bytes=path.stat().st_size,
            payload_sha256=tensor_digest(payload),
        )
        item["scientific_component_sha256"] = {
            key: tensor_digest(payload[key]) for key in SCIENTIFIC_COMPONENTS
        }
        item["scientific_payload_sha256"] = tensor_digest(
            {key: payload[key] for key in SCIENTIFIC_COMPONENTS}
        )
        write_json(self.root / item["receipt_path"], item["receipt"])
        return item

    def test_initial_and_mixed_used_unused_Adam_states_are_read_without_model_recreation(
        self,
    ):
        initial, _ = self.saved("initial.pt", 0)
        first = read_checkpoint(self.root, initial, self.binding)
        self.assertEqual(first["completed_updates"], 0)
        parameter = next(p for p in self.model.parameters() if p.requires_grad)
        parameter.grad = torch.full_like(parameter, 0.01)
        self.optimizer.step()
        self.history = completed_history(
            self.history,
            0,
            [
                {"case": {"subset": subset}, "objective": subset * 0.01}
                for subset in SUBSETS
            ],
        )
        trained, _ = self.saved("manual-fixture-step.pt", 1)
        second = read_checkpoint(self.root, trained, self.binding)
        self.assertEqual(second["completed_updates"], 1)
        self.assertNotEqual(
            first["scientific_payload_sha256"], second["scientific_payload_sha256"]
        )
        self.assertEqual(first["frozen_heads_sha256"], second["frozen_heads_sha256"])
        self.assertEqual(
            second["optimizer_sha256"], tensor_digest(self.optimizer.state_dict())
        )

    def test_changed_nonpersistent_buffer_is_rejected_after_outer_rehash(self):
        item, payload = self.saved("initial.pt", 0)
        self.assertIn("_lift_scales", payload["buffers"])
        payload["buffers"]["_lift_scales"] = payload["buffers"]["_lift_scales"] + 0.125
        changed = self.changed(item, payload, "altered-buffer.pt")
        with self.assertRaisesRegex(ValueError, "buffer payload"):
            read_checkpoint(self.root, changed, self.binding)

    def test_changed_Adam_semantics_or_binding_is_rejected_after_outer_rehash(self):
        item, payload = self.saved("initial.pt", 0)
        payload["optimizer"]["param_groups"][0]["lr"] = 0.1
        changed = self.changed(item, payload, "altered-learning-rate.pt")
        with self.assertRaisesRegex(ValueError, "Adam membership"):
            read_checkpoint(self.root, changed, self.binding)
        with self.assertRaisesRegex(ValueError, "different source"):
            read_checkpoint(
                self.root, item, {**self.binding, "unit_fixture": "wrong binding"}
            )
        wrong_component = copy.deepcopy(item)
        wrong_component["scientific_component_sha256"]["optimizer"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "scientific payload"):
            read_checkpoint(self.root, wrong_component, self.binding)


if __name__ == "__main__":
    unittest.main()
