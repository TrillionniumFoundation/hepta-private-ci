"""Offline check of published conditional support draws without model dependencies."""
from fractions import Fraction
from math import comb
from pooled_check import check,valid,read as prior
from utf8_native_switch_check import load

DIGEST="b0e8bf14c9944d21621fcb6448ff73c4b1d72fe6cfe3aa401c0e06bf82a3daeb"
RESULT="d1e64d7768672b64f615c7327a71be7688ea40c2d427911065b71e29cf95db2e"
PINS={"c":"c8cc4ae22a7e658475520385ab26ddec259fb16becbd7b751cecc9a0638f8849",
      "d":"d3d0cafe2adbeeb0133a29431043bffd519b37e6d98641822350a26e9b551150"}


def records(tag):
    return load("resample_"+tag+".json",PINS[tag])


def validate(doc,tag):
    check(doc["tag"]==tag and doc["source"]==DIGEST and doc["previous"]==RESULT,"input pins")
    check(doc["arms"]==["pooled","bp","fixed","quadratic","prior"],"order")
    check(set(doc["summary"])==set(doc["rows"])=={"2","5","10"},"shots")
    seen=set()
    total=0
    for shots,rows in doc["rows"].items():
        cap=3071 if tag=="c" else 683
        check(len(rows)==64,"draws")
        diff=[]
        good=previous=0
        for r in rows:
            check(valid(r["actions"]) and valid(r["support"]) and r["support"] not in seen,"draw")
            seen.add(r["support"])
            p,b,f,e,a=r["hits"]
            check(all(type(x) is int and 0<=x<=cap for x in (p,b,f,e,a)),"hits")
            ok=p>b and p>=max(f,e,a)
            check(type(r["original_gate"]) is bool and (ok or not r["original_gate"]),"strict")
            good+=int(ok)
            previous+=int(r["original_gate"])
            diff.append(p-b)
        p=sum(Fraction(comb(64,loss)*3**(64-loss),1<<128) for loss in range(65-good))
        passed=p<=Fraction(1,120) and sum(diff)>0
        s=dict(successes=good,strict=previous,win_tie_loss=[sum(x>0 for x in diff),
               diff.count(0),sum(x<0 for x in diff)],tail=str(p),range=[min(diff),max(diff)],
               total_gain=sum(diff),passes=passed)
        check(s==doc["summary"][shots],"outcome")
        total+=int(passed)
    return total


def verify():
    prior()
    meta=load("resample_source.json",DIGEST)
    for t,sizes in (("c",(9222,3071,77)),("d",(2000,683,7))):
        check(tuple(meta["tasks"][t]["features"][k]["n"] for k in "xzp")==sizes,"features")
    return sum(validate(records(t),t) for t in PINS)


if __name__=="__main__":
    print(verify(),"of six conditions")
