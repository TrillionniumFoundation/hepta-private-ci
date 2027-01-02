"""Read-only pre/post identity and exact fee checks; never draws or runs a model."""
from fractions import Fraction as F
import json
from pathlib import Path

from sample_once import pins_at, sha, snapshot

PROFILE = "hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1"
IMPLEMENTATION = "67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b"
BINARY_SHA = "136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf"
SOURCE_SHA = "a293d5aca43aaeebfff5991d7986743d8b967d3bf062219042d6ea71dacb8f58"
EXECUTION_ARTIFACTS = {
    "reader_binary", "reader_source_manifest", "reader_qualification",
    "reader_build_receipt", "reader_actual_receipt", "reader_identity",
    "runner_source", "invocation_contract", "reference_readback_source",
    "decimal_source", "charge_bound_source", "charge_bound_certificate",
}


def exact_record(record):
    return F(int(record["numerator"]), int(record["denominator"]))


def verify_fee(certificate, protocol, source_manifest, inputs):
    sources = {row["path"]: row for row in source_manifest["files"]}
    assert certificate["schema"] == "hepta.fit53-native-charge-bound.v1"
    assert certificate["source_semantic_lib_sha256"] == sources["src/mcp/weight_semantic/lib.rs"]["sha256"]
    assert certificate["original_joint_task_sha256"] == inputs["artifacts"]["original_task"]["sha256"]
    u, eta = F(1, 2**53), F(1, 2**1074)
    gamma = 12*u/(1-12*u)
    for domain, key, cap in (("iid", "train_domain", F(616, 1000)),
                              ("ood", "ood_domain", F(1201, 1000))):
        values = protocol[key]
        R, P, L, D = [F(v) for v in (max(values["prices"]), values["repair_price"],
                                     values["latency_price"], max(values["durations"]))]
        charge = (1+gamma)*(3*R+6*P+6*((1+u)*L*D+eta))+12*eta
        fee = (1+u)*charge+6*eta
        row = certificate["domains"][domain]
        assert row["verified"] is True and charge < 2 and fee < cap
        for name, value in zip(("R", "P", "L", "D"), (R, P, L, D), strict=True):
            assert exact_record(row["actual_F64_inputs"][name]) == value
        assert exact_record(row["charge_upper"]) == charge
        assert exact_record(row["native_fee_sum_upper"]) == fee
        assert exact_record(row["fixed_cap"]) == cap
        assert exact_record(row["strict_slack"]) == cap-fee > 0


def validate(root, freeze_path, expected_sha):
    seal_raw, seal, inputs = pins_at(root)
    freeze_raw = freeze_path.read_bytes()
    assert sha(freeze_raw) == expected_sha
    freeze = json.loads(freeze_raw)
    assert freeze["schema"] == "hepta-fit53-fixed-reference-execution-freeze-v1"
    assert freeze["design_seal_sha256"] == sha(seal_raw)
    assert freeze["reference_reader_qualified"] is True
    assert freeze["source_fee_range_bound_verified_before_sampling"] is True
    assert freeze["environment_profile"] == "independent-normalized-ctmc-with-train-fitted-decoder-reference"
    assert freeze["native_profile"] == PROFILE
    assert freeze["candidate_selection_allowed"] is False and freeze["new_fits_allowed"] is False
    assert set(freeze["artifact_locations"]) == set(inputs["artifacts"])
    captures = {name: snapshot(freeze["artifact_locations"][name], pin)
                for name, pin in inputs["artifacts"].items()}
    assert set(freeze["execution_artifacts"]) == EXECUTION_ARTIFACTS
    artifacts = {name: snapshot(pin["path"], pin)
                 for name, pin in freeze["execution_artifacts"].items()}
    assert sha(artifacts["reader_binary"]) == BINARY_SHA
    assert sha(artifacts["reader_source_manifest"]) == SOURCE_SHA
    for name, expected in {
        "reader_build_receipt": "f717831a331891a8e8230f8ad638ba1e239d8e62419db2ae364e43601db977b8",
        "reader_actual_receipt": "6b59b477f74244ba2c85485c019ea7440f87847a30dbe92296e6c9e020921b86",
        "reader_qualification": "45d9707fda969be2f7c632e781cf8519533e14a9d4076f9eb5e1c7504282541a",
        "reader_identity": "8f2373526563b00e7c3b43dc005ae9fcc082e6b17c24bf45522593875445b03f",
    }.items():
        assert sha(artifacts[name]) == expected
    source_manifest = json.loads(artifacts["reader_source_manifest"])
    source_root = Path(freeze["reader_source_root"]).resolve(strict=True)
    for entry in source_manifest["files"]:
        relative = Path(entry["path"])
        assert not relative.is_absolute() and ".." not in relative.parts
        snapshot(source_root / relative, entry)
    build = json.loads(artifacts["reader_build_receipt"])
    actual = json.loads(artifacts["reader_actual_receipt"])
    independent = json.loads(artifacts["reader_qualification"])
    identity = json.loads(artifacts["reader_identity"])
    assert build["status"] == actual["status"] == independent["status"] == "PASS"
    assert build["binary"]["sha256"] == actual["binary_sha256"] == BINARY_SHA
    assert build["compiled_source_manifest_sha256"] == actual["compiled_source_manifest_sha256"] == SOURCE_SHA
    assert actual["implementation_sha256"] == identity["implementation_sha256"] == IMPLEMENTATION
    assert actual["input_and_source_unchanged"] is True
    assert independent["independent_states"] == 792 and independent["policy_rows_checked"] == 4752
    assert independent["probability_bands_checked_once_shared_law"] == 853
    assert independent["endpoint_bands_checked_once_shared_law"] == 792
    assert actual["environment_reference_sha256"] == inputs["artifacts"]["environment_reference"]["sha256"]
    for name, row in actual["models"].items():
        assert independent["models"][name]["native_response_sha256"] == row["response_sha256"]
        assert independent["models"][name]["policy_score_and_action_words_equal_old_anchor"] is True
    assert set(actual["models"]) == set(independent["models"]) and len(actual["models"]) == 6
    named = {entry["path"]: entry for entry in source_manifest["files"]}
    for entry in identity["files"]:
        assert entry == named[entry["path"]]
    assert sha(artifacts["runner_source"]) == seal["files"]["evaluate_once.py"]["sha256"]
    assert sha(artifacts["reference_readback_source"]) == "163fb473350725a5880909164e567e6f0f5d12a577cc882057430a03e1d443d8"
    assert sha(artifacts["decimal_source"]) == "81a1d78ff877c068b2ad9cbf4c1635b7e79050d4488062f50540c1f08f0d67a0"
    assert sha(artifacts["charge_bound_source"]) == "b76af04d39b5da2731171e3ef676d8ea23753cabd6bbfe31b1164e02c1259ae6"
    assert sha(artifacts["charge_bound_certificate"]) == "bd0836b4974a38f380ed4612dec851ac58d36f717a2f6862d20b091e6618cbf2"
    verify_fee(json.loads(artifacts["charge_bound_certificate"]),
               json.loads(captures["original_protocol"]), source_manifest, inputs)
    limits = freeze["limits"]
    assert limits == {
        "worlds_per_domain": 32, "max_states_per_world": 20000,
        "memory_bytes": 1024**3, "wall_seconds": 900, "cpu_seconds": 600,
        "per_child_cpu_seconds": 35, "per_child_wall_seconds": 40,
        "maximum_raw_response_bytes": 8*1024**2+1,
        "maximum_request_bytes": 4*1024**2,
        "maximum_evidence_bytes": 3*1024**3,
        "max_native_calls": 256, "models_per_pair": 8,
    }
    invocation = json.loads(artifacts["invocation_contract"])
    assert invocation["schema"] == "hepta-fit53-new-schedule-fixed-invocation-v1"
    assert invocation["model_order"] == inputs["model_order"]
    assert invocation["batches"] == [
        {"domain": d, "ordinals": [i, i+1]}
        for d in ("iid", "ood") for i in range(0, 32, 2)]
    assert invocation["native_calls"] == 256
    assert invocation["retry_failed_calls"] is False
    assert invocation["skip_quality_rejections"] is False
    assert invocation["independent_full_graph_check_each_world"] is True
    assert type(freeze["cpu_affinity"]) is int and freeze["cpu_affinity"] >= 0
    return freeze_raw, freeze, inputs, captures, artifacts
