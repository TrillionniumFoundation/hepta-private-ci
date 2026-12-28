"""Check the frozen readout reports without the encoder, NumPy, or a network."""
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re
from statistics import median

PINS={
    "pooled_source":"217f22e9bf50defabd79ced13eccb82d4a16651f29feac16912913236157c694",
    "pooled_scores":"d1e64d7768672b64f615c7327a71be7688ea40c2d427911065b71e29cf95db2e",
    "pooled_bench":"1238131ab05f16207cf54beb7e94a0d30b104e83d70f60e795cbb61167eb2788",
    "pooled_choice":"c80f0cc774bc4fbba3cee506312cbf9bee284f841012bfb8610e471c9583ae6d",
    "contrast_choice":"2949259731b9a42f50a40f07e8b3fc950397dce5117cd71f973c35bcad33d4d8"}
ARMS={"pooled","prior","bp","fixed","quadratic","linear","global_scatter","contrast"}
TASKS={"c":(77,9233,9226),"d":(7,700,690)}


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def valid(x):
    return isinstance(x,str) and re.fullmatch("[a-f0-9]{64}",x)


def read(folder=Path(__file__).resolve().parent):
    out={}
    for name,pin in PINS.items():
        data=(folder/(name+".json")).read_bytes()
        check(sha256(data).hexdigest()==pin,name)
        out[name]=json.loads(data)
    return out


def verify_scores(row,k,n):
    hits=row["hits"]
    check(row["count"]==n and set(hits)==ARMS and set(row["effects"])==ARMS-{"pooled"}
          and all(type(v) is int and 0<=v<=n for v in hits.values()),"totals")
    for key,r in row["effects"].items():
        a,b=hits["pooled"],hits[key]
        saved,lost=r["saved"],r["lost"]
        check(type(saved) is type(lost) is int and 0<=saved<=min(a,n-b)
              and 0<=lost<=min(b,n-a) and a-b==r["net"]==saved-lost,"rescues")
        g=r["cluster_gain"]
        check(len(g)==k and all(type(i) is int for i in g) and sum(g)==a-b
              and sum(abs(i) for i in g)<=saved+lost,"intent")
        w,l=sum(i>0 for i in g),sum(i<0 for i in g)
        check((r["wins"],r["losses"],r["ties"])==(w,l,k-w-l),"signs")
        p=Fraction(sum(comb(w+l,j) for j in range(l+1)),1<<(w+l))
        check(r["tail"]==str(p),"tail")
    ok=hits["pooled"]>hits["bp"] and Fraction(row["effects"]["bp"]["tail"])*120<=1
    ok=ok and all(hits["pooled"]>=hits[name] for name in ("prior","fixed","quadratic"))
    check(row["passed"] is ok,"quality")
    return ok


def verify_times(r,score):
    check(r["first"]==score["first"]=={k:score["first"][k] for k in ("bp","pooled")}
          and all(valid(x) for x in r["first"].values()),"timed predictions")
    check(set(r["samples_ns"])==set(r["first"])==set(r["median_ns"]),"measurements")
    for name,series in r["samples_ns"].items():
        check(len(series)==31 and all(type(a) is type(b) is int and 0<a<b for a,b in series),
              "sample")
        check(r["median_ns"][name]==[median(v) for v in zip(*series,strict=True)],"median")
    fast=all(a<b for a,b in zip(r["median_ns"]["pooled"],r["median_ns"]["bp"],strict=True))
    check(r["faster"] is fast,"speed")
    return fast


def verify_parts(r,m,n,k):
    check(r["one_block_bytes"]==8*(384**2+384*k+k) and len(r["drops"])==4
          and 0<=r["merged"]<1e-10,"merge")
    for j,d in enumerate(r["drops"]):
        changed=d["changed_after_recentering"]
        check(d["worker"]==j and d["removed"]==len(range(j,m,4)) and
              0<=d["abs_error"]<1e-10 and valid(d["fixed"]) and valid(d["rebuilt"])
              and type(changed) is int and 0<=changed<=n and
              (changed==0)==(d["fixed"]==d["rebuilt"]),"removal")


def verify(files):
    src=files["pooled_source"]["data"]
    params=dict(pooled=files["pooled_choice"]["selected"],**files["contrast_choice"]["selected"])
    doc,timing=files["pooled_scores"],files["pooled_bench"]
    keys={t+str(n) for t in TASKS for n in (2,5,10)}
    for r,mode in ((doc,"evaluate"),(timing,"benchmark")):
        check(r["mode"]==mode and r["inputs"]==PINS["pooled_source"] and
              r["parameters"]==params and r["threshold"]=="1/120" and set(r["cases"])==keys,
              "frozen")
    success=[]
    for key in sorted(keys):
        tag,n=key[0],int(key[1:])
        k,total,clean=TASKS[tag]
        check(src[tag]["count"]==total and src[tag]["retained"]==clean,"rows")
        r=doc["cases"][key]
        check(set(r["actions"])==ARMS and valid(r["support"]) and
              all(valid(x) for x in r["actions"].values()) and set(r["scores"])=={"all","clean"},
              "arms")
        panels=r["scores"]
        qualities=[verify_scores(panels[t],k,size) for t,size in (("all",total),("clean",clean))]
        check(all(0<=panels["all"]["hits"][i]-panels["clean"]["hits"][i]<=total-clean
                  for i in ARMS),"filter")
        check(r["quality"] is all(qualities),"intersection")
        verify_parts(r["partitions"],k*n,total,k)
        faster=verify_times(timing["cases"][key],r)
        if faster and all(qualities):
            success.append(key)
    return success


if __name__=="__main__":
    print("Jointly passing",verify(read()))
