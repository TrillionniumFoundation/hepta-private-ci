"""Independent root join of already saved resource observations; no remote call."""
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/scratch/282018167c22/r386_resource_root_v1")
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
raw = (ROOT / "RESOURCE_DISCOVERY.original.json").read_bytes()
assert pin(raw) == {"bytes": 618951, "sha256": "cc3775e1fa4c2989df164c0c11407f6b5e42513d1be6ada62211baf0f283a8c7"}
packet = json.loads(raw)
assert len(packet["files"]) == 61
by = {}
for f in packet["files"]:
    assert f["filename"] not in by
    b = f["content"].encode()
    assert pin(b) == {"bytes": f["bytes"], "sha256": f["sha256"]}
    by[f["filename"]] = b
def doc(path):
    return json.loads(by[path])
def payload(w):
    if set(w) == {"request", "tool_response"}:
        w = w["tool_response"]
    assert w.get("isError") is not True
    rows = [x["text"] for x in w["content"] if x["type"] == "text"]
    assert len(rows) == 1
    return json.loads(rows[0])
roots = {
    "space": "ndu_r386_v8_space_observation_v1/",
    "scope": "ndu_r386_v8_space_attribution_v1/",
    "compute": "ndu_r386_compute_discovery_v1/",
    "migration": "ndu_r386_migration_resources_v1/",
}
plan = [
    ("space", "DISPATCH.json", "status.000.json", "read.000.json", "1a2d0e8b56c-5600-4ad", 0),
    ("scope", "DISPATCH.json", "status.000.json", "read.000.json", "1a2d0eb4648-5600-4c8", 0),
    ("compute", "HELP_DISPATCH.json", "HELP_STATUS.000.json", "HELP_READ.000.json", "1a2d0f0c5d8-5600-51a", 0),
    ("compute", "EVALUATE_HELP_DISPATCH.json", None, "EVALUATE_HELP_READ.000.json", "1a2d0f4195b-5600-55e", 0),
    ("compute", "CPU_AVAILABILITY_DISPATCH.json", None, "CPU_AVAILABILITY_READ.000.json", "1a2d0f95e72-5600-5a7", 0),
    ("migration", "ai395.PREFLIGHT_DISPATCH.json", None, "ai395.PREFLIGHT_READ.000.json", "1a2d0f89e5d-5600-591", 0),
    ("migration", "ai395.TOOL_VERSIONS_DISPATCH.json", None, "ai395.TOOL_VERSIONS_READ.000.json", "1a2d0fb555a-5600-5c5", 1),
    ("migration", "ai395.TOOL_VERSIONS_V2_ACTUAL.json", None, None, "1a2d0fea956-5600-601", 0),
    ("migration", "rog.AI395_SSH_ACTUAL.json", None, None, "1a2d0ff197f-5600-603", 0),
]
jobs, bodies = [], {}
for category, dispatch, status_name, read_name, jid, expected in plan:
    prefix = roots[category]
    d = doc(prefix + dispatch)
    start = payload(d["start_raw"])
    s = payload(d["status_raw"] if status_name is None else doc(prefix + status_name))
    streams = payload(d["read_raw"] if read_name is None else doc(prefix + read_name))
    j, req = start["job"], d["request"]
    assert j["id"] == s["job_id"] == streams["job_id"] == jid
    assert not start["reused"] and j["launch_state"] == "launched"
    assert all(j[k] == req[k] for k in ("host", "executable", "args", "cwd", "idempotency_key"))
    assert s["exit_code"] == expected
    assert s["state"] == ("succeeded" if expected == 0 else "failed")
    assert s["output_complete"] and s["output_durable"] and s["terminal_publication_confirmed"]
    assert not s["cancelled"] and not s["timed_out"]
    pins, bs = {}, {}
    for name in ("stdout", "stderr"):
        v = streams[name]
        b = bytes.fromhex(v["bytes_hex"])
        assert v["offset"] == 0 and v["eof"]
        assert len(b) == v["size"] == v["next_offset"]
        assert b.decode() == v["text"]
        assert len(b) == s["log_bytes"][name]["stored"] == s["log_bytes"][name]["seen"]
        assert s["log_synced"][name] and not s["log_truncated"][name]
        assert s["log_errors"][name] is None
        pins[name], bs[name] = pin(b), b
    jobs.append({"job_id": jid, "request_digest": j["request_digest"], "host": req["host"],
                 "key": req["idempotency_key"], "exit_code": expected, "streams": pins,
                 "full_dual_EOF": True, "terminal_publication_confirmed": True})
    bodies[jid] = bs
peer = doc(roots["migration"] + "DISCOVERY_VERIFICATION.json")
assert peer["passed"] and peer["check_count"] == 285 and all(c["passed"] for c in peer["checks"])
assert jobs == peer["jobs"]
capacity = json.loads(bodies["1a2d0f89e5d-5600-591"]["stdout"])
route = json.loads(bodies["1a2d0ff197f-5600-603"]["stdout"])
assert capacity["complete"] and all(capacity["sample_gates"].values())
assert capacity["hostname"] == route["hostname"] == "ai395"
assert capacity["euid"] == route["uid"] == 1000
assert capacity["login_home"] == route["home"] == "/home/qq"
assert capacity["locations"][0]["lstat"]["st_ino"] == route["home_inode"]
assert capacity["locations"][2]["exists"] is False
v1 = json.loads(bodies["1a2d0fb555a-5600-5c5"]["stdout"])
v2 = json.loads(bodies["1a2d0fea956-5600-601"]["stdout"])
assert not v1["complete"] and v1["commands"][0]["returncode"] == 127
assert b"failed to map segment from shared object" in bytes.fromhex(v1["commands"][0]["stderr_hex"])
assert v2["complete"] and all(c["returncode"] == 0 and c["identity_stable"] for c in v2["commands"])
assert b"release: 1.96.0\n" in bytes.fromhex(v2["commands"][0]["stdout_hex"])
cloud = json.loads(bodies["1a2d0f95e72-5600-5a7"]["stdout"])["result"]
assert not cloud["automatic_account_rotation"] and not cloud["quota_is_allocation_guarantee"]
assert len(cloud["candidates"]) == 6
for c in cloud["candidates"]:
    if c["provider"] == "colab":
        assert c["ready"] and c["authenticated"] and c["active_runtime_count"] == 0
        assert c["capacity_observation"]["status"] == "consistent"
    else:
        assert c["provider"] == "kaggle" and not c["ready"]
        assert c["failure_diagnostic"]["http_status"] == 401
        assert c["failure_diagnostic"]["remote_effect_unknown"] is True
result = {"schema": "r386-root-saved-resource-discovery-join-v1", "passed": True,
          "original_packet": pin(raw), "members_full_byte_joined": len(by),
          "jobs_full_dual_EOF_joined": len(jobs), "peer_285_checks_retained": True,
          "ai395_sample_gates": capacity["sample_gates"], "actual_failures_retained": 1,
          "provider_submissions": 0, "native_builds": 0, "source_writes_on_hosts": 0,
          "original_unknown_U8_status": "UNRESOLVED", "migration_execution": "NOT_IN_THIS_PACKET",
          "limitations": ["Capacity is sampled, not reserved.", "Current private cloud profiles do not admit the frozen Rust chain.",
                         "No claim that all source lines in the compute base module were read.",
                         "Original remote timestamps are preserved as evidence only."]}
encoded = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
with (ROOT / "ROOT_JOIN.json").open("xb") as f:
    f.write(encoded)
print(json.dumps({"passed": True, "result": result, "pin": pin(encoded)}, sort_keys=True))
