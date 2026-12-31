#!/usr/bin/env python3
"""Saved-byte verification only: no provider calls or model evaluation."""
import ast, hashlib, json, os, resource, time, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent
EXPECTED = (795548, "55a549e107b8abcf7146684bc471a8a69475b51baac42c98c0490ec26ac1ac41")
REQUEST = "ndu-r372-native-body-endpoint-poll-282018-colab-v4"
JOB_ID = "a4503886-04be-4782-9906-90e6b4f2e9d4"
ADAPTER = "491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756"
RUNNER = "2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3"
SINK = "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4"
WRAPPER = "624bb8705b2192ec8d40bd7878e59ab2786ae33749147cd4c921794aeae00ded"
checks = []
def need(ok, label):
    if not ok: raise ValueError(label)
    checks.append(label)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def pin(raw): return {"bytes": len(raw), "sha256": sha(raw)}
def unique(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result: raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def bad(_): raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)
def dump_new(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    fd = os.open(ROOT/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return pin(raw)
def run():
    raw = (ROOT/"INPUTS.private.json").read_bytes()
    need((len(raw),sha(raw))==EXPECTED, "complete retained input pin")
    data, members = unique(raw), {}
    for row in data["members"]:
        need(row["name"] not in members, "unique member "+row["name"])
        need(pin(row["content"].encode())=={"bytes":row["bytes"],"sha256":row["sha256"]},
             "member full bytes "+row["name"])
        members[row["name"]]=row["content"]
    need(len(members)==data["member_count"]==42,"complete member count")
    for name, expected in [("stage_phase_receipts.py",SINK),("hepta_colab.current.py",ADAPTER),
                           ("NORMAL_CPU600_WRAPPER_V4.py",WRAPPER)]:
        need(sha(members[name].encode())==expected,"source exact "+name)
    runner=unique(members["current_runner_file_info.json"])
    need(runner["sha256"]==RUNNER and runner["size"]==42920,"current runner observed pin")
    reply=unique(members["normal_execute.stdout.json"])
    need(reply["ok"] is True,"normal execute command returned")
    normal=reply["result"]
    need(normal["state"]=="RECONCILIATION_REQUIRED","original scientific state unknown")
    need(normal["request_id"]==REQUEST and normal["adapter_job_id"]==JOB_ID,"original request and job")
    need(normal["intent"]["timeout"]==600 and normal["intent"]["accelerator"]=="cpu","fixed CPU600")
    for label in ("run","observation"):
        r=normal["receipts"][label]
        need(r["state"]=="unknown" and r["cloud_execution_stopped"] is False
             and r["submit_attempts"]==1 and r["local_only_cancel"] is False,"original uncertainty "+label)
    private=normal["private_input_execution"]["private_inputs"]
    capture={"schema":"hepta-colab-stage-receipts-v1","adapter_source_sha256":ADAPTER,"sink_source_sha256":SINK}
    job={"profile_hash":normal["receipts"]["bind"]["profile_hash"],
         "code":members["NORMAL_CPU600_WRAPPER_V4.py"],"artifacts":normal["intent"]["artifacts"],
         "wall_seconds":600,"runner_sha256":RUNNER,"private_input":{"contract":private}}
    job.update(normal["private_input_execution"])
    decoder=types.ModuleType("retained_phase_decoder")
    decoder.__file__=str(ROOT/"retained_stage_phase_receipts.py")
    exec(compile(members["stage_phase_receipts.py"],decoder.__file__,"exec"),decoder.__dict__)
    binding=decoder._binding(job,capture)
    phase_raw=members["original.stage-receipts-v1.jsonl"].encode()
    rows=decoder.decode_prefix(phase_raw,binding)
    need(len(rows)==36,"all 36 exact-integer phase records")
    need(all(rows[i]["observed_monotonic_ns"]>=rows[i-1]["observed_monotonic_ns"]
             for i in range(1,len(rows))),"observed order")
    prefix=[("provider_open","ENTER"),("provider_open","RETURN"),("local_dispatch_claimed","OBSERVED"),
        ("claim_absence_check","ENTER"),("claim_absence_check","RETURN"),("prepare_execute","ENTER"),
        ("prepare_execute","RETURN"),("prepare_disconnect","ENTER"),("prepare_disconnect","RETURN"),
        ("claim_verify","ENTER"),("claim_verify","RETURN"),("local_archive_verify","ENTER"),
        ("local_archive_verify","RETURN"),("archive_upload","ENTER"),("upload_claim_verify","ENTER"),
        ("upload_claim_verify","RETURN"),("archive_absence_check","ENTER"),("archive_absence_check","RETURN"),
        ("archive_put","ENTER"),("archive_put","RAISE"),("archive_upload","RAISE"),
        ("refresh_error_observed","OBSERVED"),("provider_disconnect","ENTER"),("provider_disconnect","RETURN")]
    tail=[("provider_open","ENTER"),("provider_open","RETURN"),("provider_disconnect","ENTER"),("provider_disconnect","RETURN")]
    need([(r["phase"],r["transition"]) for r in rows]==prefix+tail*3,"specific complete upload-failure path")
    entered={r["record_sha256"] for r in rows if r["transition"]=="ENTER"}
    ended=[r["enter_sha256"] for r in rows if r["transition"] in ("RETURN","RAISE")]
    need(len(entered)==len(ended)==len(set(ended))==17 and entered==set(ended),"all 17 call outcomes")
    need(rows[19]["details"]==rows[20]["details"]=={"error":{"module":"requests.exceptions","class":"ReadTimeout"}},
         "positive nested original ReadTimeout outcomes")
    diagnostic=unique(members["original.private-upload-error-v1.json"])
    need(diagnostic["binding"]==binding and diagnostic["archive"]==private["archive"],"upload diagnostic identity")
    need(diagnostic["chunk"]=={"offset":0,"bytes":262144,"marker":1}
         and diagnostic["method"]=="PUT" and diagnostic["operation"]=="archive_put","first upload chunk")
    need(diagnostic["retry_authorized"] is False and diagnostic["scientific_dispatch_authorized"] is False
         and diagnostic["remote_effect_outcome"]=="unknown","upload uncertainty retained")
    for clock in ("observed_monotonic_ns","observed_wall_ns"):
        need(rows[18][clock]<=diagnostic[clock]<=rows[19][clock],"exact diagnostic clock "+clock)
    router=unique(members["router_close_receipt.json"])
    manager=unique(members["manager_close_receipt.json"])
    need(router["complete"] is False and manager["complete"] is False,"no complete close plan")
    need(manager["primary_error"]["code"]=="ORIGINAL_SOURCE_CHANGED"
         and manager["budget"]["provider_calls"]==0,"close rejected before provider calls")
    tree=ast.parse(members["close_contract.py"])
    old=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name) and t.id=="PINS" for t in n.targets))
    need(old["hepta_colab.py"]!=ADAPTER and old["remote_runner.py"]!=RUNNER,"unmodified source-family mismatch")
    collect=unique(members["normal_collect.stdout.json"])
    need(collect["ok"] is False and collect["error"]["code"]=="REMOTE_COMPLETION_UNCONFIRMED","no science collection")
    need((ROOT/"INPUTS.private.json").read_bytes()==raw,"retained inputs unchanged")
    return {"schema":"hepta.ndu.body-original-transport-verification.v1","request_id":REQUEST,
        "phase_file":pin(phase_raw),"diagnostic_file":pin(members["original.private-upload-error-v1.json"].encode()),
        "source_pins":{"adapter":ADAPTER,"runner":RUNNER,"sink":SINK,"science_wrapper":WRAPPER},
        "passed_checks":len(checks),"checks":checks,"phase_records":36,"completed_call_outcomes":17,
        "original_dispatch_claims":1,"successful_archive_puts":0,"failed_archive_puts":1,
        "original_scientific_state":"unknown","normal_resource_closure_confirmed":False,
        "normal_close_plan":"rejected source-family mismatch; 0 provider calls",
        "original_control_flow_finding":"First archive PUT raised and unwound staging before the science wrapper call.",
        "scientific_wrapper_reached_by_original_invocation":False,
        "basis":"Complete source-bound phase chain, positive nested exception outcomes, reviewed Engine.run/_stage_private control flow.",
        "historical_partial_upload_effect":"unknown","original_request_must_not_be_replayed":True,
        "new_provider_calls":0,"new_native_forwards":0,"new_model_tests":0,
        "scope":"Saved record verification only; no release, replay, provider query, scientific result or completed body experiment."}
if __name__=="__main__":
    for limit,amount in [(resource.RLIMIT_CPU,20),(resource.RLIMIT_AS,536870912),
                         (resource.RLIMIT_FSIZE,4194304),(resource.RLIMIT_NOFILE,64),(resource.RLIMIT_CORE,0)]:
        resource.setrlimit(limit,(amount,amount))
    started=time.monotonic()
    try:
        result=run()
        result_pin=dump_new("VERIFICATION.actual.json",result)
        owner={"status":"complete","result":result_pin,"checks":len(checks),
               "elapsed_seconds":time.monotonic()-started,"new_provider_calls":0,"new_native_forwards":0,"new_model_tests":0}
        dump_new("VERIFICATION_OWNER.actual.json",owner)
        print(json.dumps(owner,sort_keys=True))
    except BaseException as exc:
        owner={"status":"failed","error_type":type(exc).__name__,
               "error":str(exc) if isinstance(exc,ValueError) else None,
               "checks_completed":len(checks),"elapsed_seconds":time.monotonic()-started}
        dump_new("VERIFICATION_FAILURE.actual.json",owner)
        print(json.dumps(owner,sort_keys=True))
        raise
