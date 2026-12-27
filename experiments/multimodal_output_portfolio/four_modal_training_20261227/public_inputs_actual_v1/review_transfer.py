"""Verify saved public-input transport originals, without remote or model calls."""
from pathlib import Path
import base64
import hashlib
import json

ROOT = Path(__file__).resolve().parent
META = ROOT.parent / "repo_audit_modal4_development_inputs_v1"
checks = []


def check(name, condition):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


def raw(name):
    return json.loads((ROOT / name).read_text())


def tool(name):
    result = raw(name)
    check(name + ":tool_success", not result.get("isError", False))
    return json.loads(next(x["text"] for x in result["content"] if x["type"] == "text"))


def saved(kind, index):
    first = f"DEST_{kind}_{index}.tool.json"
    if not raw(first).get("isError", False):
        return tool(first), first
    check(first + ":retained_transport_refusal", "Session open refused by peer" in json.dumps(raw(first)))
    retry = f"DEST_{kind}_{index}.retry1.tool.json"
    return tool(retry), retry


plan_bytes = (META / "metadata/PUBLIC_TRANSFER_PLAN.proposed.json").read_bytes()
check("frozen_plan", len(plan_bytes) == 12431 and hashlib.sha256(plan_bytes).hexdigest() == "03e32e0d80075084b62344aefb32124eb5430974fba23503a100eaebd2486c43")
plan = json.loads(plan_bytes)
check("fixed_scope", len(plan["files"]) == 16 and plan["bytes_total"] == 144846 and plan["private_target_entries"] == 0)
request = raw("MKDIR_REQUEST.actual.json")
start = tool("MKDIR_START.tool.json")
status = tool("MKDIR_STATUS.tool.json")
streams = tool("MKDIR_READ.tool.json")
job = start["job"]
check("mkdir_job", job["id"] == "1a2b6a03dc7-d253-3bf27" and job["idempotency_key"] == request["idempotency_key"] and job["request_digest"] == "ba3e1e7db8ff0b6becf31bb1312189c7ac81e33a73d78e3fdebd2f7659f2a22f")
check("mkdir_request", all(job[k] == request[k] for k in ("host", "executable", "args", "cwd")) and job["env_keys"] == sorted(request["env"]))
check("mkdir_terminal", status["state"] == "succeeded" and status["exit_code"] == 0 and status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"])
for channel, n in (("stdout", 149), ("stderr", 0)):
    s = streams[channel]
    b = bytes.fromhex(s["bytes_hex"])
    check("mkdir_stream:" + channel, s["offset"] == 0 and s["next_offset"] == s["size"] == n == len(b) and s["eof"] and b.decode() == s["text"] and status["log_bytes"][channel]["seen"] == status["log_bytes"][channel]["stored"] == n and status["log_synced"][channel] and not status["log_truncated"][channel])

records = []
for i, f in enumerate(plan["files"]):
    expected = f["source_file"]
    dest = f["destination_file"]
    check(f"{i}:fixed_hosts_and_identity", f["source_host"] == "desktop" and f["destination_host"] == "rog" and expected["bytes"] == dest["bytes"] and expected["sha256"] == dest["sha256"])
    si = tool(f"SOURCE_INFO_{i}.tool.json")
    sr = tool(f"SOURCE_READ_{i}.tool.json")
    wr = tool(f"DEST_WRITE_{i}.tool.json")
    di, din = saved("INFO", i)
    dr, drn = saved("READ", i)
    check(f"{i}:source_full_identity", si["size"] == expected["bytes"] and si["sha256"] == expected["sha256"])
    check(f"{i}:create_only_write_identity", wr["written"] == wr["size"] == dest["bytes"] and wr["sha256"] == dest["sha256"])
    check(f"{i}:independent_destination_identity", di["size"] == dest["bytes"] and di["sha256"] == dest["sha256"] and di["version"] == wr["version"])
    data = []
    for label, read, info, spec in (("source", sr, si, expected), ("destination", dr, di, dest)):
        b = base64.b64decode(read["data_base64"], validate=True)
        check(f"{i}:{label}:version_path_eof", read["version"] == info["version"] and read["path"] == spec["path"] and read["offset"] == 0 and read["next_offset"] == read["size"] == spec["bytes"] and read["eof"])
        check(f"{i}:{label}:actual_bytes", len(b) == spec["bytes"] and hashlib.sha256(b).hexdigest() == read["chunk_sha256"] == spec["sha256"])
        data.append(b)
    check(f"{i}:source_equals_destination", data[0] == data[1])
    records.append({"index": i, **f, "source_version": si["version"], "destination_version": di["version"], "destination_info_original": din, "destination_read_original": drn, "actual_bytes_equal": True})

check("aggregate_bytes", sum(f["destination_file"]["bytes"] for f in records) == 144846)
check("aggregate_roles", sum(f["role"] == "observed" for f in records) == 8 and sum(f["role"] == "embedding" for f in records) == 8)
result = {
    "schema": "ndu.mm4.public-input-actual-root-review.v1",
    "passed": True,
    "checks": len(checks),
    "files": records,
    "total_bytes": 144846,
    "mkdir_job": job["id"],
    "mkdir_request_digest": job["request_digest"],
    "source_plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
    "cohort_identity": "a07b3ea3581e26e0503e442ccf60e1eee4585a9727e1949e12402107c006894a",
    "fixed_original_ordinals": [2, 3],
    "development_episodes": ["P18_08", "P31_06"],
    "retained_initial_read_transport_errors": 7,
    "bounded_read_retry_concurrency": 2,
    "private_descriptor_reads": 0,
    "private_target_payload_reads": 0,
    "encoder_calls": 0,
    "model_calls": 0,
    "science_START": 0,
    "packet_identities_pending_original_admit_packet": True,
    "candidate_training_or_generalization_claimed": False,
}
(ROOT / "CHECKS.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n")
(ROOT / "ROOT_ACTUAL_REVIEW.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"passed": True, "checks": len(checks), "files": len(records), "bytes": 144846, "private_target_reads": 0}))
