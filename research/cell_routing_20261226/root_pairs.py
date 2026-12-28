"""Recover exact net wins and certify paired moment bounds from public root totals.

Only a deterministic reanalysis. No new worlds or fresh tests are claimed.
"""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
from math import ceil,comb,floor
from pathlib import Path
import json
import sys

from massive_panel import body,require

ROOT=Path(__file__).resolve().parent.parent/"wsp_continuation_20261226_29b5"/"root_terminal_32768"
PINS={"STATISTICS.public.json":"b48097b623cdc5a3d7cb9615b15623e15817dd926cd83b153435d7f1e907bda4",
      "ROOT_TERMINAL_SUMMARY.public.json":"b348848bdd7f7aad13dfba0a2a6141bb2b73bacccc458dca7341aec05a5704a4",
      "root_scope_run.py":"7d2c2a53ceda0168aa3b3645e93e4c297d2a0e308ee46cd9a7c2ffef4b61c749",
      "root_scope_actor.py":"aedc62539e49de8143ee7b62dda4b061de6a63c75d96761b4b65c25710684c78",
      "root_scope_core.py":"27adc371e5b2816b8fd8fba4e080e0a91d677f1d880f60f4ca6af665fcba8165"}
ARMS=("b17","ball_direct","ball_adam","full_mlp_adam")
LAWS=("learned","independent")
N=32768
BET=tuple(map(F,("1/16","1/8","1/4","1/2","3/4","7/8","15/16")))
T=F(1,10000)
S=10**18


def logarithm(q):
    """For 1 <= q <= 2 sum the first 24 terms and cover the omitted tail."""
    require(isinstance(q,F) and 1<=q<=2,"log range")
    t=(q-1)/(q+1)
    low=2*sum(t**i/i for i in range(1,49,2))
    return low,low+2*t**49/(49*(1-t*t))


@lru_cache(None,typed=True)
def bounds(q):
    require(isinstance(q,F) and q>0,"positive fraction")
    k=q.numerator.bit_length()-q.denominator.bit_length()
    if q< F(2)**k:
        k-=1
    lo,hi=logarithm(q/(F(2)**k))
    a,b=logarithm(F(2))
    return F(floor((lo+min(k*a,k*b))*S),S),F(ceil((hi+max(k*a,k*b))*S),S)


def second(total,n,lower,c=BET[0],target=T):
    """Upper bound for sum(X^2), using a lower bound on a marginal product."""
    require(type(n) is int and n>0 and all(isinstance(t,F) for t in (total,lower,c,target))
            and abs(total)<=2*n and 0<c<1 and 0<=target<2,"domain")
    b=c/(2+target)
    h=(c-bounds(1+c)[1])/c**2
    require(h>0,"precision")
    cap=(b*(total-n*target)-bounds(lower)[0])/(h*b*b)+2*target*total-n*target**2
    require(cap>=total**2/n,"impossible product")
    return min(cap,F(4*n))


def pair_log(total,cap,c):
    """Lower bound on sum(log(1+c D/2)) for |D|<=2 and sum(D^2)<=cap."""
    require(0<c<1 and isinstance(c,F) and cap>=0,"bet")
    return c*total/2+(c+bounds(1-c)[0])*cap/4


def sign_tail(delta,n):
    require(abs(delta)<=n and (delta+n)%2==0,"sign parity")
    return F(sum(comb(n,i) for i in range((n+delta)//2,n+1)),1<<n)


def sign_bounds(x,y,n):
    """Range using only signed counts, not gain magnitudes, in the sparse regime."""
    require(len(x)==len(y)==2 and all(type(k) is int and k>=0 for k in (*x,*y))
            and type(n) is int and sum(x)+sum(y)<=n,"requires sparse sign supports")
    a,b=x
    c,d=y
    delta=a-b-c+d
    low=abs(a-c)+abs(b-d)
    high=a+b+c+d
    tails=sorted(sign_tail(delta,v) for v in (low,high))
    return dict(net=delta,discordant_range=[low,high],
                wins=[(t+delta)//2 for t in (low,high)],
                losses=[(t-delta)//2 for t in (low,high)],
                p_range=[str(t) for t in tails])


def certified(rows):
    stats,summary=rows
    require(stats["complete"] is True and summary["observed_worlds"]=={"IID":0,"OOD":N}
            and len(stats["coordinates"])==10 and len(summary["rows"])==8,"experiment")
    coordinates={(r["law"],r["coordinate"]):r for r in stats["coordinates"]}
    require(set(coordinates)=={(l,j) for l in LAWS for j in (*ARMS,"tail")},"inventory")
    data={}
    for row in summary["rows"]:
        k=row["law"],row["proposal"]
        s=coordinates[k]
        m=F(row["OOD_mean_delta_exact"])
        parent=F(summary["tail"][k[0]]["parent_OOD_root_tail_exact"])
        tail=F(row["candidate_OOD_root_tail_exact"])
        require(k not in data and s["count"]==N and m==F(s["empirical_mean"])
                and F(s["target"])==T and tuple(map(F,s["bet_fractions"]))==BET
                and len(s["component_lower"])==len(BET) and s["rounding"]=="Decimal ROUND_FLOOR"
                and F(row["calls_delta_exact"])==F(row["empirical_OOD_and_equal_mixture_risk_delta_exact"])==0
                and F(row["empirical_OOD_J_delta_exact"])==m and F(row["empirical_equal_mixture_J_delta_exact"])==m/2
                and parent==F(coordinates[k[0],"tail"]["empirical_mean"])
                and parent-m/2==tail and min(tail,parent)>=F(1,10),"root identities")
        d=row["sign_counts"]
        pos,neg,zero=(d[v] for v in ("positive","negative","zero"))
        require(all(type(v) is int and v>=0 for v in (pos,neg,zero)) and pos+neg+zero==N
                and -2*neg<=m*N<=2*pos,"signs")
        limit=second(m*N,N,F(s["component_lower"][0]))
        data[k]=dict(signs=(pos,neg),mean=m,second=F(ceil(limit*10**6),10**6),tail=tail)
    require(set(data)=={(l,j) for l in LAWS for j in ARMS},"proposals")
    return data


def report():
    files={}
    for p,d in PINS.items():
        b=(ROOT/p).read_bytes()
        require(sha256(b).hexdigest()==d,"source "+p)
        if p.endswith(".json"):
            files[p]=json.loads(b)
    data=certified((files["STATISTICS.public.json"],files["ROOT_TERMINAL_SUMMARY.public.json"]))
    pairs=[]
    for law in LAWS:
        for old,new in combinations(ARMS,2):
            x,y=(data[law,k] for k in (new,old))
            diff=x["mean"]-y["mean"]
            cap=x["second"]+y["second"]
            row=sign_bounds(x["signs"],y["signs"],N)
            evidence=[]
            for orientation in (1,-1):
                # Positive mixture: the largest guaranteed term divided by the menu size.
                lower=max(pair_log(orientation*N*diff,cap,c) for c in BET)-bounds(F(len(BET)))[1]
                upper=max(c*orientation*N*diff/2 for c in BET)
                evidence.append(dict(direction=orientation,log_lower_micro=floor(lower*10**6),
                                     log_upper_micro=ceil(upper*10**6)))
            pairs.append(dict(law=law,left=new,right=old,OOD_J=str(diff),mixture_J=str(diff/2),
                              signs=row,paired_second_cap=str(cap),product_range=evidence))
    return dict(sources=PINS,worlds=N,fresh_worlds=0,post_hoc=True,promotion=False,
                second_upper={l:{j:str(data[l,j]["second"]) for j in ARMS} for l in LAWS},
                menu=list(map(str,BET)),pairs=pairs)


if __name__=="__main__":
    sys.stdout.buffer.write(body(report())+b"\n")
