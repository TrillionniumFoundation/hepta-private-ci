"""Retrospective, read-only decomposition of the published T7 final decisions."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from catalog_prior import F, L, check, parameters
from pair_risk import table, W, M, measure

REF = "74e9f8c20024ea907fdd5f74792b8e77c561ac8b"
FILE = "research/cell_system_review_20261227/t7/local/t7_local_raw_results.tar.gz"
PIN = "c9c9388edc57fe4f103e741309e25ca2347248d08c224566399afde37cb70f2b"
ARMS = ("fixed_unconditional","fixed_monotone_gate","monotone_backtracking")
POP = (1,1,1)
UNIT = 10**24


def load(repo):
    raw = subprocess.check_output(["git","-c","credential.helper=","show",REF+":"+FILE],cwd=repo)
    check(len(raw)==395807 and sha256(raw).hexdigest()==PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
        check(len(t.getmembers())==18)
        def read(name):
            item, = [f for f in t if f.name=="results/"+name+".json"]
            check(item.isfile() and 1<=item.size<=2000000)
            return json.load(t.extractfile(item))
        return read("TRAINING_INPUTS"),read("FIT_RESULTS"),read("ASSESSMENT_INPUTS"),read("RESULT")


def weights(data,spec,n):
    check(len(data)==n)
    counts = [0,0,0]
    for i,x in enumerate(data):
        c = x["construction"]
        j = c["jitter_numerator"]
        check(type(j)==int and -1<=j<=1 and c["world_index"]==i)
        rr,ss,a,b = map(float,parameters(spec["r"],spec["den"],j))
        check(x["beta"]==0.6 and x["gamma"]==spec["gamma"])
        check(x["initial"]==[0.5,0.5] and x["reward"]==[[rr,ss],[rr,ss]])
        check(x["transition"]==[[[.75,.25],[.25,.75]]]*2 and x["terminal"]==[a,b])
        counts[j+1] += 1
    return tuple(counts)


def scaled(bounds,d):
    return [bounds[0]*UNIT//d,-((-bounds[1]*UNIT)//d)]


def calc(train,fits,assessment,result):
    check(result["all_fits_completed_before_assessment_generation"])
    check(len(train["worlds"])==len(assessment)==len(result["families"])==24 and len(fits)==72)
    output = []
    def key(seed):
        return str(seed)
    for family in sorted(result["families"],key=lambda f:f["seed"]):
        seed = family["seed"]
        cat = train["families"][key(seed)]
        check(cat==family["catalog"] and cat["center_denominator"]==128)
        spec = dict(r=cat["center_numerator"],den=cat["q_denominator"],gamma=cat["gamma"])
        w = weights(train["worlds"][key(seed)],spec,12)
        v = weights(assessment[key(seed)],spec,32)
        value,best = table(spec)
        y,x = best(w),best(POP)
        def score(t,weight):
            return tuple(sum(n*z[i] for n,z in zip(weight,value(t),strict=True)) for i in (0,1))
        def gap(t,u,weight):
            if t==u:
                return [0,0]
            a,b = score(t,weight),score(u,weight)
            lo,hi = a[0]-b[1],a[1]-b[0]
            check(lo>0 or hi<0)
            return scaled((lo,hi),sum(weight)*W)
        def risk(t,u):
            if t==u:
                return 0
            lo,hi = zip(*[(m[0]-n[1],m[1]-n[0]) for m,n in zip(value(t),value(u),strict=True)])
            lost,_ = measure(lo,hi)
            return M*M-(M-lost)**2
        rows = [f for f in fits if f["seed"]==seed]
        check(len(rows)==3 and {f["arm"] for f in rows}==set(ARMS))
        info = {}
        for row in rows:
            arm = row["arm"]
            t,s = row["parameters_q32"]
            check(type(t)==type(s)==int and t==s and -L<=t<=L)
            a,b = map(F.from_float,row["final_interval"]["utility"])
            c,d = score(t,w)
            check(12*W*a<=c<=d<=12*W*b)
            stored = family["arms"][arm]["assessment_ndu"]
            m,n = score(t,v)
            check(max(abs(i/(32*W)-stored) for i in (m,n))<1e-15)
            tr,pop = gap(y,t,w),gap(x,t,POP)
            check(tr[0]>=0 and pop[0]>=0)
            info[arm] = dict(t=t,training=tr,population=pop,observed_to_prior=gap(x,t,v),
                             observed_to_empirical=gap(y,t,v),risk_to_prior=str(risk(x,t)),
                             calls=row["native_calls"])
        output.append(dict(seed=seed,empirical=y,prior=x,train=w,observed=v,
                           empirical_to_prior=gap(x,y,v),arms=info))
        value.cache_clear()
    check(len({p["seed"] for p in output})==24)
    return output


def main(repo):
    training,fits,observed,result = load(repo)
    rows = calc(training,fits,observed,result)
    summary = {}
    for arm in ARMS:
        vals = [x["arms"][arm] for x in rows]
        calls = sum(x["calls"] for x in vals)
        check(calls==result["arms"][arm]["native_calls"])
        s = dict(calls=calls,prior_risk_pass=sum(100*int(x["risk_to_prior"])<=M*M for x in vals))
        for k in ("training","population","observed_to_prior","observed_to_empirical"):
            items = [z[k] for z in vals]
            a,b = [sum(v[i] for v in items) for i in (0,1)]
            check(all(p>0 or q<0 or p==q==0 for p,q in items))
            s[k] = dict(mean=[a//24,-((-b)//24)],positive=sum(p>0 for p,_ in items),
                        negative=sum(q<0 for _,q in items),max_upper=max(q for _,q in items),
                        above=sum(p>10**12 for p,_ in items))
        summary[arm] = s
    return dict(commit=REF,archive=PIN,units="1e-24",risk_denominator=str(M*M),summary=summary,families=rows)


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
