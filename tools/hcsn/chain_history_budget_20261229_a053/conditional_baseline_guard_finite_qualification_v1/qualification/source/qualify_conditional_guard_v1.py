"""One fixed arithmetic qualification. No retries or model execution."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

def sha(raw):return hashlib.sha256(raw).hexdigest()

def read_bound(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_size>limit:
            raise ValueError("bounded regular input required")
        data=b""
        while len(data)<=limit:
            part=os.read(fd,min(65536,limit+1-len(data)))
            if not part:break
            data+=part
        if len(data)>limit or len(data)!=s.st_size:
            raise ValueError("input extent changed")
        return data
    finally:os.close(fd)

def json_bytes(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()

def write_new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)

def load_module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def decode_arguments(arguments):
    values=dict(arguments)
    for key in ("screen_cost_upper","switch_cost_upper"):
        wire=values[key]
        if wire["wire_type"]=="tuple":values[key]=tuple(wire["items"])
        elif wire["wire_type"]=="native":values[key]=wire["value"]
        else:raise ValueError("unrecognized frozen wire tag")
    return values

def input_guards(root,plan):
    rows=[]
    for item in plan["frozen_files"]:
        path=root/item["path"]
        if not path.resolve().is_relative_to(root):raise ValueError("source path escape")
        raw=read_bound(path,item["bytes"])
        if len(raw)!=item["bytes"] or sha(raw)!=item["sha256"]:
            raise ValueError("frozen input changed: "+item["path"])
        rows.append({"path":item["path"],"bytes":len(raw),"sha256":sha(raw)})
    return rows

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--plan",required=True)
    parser.add_argument("--plan-sha256",required=True)
    a=parser.parse_args()
    plan_path=Path(a.plan).resolve(strict=True);root=plan_path.parent.parent
    raw_plan=read_bound(plan_path,1048576)
    if sha(raw_plan)!=a.plan_sha256:raise ValueError("plan pin mismatch")
    plan=json.loads(raw_plan);output=root/plan["output_namespace"]
    if not output.is_dir():raise ValueError("supervisor-created output missing")
    before=input_guards(root,plan)
    inputs_raw=read_bound(root/plan["inputs"],1048576)
    inputs=json.loads(inputs_raw);roster=json.loads(read_bound(root/plan["roster"],1048576))
    if len(inputs["cases"])!=112 or len(roster["order"])!=112:
        raise ValueError("exact frozen call count required")
    for i,(row,entry) in enumerate(zip(inputs["cases"],roster["order"])):
        if row["id"]!=entry["id"] or row["expect"]!=entry["expect"] or entry["ordinal"]!=i+1:
            raise ValueError("call roster mismatch")
    write_new(output/"SEALED_INPUTS.json",inputs_raw)
    if list(os.sched_getaffinity(0))!=plan["cpu_affinity"]:
        raise ValueError("single CPU affinity mismatch")
    if resource.getrlimit(resource.RLIMIT_AS)!=(536870912,536870912):
        raise ValueError("AS limit mismatch")
    if resource.getrlimit(resource.RLIMIT_CPU)!=(10,12):
        raise ValueError("CPU limit mismatch")
    forbidden=("subprocess.Popen","os.system","os.posix_spawn","os.fork",
               "os.forkpty","socket.__new__","socket.connect")
    allowed_writes={str(output/n) for n in plan["child_outputs"]+["CHILD_FAILURE.json"]}
    def audit(event,args):
        if event in forbidden:
            raise RuntimeError("no subprocess/network within qualification")
        if event=="open" and len(args)>=3 and type(args[0]) in (str,bytes):
            flags=args[2] if type(args[2]) is int else 0
            if flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                path=os.path.abspath(os.fsdecode(args[0]))
                if path not in allowed_writes:
                    raise RuntimeError("write outside exact output set")
    sys.addaudithook(audit)
    started=time.monotonic_ns()
    calls=0;candidate_initializations=0;reference_initializations=0
    refs=[];failure=None
    try:
        candidate=load_module(root/plan["candidate"],"_a053_guard_candidate_v1")
        candidate_initializations+=1
        output_file=output/"CANDIDATE_OUTPUTS.jsonl"
        with output_file.open("xb",buffering=0) as stream:
            for ordinal,row in enumerate(inputs["cases"],1):
                values=decode_arguments(row["arguments"])
                before_shape=repr(values)
                calls+=1
                try:
                    value=candidate.propose_override_source_only(**values)
                    got={"ok":True,"result":value,"error":None}
                except Exception as error:
                    got={"ok":False,"result":None,
                         "error":{"type":type(error).__name__,"message":str(error)}}
                got.update({"id":row["id"],"ordinal":ordinal,
                            "arguments_unchanged":before_shape==repr(values)})
                stream.write(json_bytes(got));os.fsync(stream.fileno())
                expectation=row["expect"]
                unexpected=(got["ok"] is not expectation["ok"]
                  or not got["arguments_unchanged"]
                  or (not got["ok"] and (got["error"]["type"]!=expectation["error_type"]
                      or got["error"]["message"]!=expectation["error_message"])))
                if unexpected:
                    failure={"phase":"candidate","id":row["id"],"reason":"first unexpected return or mutation"}
                    break
        output_raw=read_bound(output_file,16777216)
        sealed={"schema":"a053.conditional-guard.candidate-seal.v1",
          "candidate_calls":calls,"candidate_initializations":candidate_initializations,
          "outputs":{"bytes":len(output_raw),"sha256":sha(output_raw)},
          "inputs":{"bytes":len(inputs_raw),"sha256":sha(inputs_raw)},
          "reference_initializations_before_seal":0,
          "seal_monotonic_ns":time.monotonic_ns(),"failure":failure}
        write_new(output/"CANDIDATE_SEAL.json",json_bytes(sealed))
        if failure is None:
            reference_module=load_module(root/plan["reference"],"_a053_loss_reference_v1")
            reference_initializations+=1
            reference=reference_module.LossEnumerationReference()
            unchanged_output=read_bound(output_file,16777216)
            if sha(unchanged_output)!=sealed["outputs"]["sha256"]:
                raise ValueError("sealed output changed")
            observed=[json.loads(line) for line in unchanged_output.splitlines()]
            if len(observed)!=112:raise ValueError("exact sealed output count")
            with (output/"REFERENCE_RECORDS.jsonl").open("xb",buffering=0) as stream:
                for row,got in zip(inputs["cases"],observed):
                    checked=reference.verify(row,got)
                    refs.append(checked)
                    stream.write(json_bytes(checked));os.fsync(stream.fileno())
                    if not checked["passed"]:
                        failure={"phase":"independent_reference","id":row["id"],
                          "reason":"first reference record with a failed assertion"}
                        break
            metrics=dict(reference.metrics)
        else:
            metrics=None
        after=input_guards(root,plan)
        if before!=after:raise ValueError("input guards changed")
        expected_metrics={"records":112,"positive_records":68,"negative_records":44,
          "probability_points":340,"state_loss_terms":1360,"candidate_calls":0,
          "cost_records":42,"missing_cost_records":26}
        if failure is None and any(metrics[k]!=v for k,v in expected_metrics.items()):
            failure={"phase":"work_counts","reason":"exact reference metric mismatch"}
        checks=sum(len(r["checks"]) for r in refs)
        false_checks=sum(not c["pass"] for r in refs for c in r["checks"])
        result={"schema":"a053.conditional-guard.finite-result.v1","attempt":plan["attempt"],
          "passed":failure is None and calls==112 and len(refs)==112 and false_checks==0,
          "failure":failure,"candidate_calls":calls,
          "candidate_initializations":candidate_initializations,
          "reference_initializations":reference_initializations,
          "reference_records":len(refs),"reference_metrics":metrics,
          "saved_assertions":checks,"failed_assertions":false_checks,
          "input_guards_before":before,"input_guards_after":after,
          "candidate_outputs_pin":sealed["outputs"],
          "elapsed_ns":time.monotonic_ns()-started,
          "cpu_affinity":sorted(os.sched_getaffinity(0)),
          "RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
          "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
          "source_only_flags_preserved":True,"new_labels":0,"new_scientific_samples":0,
          "model_calls":0,"network_calls":0,"ordinary_actions":0,
          "old_panel_calls":0,"candidate_retry_count":0}
        if (output/"REFERENCE_RECORDS.jsonl").exists():
            raw=read_bound(output/"REFERENCE_RECORDS.jsonl",16777216)
            result["reference_outputs_pin"]={"bytes":len(raw),"sha256":sha(raw)}
        write_new(output/"QUALIFICATION_RESULT.json",json_bytes(result))
        print(json.dumps({"attempt":plan["attempt"],"passed":result["passed"],
             "candidate_calls":calls,"reference_records":len(refs),
             "saved_assertions":checks,"failed_assertions":false_checks},sort_keys=True))
        return 0 if result["passed"] else 1
    except BaseException as error:
        payload={"phase":"qualification_exception","type":type(error).__name__,
          "message":str(error),"traceback":traceback.format_exc()[-8000:],
          "candidate_calls":calls,"candidate_initializations":candidate_initializations,
          "reference_initializations":reference_initializations,"retry":False}
        if not (output/"CHILD_FAILURE.json").exists():
            write_new(output/"CHILD_FAILURE.json",json_bytes(payload))
        raise

if __name__=="__main__":
    raise SystemExit(main())
