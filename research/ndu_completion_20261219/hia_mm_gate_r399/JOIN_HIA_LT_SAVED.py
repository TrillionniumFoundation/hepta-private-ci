"""Independent saved-artifact join; never imports or runs HIA/model code."""
import base64
import hashlib
import json
from pathlib import Path
import resource
import signal

resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
signal.alarm(15)
root = Path("/home/agent/ndu-r399-root-v7")
raw = (root / "NATIVE_CI_LT_ORIGINAL.packet.json").read_bytes()
assert len(raw) == 315128 and hashlib.sha256(raw).hexdigest() == "7ae468d8ad8f05fb5dab9530bc67a336cb5d53215ff97cd07051377636476c3b"
packet = json.loads(raw)
files = {}
for member in packet["files"]:
    assert member["path"] not in files
    data = member["content"].encode() if member["encoding"] == "utf-8" else base64.b64decode(member["content"], validate=True)
    assert len(data) == member["bytes"] and hashlib.sha256(data).hexdigest() == member["sha256"]
    files[member["path"]] = data
assert len(files) == 51 and sum(map(len, files.values())) == 281528
def get(name):
    return json.loads(files["attempt/" + name])
def digest(name):
    return hashlib.sha256(files["attempt/" + name]).hexdigest()
result, proof, build = get("RESULT.json"), get("PROOF_RESULT.json"), get("BUILD_RESULT.json")
assert result["status"] == "PASS" and result["failure"] is None and result["secondary_failures"] == []
assert result["run_id"] == "53254162237" and result["run_attempt"] == "1"
assert result["source_head"] == "758d9dbe16df7f6c0e2bb0d8fd2d119a340f0379"
assert result["cases_completed"] == result["native_runner_entries"] == result["native_children_started_confirmed"] == 12
assert result["model_calls"] == 0 and result["policy_activation"] is False
assert proof["ok"] is True and proof["complete"] is True and build["ok"] is True
assert digest("ndu_mm_gate.core.json") == "ef33119f890c0e8f8d28df09780fcb72eda4546bc945996854cf2039b9047e3c"
assert digest("WORKLOAD.json") == "77f48d05dfe5877f6d4a6bedfcc711ef5191ef851104605b199b120781d475ce"
assert proof["core_sha256"] == build["core_sha256"] == digest("ADMITTED.core.json")
assert proof["image_binding"]["object_sha256"] == build["object_sha256"] == digest("candidate.o")
elf = digest("candidate.so")
assert proof["image_binding"]["final_image_sha256"] == build["artifact_sha256"] == elf
before, after = get("SOURCE_BEFORE.json"), get("SOURCE_AFTER.json")
assert before["files"] == after["files"] and len(before["files"]) == 367
assert after["head"] == result["compiler_head"] == "5685e385c87f603c2c4459b4642c40b9243ffe36"
assert after["tracked_status"] == ""
source_pins = {row["path"]: row["sha256"] for row in before["files"]}
for name, sha in proof["checker"]["source_identity"].items():
    assert source_pins["hepta/" + name] == sha
obligations = [("caller_contract_nonvacuous", "sat"), ("machine_memory_access_bounds", "unsat"), ("sysv_stack_alignment_and_preservation", "unsat"), ("all_inputs_reach_a_terminal_model_outcome", "unsat"), ("core_to_final_image_return_abort_and_caller_bytes", "unsat")]
assert [(r["name"], r["result"]) for r in proof["obligations"]] == obligations
for row in proof["obligations"]:
    assert row["expected"] == row["result"] and row["reason_unknown"] is None
    assert digest("queries/" + row["query_file"]) == row["query_sha256"]
    assert get("queries/" + row["query_file"] + ".result.json") == row
workload, rows = get("WORKLOAD.json"), []
assert workload["warmup_iterations"] == 0 and workload["repetitions"] == 1 and len(workload["cases"]) == 12
for index, case in enumerate(workload["cases"]):
    intent, actual = get(f"CASE_{index:02d}_INTENT.json"), get(f"CASE_{index:02d}_RESULT.json")
    assert intent["case"] == case and intent["image_sha256"] == elf
    assert intent["timeout_ms"] == 2000 and intent["memory_bytes"] == 512 << 20
    assert intent["warmup"] == 0 and intent["repetitions"] == 1
    assert actual["started"] is True and actual["termination_confirmed"] is True
    a = case["arguments"]
    assert len(a) == 5 and all(type(x) is int and 0 <= x < 1 << 64 for x in a)
    left, right = 15*a[0]+2*a[1], 15*a[2]+2*a[3]+a[4]
    trapped = max(left, right) >= 1 << 64
    assert actual["status"] == case["expected"]["status"] == ("trapped" if trapped else "returned")
    if trapped:
        assert actual["returncode"] == -6 and actual["report"] is None
    else:
        report = actual["report"]
        assert actual["returncode"] == 0 and report["complete"] is True and report["measured_calls"] == 1
        assert report["observations"][0]["values"] == case["expected"]["values"] == [left > right]
        assert report["observations"][0]["mismatch"] is False
        assert report["artifact_sha256"] == elf and report["loaded_before"] == report["loaded_after"]
        assert report["loaded_before"]["exact_live_executable_pages_observed"] is True
        assert report["loaded_before"]["exact_sealed_file_bytes_observed"] is True
    rows.append({"index":index, "status":actual["status"], "returncode":actual["returncode"], "integer_surplus":str(left-right)})
old = json.loads((root / "NATIVE_CI_ORIGINAL.packet.json").read_bytes())
old_files = {m["path"]:m for m in old["files"]}
old_proof = json.loads(old_files["attempt/PARTIAL_PROOF.original.json"]["content"])
assert proof["limits"] == old_proof["limits"] and proof["solver"] == old_proof["solver"]
assert before["files"] == json.loads(old_files["attempt/SOURCE_BEFORE.json"]["content"])["files"]
assert proof["checker"]["source_identity"] == old_proof["checker"]["source_identity"]
assert [r["query_sha256"] for r in proof["obligations"][:4]] == [r["query_sha256"] for r in old_proof["obligations"][:4]]
out = {"schema":"hepta.hia-mm.lt-saved-independent-join.v1","status":"PASS","original_run":53254162237,"complete_members":51,"bytes":281528,"proof_obligations":obligations,"proof_elapsed_seconds":proof["elapsed_seconds"],"fifth_obligation_seconds":proof["obligations"][4]["elapsed_seconds"],"source_files":367,"same_compiler_solver_limits_as_first_attempt":True,"cases":rows,"new_native_calls":0,"new_solver_calls":0,"model_calls":0,"policy_activation":False,"raw_native_streams_returned":False}
data = (json.dumps(out,ensure_ascii=False,separators=(",",":"))+"\n").encode()
with (root / "HIA_LT_SAVED_JOIN_RESULT.json").open("xb") as stream:
    stream.write(data)
print(json.dumps({"status":"PASS","result_bytes":len(data),"result_sha256":hashlib.sha256(data).hexdigest(),"cases":len(rows),"native_calls_in_this_reader":0,"solver_calls_in_this_reader":0}))
