"""Independent finite reference gate; no HIA, VM, machine or owner calls."""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
ROOT=Path(__file__).resolve().parent
MIN=0x3F80000000000000
MAX=0x3FEFC00000000000
D=1<<59
def canonical(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()
def put(name,obj):
    with (ROOT/name).open("xb") as f:
        f.write(canonical(obj));f.flush();os.fsync(f.fileno())
def ident(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module
def fraction(bits):return Fraction.from_float(struct.unpack("<d",struct.pack("<Q",bits))[0])
def deadline(signum,frame):raise TimeoutError("frozen forty-second wall limit")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256",required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
    signal.signal(signal.SIGALRM,deadline);signal.alarm(40)
    started,cpu=time.monotonic(),time.process_time()
    raw=(ROOT/"SOURCE_MANIFEST_R0.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==args.manifest_sha256
    manifest=json.loads(raw)
    before={n:ident(ROOT/n) for n in manifest["files"]}
    assert before==manifest["files"]
    rows=json.loads((ROOT/"INPUT_CASES_R0.json").read_bytes())["cases"]
    assert len(rows)==manifest["case_count"] and len(rows)<10000
    put("INTENT_R0.json",{"schema":"hepta.retention-narrow.reference-intent.r0",
       "manifest_sha256":args.manifest_sha256,"case_count":len(rows),
       "reference_calls_upper":2*len(rows),"general_reference_calls_upper":len(rows),
       "HIA_compile_VM_native_model_owner_calls":0,"automatic_retries":0})
    ref=load("narrow_retention_reference_r0",ROOT/"reference.py")
    generic=load("general_retention_reference_frozen_r0",ROOT/"general_projection_frozen_r0.py")
    calls=general_calls=numeric=refusals=maximum=0
    with (ROOT/"EXPECTED_RECORDS_R0.jsonl").open("xb") as records:
        for index,row in enumerate(rows):
            assert row["ordinal"]==index
            src,out,work=[bytes.fromhex(row[k]) for k in
                         ("source_hex","output_before_hex","workspace_before_hex")]
            code,after,work_after=ref.evaluate(src,out,work);calls+=1
            assert work_after==work
            if not row["numeric"]:
                assert code==0xFFFFFFFF and after==out
                refusals+=1
            else:
                assert code==96 and len(after)==96
                words=[int.from_bytes(after[i:i+8],"little") for i in range(0,96,8)]
                p,c,d=[int.from_bytes(src[i:i+8],"little") for i in (16,24,32)]
                magic,version,pp,cc,selected,lo,hi,n,dd,lower,upper,count=words
                assert magic==int.from_bytes(b"RETOUT01","little") and version==1
                assert (pp,cc,n,dd)==(p,c,d-1,d)
                full=generic.project_probability(p,c,generic.RetentionPolicy(d-1,d));general_calls+=1
                assert (lo,hi)==(max(MIN,full.minimum_bits),min(MAX,full.maximum_bits))
                assert selected==max(lo,min(c,hi))
                pf,qf,beta=fraction(p),fraction(selected),Fraction(d-1,d)
                assert qf>=beta*pf and 1-qf>=beta*(1-pf)
                assert MIN<=lo<=p<=hi<=MAX and lo<=selected<=hi
                assert fraction(lo)>=beta*pf and fraction(hi)<=1-beta*(1-pf)
                if lo>MIN:assert fraction(lo-1)<beta*pf
                if hi<MAX:assert fraction(hi+1)>1-beta*(1-pf)
                exact_lower=beta*pf*D
                exact_upper=(1-beta*(1-pf))*D
                assert lower==-(-exact_lower.numerator//exact_lower.denominator)
                assert upper==exact_upper.numerator//exact_upper.denominator
                assert 0<=lower<=upper<=D and 0<=count<=110
                repeat_src=src[:24]+selected.to_bytes(8,"little")+src[32:]
                repeat=ref.evaluate(repeat_src,out,work);calls+=1
                expected=words[:];expected[3]=selected
                assert repeat==(96,b"".join(x.to_bytes(8,"little") for x in expected),work)
                maximum=max(maximum,count);numeric+=1
            record={"ordinal":index,"source_hex":src.hex(),"output_before_hex":out.hex(),
                    "workspace_before_hex":work.hex(),"return_code":code,
                    "output_after_hex":after.hex(),"workspace_after_hex":work_after.hex()}
            records.write(canonical(record))
        records.flush();os.fsync(records.fileno())
    assert {n:ident(ROOT/n) for n in manifest["files"]}==before
    result={"schema":"hepta.retention-narrow.reference-result.r0","status":"passed",
       "manifest_sha256":args.manifest_sha256,"cases":len(rows),"numeric":numeric,
       "refusals":refusals,"reference_calls":calls,"general_reference_calls":general_calls,
       "maximum_endpoint_comparisons":maximum,"inputs_before_after_equal":True,
       "records":ident(ROOT/"EXPECTED_RECORDS_R0.jsonl"),
       "wall_seconds":time.monotonic()-started,"cpu_seconds":time.process_time()-cpu,
       "maximum_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
       "HIA_assemble_verify_compile_VM_native_model_owner_calls":0,
       "new_task_samples":0,"scope":"independent finite reference and exact Fraction oracle only"}
    put("RESULT_R0.json",result);signal.alarm(0);print(canonical(result).decode(),end="")
if __name__=="__main__":
    try:main()
    except BaseException as e:
        if not (ROOT/"FAILURE_R0.json").exists():
            put("FAILURE_R0.json",{"type":type(e).__name__,"message":str(e),
                                 "HIA_compile_VM_native_model_owner_calls":0})
        raise
