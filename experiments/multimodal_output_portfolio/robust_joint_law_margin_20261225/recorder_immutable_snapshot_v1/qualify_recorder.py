"""Fixed ten-case, source-only I/O qualification candidate; no numerical imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import sys
import time
import traceback
from unittest.mock import patch

NAMES=("nested_input_mutation","property_copy_mutation","two_consecutive_events",
       "unicode_and_escaped_newline","serialization_failure","byte_cap_failure",
       "partial_write_failure","fsync_failure","invoke_return_mutation","invoke_error_snapshot")
def write(path,value):
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()
    with Path(path).open("xb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def line(index,kind,value):
    return (json.dumps({"index":index,"kind":kind,"value":value},sort_keys=True,allow_nan=False)+"\n").encode()
def attempt(callback):
    try:
        callback()
        return None
    except BaseException as error:
        return {"type":type(error).__name__,"message":str(error)}
def fixture(module,path,name):
    path.mkdir();rec=module.Recorder(path);failure=None
    value={"nested":{"values":[1,2]}};initial=line(0,"first",value)
    if name not in ("invoke_return_mutation","invoke_error_snapshot"):
        rec.event("first",value)
    expected_raw=initial;expected_last=json.loads(initial);expected_records=1
    if name=="nested_input_mutation":
        value["nested"]["values"].append(3)
    elif name=="property_copy_mutation":
        rec.last_event["value"]["nested"]["values"].append(99)
    elif name in ("two_consecutive_events","unicode_and_escaped_newline"):
        second={"value":[4,5]} if name=="two_consecutive_events" else {"text":"原件\nretained"}
        following=line(1,"second",second);rec.event("second",second)
        expected_raw+=following;expected_last=json.loads(following);expected_records=2
        second["new_field"]=True;value["nested"]["values"].append(6)
    elif name=="serialization_failure":
        failure=attempt(lambda:rec.event("bad",{"invalid":float("nan")}))
    elif name=="byte_cap_failure":
        rec.cap=rec.complete_bytes
        failure=attempt(lambda:rec.event("bad",{"would_exceed":True}))
    elif name=="partial_write_failure":
        following=line(1,"attempt",{"payload":"uncommitted"})
        def partial(fd,raw):
            os.write(fd,raw[:17])
            raise OSError("injected after17 bytes")
        with patch.object(module,"write_all",partial):
            failure=attempt(lambda:rec.event("attempt",{"payload":"uncommitted"}))
        expected_raw+=following[:17]
    elif name=="fsync_failure":
        following=line(1,"attempt",{"payload":"durability_unknown"})
        def failed_sync(fd):raise OSError("injected fsync failure")
        with patch.object(module.os,"fsync",failed_sync):
            failure=attempt(lambda:rec.event("attempt",{"payload":"durability_unknown"}))
        expected_raw+=following
    elif name=="invoke_return_mutation":
        returned={"numerator":"17","denominator":"19"}
        class Return:
            def record(self):return returned
        rec.invoke("fixture",{"input":1},Return,{})
        expected_raw=rec.path.read_bytes();expected_last=json.loads(expected_raw.splitlines()[-1]);expected_records=2
        returned["numerator"]="mutated"
    elif name=="invoke_error_snapshot":
        def broken():raise RuntimeError("fixed callback failure")
        failure=attempt(lambda:rec.invoke("fixture",{"input":1},broken,{}))
        expected_raw=rec.path.read_bytes();expected_last=json.loads(expected_raw.splitlines()[-1]);expected_records=2
    else:
        raise ValueError("undeclared fixture")
    snapshot={"journal_hex":rec.path.read_bytes().hex(),"last_event":rec.last_event,
              "complete_bytes":rec.complete_bytes,"records":rec.records,"calls":dict(rec.calls)}
    closing=attempt(rec.close)
    snapshot.update(fixture=name,expected_journal_hex=expected_raw.hex(),
        expected_last_event=expected_last,expected_records=expected_records,
        exception=failure,close_exception=closing,journal_after_close_hex=rec.path.read_bytes().hex(),
        journal_close=json.loads((path/"JOURNAL_CLOSE.json").read_bytes()))
    write(path/"RETURN_BEFORE_ASSERT.json",snapshot)
    if snapshot["journal_hex"]!=expected_raw.hex() or snapshot["last_event"]!=expected_last or snapshot["records"]!=expected_records:
        raise AssertionError("immutable event snapshot differs: "+name)
    incomplete=name in ("partial_write_failure","fsync_failure")
    if incomplete:
        if failure is None or failure["type"]!="OSError" or closing is None or closing["type"]!="OSError":
            raise AssertionError("injected incomplete write not retained")
        if snapshot["complete_bytes"]!=len(initial) or snapshot["journal_close"]["exact_complete_prefix"] is not False:
            raise AssertionError("failed write was falsely committed")
    else:
        if closing is not None or snapshot["complete_bytes"]!=len(expected_raw) or snapshot["journal_close"]["exact_complete_prefix"] is not True:
            raise AssertionError("complete write identity differs")
    if name in ("serialization_failure","byte_cap_failure") and (failure is None or failure["type"]!="ValueError"):
        raise AssertionError("expected prewrite refusal absent")
    if name=="invoke_return_mutation" and snapshot["calls"]!={"intents":1,"returns":1,"failures":0}:
        raise AssertionError("invoke success counts")
    if name=="invoke_error_snapshot" and (failure is None or failure["type"]!="RuntimeError" or expected_last["kind"]!="call_error" or snapshot["calls"]!={"intents":1,"returns":0,"failures":1}):
        raise AssertionError("invoke failure prefix")
    if snapshot["journal_after_close_hex"]!=snapshot["journal_hex"]:
        raise AssertionError("close changed original journal")
    return {"name":name,"passed":True,"record":identity((path/"RETURN_BEFORE_ASSERT.json").read_bytes())}

def main(args):
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();records=[]
    try:
        here=Path(__file__).resolve().parent
        manifest=(here/"SOURCE_MANIFEST.json").read_bytes()
        if identity(manifest)["sha256"]!=args.source_manifest or not re.fullmatch("[0-9a-f]{40}",args.published_commit):
            raise ValueError("exact published source identity required")
        for name,wanted in json.loads(manifest)["files"].items():
            member=here/name
            if member.is_symlink() or not member.resolve().is_relative_to(here) or identity(member.read_bytes())!=wanted:
                raise ValueError("source member mismatch")
        for kind,limits in ((resource.RLIMIT_CPU,(10,10)),(resource.RLIMIT_AS,(256<<20,256<<20)),
            (resource.RLIMIT_FSIZE,(1<<20,1<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
            resource.setrlimit(kind,limits)
        def timeout(*unused):raise TimeoutError("fixed15s I/O fixture alarm")
        signal.signal(signal.SIGALRM,timeout);signal.alarm(15)
        sys.dont_write_bytecode=True;sys.path.insert(0,str(here))
        import recorder
        write(out/"ADMISSION.json",{"published_commit":args.published_commit,
            "source_manifest":args.source_manifest,"python":sys.version,
            "cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "address_space":list(resource.getrlimit(resource.RLIMIT_AS)),
            "fixed_cases":list(NAMES),"scientific_diagnostic_calls":0})
        for name in NAMES:records.append(fixture(recorder,out/name,name))
        write(out/"RESULT.json",{"passed":True,"cases":records,"fixed_cases":10,
            "diagnostic_calls":0,"exp_log_solver_model_calls":0,"elapsed_seconds":time.monotonic()-started})
        return 0
    except BaseException as error:
        write(out/"FAILURE.json",{"type":type(error).__name__,"message":str(error),
            "traceback":traceback.format_exc(),"completed_cases":records,"automatic_retry":False})
        return 1
    finally:
        signal.alarm(0)
        write(out/"FILE_MANIFEST.json",{"files":{p.relative_to(out).as_posix():identity(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}})
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",required=True)
    raise SystemExit(main(parser.parse_args()))
