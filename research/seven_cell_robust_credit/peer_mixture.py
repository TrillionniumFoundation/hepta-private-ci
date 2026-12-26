"""Recompute discrete CVaR and all two-panel mixture extrema using exact rational arithmetic."""
from fractions import Fraction as Q
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

PINS = {
  "pool_score.json": [
    "734dd916935bd4bb66e9b93a0008bb2bfac31e57",
    "research/cell_utility/circuit_transfer/pool_score.json",
    "ffc097d2ad084ad97dcc096578ea15f3fdf95f56"
  ],
  "pool_native.json": [
    "734dd916935bd4bb66e9b93a0008bb2bfac31e57",
    "research/cell_utility/circuit_transfer/pool_native.json",
    "fb0a38e013ace4857269696db9c2878d3e3435ff"
  ],
  "observation_effects.json": [
    "ee3948defae27f6265beb919ad43afda7513b849",
    "research/cell_routing_20261226/observation_effects.json",
    "2da91e605a524d2f7380f4e9e15549208bc88a71"
  ],
  "teachers_results.json": [
    "ee3948defae27f6265beb919ad43afda7513b849",
    "research/cell_routing_20261226/teachers_results.json",
    "14fd5fd5789c28352ef11a23ad53ec4827952739"
  ],
  "quorum_results.json": [
    "ee3948defae27f6265beb919ad43afda7513b849",
    "research/cell_routing_20261226/quorum_results.json",
    "dc5761e1acc65d84053df684177a459583c78e88"
  ],
  "RESULT.public.json": [
    "f18f3635228b79e35f3406f5dd4fa98581dc9a39",
    "research/wsp_continuation_20261226_e044/literature/looped_prefill/RESULT.public.json",
    "70ebbfabfb1c375eb3ebefe7772e998f265e01dd"
  ],
  "face_precision.json": [
    "2a11f425224685b109b0f0dad0fc291b5d6ae967",
    "research/cell_utility/circuit_transfer/face_precision.json",
    "571279f97106be3f10a400dec6c597b54b602d2a"
  ],
  "rotate_results.json": [
    "1a15e184007f169f688d17abcaf9f886c43b7dcf",
    "research/cell_routing_20261226/rotate_results.json",
    "17ba26a4175d263235a42311754d5527da88b5ba"
  ]
}
WEIGHT = Q(1,4)
BAND = Q(1,20)


def check(x):
    if not x:
        raise ValueError("peer evidence mismatch")


def fetch(git,filename):
    rev,path,oid = PINS[filename]
    data = subprocess.check_output(["git","-C",git,"--no-lazy-fetch","cat-file","blob",oid])
    check(sha1(b"blob %d\0"%len(data)+data).hexdigest()==oid)
    return json.loads(data)


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def components(row):
    h = row["histogram"]
    n = row["n"]
    check(len(h)==12 and sum(h)==n and all(type(a) is int and a>=0 for a in h))
    calls = sum((i%6+1)*v for i,v in enumerate(h))
    check(calls==row["calls"] and sum(h[:6])==row["correct"])
    check(10*row["correct"]-calls==row["net"])
    return tuple(Q(x,n) for x in h)


def reward(i):
    return Q(10*int(i<6)-(i%6+1),10)


def stats(mass):
    check(sum(mass)==1 and min(mass)>=0)
    calls = sum((i%6+2)*x for i,x in enumerate(mass))
    mean = sum(reward(i)*x for i,x in enumerate(mass))
    need,tail = BAND,Q(0)
    for i in range(11,-1,-1):
        take = min(need,mass[i])
        tail += take*reward(i)
        need -= take
    check(need==0)
    tail /= BAND
    # Dual check. Optimize a single threshold on the pooled law.
    dual = max(reward(i)-sum(max(reward(i)-reward(j),0)*v for j,v in enumerate(mass))/BAND
               for i in range(12))
    check(dual==tail)
    return mean,tail,calls,sum(mass[:6])


def point(mass):
    r,tail,n,h = stats(mass)
    return r-n/100,tail,h


def verify(row):
    h = components(row)
    r,tail,n,_ = stats(h)
    check(Q(row["R"])==r and Q(row["tail_loss"])==-tail)
    check(Q(row["J"])==r+tail*WEIGHT-n/100)
    return h


def combine(a,b,p):
    return tuple(x+p*(y-x) for x,y in zip(a,b,strict=True))


def points(a,b):
    # Every place the atom containing the bottom 5% boundary can change.
    switches = set()
    for j in range(1,12):
        x,y = sum(a[j:]),sum(b[j:])
        if x!=y:
            p = (BAND-x)/(y-x)
            if 0<p<1:
                switches.add(p)
    return switches


def solve(repo):
    scores = fetch(repo,"pool_score.json")
    native = fetch(repo,"pool_native.json")
    groups = scores["panels"]
    family = {}
    changes = {Q(0),Q(1)}
    for name,row in scores["scores"].items():
        a,b = [groups[tag]["scores"][name] for tag in ("old","shifted")]
        h,k = verify(a),verify(b)
        check(verify(row)==combine(h,k,Q(b["n"],a["n"]+b["n"])))
        family[name] = h,k
        changes.update(points(h,k))
    for k,ref in groups.items():
        report = native[k]
        item = ref["scores"]["dedup_risk"]
        check(all(report[t]==item[t] for t in ["calls","correct","net"]) and report["cases"]==item["n"])
    order = sorted(changes)
    results = {p:{k:point(combine(a,b,p)) for k,(a,b) in family.items()} for p in order}
    for l,r in zip(order,order[1:]):
        for name,(a,b) in family.items():
            mid = point(combine(a,b,(l+r)/2))
            check(mid==combine(results[l][name],results[r][name],Q(1,2)))
    chosen = "calibration_risk"
    lower,upper = (Q(0),""),(None,"")
    extrema = {}
    for key in sorted(family):
        gaps = []
        for p in order:
            x,y,_ = results[p][chosen]
            a,b,_ = results[p][key]
            intercept,slope = x-a,y-b
            if slope==0:
                check(intercept>=0)
            else:
                root = -intercept/slope
                if slope>0 and root>lower[0]:
                    lower = root,(key,p)
                if slope<0 and (upper[0] is None or root<upper[0]):
                    upper = root,(key,p)
            gaps.append((intercept+WEIGHT*slope,p))
        extrema[key] = [min(gaps),max(gaps)]
    check(lower[0]<=WEIGHT and (upper[0] is None or WEIGHT<=upper[0]))
    a,b = [results[p][chosen][2]-results[p]["dedup_risk"][2] for p in (Q(0),Q(1))]
    check(a>0>b)
    crossings = a/(a-b)
    return dict(source=sha(__file__),policies=len(family),rows=3*len(family),knots=order,objective=WEIGHT,
                best=chosen,advantage=extrema,weight_bounds=[lower,upper],accuracy_intersection=crossings,
                native=sum(native[k]["native_invocations"] for k in groups))


if __name__=="__main__":
    print(json.dumps(solve(Path(sys.argv[1])),default=str,sort_keys=True,indent=2))
