"""Use stored residual scalars and independently recount labels, choices and paired times."""
import base64
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import zlib

from .verify import require

REV = "d2e8bfd83d71197a169f9203d7b815606f2bbec1"
ROOT = "tools/hcsn/paired_renewal_20261225/active/"
ORDER = ("first","first_new","extra","extra_new")
METHODS = ("cholesky","spectral","reverse","explicit","shifted")
LAM = (.001,.01,.1,1.)


def witness(x,y,a,lam):
    # One real feature, potentially multiple examples. Same objective normalization as the note.
    n = len(x)
    feature = sum(t*b for t,b in zip(x,a,strict=True))
    ka = [v*feature for v in x]
    r = [u+lam*v-w for u,v,w in zip(ka,a,y,strict=True)]
    primal = (sum((t-b)**2 for t,b in zip(ka,y,strict=True))+lam*feature**2)/(2*n)
    dual = lam*sum(v*(2*w-u-lam*v) for u,v,w in zip(ka,a,y,strict=True))/(2*n)
    e = sum(v*v for v in r)/(2*n)
    require(primal-dual==e,"exact normalization")
    return primal,dual,e,e/lam


def decode(data,count):
    raw = zlib.decompress(base64.b64decode(data["data"],validate=True))
    require(sha256(raw).hexdigest()==data["sha256"] and data["dtype"]=="|u1","encoded bytes")
    require(data["shape"]==[count] and len(raw)==count and max(raw)<6,"vocabulary")
    return raw


def recount(repo):
    files = {}
    def read(name):
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),"show",REV+":"+ROOT+name])
        files[name] = sha256(raw).hexdigest()
        return json.loads(raw) if name.endswith(".json") else raw
    for name in ("AV_DUAL_ZH.md","AV_DUAL_PLAN.md","av_dual.py","av_dual_results.py","av_group.py",
                 "av_group_results.py","av_group_results.json","soft_record.py"):
        read(name)
    ref = read("av_dual_results.json")
    encodings = ("raw","speed","warm")
    originals = {k:read("av_cohort_"+k+".json") for k in encodings}
    replay = {k:read("av_dual_"+k+".json") for k in encodings}
    for group in (ref,*replay.values()):
        for f,expected in group["source"].items():
            require(files[f]==expected,"binding "+f)
    count = predictions = comparisons = 0
    maximum = [0.,0.]
    result = {}
    for k in encodings:
        data = replay[k]["result"]
        old = originals[k]
        sizes = (288,96,396,130)
        default = old["results"][k+"_plain"]
        truth = [decode(old["spec"]["parts"][p]["labels"],n) for p,n in zip(ORDER,sizes,strict=True)]
        earlier = b"".join(decode(default["full"][p],n) for p,n in zip(ORDER,sizes,strict=True))
        require(len(data["train"])==5 and data["encoding"]==k,"rotations")
        for j,turn in enumerate(data["train"]):
            require(tuple(turn["order"])==METHODS[j:]+METHODS[:j],"timing order")
        result[k] = {}
        for m in METHODS:
            trace = data["methods"][m]
            target = ref["models"][k][m]
            require(len(trace["gaps"])==len(trace["hits"])==len(trace["steps"])==len(LAM),"path")
            corrected = []
            for gap,p in zip(trace["gaps"],LAM,strict=True):
                require(0<=gap<=1.e-9 and 0<p<=1,"threshold")
                corrected.append(gap*p)
                maximum = [max(maximum[0],gap),max(maximum[1],gap*p)]
                count += 1
            choice = LAM[trace["hits"].index(max(trace["hits"]))]
            require(choice==trace["selected"]==target["penalty"] and max(trace["hits"])==target["valid"],"selection")
            require(max(trace["gaps"])==target["worst"] and trace["steps"]==target["steps"],"residual")
            pred = decode(trace["prediction"],sum(sizes))
            predictions += len(pred)
            switch = sum(a!=b for a,b in zip(pred,earlier,strict=True))
            require(switch==target["changes"]==trace["switches"],"changes")
            start = 0
            hits = []
            for actual in truth:
                hits.append(sum(a==b for a,b in zip(actual,pred[start:start+len(actual)],strict=True)))
                start += len(actual)
            require(hits==target["test"],"correct predictions")
            ratios = {}
            for unit in ("cpu","wall"):
                ratios[unit] = []
                for q,mode in enumerate(("head","full")):
                    raw,ratio = [],[]
                    for turn in data["train"]:
                        t = turn["elapsed"]
                        common = t["gram"][unit]+t["features"][unit] if q else 0.
                        raw.append(t[m][unit]+common)
                        ratio.append((t["reverse"][unit]+common)/raw[-1])
                    a = target[unit]
                    require(median(raw)==a[mode] and median(ratio)==a["relative_to_reverse"][q],"time")
                    comparisons += 2
                    ratios[unit].append(median(ratio))
            result[k][m] = dict(max_original=max(trace["gaps"]),max_primal_dual=max(corrected),
                                choice=choice,changes=switch,hits=hits,ratios=ratios)
    counter = witness([F(1),F(-1)],[F(1),F(-1)],[F(0),F(0)],F(1,100))
    return dict(commit=REV,files=files,penalties=LAM,computed_from_saved_ratios=True,
                retrained=False,counterexample=list(map(str,counter)),checks=count,timing_values=comparisons,
                predictions=predictions,max_recorded=maximum[0],max_primal_dual=maximum[1],rows=result)


if __name__=="__main__":
    print(json.dumps(recount(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
