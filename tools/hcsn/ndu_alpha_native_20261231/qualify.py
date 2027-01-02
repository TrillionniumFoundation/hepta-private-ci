"""Freeze and qualify the raw native scorer; task inference remains separate."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

from .raw import BIAS, Q24, Q30, NativeAlpha, config, reference, state


def sha(raw):return hashlib.sha256(raw).hexdigest()


def save(path,value):
    with Path(path).open("x") as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write("\n")


def patch(raw,offset,value):
    out=bytearray(raw);struct.pack_into("<I",out,offset,value);return bytes(out)


def cases():
    c=config([[Q24,0],[0,Q24]],0)
    s=state([Q30//4,3*Q30//4],2)
    rows=[]
    def add(name,cc,ss,expected):rows.append(dict(name=name,config_hex=cc.hex(),state_hex=ss.hex(),expected_status=expected))
    add("quarter-threequarters",c,s,0)
    add("exact-tie",c,state([Q30//2,Q30//2],2),0)
    add("negative-positive-eight",config([[-BIAS,-BIAS],[BIAS,BIAS]],0),s,0)
    add("zero-biased-tie",config([[-BIAS,-BIAS],[-BIAS,-BIAS]],0),s,0)
    add("one-integer-unit-margin",config([[0,0],[1,0]],0),state([1,Q30-1],2),0)
    add("ordinary-phase",patch(c,12,1),patch(s,12,1),0)
    add("max-query-cursor",patch(c,12,1),patch(s,12,2**32-1),0)
    add("zero-state-component",c,state([0,Q30],2),0)
    add("largest-valid-deficit",c,state([0,Q30-1],2),0)
    dense=[Q30//128]*128
    add("maximum-exact-u64-score",config([[BIAS]*128],0),state(dense,1),0)
    add("maximum-dimension-deficit",config([[0]*128],0),state(dense[:-1]+[dense[-1]-127],1),0)
    maximum=[[-BIAS+r+1]*128 for r in range(2047)]
    add("maximum-rows-and-columns",config(maximum,0),state(dense,2047),0)
    for name,cc,ss,code in (
        ("short-config",c[:15],s,10),("short-state",c,s[:15],10),
        ("config-magic",b"XXXX"+c[4:],s,10),("state-magic",c,b"XXXX"+s[4:],10),
        ("column-mismatch",patch(c,4,4),s,10),("odd-dimension",patch(c,4,3),patch(s,4,3),10),
        ("row-mismatch",patch(c,8,1),s,10),("zero-rows",patch(c,8,0),patch(s,8,0),10),
        ("excess-rows",patch(c,8,2048),patch(s,8,2048),10),
        ("config-extra-byte",c+b"x",s,10),("output-short",c,s[:-1],10),
        ("late-coefficient-overflow",patch(c,len(c)-4,2*BIAS+1),s,11),
        ("late-coefficient-u32max",patch(c,len(c)-4,2**32-1),s,11),
        ("individual-state-overflow",c,patch(s,16,Q30+1),11),
        ("sum-state-overflow",c,state([Q30,1],2),11),
        ("mass-deficit-boundary",c,state([0,Q30-2],2),11),
        ("empty-mass",c,state([0,0],2),11),
        ("invalid-phase",patch(c,12,2),s,12),
        ("genesis-after-observation",c,patch(s,12,1),12),
        ("ordinary-before-observation",patch(c,12,1),s,12)):
        add(name,cc,ss,code)
    return rows


def capture(native):
    payloads={}
    for call in native.calls:
        for item in call["native_receipt"]["buffers"]:
            raw=native.service.store.get(item["artifact"])[0]
            assert sha(raw)==item["sha256"] and len(raw)==item["byte_length"]
            payloads[sha(raw)]=raw.hex()
    return payloads


def retain(work,target):
    target.mkdir()
    for p in Path(work).iterdir():
        if p.is_file() and p.suffix in (".json",".hepta",".so"):shutil.copyfile(p,target/p.name)


def run(hepta,output,work):
    output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    package=Path(__file__).parent
    sources={p.name:sha(p.read_bytes()) for p in package.iterdir() if p.suffix in (".py",".hepta")}
    head=subprocess.check_output(["git","-C",str(hepta),"rev-parse","HEAD"],text=True).strip()
    if head!="4959d90065628ef211531e7272e74d4f980d11b3":raise ValueError("HIA compiler source pin changed")
    plan=cases()
    protocol=dict(schema="hepta.ndu-native-raw-qualification.v1",frozen_utc=datetime.now(timezone.utc).isoformat(),
        sources=sources,hepta_head=head,planned_owned_calls=len(plan),cases=plan,scientific_samples=0,
        gradient_steps=0,optimizer_steps=0,production_adoption=False,counts_exclude_pilots=True)
    save(output/"PROTOCOL.json",protocol)
    checks=[]
    with NativeAlpha(hepta,work) as native:
        try:
            for item in plan:
                c,s=bytes.fromhex(item["config_hex"]),bytes.fromhex(item["state_hex"])
                expected=reference(c,s)
                assert expected[0]==item["expected_status"]
                code,after,_=native.query(c,s)
                assert (code,after)==expected
                if not code:
                    d,n=struct.unpack_from("<II",s,4)
                    assert after[:16+4*d]==s[:16+4*d]
                    winner=struct.unpack_from("<I",after,len(after)-4)[0]
                else:
                    assert after==s
                    winner=None
                checks.append(dict(name=item["name"],status=code,exact_bytes=True,winner=winner))
            calls,payloads,build=list(native.calls),capture(native),native.receipt
        except BaseException:
            save(output/"FAILED_CALLS.json",native.calls)
            save(output/"FAILED_CHECKS.json",checks)
            save(output/"FAILED_PAYLOADS.json",capture(native))
            raise
    retain(work,output/"native")
    save(output/"CALLS.json",calls);save(output/"PAYLOADS.json",payloads)
    closure=json.loads((output/"native/closed.json").read_text())
    assert closure["closed"] and not closure["active"] and not closure["blocked"]
    assert sources=={p.name:sha(p.read_bytes()) for p in package.iterdir() if p.suffix in (".py",".hepta")}
    result=dict(schema="hepta.ndu-native-raw-result.v1",status="passed",owned_native_calls=len(calls),
        checks=checks,rejections=sum(r["status"]!=0 for r in checks),source=build["source"],image=build["native_image"],
        sources=sources,protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        elapsed_seconds=time.monotonic()-started,closure=closure,scientific_samples=0,production_adoption=False)
    save(output/"RESULT.json",result)
    print(json.dumps({k:result[k] for k in ("status","owned_native_calls","rejections","source","image","elapsed_seconds")}),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("hepta","output","work"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:run(a.hepta,a.output,a.work)
    except BaseException as e:
        if a.output.is_dir():save(a.output/"FAILURE.json",dict(type=type(e).__name__,error=str(e)))
        raise
