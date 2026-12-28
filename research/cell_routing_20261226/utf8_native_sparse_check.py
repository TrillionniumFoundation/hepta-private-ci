"""Verify frozen packing, build, traffic identities and optional fresh reproduction."""
import json
from pathlib import Path
import sys

from utf8_native_switch_check import load,require,verify as dense

PREVIOUS="149c2f6623f716b6034c6a04fa18c2a32d7e8a4c9489dac81b0b62bfdd0844c1"


def summarize(doc,reference):
    require(doc["previous"]==PREVIOUS and set(doc["plans"])==set(reference["plans"]),"links")
    for name,plan in doc["plans"].items():
        ref=reference["plans"][name]
        n=plan["events"]
        c=plan["tally"]
        require(n==ref["events"] and plan["outputs"]==ref["outputs"] and
                plan["dense"]==ref["inputs"],"bitwise match")
        require(c["visits"]==ref["visits"]==c["extra"]+c["h"] and
                c["extra"]==ref["extra"] and c["s"]==n-ref["gate_histogram"][10],"count")
        rows=plan["samples"]
        require(len(rows)==11 and sum(x["events"] for x in rows)==n,"batches")
        for b in rows:
            m=b["events"]
            require(1<=m<=65536 and b["dense_bytes"]==65888+184*m,"dense")
            require(65888+40*m<=b["sparse_bytes"]<=65888+120*m and
                    b["sparse_bytes"]%8==0,"sparse")
            t=b.pop("native_ns")
            require(set(t)=={"dense","sparse"} and all(type(v) is int and v>0 for v in
                    [b.pop("encode_ns"),*t.values()]),"clock")
        require(sum(b["sparse_bytes"] for b in rows)==65888*len(rows)+32*n+8*(c["h"]+c["s"]),
                "wire accounting")
    return doc


def verify(replay=None):
    require(dense()==554308,"previous")
    for name,pin in (
        ("utf8_sparse.hepta","555c3e59b459bea39a32028a7d183fae13b9461d42d98240be03f1caf7c89f42"),
        ("utf8_native_sparse.py","d86a9db40d4343a4a9762b48850f8318fba5b6199ad4bc2d040addfbc8d777f3"),
        ("utf8_native_sparse_tests.py","aaa1b44ef9e08d33eeab94bda7db3023bf4d08e9ce8619868cb1a3b911c8e7ae"),
        ("utf8_native_sparse_trial.py","ce0549452a0bda6df5f446eb41ea66777501b8da595ae5ec4a32a0e5c72f38e1")):
        load(name,pin)
    receipt=load("utf8_sparse_build.json","972ed99dca1ddce85101fd71eae38ac27e274da237613278cc02028dcccbd784")
    tests=load("utf8_sparse_tests.json","05f4e2a8a68c908698743ceca56272aa46d20eb7333c5af709fc6ca1303d15cc")
    report=load("utf8_native_sparse_trial.json","01cb9e0497a4df2428cb5fc1087829d8fa68c6005692287c8d44d55d5665ce1e")
    old=load("utf8_native_switch_trial.json",PREVIOUS)
    built=receipt["native"]
    require(built["artifact_sha256"]==tests["image"]==report["image"] and
            built["python_emitter_used"] is False and built["fallback_used"] is False,"compiler")
    require(len(tests["valid"])==11 and tests["rejected"]=={"1":128,"2":86,"3":1},"tests")
    expected=summarize(report,old)
    if replay is not None:
        require(summarize(json.loads(replay.read_bytes()),old)==expected,"replay")
    return {k:sum(b["sparse_bytes"] for b in v["samples"]) for k,v in expected["plans"].items()}


if __name__=="__main__":
    print(verify(*map(Path,sys.argv[1:])))
