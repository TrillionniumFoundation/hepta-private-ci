"""Recompute the clock panel and bound non-regression under a shifted prior."""
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import product
import json
import sys
import subprocess as sp
from .verify import require
from .endpoint_mixture import sub,gate,GROUPS,LAWS,METRICS

TIP = "0767cb0774c4ef2829f6b432d2f503ae95d9851e"
ROOT = "research/wsp_continuation_20261226_29b5/clock_scope/audit/"
PINS = {
    "observed/PAIRED_STATISTICS.json":"7ff095e893ad0b9151a10092a5b946ed6e1baebc",
    "observed/EMPIRICAL_POOLED_ENCLOSURES.json":"5ac75c5d5d058b644bdf73a9284703b7ede8d017",
    "CLOCK_RUN_PUBLIC_RECEIPT.json":"02e49b1ed5fe31723ab998d7c12252e3bce75939",
    "observed/GATED_ADAM.json":"ee6c95677785f114a7de13e1c83afeefbecbc8bc",
    "observed/GATED_DIRECT.json":"bda496b7c6bc87763d157f2185254b4767c58b19",
}
ENDPOINTS = ("e6","adam","direct","gated_direct","gated_adam")
PAIRS = (("gated_direct","e6"),("gated_adam","e6"),("gated_direct","gated_adam"),
         ("gated_direct","direct"),("gated_adam","adam"))


def load(trees,objects):
    def git(root,*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",root,*args])
    docs = []
    for name,key in PINS.items():
        require(git(trees,"rev-parse",TIP+":"+ROOT+name).strip().decode()==key,"snapshot")
        raw = git(objects,"cat-file","blob",key)
        require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==key,"object")
        if name.startswith("observed/GATED_"):
            docs.append(dict(bytes=len(raw),sha256=sha256(raw).hexdigest()))
        else:
            docs.append(json.loads(raw))
    return docs


def threshold(iid,ood):
    """Tight root enclosure for affine mean if the sign flips."""
    a,b = iid
    c,d = ood
    require(0<a<=b and c<=d<0,"sign")
    return a/(a-c),b/(b-d)


def check(stats,emp,run,adam,direct):
    require(stats["pairs"]==emp["pairs"]==run["pairs"]==512 and stats["interval_coordinates"]==15150
            and stats["current_population_qualification"] is False and emp["production_eligible"] is False
            and run["production_eligible"] is False and run["model_updates"]==run["checkpoint_writes"]==0,"units")
    spec = stats["binding"]
    require(spec["candidate_bindings"]["gated_adam"]==adam and
            spec["candidate_bindings"]["gated_direct"]==direct and
            spec["expected_pairs"]==512 and spec["CVaR_tail_mass"]=="1/20","bindings")
    clocks = run["counts"]
    gated = ("gated_direct","gated_adam")
    n = sum(clocks[m+"_full_Actor_predict_returns"] for m in gated)
    require(n==clocks["native_clock_gate_attempts"]==clocks["native_clock_gate_returns"]==
            clocks["gated_parent_full_word_checks"]+clocks["gated_candidate_full_word_checks"] and
            clocks["complete_conditional_PMFs"]==512*2*2*5 and
            run["gated_full_prediction_word_mismatches"]==0,"evaluations")
    for clock in ("CPU_ns","wall_ns"):
        require(sum(clocks[k+"_native_clock_"+clock] for k in gated)==
                clocks["native_clock_call_"+clock],"cost")
    table = {}
    for row in emp["rows"]:
        g,l,k = row["cohort"],row["law"],row["label"]
        require((g,l,k) not in table and not row["population_confidence_interval"]
                and row["worlds"]==(1024 if g=="pooled" else 512),"worlds")
        v = {t:tuple(map(F,row[t])) for t in METRICS}
        require(all(len(a)==2 and a[0]<=a[1] for a in v.values()),"endpoints")
        m,c,r = (v[t] for t in METRICS[:-1])
        require(v["J"]==tuple(m[i]-r[1-i]/4-c[1-i]/100 for i in (0,1)),"score")
        table[g,l,k] = v
    require(set(table)==set(product(GROUPS,LAWS,ENDPOINTS)),"all rows")
    def index(data):
        out = {(d["cohort"],d["law"],(d["candidate"],d["parent"])):d for d in data}
        require(len(data)==len(out) and set(out)==set(product(GROUPS,LAWS,PAIRS)),"all panels")
        return out
    pairs,lower = index(emp["differences"]),index(stats["summaries"])
    empirical,certified = [],[]
    record = {}
    for (g,l,(a,b)),d in pairs.items():
        s = lower[g,l,(a,b)]
        require(s["independent_observations"]==512 and not d["population_confidence_interval"],
                "independent pairs")
        x,y = table[g,l,a],table[g,l,b]
        gains = {}
        for t in METRICS:
            p,q = (x[t],y[t]) if t in ("mean","J") else (y[t],x[t])
            gains[t] = sub(p,q)
            require(gains[t]==tuple(map(F,d["improvement_intervals"][t])),"interval")
        key = "/".join((g,l,a,b))
        record[key] = gains
        ok = gate({t:v[0] for t,v in gains.items()})
        pop = gate({t:F(v) for t,v in s["lower_bounds"].items()})
        require(ok is d["empirical_joint_pass"] and pop is s["finite_sample_inequalities_pass"],"gate")
        if ok:
            empirical.append(key)
        if pop:
            certified.append(key)
    shifts = {}
    for l in LAWS:
        def relative(g,k):
            return sub(table[g,l,k]["mean"],table[g,l,"e6"]["mean"])
        alt = ENDPOINTS[1:]
        for k in alt:
            for metric in ("mean","calls"):
                a,b,p = (table[g,l,k][metric] for g in GROUPS)
                require((a[0]+b[0])/2<=p[1] and p[0]<=(a[1]+b[1])/2,"pooling")
            require(relative("pooled",k)[1]<0 and relative("ood",k)[1]<0,"loss")
            if k!="gated_adam":
                require(relative("iid",k)[1]<0,"other iid")
        x = relative("iid","gated_adam")
        y = relative("ood","gated_adam")
        lo,hi = threshold(x,y)
        # Largest possible OOD gain among all non-parent policies is negative.
        closest = max(alt,key=lambda k:relative("ood",k)[1])
        limit = x[1]/-relative("ood",closest)[1]
        shifts[l] = dict(fixed_ood_fraction=[str(lo),str(hi)],
                         fixed_ppb=[lo*10**9//1,-(-hi*10**9//1)],closest=closest,
                         iid_uplift=list(map(str,x)),ood_uplift=list(map(str,y)),
                         ood_to_iid_activation_cap=str(limit),total_activation_cap=str((1+limit)/2),
                         min_pooled_loss=str(-max(relative("pooled",k)[1] for k in alt)))
    common = [min(F(x["fixed_ood_fraction"][i]) for x in shifts.values()) for i in (0,1)]
    return dict(tip=TIP,pins=PINS,empirical=sorted(empirical),finite=sorted(certified),pairs=512,
                shift=shifts,common=list(map(str,common)),native=n,
                native_wall_ns=clocks["native_clock_call_wall_ns"],pmfs=clocks["complete_conditional_PMFs"],
                native_cpu_ns=clocks["native_clock_call_CPU_ns"],settlement=False,model_execution=False)


if __name__=="__main__":
    print(json.dumps(check(*load(*sys.argv[1:])),sort_keys=True,indent=2))
