#!/usr/bin/env python3
"""Independently audit the saved F32 MCP qualification; execute no native code."""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import struct
import time
import zipfile

ARCHIVE_SHA = "afa2e3c5a22c8c54162850a113ad1fe9d0815f2257a457cec710678b4a7d5f48"
RESULT_SHA = "ea673a3cf8ee985f167aa4b9de2baebae3a2647ed20a19b08b510a126011b80d"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(data):
    return {"bytes": len(data), "sha256": sha(data)}


def audit(archive, database):
    start = time.perf_counter()
    cpu = time.process_time()
    archive_bytes = archive.read_bytes()
    assert sha(archive_bytes) == ARCHIVE_SHA
    database_before = database.read_bytes()
    z = zipfile.ZipFile(archive)
    manifest = json.loads(z.read("ORIGINAL_FILE_MANIFEST.json"))
    members = {x["member"]: x for x in manifest["files"]}
    assert len(members) == len(manifest["files"])
    for name, entry in members.items():
        assert pin(z.read(name)) == {k: entry[k] for k in ("bytes", "sha256")}
    result_bytes = z.read("f32_q1/RESULT.private.json")
    assert sha(result_bytes) == RESULT_SHA
    result = json.loads(result_bytes)
    assert database_before == z.read("f32_q1/services/patch/state.sqlite3")
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    # The database is a forensic copy. It is never treated as a live lease authority.
    owned = [dict(x) for x in db.execute("SELECT * FROM hia_owned_lease_calls_v1")]
    assert len(owned) == 2 and all(x["state"] == "complete" for x in owned)
    assert db.execute("SELECT count(*) FROM leases WHERE active != 0").fetchone()[0] == 0
    leases = [dict(x) for x in db.execute("SELECT * FROM hia_owned_leases_v1")]
    assert len(leases) == 3 and all(x["state"] == "released" for x in leases)
    assert {x["request_id"] for x in leases} == {"acquire/affine", "acquire/patch", "acquire/quality"}
    assert all(json.loads(x["release_result"])["released"] is True for x in leases)
    owners = list(db.execute("SELECT owner,state FROM hia_owned_lease_owners_v1"))
    assert len(owners) == 1 and owners[0]["state"] == "closed"

    # Join every request and response independently for each controller incarnation.
    exchanges = []
    stream_records = {}
    binary_pages = {}
    for controller in (1, 2):
        entries = [json.loads(x) for x in z.read(f"f32_q1/controller{controller}.jsonl").splitlines()]
        requests = {}
        for entry in entries:
            value = entry["value"]
            if entry["direction"] == "request":
                if value.get("id") is not None:
                    assert value["id"] not in requests
                    requests[value["id"]] = value
                continue
            request = requests[value["id"]]
            if request["method"] != "tools/call":
                continue
            tool = request["params"]["name"]
            arguments = request["params"]["arguments"]
            response = value["result"]
            assert len(response["content"]) == 1
            content = response["content"][0]["text"]
            data = content if response["isError"] else json.loads(content)
            exchanges.append((controller, tool, arguments, data, response["isError"]))
            if response["isError"]:
                continue
            if tool == "binary_read":
                payload = base64.b64decode(data["data_base64"], validate=True)
                assert len(payload) == data["next_offset"] - data["offset"]
                assert sha(payload) == data["chunk_sha256"]
                assert arguments["path"] == data["path"]
                assert arguments["offset"] == data["offset"]
                if "expected_version" in arguments:
                    assert arguments["expected_version"] == data["version"]
                key = (data["path"], data["offset"])
                assert key not in binary_pages
                binary_pages[key] = (data, payload)
            if tool == "weight_read":
                for stream in ("stdout", "stderr"):
                    chunk = data[stream]
                    payload = bytes.fromhex(chunk["bytes_hex"])
                    assert len(payload) == chunk["next_offset"] - chunk["offset"]
                    assert payload.decode("utf-8") == chunk["text"]
                    if payload:
                        assert stream == "stdout"
                        assert chunk["offset"] == 0 and chunk["eof"] is True
                        assert chunk["size"] == len(payload)
                        decoded = json.loads(payload)
                        if data["job_id"] in stream_records:
                            assert stream_records[data["job_id"]] == decoded
                        stream_records[data["job_id"]] = decoded

    opens = [x for x in exchanges if x[1] == "weight_open"]
    assert len(opens) == 2 and opens[0][2:] == opens[1][2:]
    assert opens[0][3]["job_id"] == result["worker_terminal"]["job_id"]
    calls = [x for x in exchanges if x[1] == "weight_call"]
    assert len(calls) == 5
    errors = [x for x in calls if x[4]]
    assert len(errors) == 1
    assert errors[0][3] == "weight request identity is already bound to different content"
    stage_calls = [x for x in calls if not x[4] and x[2]["request_id"] == "f32-stage"]
    inverse_calls = [x for x in calls if not x[4] and x[2]["request_id"] == "f32-inverse"]
    assert len(stage_calls) == len(inverse_calls) == 2
    for pair in (stage_calls, inverse_calls):
        assert pair[0][2:] == pair[1][2:]
    assert stage_calls[0][0] == 1 and stage_calls[1][0] == 2
    bad = errors[0][2]
    assert bad["session_id"] == stage_calls[0][2]["session_id"]
    assert bad["request_id"] == stage_calls[0][2]["request_id"]
    assert bad["params"] != stage_calls[0][2]["params"]

    source = z.read("f32_q1/source.private.safetensors")
    assert pin(source) == result["checkpoint"]
    header_len = 8 + struct.unpack_from("<Q", source)[0]
    assert header_len == 472 and pin(source[:header_len]) == result["header"]
    header = json.loads(source[8:header_len])
    tensor_entries = [v for k, v in header.items() if k != "__metadata__"]
    assert len(tensor_entries) == 6 and all(x["dtype"] == "F32" for x in tensor_entries)
    payload = source[header_len:]
    assert pin(payload) == result["payload"] and len(payload) == 9516
    assert all(math.isfinite(x) for x in struct.unpack("<2379f", payload))
    operations = []
    verified_artifacts = set()
    verified_pages = 0

    def artifact(ref, expected_kind):
        row = db.execute("SELECT id,sha256,uri,kind,metadata FROM artifacts WHERE id=?", (ref["id"],)).fetchone()
        assert row is not None
        assert all(row[k] == ref[k] for k in ("id", "sha256", "uri"))
        assert row["kind"] == expected_kind
        name = "f32_q1/services/patch/artifacts/" + row["sha256"]
        content = z.read(name)
        assert sha(content) == row["sha256"]
        verified_artifacts.add(ref["id"])
        return name, content, json.loads(row["metadata"])

    def read_pages(saved, content, member):
        nonlocal verified_pages
        assert pin(content) == {k: saved[k] for k in ("bytes", "sha256")}
        identity = ":".join(map(str, members[member]["source_identity"]))
        offset = 0
        for page in saved["pages"]:
            assert page["offset"] == offset
            data, chunk = binary_pages[(saved["path"], offset)]
            assert {k: v for k, v in data.items() if k != "data_base64"} == page
            assert page["version"] == identity
            assert page["size"] == len(content)
            assert chunk == content[offset:page["next_offset"]]
            offset = page["next_offset"]
            assert page["eof"] is (offset == len(content))
            verified_pages += 1
        assert offset == len(content)

    previous = payload
    for label, recorded, call_group in zip(("stage", "inverse"), result["results"], (stage_calls, inverse_calls)):
        assert recorded["label"] == label
        patch = z.read(f"f32_q1/{label}.private.patch")
        words = struct.unpack("<9I", patch)
        assert words[:3] == (0x31323350, 2, 2379)
        independent = bytearray(previous)
        touched = []
        for index, old, new in (words[3:6], words[6:9]):
            assert struct.unpack_from("<I", independent, 4 * index)[0] == old
            struct.pack_into("<I", independent, 4 * index, new)
            touched.append(index)
        independent = bytes(independent)
        assert touched == [64, 65]
        assert all(math.isfinite(x) for x in struct.unpack("<2379f", independent))
        changed = [i for i in range(2379) if previous[4*i:4*i+4] != independent[4*i:4*i+4]]
        assert changed == recorded["changed_words"] == [64, 65]
        whole = z.read(f"f32_q1/{label}.private.safetensors")
        assert whole == source[:header_len] + independent
        assert pin(whole) == recorded["whole_adapter"]
        assert call_group[0][3] == recorded["client_job"]
        stream = stream_records[recorded["client_job"]["job_id"]]
        assert stream == recorded["native_reply"] and stream["ok"] is True
        api_result = stream["result"]
        sql_rows = [row for row in owned if json.loads(row["result"])["buffers"] == api_result["buffers"]]
        assert len(sql_rows) == 1
        row = sql_rows[0]
        sql_request = json.loads(row["request"])
        sql_result = json.loads(row["result"])
        assert all(api_result[k] == v for k, v in sql_result.items())
        assert sql_result["status"] == "returned" and sql_result["termination_confirmed"] is True
        assert sql_result["values"] == [0]
        assert sql_request["function"] == "patch_f32" and sql_request["acquire_request_id"] == "acquire/patch"
        args = [bytes.fromhex(x["bytes_hex"]) for x in sql_request["arguments"]]
        assert args == [patch, previous]
        assert call_group[0][2]["params"]["arguments"] == sql_request["arguments"]
        _, image, _ = artifact(sql_result["artifact"], "native")
        assert sha(image) == "bb9d73732aeace7d4f32a3810a81fd4bcb88e6ff25518cfd2a10e45ac455d8eb"
        for buf, expected, read_field in zip(sql_result["buffers"], (patch, independent), ("readbuf_read", "payload_read")):
            assert buf["argument"] in (0, 1)
            name, content, meta = artifact(buf["artifact"], "invocation-buffer")
            assert content == expected and pin(content) == {"bytes": buf["byte_length"], "sha256": buf["sha256"]}
            assert meta["argument"] == buf["argument"]
            assert meta["lease"] == sql_request["lease"]["id"]
            assert meta["artifact"] == sql_request["lease"]["artifact"] == sql_result["artifact"]
            assert meta["generation"] == sql_request["lease"]["generation"] == sql_result["generation"]
            assert sql_request["lease"]["slot"] == "formal-route/f32-patch"
            assert meta["function"] == "patch_f32" and meta["termination_confirmed"] is True
            assert recorded[read_field]["artifact"] == buf["artifact"]
            read_pages(recorded[read_field], content, name)
        operations.append({"label": label, "changed_word_indices": changed, "other_f32_words_unchanged": 2377, "payload": pin(independent), "whole_checkpoint": pin(whole)})
        previous = independent
    assert previous == payload
    assert z.read("f32_q1/inverse.private.safetensors") == source
    close = [x for x in exchanges if x[1] == "weight_close"]
    status = [x for x in exchanges if x[1] == "weight_status"]
    assert len(close) == len(status) == 1
    assert close[0][3] == result["close"] and status[0][3] == result["worker_terminal"]
    assert all(close[0][3][k] is True for k in ("closed", "closed_to_new_calls", "cleanup_confirmed", "worker_termination_confirmed"))
    terminal = status[0][3]
    assert terminal["exit_code"] == 0 and terminal["state"] == "succeeded"
    assert all(terminal[k] is True for k in ("terminal_publication_confirmed", "output_complete", "output_durable"))
    assert terminal["cancelled"] is False and terminal["timed_out"] is False
    db.close()
    assert database.read_bytes() == database_before
    assert archive.read_bytes() == archive_bytes
    return {
        "schema": "hepta.wsp.f32-mcp-independent-readonly-audit.v1", "passed": True,
        "archive": pin(archive_bytes), "source_result": pin(result_bytes),
        "runtime_commit_qualified": "42f0acd040eaf28a955191a08ad109d1625fe28c",
        "manifest_original_files_verified": len(members), "database": pin(database_before),
        "recorded_owned_native_calls": 2, "recorded_released_leases": 3, "recorded_active_leases": 0,
        "recorded_owner_closed": True, "artifact_rows_verified": len(verified_artifacts),
        "binary_pages_verified": verified_pages, "recorded_mcp_weight_call_requests": 5,
        "controller_restart_reused_same_worker_and_stage_job": True,
        "both_same_content_retries_returned_identical_job": True,
        "changed_content_same_identity_rejected": True, "operations": operations,
        "whole_9988_byte_checkpoint_restored": True, "header_472_bytes_unchanged": True,
        "native_calls_during_audit": 0, "model_calls_during_audit": 0,
        "new_quality_observations": 0, "new_production_or_live_state_claim": False,
        "archive_and_forensic_database_unchanged": True,
        "scope": "Independent cross-check of archived bytes, SQLite rows and original MCP logs; the database copy is not a live lease authority. This is not a quality-improvement experiment or qualification of a later source commit.",
        "wall_seconds": time.perf_counter()-start, "cpu_seconds": time.process_time()-cpu,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("database_copy", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.archive, args.database_copy)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("passed", "recorded_owned_native_calls", "artifact_rows_verified", "binary_pages_verified", "whole_9988_byte_checkpoint_restored", "wall_seconds", "cpu_seconds")}))
