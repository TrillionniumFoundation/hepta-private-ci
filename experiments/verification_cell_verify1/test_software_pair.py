"""Unit-only fake encoder checks; these never count as model confirmation."""

import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from .model_heads import parameter_digest
from .model_protocol import canonical, digest, file_sha
from .software_pair_audit import qualify
from .software_pair_evaluate import run
from .software_pair_protocol import selected_index, selector_identity
from .software_service import BUNDLE_SCHEMA


class UnitOnlyEncoder:
    def __init__(self, journal, *args, **kwargs):
        self.journal = journal

    def encoder_identity(self):
        return {"unit_fake_encoder": True}

    def features(self, view, context):
        vector = [0.0]*1024
        with self.journal.operation("model_features", context) as operation:
            self.journal.consume(assessments=1, forward_passes=1, input_tokens=1)
            operation.update(model="qwen", view=view, evidence_sha256=digest(view),
                feature_sha256=digest(vector), feature_dimension=1024, prompt_tokens=1)
        return dict(values=vector, operation_id=operation["operation_id"])


class PairEvidenceTests(unittest.TestCase):
    def test_public_digest_tie_break_is_independent_of_candidate_order(self):
        pair = [{"public": {"source": value}} for value in ("left", "right")]
        self.assertEqual(pair[selected_index(pair, [0.5, 0.5])],
                         list(reversed(pair))[selected_index(list(reversed(pair)), [0.5, 0.5])])

    def test_source_outcome_or_selection_substitutions_fail_independent_audit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            head = dict(kind="trained_frozen_feature_logistic_readout", base_sha256="unit-only",
                feature_count=1024, mean=[0.0]*1024, scale=[1.0]*1024, coefficients=[0.0]*1024, bias=0.0)
            head["parameters_sha256"] = parameter_digest(head)
            head["adapter_sha256"] = digest(head)
            mapping = dict(slope=1.0, bias=0.0)
            mapping["sha256"] = digest(mapping)
            bundle = dict(schema=BUNDLE_SCHEMA, encoder_identity={"unit_fake_encoder": True},
                base_sha256="unit-only", heads=[head, copy.deepcopy(head)], calibration=mapping,
                source_plan_sha256=digest("unit-only"), target="goal_error")
            checkpoint = root/"checkpoint.json"
            checkpoint.write_text(canonical(bundle)+"\n")
            selector = selector_identity(bundle, file_sha(checkpoint))
            mappings = dict(candidate_pair=mapping, selected_pair=mapping)
            protocol = dict(schema="hepta.selected-software-calibration-protocol.v1",
                checkpoint_sha256=file_sha(checkpoint), selector=selector, selector_sha256=digest(selector),
                calibration=mappings, calibration_sha256=digest(mappings), source_sha256={},
                confirmation_populations=[dict(seed=1, groups_per_family=1, slot_base=3)],
                candidate_pair_prior=0.5, selected_pair_prior=0.5,
                gates=dict(minimum_pairs_per_population=6, minimum_pairs_per_context=2,
                    maximum_ece=1.0, maximum_brier_excess_over_development_selected_prior=1.0))
            path = root/"PROTOCOL.json"
            path.write_text(canonical(protocol)+"\n")
            args = SimpleNamespace(protocol=path, protocol_sha=file_sha(path), checkpoint=checkpoint,
                checkpoint_sha=file_sha(checkpoint), assets="unused-unit-assets", assets_sha="unused-unit-assets",
                output=root/"run")
            with patch.dict("sys.modules", {"torch": SimpleNamespace(set_num_threads=lambda count: None)}), \
                    patch("experiments.verification_cell_verify1.software_pair_evaluate.SoftwareBackend", UnitOnlyEncoder), \
                    contextlib.redirect_stdout(io.StringIO()):
                result = run(args)
            self.assertEqual((result["status"], result["completed_programs"]), ("COMPLETED", 12))
            self.assertTrue(all(result["audit_gates"].values()))
            observations = root/"run/observations.jsonl"
            original = observations.read_text()
            for index, field in enumerate(("target", "selected", "features")):
                rows = [json.loads(line) for line in original.splitlines()]
                rows[0][field] = ([1.0]*1024 if field == "features" else
                                 not rows[0][field] if field == "selected" else 1.0-rows[0][field])
                observations.write_text("".join(canonical(row)+"\n" for row in rows))
                with self.assertRaisesRegex(ValueError, "source linkage failed"):
                    qualify(root/"run", checkpoint, file_sha(checkpoint), f"tamper-{index}.json")


if __name__ == "__main__":
    unittest.main()
