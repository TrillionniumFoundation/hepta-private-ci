"""Verify retained bytes and recorded costs only; no tokenizer/model/network work."""
import base64
import collections
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / "actual_qualification"
ORIGINALS = ROOT / "retained_originals"
JOB = "1a29eaa121d-d253-ba30"
SPEC_SHA = "801badf1259d02e911f77d29b2225c4248b49d1955d93c7b04112bc0c9952b83"


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    assert path.is_file() and not path.is_symlink()
    return path.read_bytes()


def obj(path):
    return json.loads(read(path))


def api(value):
    if "status" in value and "value" in value:
        assert value["status"] == "fulfilled"
        value = value["value"]
    assert value["isError"] is False and len(value["content"]) == 1
    assert value["content"][0]["type"] == "text"
    return json.loads(value["content"][0]["text"])


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    request_raw = read(ROOT / "REQUEST.private.json")
    assert digest(request_raw)["sha256"] == "425e6cfb78960d75813c5d492b1a519b8552f49410f02e8c68bb15407e84a784"
    request = json.loads(request_raw)
    start = api(obj(ROOT / "START.json"))
    assert not start["reused"] and start["job"]["id"] == JOB
    assert start["job"]["launch_state"] == "launched" and start["job"]["launch_error"] is None
    assert start["job"]["host"] == "desktop" and start["job"]["env_keys"] == []
    for key in ("args", "cwd", "executable", "idempotency_key"):
        assert start["job"][key] == request[key]
    terminal_raw = read(ROOT / "STATUS_00.json")
    terminal = api(json.loads(terminal_raw))
    assert terminal["job_id"] == JOB and terminal["state"] == "succeeded" and terminal["exit_code"] == 0
    for key in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        assert terminal[key] is True
    for key in ("timed_out", "cancelled", "automatic_retry"):
        assert terminal[key] is False
    streams = api(obj(ROOT / "READ_00.json"))
    assert streams["job_id"] == JOB
    controller = {}
    for name in ("stdout", "stderr"):
        row = streams[name]
        raw = bytes.fromhex(row["bytes_hex"])
        assert raw == row["text"].encode() and row["eof"] is True
        assert row["offset"] == 0 and row["next_offset"] == row["size"] == len(raw)
        assert terminal["log_bytes"][name] == {"seen": len(raw), "stored": len(raw)}
        assert terminal["log_errors"][name] is None and not terminal["log_truncated"][name]
        controller[name] = raw
    assert controller["stderr"] == b""
    controller_summary = json.loads(controller["stdout"])

    initial = [api(x) for x in obj(ROOT / "RETENTION_INITIAL_RESPONSES.private.json")]
    small = initial[0]
    assert small["truncated"] is False and len(small["files"]) == 10
    files = {}
    for row in small["files"]:
        name = Path(row["path"]).name.replace(".stdout", "_STDOUT.bin").replace(".stderr", "_STDERR.bin")
        raw = read(ORIGINALS / name)
        assert raw == row["text"].encode() and row["eof"] is True
        assert digest(raw) == {"bytes": row["size"], "sha256": row["sha256"]}
        files[name] = {**digest(raw), "version": row["version"], "remote_path": row["path"]}
    requests = obj(ROOT / "BINARY_READ_REQUESTS.private.json")
    assert len(requests) == 9
    pieces = collections.defaultdict(list)
    for q in requests:
        i = q["index"]
        filename = f"BINARY_READ_{i:02d}_RESPONSE.json"
        if i in (4, 5):
            failed = obj(ROOT / filename)
            assert failed["status"] == "fulfilled" and failed["value"]["isError"] is True
            assert "Connection closed" in failed["value"]["content"][0]["text"]
            filename = f"BINARY_READ_{i:02d}_RECOVERY01_RESPONSE.json"
        result = api(obj(ROOT / filename))
        args = q["arguments"]
        raw = base64.b64decode(result["data_base64"], validate=True)
        assert result["path"] == args["path"] and result["version"] == args["expected_version"]
        assert result["size"] == q["file_info"]["bytes"] and result["offset"] == args["offset"]
        assert result["next_offset"] == result["offset"] + len(raw)
        assert digest(raw)["sha256"] == result["chunk_sha256"]
        assert result["eof"] is (result["next_offset"] == result["size"])
        pieces[q["file"]].append((result["offset"], raw, q))
    pending = {}
    for name, blocks in pieces.items():
        offset = 0
        full = []
        for observed_offset, raw, q in sorted(blocks):
            assert observed_offset == offset
            full.append(raw)
            offset += len(raw)
        raw = b"".join(full)
        info = blocks[0][2]["file_info"]
        assert digest(raw) == {k: info[k] for k in ("bytes", "sha256")}
        path = ORIGINALS / name
        if path.exists():
            assert read(path) == raw
        else:
            assert name == "PIP_REPORT.json"
            pending[path] = raw
        files[name] = {**digest(raw), "version": info["version"],
                       "remote_path": blocks[0][2]["arguments"]["path"]}
    assert len(files) == 13 and set(pieces) == {"PIP_REPORT.json", "TOKENIZER_ADMISSION.json", "TOKENIZER_MODULES.private.json"}

    spec_raw = read(HERE / "QUALIFICATION_SPEC_RECOVERY_V2R1.private.json")
    assert digest(spec_raw)["sha256"] == SPEC_SHA
    spec = json.loads(spec_raw)
    setup = obj(ORIGINALS / "SETUP_RESULT.private.json")
    token = obj(ORIGINALS / "TOKENIZER_ADMISSION.json")
    modules = obj(ORIGINALS / "TOKENIZER_MODULES.private.json")
    pip_report = json.loads(pending[ORIGINALS / "PIP_REPORT.json"])
    assert setup["completed"] is True and setup["failure"] is None and setup["source_spec_sha256"] == SPEC_SHA
    assert controller_summary["completed"] is True and controller_summary["failure"] is None
    assert setup["costs"] == controller_summary["costs"]
    assert [x["label"] for x in setup["children"]] == ["PIP", "PIP_CHECK", "TOKENIZER"]
    assert all(x["started"] and x["returned"] and x["exit_code"] == 0 for x in setup["children"])
    assert setup["automatic_retries"] == 0 and not setup["model_weights_read_or_downloaded"]
    assert setup["new_target_editor_candidate_or_training"] == 0
    assert token["completed"] and token["failure"] is None and token["spec_sha256"] == SPEC_SHA
    assert token["calls"] == {"started": 462, "returned": 462} and token["tokenizer_loads"] == 1
    assert all(token[k] == 0 for k in ("target_calls", "editor_calls", "training_calls", "full_hidden_or_logit_calls"))
    assert not token["model_weights_downloaded_or_loaded"] and not token["auto_row_drop_or_prompt_change_or_alias_change"]
    summary = json.loads(read(ORIGINALS / "TOKENIZER_STDOUT.bin"))
    assert summary["completed"] and summary["calls"] == token["calls"] and summary["target_calls"] == 0
    assert {k: summary[k] for k in ("bytes", "sha256")} == digest(read(ORIGINALS / "TOKENIZER_ADMISSION.json"))
    assert summary["wall_through_fsync"] < 60 and summary["CPU_through_fsync"] < 45
    assert token["runtime_module_files"] == len(modules["files"]) == 514
    assert token["runtime_module_bytes_hashed"] == modules["hashed_bytes"] == sum(r["bytes"] for r in modules["files"])
    expected = {r["name"]: r["version"] for r in spec["packages"]}
    assert token["installed_versions"] == expected and len(expected) == 19
    canon = lambda name: name.lower().replace("_", "-").replace(".", "-")
    assert {canon(x["metadata"]["name"]): x["metadata"]["version"] for x in pip_report["install"]} == expected
    by_name = {x["name"]: x for x in spec["packages"]}
    for item in pip_report["install"]:
        assert item["download_info"]["archive_info"]["hashes"]["sha256"] == by_name[canon(item["metadata"]["name"])]["sha256"]
    metadata = obj(ORIGINALS / "WHEEL_METADATA_AUDIT.json")
    assert {x["name"] for x in metadata["packages"]} == set(expected)
    view = token["view"]
    assert view["rows"] == 32 and view["accepted_answers"] == 33 and view["calls"] == token["calls"]
    assert len(view["prompts"]) == len(view["batches"]) == 6 and len(view["answers"]) == 33 and len(view["boundaries"]) == 198
    assert sum(len(x) for x in view["prompts"].values()) == 192
    assert view["prompt_encodes"] + view["standalone_answer_encodes"] + view["prompt_answer_boundary_encodes"] + view["padded_batch_encodes"] == 462
    assert not view["row_dropping"] and view["target_calls"] == view["training"] == view["editor_calls"] == 0
    events = [json.loads(x) for x in read(ORIGINALS / "TRANSPORT_EVENTS.jsonl").splitlines()]
    counts = dict(collections.Counter(x["event"] for x in events))
    assert counts == {"COMPLETE_REUSED": 23, "PREFIX_COPIED": 2, "HEAD_BEGIN": 2, "REDIRECT": 2,
                      "HEAD_COMPLETE": 2, "SUFFIX_BEGIN": 2, "SUFFIX_COMPLETE": 2,
                      "CHILD_BEGIN": 3, "CHILD_STARTED": 3, "CHILD_END": 3}
    heads = {x["kind"]: x for x in events if x["event"] == "HEAD_COMPLETE"}
    suffix = {x["kind"]: x for x in events if x["event"] == "SUFFIX_BEGIN"}
    for kind in heads:
        assert heads[kind]["etag"] == suffix[kind]["if_match"]
        assert heads[kind]["etag"].startswith('"') and heads[kind]["etag"].endswith('"')
    costs = setup["costs"]
    assert costs["network_body_bytes"] == 6381688 and costs["retained_prefix_copy_bytes"] == 8388608
    assert costs["cache_objects_reused"] == 23 and costs["cache_bytes_reused"] == 39010997
    assert costs["logical_GET_started"] == costs["logical_GET_completed"] == costs["metadata_HEAD_started"] == costs["metadata_HEAD_completed"] == 2
    assert costs["target_calls"] == costs["editor_calls"] == costs["training_calls"] == 0

    old_root = HERE.parent / "tokenizer_admission/actual_qualification"
    old_raw = read(old_root / "SETUP_RESULT.private.json")
    old = json.loads(old_raw)
    assert digest(old_raw) == setup["prior_failed_setup_identity"]
    assert not old["completed"] and old["costs"] == setup["prior_failed_costs"]
    assert old["children"] == [] and old["costs"]["tokenizer_child_attempts"] == 0
    old_streams = api(obj(old_root / "READ_00.json"))
    old_summary = json.loads(old_streams["stdout"]["text"])
    fixture1 = obj(HERE / "actual_guard_qualification/ACTUAL_FAILURE.json")
    fixture2 = obj(HERE / "actual_guard_qualification_r2/ACTUAL_ACCEPTANCE.json")
    assert fixture1["controller_exit_code"] == 2 and fixture1["errors"] == 1
    assert fixture2["completed"] and fixture2["passed"] == 8 and fixture2["actual_fixture_invocations_total"] == 2
    cumulative = {
        "schema": "new32-tokenizer-preparation-cumulative-costs-v1",
        "scope": "recorded setup processes and two local finite fixtures; excludes controller/SSH/retention/research elapsed time and prior metadata discovery",
        "setup_attempts": 2, "setup_outcomes": ["failed", "succeeded"],
        "tokenizer_process_attempts": 1, "tokenizer_API_started": 462, "tokenizer_API_returned": 462,
        "fixture_attempts": 2, "fixture_outcomes": ["7pass_1error", "8pass"],
        "logical_GET_started": old["costs"]["logical_GET_started"] + costs["logical_GET_started"],
        "logical_GET_completed": old["costs"]["logical_GET_completed"] + costs["logical_GET_completed"],
        "metadata_HEAD_started": 2, "metadata_HEAD_completed": 2,
        "network_body_bytes": old["costs"]["network_body_bytes"] + costs["network_body_bytes"],
        "HTTP_redirects": old["costs"]["redirects"] + costs["redirects"],
        "parent_own_CPU_seconds_sum": old["parent_own_CPU_seconds"] + setup["parent_own_CPU_seconds"],
        "waited_child_CPU_seconds_sum": old["waited_child_CPU_seconds"] + setup["waited_child_CPU_seconds"],
        "fixture_CPU_seconds_sum": fixture1["CPU_seconds_through_fsync"] + fixture2["CPU_seconds_through_fsync"],
        "setup_wall_seconds_sum_through_fsync": old_summary["through_fsync_wall_seconds"] + controller_summary["through_fsync_wall_seconds"],
        "fixture_wall_seconds_sum_through_fsync": fixture1["wall_seconds_through_fsync"] + fixture2["wall_seconds_through_fsync"],
        "parent_hashed_bytes_sum": old["costs"]["hash_input_bytes"] + costs["hash_input_bytes"],
        "tokenizer_loaded_module_hash_bytes_separate": modules["hashed_bytes"],
        "parent_and_child_CPU_not_double_counted": True,
        "tokenizer_child_CPU_not_added_again_to_waited_child_CPU": True,
        "failed_read_RPC_count": 2, "successful_same_version_read_recovery_RPC_count": 2,
        "setup_replay_count": 0, "target_calls": 0, "editor_calls": 0, "training_calls": 0,
        "prior_failed_setup": digest(old_raw),
        "prior_fixture_result": digest(read(HERE / "guard_finite_qualification_v1/RESULT.json")),
        "successful_fixture_result": digest(read(HERE / "guard_finite_qualification_r2/RESULT.json")),
    }
    assert cumulative["network_body_bytes"] == setup["cumulative_network_body_bytes"] == 31039176
    assert cumulative["logical_GET_started"] == setup["cumulative_logical_GET_started"] == 17
    cumulative["recorded_preparation_CPU_seconds_sum"] = sum(cumulative[k] for k in (
        "parent_own_CPU_seconds_sum", "waited_child_CPU_seconds_sum", "fixture_CPU_seconds_sum"))
    acceptance = {
        "schema": "new32-tokenizer-full-original-retention-acceptance-v2", "completed": True,
        "job_id": JOB, "host": "desktop", "controller_exit_code": 0, "files": files,
        "file_count": 13, "total_file_bytes": sum(x["bytes"] for x in files.values()),
        "controller_streams": {k: digest(v) for k, v in controller.items()},
        "all_versions_equal_original_read_or_file_info": True, "all_original_bytes_retained": True,
        "actual_tokenizer_calls": token["calls"], "zero_target_editor_training_calls": True,
        "transport_events": counts, "source_spec_sha256": SPEC_SHA,
        "source_stage_acceptance": digest(read(HERE / "actual_stage/ACTUAL_STAGE_ACCEPTANCE.json")),
        "retention_source": digest(read(Path(__file__))),
        "no_tokenizer_or_model_execution_in_this_acceptance": True,
    }
    for path, raw in pending.items():
        save(path, raw)
    save(ROOT / "STATUS_TERMINAL.json", terminal_raw)
    for name, raw in controller.items():
        save(ROOT / ("CONTROLLER_" + name.upper() + ".bin"), raw)
    save(ROOT / "CUMULATIVE_PREPARATION_COSTS.json", encoded(cumulative))
    save(ROOT / "RETENTION_ACCEPTANCE.private.json", encoded(acceptance))
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)
    print(json.dumps({"completed": True, "job_id": JOB, "files": 13,
                      "total_file_bytes": acceptance["total_file_bytes"],
                      "admission": digest(read(ORIGINALS / "TOKENIZER_ADMISSION.json")),
                      "acceptance": digest(read(ROOT / "RETENTION_ACCEPTANCE.private.json")),
                      "costs": digest(read(ROOT / "CUMULATIVE_PREPARATION_COSTS.json")),
                      "new_tokenizer_or_target_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
