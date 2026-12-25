"""Original-source/receipt verification only. No adapter import or provider call."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def read_pin(path, expected):
    raw = path.read_bytes()
    assert sha(raw) == expected, (str(path), sha(raw))
    return raw


def unique(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            assert k not in out
            out[k] = v
        return out
    def reject(value):
        raise ValueError(value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def tool(name):
    value = unique((HERE / name).read_bytes())
    if "value" in value:
        assert value["status"] == "fulfilled"
        value = value["value"]
    assert not value.get("isError", False)
    return value.get("structuredContent") or unique(next(
        x["text"] for x in value["content"] if x["type"] == "text"))


pins = {
    "ACTUAL_PHASE_AFTER_COLLECT.jsonl": "45330a2a0defaed054273068257208e7c4a1974bf99019b0a911a9426baddfe2",
    "ACTUAL_IOPUB.jsonl": "3bc1fb556fef673bfe4f5b80bb83369541c60437f61de39c3e62516028fc336c",
    "EXECUTE_STDOUT.json": "223966e32e0f593e6e6b3a7a19c328240aec7786a14ea1423c62e6a64ef86f98",
    "COLLECT_STDOUT.json": "62400254fa4be1c6003c96c16b362e903cfa1db5ccf295ac9c0adf8ef19f1317",
    "registered_sources/hepta_colab.py": "0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417",
    "registered_sources/stage_phase_receipts.py": "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4",
    "registered_sources/remote_runner.py": "33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778",
    "registered_sources/manage_colab.py": "ab43f4dd2beebaeb42a158558864f3645ada987405d1f269a4233e34ecb0b6c3",
}
raws = {name: read_pin(HERE / name, digest) for name, digest in pins.items()}
source = read_pin(BASE / "cloud_preparation_v1/cloud_source.py",
                  "b364a5a926804007c5910242dd19396099bff707ba4979b9a6ba091bacded708")
private_source = read_pin(BASE / "resource_discovery_v1/colab_private_protocol.py",
                          "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae")
job = unique(raws["EXECUTE_STDOUT.json"])["result"]
binding_job = job["private_input_execution"]
raw = raws["ACTUAL_PHASE_AFTER_COLLECT.jsonl"]
assert len(raw) <= 262144 and raw.endswith(b"\n")
rows = [unique(line) for line in raw.splitlines()]
assert len(rows) == 36
binding = rows[0]["binding"]
assert binding["identity"] == {k: binding_job[k] for k in
    ("job_id", "endpoint", "kernel_id", "session_id")}
assert binding["identity"]["job_id"] == "93252a66-a313-4af7-8fce-4ab62d055953"
assert binding["code_sha256"] == sha(source) == binding_job["code_sha256"]
assert binding["profile_sha256"] == job["receipts"]["bind"]["profile_hash"]
assert binding["private_contract_sha256"] == sha(canonical(binding_job["private_inputs"]))
assert binding["private_protocol_sha256"] == sha(private_source)
assert binding["runner_sha256"] == pins["registered_sources/remote_runner.py"]
capture = binding["capture_policy"]
assert capture == {
    "schema": "hepta-colab-stage-receipts-v1",
    "adapter_source_sha256": pins["registered_sources/hepta_colab.py"],
    "sink_source_sha256": pins["registered_sources/stage_phase_receipts.py"],
}
request = {"profile_hash": binding["profile_sha256"], "code": source.decode(),
           "artifacts": sorted(job["intent"]["artifacts"]),
           "wall_seconds": job["intent"]["timeout"],
           "runner_sha256": binding["runner_sha256"], "adapter_schema": 2,
           "private_inputs": binding_job["private_inputs"], "phase_capture": capture}
assert sha(canonical(request)) == binding["payload_sha256"] == binding_job["payload_sha256"]
previous, entered, finished = "0" * 64, {}, set()
for sequence, (line, row) in enumerate(zip(raw.splitlines(), rows), 1):
    assert row["schema"] == "hepta-colab-stage-receipts-v1" and row["binding"] == binding
    assert row["sequence"] == sequence and type(row["sequence"]) is int
    assert row["previous_sha256"] == previous
    assert all(type(row[k]) is int and row[k] >= 0 for k in
               ("observed_wall_ns", "observed_monotonic_ns"))
    unsigned = {k: v for k, v in row.items() if k != "record_sha256"}
    assert sha(canonical(unsigned)) == row["record_sha256"] and canonical(row) == line
    phase, transition = row["phase"], row["transition"]
    if transition == "ENTER":
        assert row["enter_sha256"] is None and not row["details"]
        entered[row["record_sha256"]] = phase
    elif transition in ("RETURN", "RAISE"):
        assert entered[row["enter_sha256"]] == phase and row["enter_sha256"] not in finished
        finished.add(row["enter_sha256"])
        if transition == "RETURN":
            assert not row["details"]
    else:
        assert transition == "OBSERVED" and row["enter_sha256"] is None
    previous = row["record_sha256"]
assert set(entered) == finished and len(entered) == 17
events = [(r["phase"], r["transition"]) for r in rows]
assert events.count(("local_dispatch_claimed", "OBSERVED")) == 1
assert next(r for r in rows if r["phase"] == "local_dispatch_claimed")["details"] == {"submit_attempts": 1}
for pair in [("prepare_execute", "RETURN"), ("local_archive_verify", "RETURN"),
             ("archive_put", "ENTER"), ("archive_put", "RAISE"),
             ("archive_upload", "RAISE"), ("refresh_error_observed", "OBSERVED")]:
    assert events.count(pair) == 1
assert events.index(("local_archive_verify", "RETURN")) < events.index(("archive_put", "ENTER"))
assert events.index(("archive_put", "RAISE")) < events.index(("archive_upload", "RAISE")) < events.index(("refresh_error_observed", "OBSERVED"))
for row in rows:
    if row["phase"] in ("archive_put", "archive_upload") and row["transition"] == "RAISE":
        assert row["details"] == {"error": {"module": "requests.exceptions", "class": "ConnectionError"}}
assert not any(r["phase"] in ("archive_readback_verify", "science_wrapper_execute",
                              "child_process_created_observed", "terminal_receipt_verified") for r in rows)
iopub = [unique(line) for line in raws["ACTUAL_IOPUB.jsonl"].splitlines()]
assert len(iopub) == 1
assert unique(iopub[0]["text"]) == {"job_id": binding_job["job_id"],
    "private_inputs_claimed": True, "scientific_child_started": False}
controller = tool("EXECUTE_STATUS_FIRST_TOOL.json")
assert controller["job_id"] == "1a29804b660-d253-3157"
assert controller["exit_code"] == 0 and controller["output_complete"] and controller["output_durable"]
assert controller["terminal_publication_confirmed"] and not controller["automatic_retry"]
tree = ast.parse(raws["registered_sources/hepta_colab.py"])
engine = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Engine")
run = next(n for n in engine.body if isinstance(n, ast.FunctionDef) and n.name == "run")
gates = [n for n in ast.walk(run) if isinstance(n, ast.Try) and len(n.body) == 2
         and isinstance(n.body[0], ast.If) and isinstance(n.body[1], ast.Expr)
         and ast.get_source_segment(raws["registered_sources/hepta_colab.py"].decode(), n.body[1]) ==
         "phases.call('science_wrapper_execute', lambda: provider.execute(job, wrapper, record))"]
assert len(gates) == 1
assert ast.get_source_segment(raws["registered_sources/hepta_colab.py"].decode(), gates[0].body[0].body[0]) == \
       "self._stage_private(job, payload, private_source, provider, record, phases)"
assert len(gates[0].handlers) == 1 and ast.unparse(gates[0].handlers[0].type) == "BaseException"
collect = unique(raws["COLLECT_STDOUT.json"])
assert collect["error"]["code"] == "REMOTE_COMPLETION_UNCONFIRMED"
assert collect["error"]["details"]["job"]["state"] == "RECONCILIATION_REQUIRED"
result = {
    "schema": "old33-original-cloud-predispatch-bound-source-review-v1",
    "scope": "byte, canonical JSON, original control-flow and saved receipt verification only",
    "pins": [{"path": name, "bytes": len(raws[name]), "sha256": pins[name]} for name in pins],
    "same_original_job": binding_job["job_id"], "same_scientific_key": job["request_id"],
    "phase_rows": 36, "complete_call_pairs": 17, "unclosed_calls": 0,
    "same_submission_request_sha256_reconstructed": binding["payload_sha256"],
    "phase_sequence": [{"sequence": r["sequence"], "phase": r["phase"],
                        "transition": r["transition"], "details": r["details"]} for r in rows],
    "first_failure": "requests.exceptions.ConnectionError in first archive_put",
    "local_archive_verified": True,
    "declared_archive_bytes": binding_job["private_inputs"]["archive"]["bytes"],
    "registered_put_block_bytes": 1048576, "observed_put_attempts": 1,
    "first_put_chunk_marker_from_bound_source": 1,
    "remaining_puts_not_reached": 1, "remote_archive_completion_known": False,
    "refresh_first_requested_path_from_source": binding_job["remote_dir"] + "/status.json",
    "exception_specific_path_or_trace_retained": False,
    "scientific_wrapper_execute_calls_proved": 0,
    "scientific_child_calls_proved": 0,
    "proof_basis": ["payload and phase chain bound to actual registered source", "prepare_remote only creates private staging claim", "archive upload propagates actual first PUT exception", "Engine.run stage failure skips sole science_wrapper_execute in same try", "refresh/status do not execute science", "original controller durably exited"],
    "not_based_on_marker_absence_alone": True,
    "business_state_preserved": "RECONCILIATION_REQUIRED",
    "business_run_outcome_preserved": "unknown",
    "cloud_quiescence_independently_verified": False,
    "release_confirmed": False,
    "new_provider_or_scientific_calls_by_this_checker": 0,
}
path = HERE / "PHASE_AND_SOURCE_PREDISPATCH_REVIEW.json"
with path.open("xb") as stream:
    stream.write(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n")
print(path, path.stat().st_size, sha(path.read_bytes()))
