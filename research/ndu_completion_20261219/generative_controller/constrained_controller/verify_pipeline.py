"""Transport, serialization, decision and score-order checks using artificial labels."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from cluster_summary import summarize
from freeze_decisions import HERE, ledger, read, sha, write
from .artifact_io import identity, load_record
from .contracts import PRIMARY, export_gate, load_frozen_critics, read_labels, read_plan
from .data import SPLITS, admit_headers, labeled_examples
from .fit import save_fit
from .fitting import fit_suite
from .inference import decide, raw_features
from .predict import DIAGNOSTICS, make_decisions, save_decisions, validate_decisions
from .score import evaluate
from . import score as score_module
from .uncertainty_observation import step_statistics
from .verify_core import raw_fixture

sys.path.insert(0, str(HERE / "ascii_mask_decoder"))
from artifact_store import ArtifactStore


def fixture():
    packets, indexed = {}, {}
    for index in range(96):
        split = next(name for name, indices in SPLITS.items() if index in indices)
        damaged, initial = raw_fixture(high_entropy=index % 2 == 0)
        packets[index] = {"packet_index": index, "experimental_split": split, "damaged_text": damaged}
        for action in ("initial", "refine"):
            row = copy.deepcopy(initial)
            row.update(packet_index=index, experimental_split=split, action=action)
            if action == "refine":
                row["raw_text"] = '"zby"'
                row["output_token_ids"][1:4] = list(b"zby")
                for position, token in enumerate(row["output_token_ids"]):
                    row["token_observations"][position].update(selected_token_id=token, support_token_ids=[token],
                        post_warper_scores=[0.0], **step_statistics([token], [0.0], token))
            row.update(input_token_count=100, generation_call_wall_seconds=0.01, cuda_event_span_milliseconds=5,
                score_reduction_wall_seconds=0.001, whole_output_validation_wall_seconds=0.001,
                output_persistence_wall_seconds=0.002, decoded_record_sha256=sha((str(index)+action).encode()))
            row["features"] = {family: raw_features(damaged, row, family) for family in ("raw7", "uncertainty10")} if action == "initial" else None
            indexed[index, action] = row
    people = {"train": ["P10", "P18", "P23", "P25"], "calibration": ["P05", "P20", "P35", "P37"], "sealed_test": ["P17", "P21", "P24", "P29"]}
    labels = {split: {"experimental_split": split, "packets": [{"packet_index": index,
        "participant_id": people[split][position//8], "target_text": '"zby"' if index % 2 == 0 else '"abc"'}
        for position, index in enumerate(sorted(indices))]} for split, indices in SPLITS.items()}
    admission = {"passed": True, "sealed_targets_read": False, "actual_batch": {
        "all_recorded_call_cost": ledger(list(indexed.values())), "run_wall_seconds": 10,
        "uncertain_physical_call_count": 0}, "input_artifacts": {name: {"bytes": 1, "sha256": sha(name.encode())}
        for name in ("original_manifest", "source_manifest", "controller_plan", "selection_manifest")}}
    return packets, indexed, {"participants": people, "artifacts": []}, labels, admission


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    checks = []
    def rejection(label, function):
        try:
            function()
        except (ValueError, KeyError, FileNotFoundError):
            checks.append(label)
        else:
            raise AssertionError("accepted invalid fixture: " + label)
    with tempfile.TemporaryDirectory(prefix="ndu-raw-cli-") as directory:
        temporary = Path(directory)
        transport = temporary / "transport"
        transport.mkdir()
        _, raw = raw_fixture()
        raw.update(packet_index=0, experimental_split="train")
        entry = ArtifactStore(transport, part_bytes=96).write_record(0, raw)
        manifest = {part["name"]: identity(transport / part["name"]) for part in entry["record_artifact"]["parts"]}
        assert 1 < len(entry["record_artifact"]["parts"]) <= 8 and load_record(transport, entry, manifest) == raw
        checks.append("actual ArtifactStore multipart gzip round-trip through independent parser")
        for field, value in (("compressed_sha256", "0"*64), ("decoded_sha256", "0"*64),
                             ("decoded_bytes", entry["record_artifact"]["decoded_bytes"]-1), ("decoded_bytes", 512*1024*1024+1)):
            changed = copy.deepcopy(entry)
            changed["record_artifact"][field] = value
            rejection("reject transport " + field + "=" + str(value), lambda: load_record(transport, changed, manifest))
        changed = copy.deepcopy(entry)
        changed["record_artifact"]["parts"][0]["name"] = "../outside"
        rejection("reject part path traversal", lambda: load_record(transport, changed, manifest))
        changed = copy.deepcopy(entry)
        changed["record_artifact"]["parts"].reverse()
        rejection("reject part permutation", lambda: load_record(transport, changed, manifest))
        changed = copy.deepcopy(entry)
        changed["experimental_split"] = "sealed_test"
        rejection("reject record/index split mismatch", lambda: load_record(transport, changed, manifest))
        changed_manifest = copy.deepcopy(manifest)
        changed_manifest[next(iter(changed_manifest))]["sha256"] = "0"*64
        rejection("reject part/original-manifest disagreement", lambda: load_record(transport, entry, changed_manifest))
        packets, indexed, selection, labels, admission = fixture()
        plan, _ = read_plan()
        bundle = HERE / "new_cohort/constrained_generation_v1"
        actor_plan, _ = read(bundle / "PLAN.json")
        actor_inputs, input_id = read(bundle / "INPUTS.json")
        names = ("OUTPUTS.json", "TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json", "PROCESSOR_PREFLIGHT.json",
                 "DECODER_SOURCE_MANIFEST.json", "INPUTS.json", "PLAN.json")
        fake_identities = {name: {"sha256": sha(name.encode()), "bytes": 1} for name in names}
        fake_identities["INPUTS.json"] = input_id
        values = {"INPUTS.json": actor_inputs, "PLAN.json": actor_plan,
            "OUTPUTS.json": {"schema": "hepta.ndu.constrained-text-payloads.v1", "complete": True, "target_content_received": False},
            "MODEL_MANIFEST.json": {"complete": True, "model": actor_plan["model"], "files": [actor_plan["transport"]["weight"]]},
            "PREDICTIONS_FIXED_BEFORE_SCORING.json": {"outputs_fixed": True, "target_content_received": False,
                "source_sha256": "synthetic", "artifact_sha256": {name: fake_identities[name]["sha256"] for name in names}},
            "RUN_MANIFEST.json": {"passed": True, "plan": actor_plan, "source_sha256": "synthetic",
                "target_bytes_received": 0, "model_training_calls": 0, "input_count": 96,
                "libraries": actor_plan["libraries"], "model_loading_info": {}, "wall_seconds": 10,
                "load_seconds": 1, "preflight_seconds": 1, "download_and_preflight_seconds": 2}}
        assert len(admit_headers(values, fake_identities, plan)) == 96
        checks.append("synthetic metadata exercises exact fixed actor input, generation and weight-header admission")
        for label, section, field, replacement in (
            ("target contamination", "RUN_MANIFEST.json", "target_bytes_received", 1),
            ("training contamination", "RUN_MANIFEST.json", "model_training_calls", 1),
            ("incomplete output", "OUTPUTS.json", "complete", False),
            ("invalid runtime clock", "RUN_MANIFEST.json", "wall_seconds", float("nan"))):
            changed = copy.deepcopy(values)
            changed[section][field] = replacement
            rejection("reject header " + label, lambda: admit_headers(changed, fake_identities, plan))
        training = labeled_examples(packets, indexed, labels["train"], "train", selection["participants"]["train"])
        calibration = labeled_examples(packets, indexed, labels["calibration"], "calibration", selection["participants"]["calibration"])
        rejection("fitting API rejects synthetic sealed label role", lambda: labeled_examples(packets, indexed, labels["sealed_test"], "sealed_test", []))
        suite = fit_suite(training, calibration, plan)
        fit_out, decisions_out = temporary / "fit", temporary / "decisions"
        fit_out.mkdir()
        decisions_out.mkdir()
        save_fit(suite, admission, {}, plan, fit_out)
        restored, critic_ids, marker = load_frozen_critics(fit_out / "CRITICS.json", fit_out / "CRITICS_FIXED_BEFORE_TEST_SCORING.json", admission, plan)
        gate, gate_id = read(fit_out / "ONLINE_GATE.json")
        assert gate == export_gate(restored, critic_ids["critics"]["sha256"], plan) and marker["online_gate_sha256"] == gate_id["sha256"]
        assert len(restored["candidates"]) == 36 and len(restored["selected"]) == 12 and all(len(h["weights"]) == 10 for h in gate["heads"].values())
        checks.append("36 candidates, 12 selected families and primary 10-coordinate gate survive JSON serialization")
        decisions = make_decisions(restored, packets, indexed, plan)
        save_decisions(decisions, critic_ids, admission, decisions_out)
        validated, _ = validate_decisions(decisions_out / "TEST_DECISIONS.json", decisions_out / "TEST_DECISIONS_FIXED_BEFORE_SCORING.json",
            restored, critic_ids, packets, indexed, admission, plan)
        for row in validated["policies"][PRIMARY]["rows"]:
            initial = indexed[row["packet_index"], "initial"]
            assert row["decision"] == decide(initial["features"]["uncertainty10"], initial["output_token_count"], gate["heads"], "uncertainty10", "ndu", 1/256)
        checks.append("all 15 x 32 decisions rederived; portable gate exactly matches offline primary")
        mutation = copy.deepcopy(validated)
        mutation["policies"][PRIMARY]["rows"][0]["trace_cost"]["call_count"] += 1
        write(decisions_out / "TEST_DECISIONS.json", mutation)
        fixed, _ = read(decisions_out / "TEST_DECISIONS_FIXED_BEFORE_SCORING.json")
        fixed["decisions_sha256"] = sha((decisions_out / "TEST_DECISIONS.json").read_bytes())
        write(decisions_out / "TEST_DECISIONS_FIXED_BEFORE_SCORING.json", fixed)
        rejection("reject semantic cost mutation even with refreshed decision checksum", lambda: validate_decisions(
            decisions_out / "TEST_DECISIONS.json", decisions_out / "TEST_DECISIONS_FIXED_BEFORE_SCORING.json", restored, critic_ids, packets, indexed, admission, plan))
        scores = evaluate(validated, labels["sealed_test"], selection)
        cluster_plan, _ = read(HERE / "CLUSTER_REPORTING_PLAN.json")
        summary = summarize(scores, cluster_plan)
        assert len(summary["policies"]) == 15 and len(summary["fixed_primary_paired_comparisons"]) == 14
        assert scores["policies"]["always_initial/raw"]["groups"]["all_sealed_test"]["trace_cost_total"]["call_count"] == 32
        assert scores["policies"]["always_refine/raw"]["groups"]["all_sealed_test"]["trace_cost_total"]["call_count"] == 64
        assert scores["actual_batch"]["all_recorded_call_cost"]["call_count"] == 192
        checks.append("synthetic scoring retains 15 policies, all 3 rates, 4 clusters and separates replay from physical cost")
        label_path = temporary / "TARGETS_train.json"
        write(label_path, labels["train"])
        selection["artifacts"].append({"name": "scoring_only/TARGETS_train.json", **identity(label_path)})
        assert read_labels(label_path, "train", selection)[0] == labels["train"]
        rejection("train path cannot be read as sealed targets", lambda: read_labels(label_path, "sealed_test", selection))
        checks.append("synthetic label role and checksum validated before JSON parsing")
        # Exercise the post-admission failure boundary with artificial bytes, never real sealed labels.
        bad_target = temporary / "TARGETS_sealed_test.json"
        write(bad_target, labels["sealed_test"])
        selection["artifacts"].append({"name": "scoring_only/TARGETS_sealed_test.json", "bytes": bad_target.stat().st_size, "sha256": "0"*64})
        bad_out = temporary / "checksum-failed-score"
        arguments = ["score", "--out", str(bad_out), "--targets", str(bad_target)]
        for role in ("artifacts", "bundle", "selection-manifest", "critics", "critics-fixed", "decisions", "decisions-fixed"):
            arguments += ["--" + role, str(temporary / role)]
        with patch.object(sys, "argv", arguments), patch.object(score_module, "load_cohort", return_value=(packets, indexed, selection, admission)), \
             patch.object(score_module, "load_frozen_critics", return_value=(restored, critic_ids, marker)), \
             patch.object(score_module, "validate_decisions", return_value=(validated, {})):
            rejection("synthetic target checksum fails after target-free gates", score_module.main)
        failed, _ = read(bad_out / "SCORING_FAILURE.json")
        assert failed["sealed_target_access_attempted"] is True and failed["sealed_targets_read"] is None
        checks.append("after-attempt scoring failure records target access as unknown rather than false")
        for module, roles, failure in (
            ("fit", ("artifacts", "bundle", "selection-manifest", "train-targets", "calibration-targets"), "FITTING_FAILURE.json"),
            ("predict", ("artifacts", "bundle", "selection-manifest", "critics", "critics-fixed"), "DECISION_FAILURE.json"),
            ("score", ("artifacts", "bundle", "selection-manifest", "critics", "critics-fixed", "decisions", "decisions-fixed", "targets"), "SCORING_FAILURE.json")):
            out = temporary / ("invalid-" + module)
            command = [sys.executable, "-m", "constrained_controller." + module, "--out", str(out)]
            for role in roles:
                command += ["--" + role, str(temporary / ("absent-" + role))]
            run = subprocess.run(command, cwd=HERE, capture_output=True, text=True, timeout=30)
            failed, _ = read(out / failure)
            assert run.returncode != 0 and failed["sealed_targets_read"] is False and "ORIGINAL_ARTIFACT_MANIFEST.json" in failed["error"]
            checks.append(module + " real CLI rejects missing originals before any missing label access")
    write(args.out, {"schema": "hepta.ndu.raw-controller-pipeline-verification.v1", "passed": True,
        "checks": checks, "check_count": len(checks), "model_calls": 0, "gpu_calls": 0,
        "real_labels_read": False, "all_label_strings_artificial": True,
        "complete_real_tokenizer_and_runtime_admission_executed": False,
        "remaining_live_gate": "Production admission must verify the real pinned tokenizer, CPU receipt and 192 recovered raw records before fitting.",
        "source_sha256": {name: sha((HERE / "constrained_controller" / name).read_bytes()) for name in
            ("artifact_io.py", "tokenizer_evidence.py", "data.py", "contracts.py", "fit.py", "predict.py", "score.py", "verify_pipeline.py")}})
    print(json.dumps({"passed": True, "checks": len(checks), "real_labels_read": False}))


if __name__ == "__main__":
    main()
