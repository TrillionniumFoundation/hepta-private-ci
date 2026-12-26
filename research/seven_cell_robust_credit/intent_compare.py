"""Validate three builds, reconstruct every expected input and receipt and compare paired resource usage."""
from pathlib import Path
import json
import statistics
import struct
import sys
import zlib
from sense_prepare import HERE,digest,check,pin
from intent_load import STRICT,PLAN,EXPECTED,PANEL,SOURCE

IMAGES={
    "":"9efa6177fe8129a8a1cdb5b1cc3d8464f61141843f7dfce33c01a5eaf0b4e396",
    "_opt":"6c7d009a51e8b62837e5115dad5cb32da77a13644ab1a09b3ba5a50a733f3041",
    "_fullopt":"72247fb7925a3d1dbaccc85ce87441a7383b3c62bfcb74f200a6a1b450c17acd"
}


def sample(root):
    panel=HERE/"intent_pack.json"
    receipt=HERE/"intent_live.json"
    check(digest(panel)==PANEL and digest(receipt)==EXPECTED,"study")
    locked=json.loads(panel.read_bytes())["tables"]
    choices=json.loads(receipt.read_bytes())["result"]["validation"]["selected"]
    tasks=[]
    for d,k in enumerate(("MixATIS","MixSNIPS")):
        tag="mixed_"+k+"_c"
        raw=zlib.decompress((root/(tag+".z")).read_bytes())
        check(pin(raw)==locked[tag]["mask"],"terminal cases")
        tasks.append(list(struct.iter_unpack("<4I",raw)))
    for block in range(6):
        source=[]
        signed=[]
        good=0
        for pos in range(8*block,8*block+8):
            for d in (0,1):
                b=tasks[d][pos]
                a=choices[d]
                chunk=struct.pack("<4BH3I",d,1,a,1,pos,b[0],b[a],b[-1])
                source.append(chunk)
                exact=int(b[a]==b[-1])
                good+=exact
                signed.append(chunk+(exact<<32).to_bytes(8,"little"))
        yield dict(batch=block,n=16,inputs=pin(b"".join(source)),receipt=pin(b"".join(signed)),correct=good)


def distribution(row):
    return [min(row),statistics.median(row),max(row)]


def verify(root):
    baseline=list(sample(root))
    check(digest(HERE/"INTENT_LOAD_PLAN.md")==PLAN,"protocol")
    check(digest(HERE/"../../codex-rs/hepta-agentd/tests/mixed_policy.rs")==SOURCE,"fixture")
    results={}
    for mode in ("strict","standard"):
        ref=None
        for suffix,image in IMAGES.items():
            tag="intent_"+mode+suffix
            path=HERE/(tag+".json")
            data=json.loads(path.read_bytes())
            strict=mode=="strict"
            check(data["record"]==EXPECTED and data["binary"]==image and data["fixture"]==SOURCE and
                  data["plan"]==PLAN and data["strict"]==strict and data["source"]==digest(HERE/"intent_load.py"),"identity")
            caps={k:data["initial"][k] for k in STRICT}
            check(all(v==data["final"][k] for k,v in caps.items()) and (caps==STRICT)==strict,"scope")
            if strict:
                for field in ("memory","memory.swap","pids"):
                    check(int(data["final"][field+".peak"])<=int(STRICT[field+".max"]),"peak")
                check(data["final"]["cpu"]["nr_bursts"]==0,"no measured burst")
            valid=ontime=0
            wall=[]
            cpu=[]
            for obs,expected in zip(data["runs"],baseline,strict=True):
                check(all(obs[k]==expected[k] for k in ("batch","n","inputs")),"same tasks")
                if obs["code"]==0:
                    check(all(obs[k]==v for k,v in expected.items()),"readback")
                    valid+=1
                else:
                    check(obs["receipt"] is None,"failed without receipt")
                check(obs["passed"]==(obs["code"]==0 and obs["available_ns"]<=4000000000),"deadline")
                ontime+=obs["passed"]
                wall.append(obs["available_ns"])
                cpu.append(obs["children_cpu_ns"])
            check(ontime==data["on_time"],"count")
            if ref is None:
                ref=wall
            ratios=[round(t0/t,5) for t0,t in zip(ref,wall,strict=True)]
            results[tag]=dict(source=digest(path),valid=valid,on_time=ontime,wall_ns=distribution(wall),
                              children_cpu_ns=distribution(cpu),paired_wall_ratios=distribution(ratios),
                              min_nominal_cpu_reduction_ns=max(0,min(cpu)-1000000000) if strict else None,
                              peak=int(data["final"]["memory.peak"]),tasks=int(data["final"]["pids.peak"]),
                              correct=sum(x["correct"] or 0 for x in data["runs"]))
    return dict(code=digest(Path(__file__)),controlled=True,production=False,distinct_queries=96,results=results)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),indent=2,sort_keys=True))
