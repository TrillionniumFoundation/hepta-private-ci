"""Population equivalence and 396 actual requests across five source blocks."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from .sampled_branch_partition_v3 import block_cases, collect_block, partitions
from .sampled_branch_study_v3 import StudyPlan


class PartitionPopulationTests(unittest.TestCase):
    def test_complete_blocks_preserve_every_ordered_formal_case_and_prefix(self):
        plan = StudyPlan(); choices = {name: 0 for name, _ in plan.ancestors}
        whole = {"TRAIN": list(plan.training_branches()), "TRAIN_STATIC": list(plan.static_selection()),
                 "CAL": list(plan.calibration(choices))}
        owner = {}; count = 0
        for phase in whole:
            collected = []
            for block in partitions(plan):
                if block["phase"] != phase:
                    continue
                _, cases = block_cases(plan, phase, block["index"], choices if phase == "CAL" else None)
                collected.extend(cases)
                for case in cases:
                    if case.conditional:
                        self.assertEqual(owner.setdefault(case.prefix_key, (phase, block["index"])), (phase, block["index"]))
            self.assertEqual([case.declaration() for case in collected], [case.declaration() for case in whole[phase]])
            count += len(collected)
        self.assertEqual(count, 38400)

    def test_invalid_block_or_CAL_choice_cannot_shorten_the_population(self):
        plan = StudyPlan()
        for phase, index in (("TRAIN", -1), ("TRAIN", 8), ("CAL", 4), ("OTHER", 0), ("TRAIN", True)):
            with self.assertRaises(ValueError):
                block_cases(plan, phase, index)
        with self.assertRaises(ValueError):
            block_cases(plan, "CAL", 0, {"hepta-17-32": 0})
        with self.assertRaises(ValueError):
            block_cases(plan, "TRAIN", 0, {name: 0 for name, _ in plan.ancestors})


class PartitionActualIntegrationTests(unittest.TestCase):
    def test_all_five_blocks_fit_before_CAL_and_reject_missing_or_changed_admission(self):
        import torch
        from .model import JointGenerator, tensor_digest
        from .sampled_branch_coordinator_v3 import analyze_blocks, freeze_train

        source_manifest = Path(os.environ["HEPTA_HEADROOM_SOURCE_MANIFEST"])
        source_sha = os.environ["HEPTA_HEADROOM_SOURCE_SHA256"]
        retained = os.environ.get("HEPTA_QUALIFICATION_OUTPUT_ROOT")
        temporary = None if retained else tempfile.TemporaryDirectory()
        root = Path(retained) / "partitioned-headroom-pipeline" if retained else Path(temporary.name)
        root.mkdir(parents=True, exist_ok=not retained)
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        try:
            torch.set_num_threads(1); torch.manual_seed(481)
            original = JointGenerator(width=2)
            checkpoint = root / "ANCESTOR.pt"
            torch.save({"model": original.state_dict(), "config": original.config}, checkpoint)
            entry = {"label": "fixture", "path": checkpoint.name, "file_sha256": sha(checkpoint),
                     "model_sha256": tensor_digest(original.state_dict()), "width": 2, "mode": "dual"}
            manifest = root / "CHECKPOINTS.json"
            manifest.write_text(json.dumps({"schema": "explicit_integration_fixture", "checkpoints": [entry]}))
            plan = StudyPlan((("fixture", entry["file_sha256"]),), True)
            blocks = []
            for spec in partitions(plan):
                if spec["phase"] == "CAL":
                    continue
                output = root / (spec["phase"] + "-" + str(spec["index"]))
                collect_block(manifest, source_manifest, source_sha, output, phase=spec["phase"], index=spec["index"], integration=True)
                blocks.append({"phase": spec["phase"], "index": spec["index"], "directory": str(output),
                               "seal_sha256": sha(output / "FINAL_SEAL.json")})
            with self.assertRaises(ValueError):
                freeze_train(blocks[:-1], source_manifest, source_sha, root / "missing-block-fit", plan=plan)
            with self.assertRaises(ValueError):
                freeze_train(blocks + [blocks[0]], source_manifest, source_sha, root / "duplicated-block-fit", plan=plan)
            frozen = freeze_train(blocks, source_manifest, source_sha, root / "fit", plan=plan)
            frozen_path = root / "fit/FROZEN_BEFORE_CAL.json"; frozen_sha = sha(frozen_path)
            self.assertEqual(frozen["CAL_request_count_at_freeze"], 0)
            self.assertFalse(frozen["CAL_data_constructed"])
            self.assertEqual(frozen["TRAIN_requests"], 40)
            self.assertEqual(frozen["TRAIN_STATIC_requests"], 328)
            with self.assertRaises(ValueError):
                collect_block(manifest, source_manifest, source_sha, root / "bad-CAL", phase="CAL", index=0,
                              frozen_path=frozen_path, frozen_sha256="0" * 64, integration=True)
            self.assertFalse((root / "bad-CAL").exists())
            output = root / "CAL-0"
            collect_block(manifest, source_manifest, source_sha, output, phase="CAL", index=0,
                          frozen_path=frozen_path, frozen_sha256=frozen_sha, integration=True)
            cal = [{"phase": "CAL", "index": 0, "directory": str(output), "seal_sha256": sha(output / "FINAL_SEAL.json")}]
            result = analyze_blocks(cal, frozen_path, frozen_sha, source_manifest, source_sha, root / "analysis", plan=plan)
            self.assertEqual(result["total_study_requests"], 396)
            self.assertEqual(result["CAL_requests"], 28)
            self.assertEqual(result["CAL_actual_media_files"], 112)
            seals = [json.loads((Path(row["directory"]) / "FINAL_SEAL.json").read_text()) for row in blocks + cal]
            self.assertEqual(sum(row["actual_media_files"] for row in seals), 1584)
            self.assertEqual(sum(row["failed_requests_retained"] for row in seals), 0)
            self.assertEqual(sha(frozen_path), frozen_sha)
            model = result["models"]["fixture"]
            self.assertTrue(model["public_selection_available"])
            for policy in model["policies"].values():
                self.assertEqual(policy["selected_request_count"], 4)
                self.assertEqual(policy["selected_failure_count"], 0)
            self.assertFalse(result["deployed_public_query_cost_included"])
        finally:
            if temporary is not None:
                temporary.cleanup()


if __name__ == "__main__":
    unittest.main()
