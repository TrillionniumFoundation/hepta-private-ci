"""Offline audit of complete point records, no source matrices or old project imports."""
from pathlib import Path
import json
import base64
import hashlib
import zlib
from fractions import Fraction as F
import math

D = Path(__file__).resolve().parent
Q,K = 1<<48,10**21
CAP = K//100
T = {1,4,8,17,25,35}
MUS = {-290,-117,31,163,287}


def check(v):
    if not v:
        raise ValueError("receipt")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def item(name):
    return json.loads((D/(name+".json")).read_bytes())


def points(name,summary):
    packed = (D/(name+"_POINTS.z.b64")).read_bytes()
    raw = zlib.decompress(base64.b64decode(packed.strip(),validate=True))
    check(sha(raw)==summary["points"])
    return json.loads(raw)


def validate(t,value,error,upper,a,b,lo,hi,total,linear=False):
    check(t in T and 0<=value<=t*Q*Q and 0<=error<=upper)
    check(0<=a<=b and lo==max(0,a-error) and hi==a+error and total==b+upper)
    check(upper<=math.ceil(F(K*(59*t*(t-1)+(4*t if linear else 0)),8*Q)))


def verify():
    n,d,l,interface,clock = [item(k) for k in ("NODES","ENTRY","LINEAR","INTERFACE","TIMES")]
    check(n["build"]==d["build"]==l["build"]==interface["build"]==clock["build"])
    check(sha((D/"entry_transfer.hia").read_bytes())==n["build"]["source"])
    check(n["protocol"]==d["protocol"]=="ec1ce2f3fcdf3db61deabb8fd70f87f3b80d4616")
    check(sha((D/"PLAN_ZH.md").read_bytes())=="19adc28a11f48494b6aec26d73e9e46b97a563b367961c5946927bfd9b8ac1ef")
    check(n["weights"]==d["hold_fields"] and n["manifest"]==d["hold_manifest"])
    check(len(n["cases"])==20 and len(d["cases"])==len(l["traces"])==160)
    check(clock["samples"]==160 and clock["threads"]==1)
    check(interface["tests"]["confirmed"]==140 and sum(interface["tests"]["rejected"].values())==260)
    for c in n["cases"]:
        check(c["starts"]==58 and c["basis"]==59 and c["enter_checks"]==52)
        check(c["steps"]==58*35 and c["words"]==58*35*241)
    node = points("NODE",n)
    for method,rows in node.items():
        check(len({(x[0],x[1],x[10]) for x in rows})==len(rows)==1740)
        for t,j,v,e,g,a,b,lo,hi,h,u in rows:
            check(u in MUS and 0<=j<58)
            validate(t,v,e,g,a,b,lo,hi,h)
        m = n["nodes"][method]
        check(m["sum_lo"]==sum(x[7] for x in rows) and m["sum_hi"]==sum(x[8] for x in rows))
        check(m["max_hi"]==max(x[8] for x in rows) and m["max_new_defect"]==max(x[9] for x in rows))
        check(m["within"]==sum(x[9]<=CAP for x in rows))
        if method!="quadratic":
            q = node["quadratic"]
            c = n["comparisons"][method]
            check(c["certainly_smaller"]==sum(y[8]<x[7] for x,y in zip(rows,q)))
            check(c["certainly_larger"]==sum(y[7]>x[8] for x,y in zip(rows,q)))
            check(c["original_larger"]==sum(y[5]>x[5] for x,y in zip(rows,q)))
    direct,linear = points("ENTRY",d),points("LINEAR",l)
    for mode,count in (("old",360),("new",600)):
        x,y = direct[mode],linear[mode]
        check(len(x)==len(y)==count and len({tuple(z[:3]) for z in x})==count)
        for record,baseline in zip(x,y,strict=True):
            u,distance,t,a,b,c,z,init,prop,v,e,g,lo,hi,h = record
            check(record[:3]==baseline[:3] and u in MUS and distance>0)
            check(init+prop-z in (0,1))
            validate(t,v,e,g,a,b,lo,hi,h)
            _,_,_,value,delta,upper,left,right,s,rank = baseline
            validate(t,value,delta,upper,c,z,left,right,s,True)
            check(rank==int(hi<left)-int(lo>right))
        d0 = d["summary"][mode]
        check(d0["before"]["worse"]==sum(t[3]>t[5] for t in x))
        check(d0["worse"]==sum(t[12]>t[5] for t in x))
        check(d0["better"]==sum(t[13]<t[5] for t in x))
        check(d0["transferred"]["passed"]==sum(t[14]<=CAP for t in x))
        check(d0["transferred"]["max_bound"]==max(t[14] for t in x))
        check(d0["transferred"]["sum_abs_hi"]==sum(t[13] for t in x))
        h0 = l["summary"][mode]
        check(h0["linear_passed"]==sum(t[8]<=CAP for t in y))
        check(h0["entry_larger"]==sum(t[9]==-1 for t in y))
        check(h0["entry_smaller"]==sum(t[9]==1 for t in y))
    return dict(native_basis=20*59,active_as_dynamic=20*52,node_checkpoints=6960,
                node_steps=20*58*35,dynamic_calls=160,advance_after_dynamic=160*34,
                linear_control_steps=160*35,negative=260)


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
