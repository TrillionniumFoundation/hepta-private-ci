"""Read the original focused CI ZIP without executing repository code."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.archive.read_bytes()
    expected_hash = "312697c4bb0b6f3f8b8b4eb6821bd3c647a58ea9c42825b07330703e6bb4d971"
    if len(raw) != 76685 or hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError("original artifact identity")
    source = "ac39908cc18c1528bc5f0b4978985f01f1593f58"
    base = "48bfa1eef76b2f5717d80290bd9580c688ab91e8"
    workflow = "07e5265b02853da34c97aed44e2bdeeb85c1831d"
    categories = ("candidate", "cell_tests", "clippy", "compile", "fmt", "lock",
                  "metadata", "ndu_identity_tests", "ndu_source_policy", "workspace")
    records, test_names, pins = {}, {}, {}
    with zipfile.ZipFile(args.archive) as archive:
        members = archive.infolist()
        if len(members) != 24 or len(set(archive.namelist())) != 24 or archive.testzip() is not None:
            raise ValueError("original ZIP namespace or CRC")
        for item in members:
            body = archive.read(item)
            pins[item.filename] = dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
        result = strict_json(archive.read("RESULT.json"))
        request = strict_json(archive.read("REQUEST.json"))
        binding = strict_json(archive.read("SOURCE_BINDING.json"))
        tools = strict_json(archive.read("TOOLS.json"))
        assert request["status"] == "bound" and request["errors"] == []
        assert request["run_id"] == "53258012931" and request["run_attempt"] == "1"
        assert request["identities"] == dict(BASE_SHA=base, EXPECTED_WORKFLOW_SHA=workflow,
                GITHUB_SHA=workflow, SOURCE_SHA=source, WORKFLOW_SHA=workflow)
        assert binding["source_sha"] == binding["tested_sha"] == source
        assert binding["base_sha"] == base and binding["source_parents"] == [base]
        assert binding["workflow_sha"] == workflow and len(binding["gate_blobs"]) == 13
        assert binding["complete_working_tree_required"] is True and binding["history_fetch_depth"] == 2
        assert result["status"] == "passed_focused_scope" and result["errors"] == []
        assert result["source_sha"] == source and result["workflow_sha"] == workflow
        assert result["after"]["source_sha"] == source and result["after"]["dirty"] is False
        assert set(result["record_statuses"]) == set(categories)
        for category in categories:
            record = strict_json(archive.read(category + ".json"))
            assert record["status"] == result["record_statuses"][category] == "passed"
            assert record["source_sha"] == record["tested_sha"] == source
            assert record["base_sha"] == base
            assert record["run_id"] == "53258012931" and record["run_attempt"] == "1"
            assert record["before"] == record["after"] and record["after"]["dirty"] is False
            assert all(record[key] == 0 for key in ("exit_code", "returncode", "command_exit_code"))
            assert record["timed_out"] is False and record["output_limit_exceeded"] is False
            log = archive.read(record["log_file"])
            assert len(log) == record["log_bytes"]
            assert hashlib.sha256(log).hexdigest() == record["log_sha256"]
            records[category] = dict(status="passed", command=record["command"],
                                    elapsed_seconds=record["elapsed_seconds"], log=record["log_file"])
            if category in ("cell_tests", "ndu_identity_tests"):
                count = 32 if category == "cell_tests" else 5
                command = record["command"]
                assert command[command.index("--retries") + 1] == "0"
                expected = set(re.findall(r"test\(=([^()]+)\)", command[-1]))
                observed = re.findall(r"^\s*PASS \[[^\]]+\] codex-hepta-neuron (\S+)\s*$",
                                      log.decode(), re.MULTILINE)
                assert len(observed) == len(set(observed)) == len(expected) == count
                assert set(observed) == expected
                assert record["observed_passed_tests"] == count and record["observed_failed_tests"] == 0
                assert re.search(rf"Summary \[[^\]]+\] {count} tests run: {count} passed,", log.decode())
                test_names[category] = sorted(observed)
        assert result["cell_passed"] == 32 and result["ndu_identity_passed"] == 5
        for key in ("global_ndu_solver_qualified", "hia_native_qualified", "production_activation_authorized",
                    "prospective_merge_tested", "reverse_consumers_tested", "release_authorized"):
            assert result[key] is False
    report = dict(schema="hepta.focused-ci-independent-readback.v1", passed=True,
                  original_run_id=53258012931, original_job_id=164930274248,
                  artifact=dict(bytes=len(raw), sha256=expected_hash), members=pins,
                  source_sha=source, base_sha=base, workflow_sha=workflow,
                  record_count=len(records), records=records, exact_test_names=test_names,
                  cell_passed=32, ndu_identity_passed=5, tools=tools,
                  new_compilations=0, new_rust_tests=0, new_model_calls=0,
                  whole_workspace_qualification=False, global_ndu_integration_qualification=False)
    with args.output.open("x") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=True, original_members=len(pins), original_records=len(records),
                         original_cell_passed=32, original_ndu_passed=5, new_test_runs=0)))


if __name__ == "__main__":
    main()
