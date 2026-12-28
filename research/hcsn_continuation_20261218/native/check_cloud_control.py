"""Qualify collection helpers using saved v2 bytes; never contact a runtime."""

import copy
import hashlib
import json
from pathlib import Path

from cloud_control import official_commands, validate_request_identity, verify_collection


HERE = Path(__file__).resolve().parent


def check():
    fixture = json.loads((HERE / "cloud_control_fixture_v2.json").read_text())
    spec = {
        "request_id": fixture["request_id"], "provider": "colab", "accelerator": "T4",
        "source_sha256": fixture["intent"]["source_sha256"],
        "source_commit": None,
        "source_commit_qualification": "Historical artifact check only; unavailable here, so not dispatchable",
        "source_bytes": 54272,
        "embedded_scientific_payload_sha256": "a22db42a9039914fc5766328690c65aea52a92154521fbc84260b1bc37dc8474",
        "artifacts": fixture["intent"]["artifacts"],
        "source_budget_seconds": 480, "allocation_seconds": 600,
        "collection_bytes": 10485760,
    }
    summary = verify_collection(spec, fixture, HERE / "cloud_v2_artifacts")
    assert summary["collection_identity_verified"]
    assert summary["provider_execution_payload_sha256"] != summary["embedded_scientific_payload_sha256"]
    forbidden_keys = {"endpoint", "account", "account_identity_sha256", "kernel_id", "session_id"}
    pending = [summary]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            assert not forbidden_keys & set(item)
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    rejections = []
    cases = [
        ("wrong_request_id", lambda row: row.update(request_id="different-request")),
        ("wrong_source_hash", lambda row: row["intent"].update(source_sha256="0" * 64)),
        ("repeated_submission", lambda row: row["receipts"]["run"].update(submit_attempts=2)),
        ("not_collected", lambda row: row.update(state="REMOTE_TERMINAL")),
        ("runtime_not_released", lambda row: row["receipts"]["release"].update(phase="allocated")),
        ("missing_artifact", lambda row: row["outputs"].update(missing_expected_artifacts=[spec["artifacts"][0]])),
        ("artifact_metadata_mismatch", lambda row: row["outputs"]["files"][0].update(sha256="0" * 64)),
    ]
    for name, change in cases:
        altered = copy.deepcopy(fixture)
        change(altered)
        try:
            verify_collection(spec, altered, HERE / "cloud_v2_artifacts")
        except ValueError as error:
            rejections.append({"case": name, "rejected": True, "reason": str(error)})
        else:
            raise AssertionError(f"Invalid collection was accepted: {name}")
    validate_request_identity(spec, fixture)
    commands = official_commands(
        spec, "/home/qian-qi/.local/bin/hepta-compute",
        "/home/qian-qi/HeptaRuntimeTasks/frozen-source-example.py",
    )
    assert all(spec["request_id"] in argv for argv in commands.values())
    return {
        "schema": "hcsn.official-cloud.control-checks.v1", "passed": True,
        "new_scientific_execution": False, "remote_commands_issued": False,
        "historical_request_id": spec["request_id"],
        "verified_artifacts": summary["locally_verified_artifacts"],
        "source_payload_and_execution_payload_kept_distinct": True,
        "rejections": rejections,
        "helper_sha256": hashlib.sha256((HERE / "cloud_control.py").read_bytes()).hexdigest(),
        "fixture_sha256": hashlib.sha256((HERE / "cloud_control_fixture_v2.json").read_bytes()).hexdigest(),
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
