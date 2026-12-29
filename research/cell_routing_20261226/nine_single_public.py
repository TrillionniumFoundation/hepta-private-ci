"""Public check of the fixed single-actor result plus secondary lower bounds.

No private tape, outcomes or model files are used by this aggregate reader.
The original score and the second private computation are separately pinned.
"""
from fractions import Fraction as Q
import json
from math import ceil, floor, factorial
from pathlib import Path

from nine_single_check import (ANCHOR, REV, DOMAIN, H, K, N, LAWS, digest, dump, indices,
                               linear, publication, require)

ROOT = Path(__file__).resolve().parent
SUMMARY = "0a1c0d53f94f35791f44273b6ede94ff97188881f4cf125b50c7e3ff32f6dc06"
CHECKS = dict(recheck="5aada6b4b5207943275778b73596608a77c2ceb90450a5893af07a9602accbbb",
              replay="e92f22e868dfd2c0f67d295a90f1a271c7b09c9f5aca04a3a30d78939abd7448")
SCALE = 10**12
EXTRA = 17


def exp_upper(t):
    # For t>0 the truncated Taylor sum is less than exp(t).
    require(t>0,"positive cutoff")
    return 1/sum(Q(t**j,factorial(j)) for j in range(81))


def risk_range(highs,h):
    m = len(highs)
    bounds = []
    for k in range(-800,max(highs)+1):
        pos = (m*(k-h)+20*sum(max(0,u-k) for u in highs))*K
        neg = (m*(h-k)+20*sum(max(0,u-h) for u in highs))*K + m*(K>>19)
        bounds.append(max(pos,neg))
    return min(bounds),max(bounds)


def estimates(row):
    s = row["cohort"]
    u = [DOMAIN[s]] if s in DOMAIN else list(DOMAIN.values())
    m = len(u)
    fixed = [ceil(Q(K*(800*m+sum(u)),800))+m,6*m*K]
    require(row["linear_bounds"]==list(map(str,fixed)),"support")
    sums = [[int(v) for v in x] for x in row["moment_sums"]]
    x,y,z = [Q(v,SCALE) for v in row["log_lower_floor"]]
    for powers,cap,stored,pair in zip(sums,fixed,(x,z),(0,2),strict=True):
        a,b,c,d = powers
        require(a*a<=N*b and b*b<=N*d and c*c<=b*d and 0<=d<=b*cap*cap,
                "moment bounds")
        require(floor(SCALE*linear(powers,cap))==stored*SCALE,"fourth order")
        require(row["empirical"][pair]==[floor(Q(a*10**18,N*m*K)),
                                        ceil(Q((a+N*m)*10**18,N*m*K))],"empirical")
    # For a positive excess use the smallest possible B, otherwise use
    # the largest. The coordinate with minimum test statistic need not
    # have the smallest bound on its population effect.
    low,high = risk_range(u,H[s])
    cap = low if y>=EXTRA else high
    lower = [(x-EXTRA)*5*fixed[0]/(2*N*m*K),
             (y-EXTRA)*3*cap/(2*N*m*K*800),
             (z-EXTRA)*5*fixed[1]/(2*N*m*K)]
    lower.append(lower[0]+lower[1]/4+lower[2]/100)
    return [floor(t*SCALE) for t in lower]


def audit():
    receipt,plan = publication(ROOT,ROOT/"nine_single_receipt.json")
    raw = (ROOT/"nine_single_result.json").read_bytes()
    pin = digest(raw)
    require(pin==dict(bytes=144864,sha256=SUMMARY),"reported result")
    d = json.loads(raw)
    require(d["schema"]=="hepta.single.score.v2" and d["receipt"]==receipt and
            d["anchor"]==ANCHOR and d["revision"]==REV and d["source"]==plan["files"],"binding")
    require(d["pairs"]==N and d["worlds"]==2*N and len(d["blocks"])==512 and
            d["pmfs"]==8*N and d["rng_calls"]==12*N and d["active"] is False and
            d["settlement"] is False and d["conditional_generator_only"] is True,"sample")
    for i,block in enumerate(d["blocks"]):
        require(block["index"]==i and block["anchor"]==ANCHOR and block["worlds"]==1024
                and block["pmfs"]==4096 and block["forwards"]>0,"block")
    for k in ("forwards","worlds","pmfs"):
        require(d[k]==sum(a[k] for a in d["blocks"]),"totals")
    for key,stamp in CHECKS.items():
        package = (ROOT/f"nine_single_{key}.json").read_bytes()
        require(digest(package)["sha256"]==stamp,"second pass")
        info = json.loads(package)
        require(info["summary"]==pin and info["anchor"]==ANCHOR,"crosscheck subject")
        if key=="replay":
            require(info["matched"]==indices() and info["worlds"]==1024*len(indices())
                    and info["pmfs"]==4096*len(indices()),"replay")
        else:
            require(info["matched"] is True and info["pmfs"]==d["pmfs"] and info["blocks"]==512
                    and info["risk_coordinates"]==13812 and info["panels"]==6,"full secondary")
    test = d["comparison"]
    require(test["joint"] is True and test["threshold"]==7 and test["log_scale"]==SCALE
            and test["display_scale"]==10**18,"global")
    rows = test["rows"]
    require([(v["cohort"],v["law"]) for v in rows]==[(s,l) for s in H for l in LAWS],"order")
    result = []
    for r in rows:
        s = r["cohort"]
        require(r["pairs"]==N and r["eta"]==H[s] and
                r["thresholds"]==r["risk_above"]==DOMAIN.get(s,1641)+801,"grid")
        require(r["above"]==[v>7*SCALE for v in r["log_lower_floor"]]==[True]*3,"cutoff")
        require(all(0<lo<=hi for lo,hi in r["empirical"]),"empirical")
        lower = estimates(r)
        require(all(0<a<=p[0]//10**6 for a,p in zip(lower,r["empirical"],strict=True)),"margin")
        result.append(dict(cohort=s,law=r["law"],lower_floor=lower))
    count = sum(v["thresholds"]+2 for v in rows)
    extra = exp_upper(EXTRA)*count
    combined = exp_upper(5)+exp_upper(7)+extra
    require(count==13824 and combined<Q(83,10000),"fixed family budget")
    return dict(score=pin,coordinates=count,diagnostic_cutoff=EXTRA,scale=SCALE,
                error_upper_ceil=ceil(extra*SCALE),combined_upper_ceil=ceil(combined*SCALE),
                secondary=True,rows=result,active=False,settlement=False)


if __name__=="__main__":
    print(dump(audit()).decode(),end="")
