"""Full raw online parser plus pure scoring; all calls and labels are artificial."""
import argparse
import copy
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from freeze_decisions import HERE, sha, write
from .artifact_io import identity
from .online_admission import bind_sources, load_evidence, load_originals
from .online_headers import admit_headers
from .online_cluster_summary import read_reporting_plan, summarize
from .online_semantics import POLICIES
from .score_online import SOURCE_NAMES, evaluate
from . import score_online as cli
from .verify_online_fixture import build


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-tokenizer-archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    checks = []
    selection = HERE / "new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json"
    report_plan, report_id = read_reporting_plan()
    def rejects(label, callback):
        try:
            callback()
        except (ValueError, KeyError, FileNotFoundError):
            checks.append("reject " + label)
        else:
            raise AssertionError("accepted " + label)
    with tempfile.TemporaryDirectory(prefix="ndu-raw-online-pipeline-") as name:
        directory = Path(name)
        root, bundle = build(directory / "fixture", args.public_tokenizer_archive)
        admitted, selected, identities = load_evidence(root, bundle, selection)
        assert admitted["actual_batch"]["all_recorded_call_cost"]["call_count"] == 144
        assert len(admitted["per_record_replay"]) == 144 and admitted["token_table_entries"] == 85170
        assert admitted["sealed_targets_read"] is False and admitted["target_free_admission_passed"] is True
        checks.append("full source/header/public-tokenizer/144 gzip raw records/tickets/cost admission with artificial receipts")
        targets = {"experimental_split": "sealed_test", "packets": []}
        for index, row in enumerate(admitted["policies"][POLICIES[0]]):
            person = report_plan["participants"][index // 8]
            fill = ("a", "b", "a", "c")[index // 8]
            targets["packets"].append({"packet_index": row["packet_index"], "participant_id": person,
                "target_text": row["damaged_text"].replace("_", fill)})
        scores = evaluate(admitted, targets, report_plan["participants"])
        clusters = summarize(scores, report_plan)
        for policy, exact, calls, missing in zip(POLICIES, (12, 16, 8), (48, 32, 64), (F(3, 8), F(1, 2), F(1, 4))):
            group = scores["policies"][policy]["groups"]["all_sealed_test"]
            assert group["exact_captions"] == exact and group["actual_call_cost_total"]["call_count"] == calls
            assert F(group["mean_quality"]["missing_character_accuracy"]) == missing
            assert F(group["mean_quality"]["known_character_accuracy"]) == 1
            assert set(group["empirical_net_ce_rho_1"]) == {"0", "1/256", "1/64"}
        checks.append("independent exact-caption/missing-character/call-count arithmetic for all three policies and rates")
        for pair in scores["between_policy_same_seed_output_comparison"]:
            assert pair["groups"]["all_sealed_test"]["identical_initial_raw_texts"] == 32
            assert pair["groups"]["all_sealed_test"]["identical_initial_token_sequences"] == 32
            assert set(pair["groups"]) == {"all_sealed_test", *report_plan["participants"]}
        checks.append("all three fresh same-seed identity pairs retained globally and by participant")
        for policy, summary in clusters["policies"].items():
            assert summary["equal_participant_mean_quality"] == scores["policies"][policy]["groups"]["all_sealed_test"]["mean_quality"]
            assert set(summary["mean_participant_auxiliary_time"]) == set(report_plan["auxiliary_time_fields"])
            assert set(summary["mean_participant_call_diagnostics"]) == set(report_plan["nested_call_diagnostics"])
        assert clusters["policies"][POLICIES[2]]["arithmetic_mean_participant_ce"] != clusters["policies"][POLICIES[2]]["pooled_global_ce_retained_separately"]
        checks.append("four equal clusters retain nested timings and distinguish mean participant CE from pooled CE")
        pair = clusters["fixed_primary_paired_comparisons"][POLICIES[1]]
        assert F(pair["equal_participant_mean_quality_difference"]["missing_character_accuracy"]) == -F(1, 8)
        assert F(pair["equal_participant_mean_cost_total_difference"]["call_count"]) == 4
        assert clusters["bootstrap_or_significance_testing"] is False and clusters["population_confidence_bounds"] is False
        checks.append("fixed primary participant-paired quality and physical cost differences without population inference")
        values, header_ids, files = load_originals(root)
        source_sha = bind_sources(bundle, values, header_ids)
        for label, mutate in (
            ("wrong primary family", lambda v: v["ONLINE_GATE.json"].update(family="changed")),
            ("short inference head", lambda v: v["ONLINE_GATE.json"]["heads"]["stop"].update(weights=[0.0]*7)),
            ("extra gate payload", lambda v: v["ONLINE_GATE.json"].update(extra="forbidden")),
            ("unfrozen raw output", lambda v: v["PREDICTIONS_FIXED_BEFORE_SCORING.json"].update(outputs_fixed=False)),
            ("model-default inheritance", lambda v: v["PLAN.json"]["generation"].update(use_model_defaults=True))):
            modified = copy.deepcopy(values)
            mutate(modified)
            rejects(label, lambda: admit_headers(modified, header_ids, source_sha))
        manifest_path = root / "ORIGINAL_ARTIFACT_MANIFEST.json"
        old_manifest = manifest_path.read_bytes()
        manifest = json.loads(old_manifest)
        manifest["files"].append({"name": "TARGETS_sealed_test.json", "bytes": 0, "sha256": "0"*64})
        write(manifest_path, manifest)
        rejects("target file mixed into actor originals", lambda: load_originals(root))
        manifest_path.write_bytes(old_manifest)
        source_path, cloud_path = bundle / "SOURCE_MANIFEST.json", bundle / "cloud_task.py"
        saved_source, saved_cloud = source_path.read_bytes(), cloud_path.read_bytes()
        cloud_path.write_bytes(saved_cloud.replace(("SOURCE_SHA256=" + repr(source_sha)).encode(),
                                                  ("SOURCE_SHA256=" + repr("0"*64)).encode(), 1))
        changed_source = json.loads(saved_source)
        for entry in changed_source["files"]:
            if entry["path"] == "cloud_task.py":
                entry.update({key: identity(cloud_path)[key] for key in ("bytes", "sha256")})
        write(source_path, changed_source)
        rejects("changed embedded actor despite internally rebound file digest", lambda: bind_sources(bundle, values, header_ids))
        source_path.write_bytes(saved_source)
        cloud_path.write_bytes(saved_cloud)
        fake_target = directory / "TARGETS_sealed_test.json"
        fake_target.write_bytes(b'{"synthetic_invalid_target_identity":true}\n')
        arguments = ["score_online", "--artifacts", str(root), "--bundle", str(bundle),
            "--selection-manifest", str(selection), "--targets", str(fake_target), "--out", str(directory / "early_failure")]
        arguments[2] = str(directory / "missing_originals")
        with patch.object(sys, "argv", arguments), patch.object(cli, "read_labels", side_effect=AssertionError("labels touched")) as reader:
            rejects("missing original evidence before any target API", cli.main)
            reader.assert_not_called()
        failure = json.loads((directory / "early_failure/SCORING_FAILURE.json").read_bytes())
        assert failure["sealed_target_access_attempted"] is False and failure["sealed_targets_read"] is False
        checks.append("early CLI failure audit records no attempted or completed target access")
        arguments[2], arguments[-1] = str(root), str(directory / "target_identity_failure")
        with patch.object(sys, "argv", arguments):
            rejects("private artificial target identity after full admission", cli.main)
        failure = json.loads((directory / "target_identity_failure/SCORING_FAILURE.json").read_bytes())
        assert failure["sealed_target_access_attempted"] is True and failure["sealed_targets_read"] is None
        assert (directory / "target_identity_failure/ADMISSION_PASSED.json").is_file()
        assert not failure["score_artifact_written"]
        checks.append("post-admission attempted-byte read is unknown rather than falsely reported unread")
        fixture_identity = {"original_manifest": identity(manifest_path), "source_manifest": identity(source_path),
                            "public_tokenizer_archive": identity(args.public_tokenizer_archive)}
    names = (*SOURCE_NAMES, "constrained_controller/verify_online_fixture.py", "constrained_controller/verify_online_pipeline.py")
    write(args.out, {"schema": "hepta.ndu.raw-online-pipeline-verification.v1", "passed": True,
        "checks": checks, "check_count": len(checks), "synthetic_call_records": 144, "synthetic_policy_runs": 96,
        "real_model_calls": 0, "real_scoring_targets_read": False, "private_artificial_target_file_read": True,
        "public_pinned_tokenizer_reconstructed": True, "live_backend_or_generation_verified_by_this_test": False,
        "synthetic_receipts_and_call_scores_and_clocks": True, "provider_archive_collection_exercised": False,
        "synthetic_outputs_and_labels_not_scientific_results": True,
        "remaining_live_gate": "Independent production admission must accept the actual collected online originals before any real sealed score.",
        "reporting_plan": report_id, "ephemeral_fixture_identities": fixture_identity,
        "source_sha256": {name: sha((HERE / name).read_bytes()) for name in names}})
    print(json.dumps({"passed": True, "checks": len(checks), "real_model_calls": 0, "real_scoring_targets_read": False}))


if __name__ == "__main__":
    main()
