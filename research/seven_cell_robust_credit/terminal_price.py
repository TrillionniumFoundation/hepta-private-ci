"""Counterfactual identification bounds for terminal action changes on fixed prediction tapes."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from share_core import HERE,require
from terminal_tapes import PIN,TAPE

BETA = F(1,4)


def stream(tape,answers):
    x = Counter()
    for (*_,p,q),y in zip(TAPE.iter_unpack(tape),answers,strict=True):
        raw = 0 if p*2==q else (1 if p*2<q else 2)
        changed = 1 if 7*p<q else 2 if 7*p>6*q else 0
        require(changed in (0,raw),"nested")
        bucket = "hold" if not raw else ("withdraw" if not changed else "active")
        label = "unknown" if y==2 else (
            "known" if not raw else ("correct" if raw==y+1 else "wrong"))
        x[bucket+"_"+label] += 1
    return x


def utility(wrong,stop,empty,right,price):
    """Scaled exact lower-tail reward integral, using integer units of 1/20 of a count."""
    require(0<=price<=1 and min(wrong,stop,empty,right)>=0,"support")
    n = wrong+right+stop+empty
    mean = F(right-wrong,n)-price*F(stop,n)
    remaining = n
    tail = 0
    for loss,count in [(1,wrong),(price,stop),(0,empty),(-1,right)]:
        units = min(remaining,20*count)
        tail += units*loss
        remaining -= units
    require(remaining==0,"mass")
    return mean-BETA*F(tail,n)-F(1,100)


def line(wrong,stop,empty,right):
    u = utility(wrong,stop,empty,right,0)
    v = utility(wrong,stop,empty,right,1)
    require(utility(wrong,stop,empty,right,F(1,3))==(2*u+v)/3,"affine")
    return u,v-u


def delta(x,common=None,extra=None):
    z,b,h = x["active_unknown"],x["withdraw_unknown"],x["hold_unknown"]+x["hold_known"]
    c,w = x["active_correct"],x["active_wrong"]
    a,d = x["withdraw_correct"],x["withdraw_wrong"]
    if common is not None:
        require(0<=common<=z and 0<=extra<=b,"missing completion")
        w,c,z = w+common,c+z-common,0
        d,a,b = d+extra,a+b-extra,0
    keep = line(w+d,h,b+z,c+a)
    change = line(w,h+a+d+b,z,c)
    return change[0]-keep[0],change[1]-keep[1]


def limit(lines):
    require(all(b<=0 for a,b in lines),"monotone")
    if min(a for a,b in lines)<=0:
        return None
    return min([F(1)]+[-a/b for a,b in lines if b<0])


def assess(counts):
    common = counts["active_unknown"]
    extra = counts["withdraw_unknown"]
    worst = [delta(counts,k,0) for k in range(common+1)]
    best = [delta(counts,k,extra) for k in range(common+1)]
    nominal = delta(counts)
    lower = min(a for a,b in worst)
    upper = max(a for a,b in best)
    n = sum(counts.values())
    return dict(n=n,counts=dict(counts),mean_only=F(counts["withdraw_wrong"]-
        counts["withdraw_correct"],n),nominal=nominal,nominal_limit=limit([nominal]),
        missing_zero=[lower,upper],all_limit=limit(worst),unknown_q10=[
        min(a+b/10 for a,b in worst),max(a+b/10 for a,b in best)])


def brute():
    checked = 0
    for u in range(6):
        for v in range(6):
            for w in range(3):
                x = Counter(active_wrong=w,active_correct=12,withdraw_wrong=3,withdraw_correct=2,
                            active_unknown=u,withdraw_unknown=v)
                table = [delta(x,i,j) for i in range(u+1) for j in range(v+1)]
                ans = assess(x)
                for p,field in [(0,"missing_zero"),(F(1,10),"unknown_q10")]:
                    values = [a+p*b for a,b in table]
                    require(ans[field]==[min(values),max(values)],"identified")
                    checked += 1
                require(ans["all_limit"]==limit(table),"limit")
    return checked


def run(root):
    def get(file,reference):
        body = file.read_bytes()
        require(sha256(body).hexdigest()==reference,"pin")
        return body
    base = json.loads(get(HERE/"share_results.json",PIN))
    view = json.loads(get(root/"bank"/"bank.json",base["bank"]))
    result = json.loads(get(HERE/"terminal_tapes.json",
                             "041b9bd1888f3aa70dc459f3dfc11227c4610a32e33c6b5f2540d98a915b3c4f"))
    def val(methods):
        return F(*methods["hinge"]["optimum"])-F(*methods["no_bias"]["optimum"])
    tasks,blocks = {},{"it":Counter(),"bj":Counter()}
    for m,r,t in zip(view["tasks"],base["results"],result["trials"],strict=True):
        k = m["tag"]
        require(k==r["tag"]==t["tag"] and t["counts"]["uncertain"]==0,"fixed certified route")
        x = stream(get(root/"marks"/(k+".raw"),r["tape"]),
                   get(root/"bank"/(k+".answers"),m["pins"]["answers"]))
        tasks[k] = assess(x)
        require(tasks[k]["nominal"][0]==val(t["methods"]),"panel parity")
        blocks[k[:2]].update(x)
    groups = {k:assess(x) for k,x in blocks.items()}
    for k,x in groups.items():
        require(x["nominal"][0]==val(result["groups"][k]["aggregate"]),"pooling")
    return dict(tasks=tasks,groups=groups,tests=brute(),frozen_full_feedback=True)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),default=lambda q:[q.numerator,q.denominator],
                     separators=(",",":"),sort_keys=True))
