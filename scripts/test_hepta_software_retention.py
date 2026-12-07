"""Contract fixtures test admission/recovery, not foundation-model efficacy."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, RetentionBank, fit_budget
from hepta_cells.retention_controls import Monolith
from hepta_cells.retention_next_use import qualify_next_use
from hepta_cells.software_retention import BoundSoftwareBank, CONTEXTS
from hepta_cells.software_retention import admit_training_pair, load_software_panel


ENCODER = dict(
    model_repository="contract-fixture/no-model-executed",
    model_revision="a" * 40,
    weight_files={"model.safetensors": "b" * 64},
    tokenizer_sha256="c" * 64,
    prompt_template_sha256="d" * 64,
    hidden_layer=-1,
    backend_sha256="f" * 64,
    normalization="none; fixture numeric values",
)


def row(split, index=0, context="numeric"):
    return dict(
        schema="hepta.software-feature.v1",
        task_id="same-id-never-a-route",
        source_group=f"{split}-{context}-source",
        split=split,
        context=context,
        encoder_identity=copy.deepcopy(ENCODER),
        feature_operation_id=f"{split}-{context}-encode-{index}",
        evidence_sha256="e" * 64,
        features=[float(index % 2), 1.0, 0.0],
        target=[float(index % 2)],
        outcome_operation_id=f"{split}-{context}-outcome-{index}",
    )


def write_panel(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


class SoftwareRetentionTests(unittest.TestCase):
    def test_public_context_route_and_disjoint_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            panels = []
            for split in ("train", "development"):
                path = root / f"{split}.jsonl"
                write_panel(
                    path, [row(split, i, t) for t in CONTEXTS for i in range(4)]
                )
                panels.append(load_software_panel(path, expected_split=split))
            train, development = admit_training_pair(*panels)
            self.assertEqual(set(train), set(CONTEXTS))
            self.assertEqual(set(development), set(CONTEXTS))
            self.assertEqual(
                {r.task_id for r in panels[0].records}, {"same-id-never-a-route"}
            )
            self.assertFalse(train["numeric"][0].flags.writeable)
            self.assertEqual(panels[0].records[0].evidence_sha256, "e" * 64)
            bad = row("development")
            bad["source_group"] = row("train")["source_group"]
            write_panel(root / "bad.jsonl", [bad])
            with self.assertRaisesRegex(ValueError, "source groups cross"):
                admit_training_pair(
                    panels[0],
                    load_software_panel(
                        root / "bad.jsonl", expected_split="development"
                    ),
                )

    def test_invalid_roles_basis_and_repeated_operations_are_refused(self):
        variants = []
        for field, value in (
            ("split", "confirmation"),
            ("target", [True]),
            ("features", [float("nan")]),
            ("extra", "field"),
        ):
            bad = row("train", 1)
            bad[field] = value
            variants.append([row("train"), bad])
        bad = row("train", 1)
        bad["encoder_identity"]["model_revision"] = "f" * 40
        variants.append([row("train"), bad])
        variants.append([row("train"), row("train")])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "panel.jsonl"
            for rows in variants:
                write_panel(path, rows)
                with self.assertRaises(ValueError):
                    load_software_panel(path, expected_split="train")
            with self.assertRaisesRegex(ValueError, "evaluator-only"):
                load_software_panel(path, expected_split="confirmation")
            path.write_text('{"schema":"x","schema":"y"}\n')
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_software_panel(path, expected_split="train")

    def test_bound_checkpoint_unknown_context_and_cold_fresh_use(self):
        fixtures = {
            t: (
                np.array([[0.0, 1.0, 0.0], [1.0, 1.0, 0.0]] * 4),
                np.array([[0.0], [1.0]] * 4),
            )
            for t in CONTEXTS
        }
        for raw in (RetentionBank(3, 1, CONTEXTS, 7, "experts"), Monolith(3, CONTEXTS)):
            initial = BoundSoftwareBank(raw, ENCODER)
            self.assertEqual(
                initial.infer("unknown", [[1, 2, 3]], encoder_identity=ENCODER)[
                    "status"
                ],
                "unknown_context",
            )
            self.assertEqual(
                initial.infer("numeric", [[1, 2, 3]], encoder_identity=ENCODER)[
                    "status"
                ],
                "untrained_context",
            )
            fitted, _ = fit_budget(initial, fixtures, CONTEXTS, MacBudget(50000))
            self.assertNotEqual(initial.digest, fitted.digest)
            self.assertEqual(
                fitted.infer("numeric", [[1, 1, 0]], encoder_identity=ENCODER)[
                    "target_semantics"
                ],
                "goal_error",
            )
            wrong = dict(ENCODER, backend_sha256="1" * 64)
            with self.assertRaisesRegex(ValueError, "encoder identity changed"):
                fitted.infer("numeric", [[1, 1, 0]], encoder_identity=wrong)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                pin = fitted.checkpoint(root / "model", cursor=3, plan_sha256="1" * 64)
                with self.assertRaisesRegex(ValueError, "encoder or training plan"):
                    BoundSoftwareBank.restore(
                        root / "model",
                        manifest_sha256=pin,
                        plan_sha256="1" * 64,
                        encoder_identity=wrong,
                    )
                restored, cursor = BoundSoftwareBank.restore(
                    root / "model",
                    manifest_sha256=pin,
                    plan_sha256="1" * 64,
                    encoder_identity=ENCODER,
                )
                self.assertEqual(cursor, 3)
                self.assertEqual(restored.digest, fitted.digest)
                left, _ = fitted.step("numeric", *fixtures["numeric"], 0.05)
                right, _ = restored.step("numeric", *fixtures["numeric"], 0.05)
                self.assertEqual(left.digest, right.digest)
                evidence = qualify_next_use(
                    root,
                    fitted,
                    dict(
                        kind="software",
                        checkpoint="model",
                        checkpoint_sha256=pin,
                        plan_sha256="1" * 64,
                        model_digest=fitted.digest,
                        encoder_identity=ENCODER,
                        identity="fixture-software-next-use",
                    ),
                    {t: x for t, (x, _) in fixtures.items()},
                )
                self.assertEqual(evidence["fresh_encoder_calls"], 3)
                self.assertEqual(evidence["cold_replay_encoder_calls"], 0)
                self.assertIn(
                    "no foundation-model reload", evidence["feature_execution"]
                )


if __name__ == "__main__":
    unittest.main()
