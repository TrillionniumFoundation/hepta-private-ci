#!/usr/bin/env python3
"""Saved-byte verification only. Does not import or execute retained sources."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import sys
import traceback

resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
signal.alarm(30)
ROOT = Path(__file__).resolve().parent
CHECKS = []
REPORT = {"schema": "hepta.machine32.saved-phase-exact-join.v1",
          "scope": "saved text/JSON/byte hashes only; zero retained-source import or execution",
          "remote_calls": 0, "model_calls": 0, "science_replays": 0, "checks": CHECKS}
JOB = "672ee637-b169-44e6-996f-f9704914b686"
TASK = "ndu-r399-machine-mix-282018-colab-qiqian-v1"
PROVISION = "hc-ea16805e83c5f01d1f9256abe060da8ae7690de9"
HEX = re.compile(r"[a-f0-9]{64}\Z")


def need(value, label):
    CHECKS.append({"label": label, "passed": bool(value)})
    if not value:
        raise ValueError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def canonical(value, *, ascii=False):
    return json.dumps(value, ensure_ascii=ascii, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def unique(raw):
    def pairs(items):
        answer = {}
        for k, v in items:
            if k in answer:
                raise ValueError("duplicate key: " + k)
            answer[k] = v
        return answer
    def reject(x):
        raise ValueError("nonfinite JSON: " + x)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def load_exact(name, count, sha):
    p = ROOT / name
    need(p.is_file() and not p.is_symlink(), name + ": regular path")
    raw = p.read_bytes()
    need(len(raw) == count and digest(raw) == sha, name + ": whole pin")
    return raw


def packet(raw, key):
    p = unique(raw)
    rows = p[key]
    need(isinstance(rows, list) and 1 <= len(rows) <= 64, "packet bounded members")
    out = {}
    for row in rows:
        path = row["path"]
        need(isinstance(path, str) and path not in out and not path.startswith("/")
             and ".." not in Path(path).parts, "member unique safe path: " + path)
        body = row["content"].encode("utf-8")
        need(pin(body) == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "member exact pin: " + path)
        out[path] = body
    return out


def payload(raw):
    outer = unique(raw)
    need(not outer.get("isError"), "raw MCP not error")
    structured = outer.get("structuredContent")
    if structured is not None:
        return structured
    texts = [x["text"] for x in outer["content"] if x["type"] == "text"]
    need(len(texts) == 1, "one raw MCP text payload")
    return unique(texts[0])


def main():
    ready_raw = load_exact("STAGE_INSPECT_READY.packet.json", 478154,
        "bcb6bac71869b091306a9cf05a36a01ba6300ef01fd2d707647371dcabf8f9fc")
    checkpoint_raw = load_exact("CHECKPOINT1.packet.json", 662623,
        "c989046696bc1e1d3ab0b1bdaa2c7cf38328e5075dcc734043c3648c45296b47")
    scientific = load_exact("SCIENTIFIC_SOURCE.original.py", 247496,
        "4d0ab2aa70c3efeb1a38449616fc7812a8f6370ace46dbabfed94704dbad7a4e")
    ready, checkpoint = packet(ready_raw, "files"), packet(checkpoint_raw, "members")
    for name in set(ready) & set(checkpoint):
        need(ready[name] == checkpoint[name], "cross-packet exact overlap: " + name)
    journal = ready["actual/STAGE_JOURNAL.original.jsonl"]
    stdout = ready["actual/EXECUTE_STDOUT.original.json"]
    need(pin(journal) == {"bytes": 138379, "sha256":
        "527810b29ae03a222910af586b642dccbae1e8cdf63324d8dffc37d7721edc58"},
        "original journal whole pin")
    need(pin(stdout) == {"bytes": 17394, "sha256":
        "a559858b29bf5556942c79ddd0d11e5610af423398eea70caae6db5ec2078874"},
        "original execute stdout whole pin")
    position, chunks = 0, []
    version = "66306:33950249:138379:1798853611050415865:1798853611050415865"
    path = "/home/qian-qi/.local/state/hepta-colab/jobs/" + JOB + ".stage-receipts-v1.jsonl"
    for i in range(3):
        obj = payload(checkpoint[f"actual/STAGE_JOURNAL_READ.{i}.raw.json"])
        data = base64.b64decode(obj["data_base64"], validate=True)
        need(obj["path"] == path and obj["version"] == version and obj["size"] == len(journal),
             f"journal page {i}: fixed file/version/size")
        need(obj["offset"] == position and 0 < len(data) <= 65536
             and obj["next_offset"] == position + len(data)
             and obj["eof"] is (i == 2), f"journal page {i}: contiguous bounded EOF")
        need(digest(data) == obj["chunk_sha256"], f"journal page {i}: chunk digest")
        position += len(data)
        chunks.append(data)
    need(position == len(journal) and b"".join(chunks) == journal, "three raw pages join original journal")
    chunks, position = [], 0
    for i in range(2):
        obj = payload(checkpoint[f"actual/EXECUTE_READ.{i}.raw.json"])
        need(obj["job_id"] == "1a2d3f9b4fd-5600-3331" and obj["audit_recorded"] is True,
             f"execute stream page {i}: original job")
        out, err = obj["stdout"], obj["stderr"]
        data = bytes.fromhex(out["bytes_hex"])
        need(data == out["text"].encode("utf-8") and len(data) <= 16384
             and out["offset"] == position and out["next_offset"] == position + len(data)
             and out["size"] == len(stdout) and out["eof"] is (i == 1),
             f"execute stream page {i}: exact continuous stdout")
        need(bytes.fromhex(err["bytes_hex"]) == b"" and err["text"] == ""
             and err["offset"] == err["next_offset"] == err["size"] == 0 and err["eof"] is True,
             f"execute stream page {i}: complete empty stderr")
        chunks.append(data)
        position += len(data)
    need(b"".join(chunks) == stdout and position == len(stdout), "two raw stream pages join")
    outer = unique(stdout)
    need(outer["ok"] is True, "original router returned handled result")
    r = outer["result"]
    need(r["request_id"] == TASK and r["adapter_job_id"] == JOB
         and r["provision_key"] == PROVISION and "hc-" + digest(TASK.encode())[:40] == PROVISION,
         "original request/key/job identity")
    need(digest(canonical(r["intent"], ascii=True)) == r["digest"]
         == "f3428f23097b0a89875b43ff3fc59aa042a8d85ddbccd44078cafd61db77a0fe",
         "exact intent digest")
    need(r["state"] == "RECONCILIATION_REQUIRED"
         and r["receipts"]["run"]["state"] == "unknown"
         and r["receipts"]["run"]["submit_attempts"] == 1
         and r["receipts"]["run"]["error_code"] == "OSError"
         and r["receipts"]["run"]["cloud_execution_stopped"] is False,
         "retained original unknown/error boundary")
    private = r["private_input_execution"]["private_inputs"]
    need(private == r["receipts"]["run"]["private_inputs"]
         == r["receipts"]["observation"]["private_inputs"]
         == r["receipts"]["submit_local"]["private_inputs"], "four original private contracts agree")
    need(private["schema"] == "hepta-colab-private-inputs-cpu600-v1"
         and private["archive"] == {"bytes": 8158259, "sha256":
             "579f06dc5697e0befa9bbbe9f0069274051eb46e6b2e9b939ceeb2418fadcece"},
         "original CPU600 archive identity")
    need(private["files"] == r["intent"]["private_input_files"]
         and len(private["files"]) == 6
         and sum(x["bytes"] for x in private["files"]) == private["total_bytes"] == 8156017
         and all(0 < x["bytes"] <= 4 << 20 for x in private["files"]),
         "six original input identity declarations only")
    need(private["router_binding"] == {
        "task_id": TASK, "intent_sha256": r["digest"],
        "account_identity_sha256": r["account_identity_sha256"]}, "private router binding")
    need(journal.endswith(b"\n") and len(journal) <= 256 << 10, "journal closed bounded bytes")
    lines = journal.splitlines()
    need(len(lines) == 100, "exact original 100 rows")
    rows = [unique(line) for line in lines]
    binding = rows[0]["binding"]
    need(all(x < 128 for x in scientific), "original source ASCII; no JSON escape ambiguity")
    request = {"profile_hash": r["receipts"]["bind"]["profile_hash"],
               "code": scientific.decode(), "artifacts": sorted(r["intent"]["artifacts"]),
               "wall_seconds": r["intent"]["timeout"], "runner_sha256": binding["runner_sha256"],
               "adapter_schema": 2, "private_inputs": private, "phase_capture": binding["capture_policy"]}
    need(request["artifacts"] == r["intent"]["artifacts"] and request["wall_seconds"] == 600,
         "original artifacts sorted and original wall")
    need(canonical(request) == canonical(request, ascii=True)
         and digest(canonical(request)) == binding["payload_sha256"]
         == r["private_input_execution"]["payload_sha256"]
         == "d628c2f02f245ab8ac37b80ca54785992f68ef597e9553997492f9ab7e02d446",
         "exact reconstructed original submitted payload")
    need(binding == {
        "identity": {k: r["private_input_execution"][k] for k in ("job_id", "endpoint", "kernel_id", "session_id")},
        "payload_sha256": r["private_input_execution"]["payload_sha256"],
        "profile_sha256": r["receipts"]["bind"]["profile_hash"],
        "code_sha256": digest(scientific), "runner_sha256": binding["runner_sha256"],
        "private_protocol_sha256": private["protocol_sha256"],
        "private_contract_sha256": digest(canonical(private)),
        "capture_policy": binding["capture_policy"]}, "complete original bound journal identity")
    sources_root = "sources/home/qian-qi/.hepta-colab-releases/"
    adapter = ready[sources_root + "current-contract-base-282018-v24-r2/hepta_colab.py"]
    sink = ready[sources_root + "current-contract-base-282018-v24-r2/stage_phase_receipts.py"]
    need(binding["capture_policy"] == {"schema": "hepta-colab-stage-receipts-v1",
         "adapter_source_sha256": digest(adapter), "sink_source_sha256": digest(sink)},
         "bound exact original adapter/sink source")
    registry = unique(ready["sources/home/qian-qi/.config/hepta-colab/release-map.json"])
    original = registry["original_routing"]["job_registry"]["releases"]["current-contract-base-282018-v24-r2"]
    control = registry["original_routing"]["control"]
    need(original["runner_sha256"] == control["runner_sha256"] == binding["runner_sha256"]
         and original["files"]["hepta_colab.py"] == control["files"]["hepta_colab.py"] == digest(adapter)
         and original["files"]["stage_phase_receipts.py"] == control["files"]["stage_phase_receipts.py"] == digest(sink)
         and original["files"]["colab_private_cpu600.py"] == control["files"]["colab_private_cpu600.py"]
             == private["protocol_sha256"], "original release/control source identities")
    need(control["files"]["stage_observation.py"]
         == "bb5baa8969a53aa2b9b64d3b2c84b0803f247da99f365a4adbd7ca8ed1abed7b"
         and original["files"]["stage_observation.py"]
         == "80b74b7220da7dd75a63f033fd695d2eab8bd32787c40f516c009ca69cb44825",
         "explicit base/control observer distinction")
    expect = [("provider_open","ENTER"),("provider_open","RETURN"),
        ("local_dispatch_claimed","OBSERVED"),("claim_absence_check","ENTER"),("claim_absence_check","RETURN"),
        ("prepare_execute","ENTER"),("prepare_execute","RETURN"),
        ("prepare_disconnect","ENTER"),("prepare_disconnect","RETURN"),
        ("claim_verify","ENTER"),("claim_verify","RETURN"),
        ("local_archive_verify","ENTER"),("local_archive_verify","RETURN"),
        ("archive_upload","ENTER"),("upload_claim_verify","ENTER"),("upload_claim_verify","RETURN"),
        ("archive_absence_check","ENTER"),("archive_absence_check","RETURN")]
    expect += [x for _ in range(32) for x in (("archive_put","ENTER"),("archive_put","RETURN"))]
    expect += [("archive_readback_verify","ENTER"),("archive_readback_verify","RAISE"),
               ("archive_upload","RAISE"),("refresh_error_observed","OBSERVED"),
               ("provider_disconnect","ENTER"),("provider_disconnect","RETURN")]
    expect += [x for _ in range(3) for x in (("provider_open","ENTER"),("provider_open","RETURN"),
                                           ("provider_disconnect","ENTER"),("provider_disconnect","RETURN"))]
    need(len(expect) == 100, "fixed expected grammar length")
    entered, finished, previous = {}, set(), "0" * 64
    last_wall = last_mono = -1
    row_receipts = []
    for i, (line, row, (phase, trans)) in enumerate(zip(lines, rows, expect), 1):
        need(set(row) == {"schema","binding","sequence","phase","transition","enter_sha256","details",
             "observed_wall_ns","observed_monotonic_ns","previous_sha256","record_sha256"},
             f"row {i}: exact fields")
        need(row["schema"] == "hepta-colab-stage-receipts-v1" and row["binding"] == binding
             and type(row["sequence"]) is int and row["sequence"] == i and row["previous_sha256"] == previous,
             f"row {i}: sequence/previous/identity")
        need(type(row["observed_wall_ns"]) is int and type(row["observed_monotonic_ns"]) is int
             and row["observed_wall_ns"] >= last_wall and row["observed_monotonic_ns"] >= last_mono
             and row["observed_wall_ns"] >= 0 and row["observed_monotonic_ns"] >= 0,
             f"row {i}: exact integer monotone nanoseconds")
        claimed = row["record_sha256"]
        unsigned = {k:v for k,v in row.items() if k != "record_sha256"}
        need(isinstance(claimed,str) and HEX.fullmatch(claimed) and digest(canonical(unsigned)) == claimed
             and canonical(row) == line, f"row {i}: exact canonical bytes and record hash")
        need((row["phase"], row["transition"]) == (phase, trans), f"row {i}: fixed event")
        if trans == "ENTER":
            need(row["enter_sha256"] is None and row["details"] == {} and claimed not in entered,
                 f"row {i}: unique entry")
            entered[claimed] = phase
        elif trans in ("RETURN","RAISE"):
            ref = row["enter_sha256"]
            need(entered.get(ref) == phase and ref not in finished, f"row {i}: unique matching completion")
            finished.add(ref)
            need(row["details"] == ({"error":{"module":"builtins","class":"OSError"}}
                 if trans == "RAISE" else {}), f"row {i}: exact completion details")
        else:
            need(row["enter_sha256"] is None and row["details"] ==
                 ({"submit_attempts":1} if i == 3 else {"error":{"module":"builtins","class":"FileNotFoundError"}}),
                 f"row {i}: exact observation")
        previous = claimed
        last_wall, last_mono = row["observed_wall_ns"], row["observed_monotonic_ns"]
        row_receipts.append({"sequence":i,"phase":phase,"transition":trans,
            "observed_wall_ns_decimal":str(last_wall), "observed_monotonic_ns_decimal":str(last_mono),
            "record_sha256":claimed,"enter_sha256":row["enter_sha256"]})
    need(set(entered) == finished and len(entered) == 49, "all 49 recorded calls terminal in original log")
    need(sum(rw["phase"] == "archive_put" and rw["transition"] == "RETURN" for rw in rows) == 32,
         "exact 32 returned PUT calls")
    need(not any(rw["phase"] in {"science_wrapper_execute","child_process_created_observed",
         "terminal_receipt_verified"} for rw in rows), "no science/child/terminal event in this original log")
    intervals = {}
    for name, a, b in (("prepare_execute",6,7),("32_put_interval",19,82),
                       ("archive_readback_verify_failure",83,84),("failure_to_refresh_error",84,86)):
        elapsed = rows[b-1]["observed_monotonic_ns"] - rows[a-1]["observed_monotonic_ns"]
        need(elapsed >= 0, name + ": exact nonnegative duration")
        intervals[name] = {"start_row":a,"end_row":b,"nanoseconds_decimal":str(elapsed)}
    REPORT.update(passed=True, checks_passed=len(CHECKS),
        input_pins={"ready":pin(ready_raw),"checkpoint1":pin(checkpoint_raw),"scientific_source_text":pin(scientific)},
        original_journal=pin(journal), journal_version=version, original_execute_stdout=pin(stdout),
        source_bound_identity=binding, reconstructed_payload_sha256=digest(canonical(request)),
        records=100, recorded_calls=49, returned_puts=32, calls_all_closed_in_saved_log=True,
        exact_ns_and_chain_verified=True, rows=row_receipts, intervals=intervals,
        finding={"first_failed_phase":"archive_readback_verify","exception_module":"builtins",
                 "exception_class":"OSError","errno":"NOT_RETAINED",
                 "next_refresh_error":"FileNotFoundError","scientific_wrapper_events":0,
                 "historical_global_nonexecution_or_current_stop_proven":False,
                 "normal_recovery_or_replay_authorized":False},
        reasoning_scope="Under the retained adapter's bound control flow, the recorded _stage_private failure precedes science_wrapper_execute; this saved journal is not an independent global liveness or future-stop authority.",
        original_terminal_status_scope="Root owns the original H status. This verifier independently joins the two full stdout/stderr read receipts, not a missing status record.",
        base_control_erratum="Actual control observer bb5baa8969... uses CPU600 namespace. Earlier base-only wording remains preserved; normal request unchanged.")
    return REPORT


try:
    main()
except BaseException as exc:
    REPORT.update(passed=False, error={"type":type(exc).__name__,"message":str(exc),
                  "traceback":traceback.format_exc()}, checks_completed=len(CHECKS))
raw = json.dumps(REPORT,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False).encode() + b"\n"
need_out = ROOT / "JOURNAL_EXACT_JOIN.attempt1.json"
with need_out.open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"passed":REPORT["passed"],"checks":len(CHECKS),"report":str(need_out),
                  "bytes":len(raw),"sha256":digest(raw)},sort_keys=True))
sys.exit(0 if REPORT["passed"] else 1)
