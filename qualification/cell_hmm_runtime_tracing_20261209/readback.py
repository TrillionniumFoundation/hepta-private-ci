"""Verify collected bytes and independently classify externally fixed fixture groups."""
import hashlib
import json
from pathlib import Path
import sys


def sha(body):
    return hashlib.sha256(body).hexdigest()


def main(directory):
    base = Path(directory)
    plan = json.loads((base / "PLAN.json").read_bytes())
    frozen = json.loads((base / "FROZEN.json").read_bytes())
    for name, expected in frozen["files"].items():
        body = (base / name).read_bytes()
        assert expected == {"bytes": len(body), "sha256": sha(body)}
    ext = (base / "EXTERNAL_RUNTIME_EVIDENCE.json").read_bytes()
    assert hashlib.sha1(b"blob " + str(len(ext)).encode() + b"\0" + ext).hexdigest() == plan["reference"]["git_blob"]
    expected_version = json.loads(ext)["environment"]["python"]
    assert expected_version == plan["allowed_profiles"][0]["sys_version"]
    original = base / "originals"
    receipt = json.loads((base / "COLLECT.json").read_bytes())
    router = json.loads((base / "EXECUTE.json").read_bytes())["result"]
    assert router["request_id"] == plan["request_id"]
    assert router["account_identity_sha256"] == plan["account"]["uid_digest"]
    assert router["intent"]["source_sha256"] == frozen["files"]["source.py"]["sha256"]
    detail = {}
    for name in plan["budget"]["returned_artifacts"]:
        body = (original / name).read_bytes()
        assert len(body) <= plan["budget"]["max_single_artifact_bytes"]
        pin = router["artifact_manifest"][name]
        assert len(body) == pin["size"] and sha(body) == pin["sha256"]
        detail[name] = {"bytes": len(body), "sha256": sha(body)}
    status = json.loads((original / "trace-control.json").read_bytes())
    raw = json.loads((original / "trace-events.json").read_bytes())
    assert status["events_sha256"] == detail["trace-events.json"]["sha256"]
    assert status["source_py_sha256"] == frozen["files"]["source.py"]["sha256"]
    assert status["plan_sha256"] == frozen["files"]["PLAN.json"]["sha256"]
    assert status["monitor_sha256"] == frozen["files"]["monitor_protocol.py"]["sha256"]
    assert status["profile_matches_preregistration"] == (status["actual_profile"] in plan["allowed_profiles"])
    groups = {}
    for row in raw["raw_events"]:
        key = row["case"] + "/" + row["name"]
        groups.setdefault(key, []).append([row["event"], row["value_type"]])
        assert row["frame_matches_code"]
    expected = plan["predeclared_sequences"]
    mismatches = sorted(key for key in set(expected) | set(groups) if groups.get(key) != expected.get(key))
    open_groups = sorted(key for key, seq in groups.items() if seq[-1][0] not in {"PY_RETURN", "PY_UNWIND"})
    independent_semantic_accept = (
        status["actual_profile"] in plan["allowed_profiles"] and not mismatches and not open_groups
        and len(groups) == plan["budget"]["monitored_code_groups"]
        and len(raw["raw_events"]) <= plan["budget"]["max_raw_events"])
    if status["passed"]:
        assert independent_semantic_accept and raw.get("passed")
    elif mismatches or open_groups:
        assert not independent_semantic_accept
    print(json.dumps({"schema": "hepta.formal-runtime.read-only-qa.v1",
        "request": router["request_id"], "adapter_job": router["adapter_job_id"],
        "router_retained_and_fetched": detail, "published_original_runtime_git_blob": plan["reference"]["git_blob"],
        "version_matches_external_record": status["actual_profile"]["sys_version"] == expected_version,
        "implementation_profile_matches": status["actual_profile"] in plan["allowed_profiles"],
        "distinct_source_case_groups": len(groups), "event_count": len(raw["raw_events"]),
        "mismatched_sequences": mismatches, "unfinished_groups": open_groups, "observed_sequences": groups,
        "independent_profile_and_sequence_accept": independent_semantic_accept,
        "frozen_campaign_accepted": bool(status["passed"]), "recorded_classification": status["classification"],
        "collected_router_state": receipt.get("result", {}).get("state"),
        "collection_ok": bool(receipt["ok"]), "readonly_model_calls": 0, "readonly_fixture_calls": 0,
        "limits": "No numerical model or new data. Provider-specific raw bytes and hashes for two small artifacts only."}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
