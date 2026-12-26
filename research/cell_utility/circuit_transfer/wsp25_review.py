"""Audit public Actor counters, classification counts and risk-mixture arithmetic."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha1,sha256
from itertools import product
import json
from pathlib import Path
import sys

import wsp24_review as last
from wsp24_review import METRICS, require

MAIN="113d455d8a9c2365f1a107788b589d474d428015"
PUBLICATION="36900fda71c1f65781d8121210d795c19662207d1761830528519e6b51770a82"
INVENTORY="1345f455ed361ba9eb2067995bacf71bbfc7e61bf8b5e8ad571a3acd01ff0f5d"
ACTOR="e6_full_actor_bias_local_event_v2/public_actual_q1/PUBLIC_RESULT.json"
PARETO="e6_shared_bias_train_pareto_diagnostic_v1/run_q1/RESULT.json"
EVAL="e6_fresh_holdout_prepare_v1/"
EXEC=EVAL+"actual_execution_v1/"
LAWS=("learned","independent")
SAMPLES=("iid","ood","pooled")
LABELS=("e6","candidate")


def materials(folder):
    raw=(folder/"MILESTONE_25_PUBLICATION.json").read_bytes()
    require(sha256(raw).hexdigest()==PUBLICATION,"manifest")
    records=json.loads(raw)["files"]
    index={e["path"]:e for e in records}
    require(len(index)==len(records)==68,"publication size")
    text="".join(f"{index[k]['git_blob']} {k}\n" for k in sorted(index))
    require(sha256(text.encode()).hexdigest()==INVENTORY,"inventory")
    def read(name):
        data=(folder/name).read_bytes()
        e=index[name]
        require(len(data)==e["bytes"] and sha256(data).hexdigest()==e["sha256"] and
                sha1(b"blob %d\0"%len(data)+data).hexdigest()==e["git_blob"],"projection")
        return json.loads(data)
    return read


def sub(a,b):
    return a[0]-b[1],a[1]-b[0]


def plus(a,b):
    return a[0]+b[0],a[1]+b[1]


def mul(a,x):
    return tuple(sorted((x*a[0],x*a[1])))


def avg(a,b):
    return mul(plus(a,b),Q(1,2))


def metric(row):
    result={k:tuple(map(Q,row[k])) for k in METRICS}
    require(all(len(v)==2 and v[0]<=v[1] for v in result.values()),"enclosure")
    return result


def value(m,direction):
    require(direction in (-1,1),"direction")
    return plus(m["mean"],plus(mul(m["risk"],Q(direction,4)),mul(m["calls"],Q(direction,100))))


def display(x):
    # Round outward to 12 decimal places, retaining strict signs and enclosure.
    return [x[0]*10**12//1,-(-x[1]*10**12//1)]


def actors(v,n):
    require(v["passed"] and v["complete_worlds"]==128 and sum(v["positive_rows_by_tick"])==
            v["complete_rows"]==1386 and v["identities"]["candidate"]==n,"actor rows")
    c=v["counters"]
    for label in ("candidate","parent"):
        for method in ("full_Actor_predict","original_argmax"):
            for step in ("attempts","returns"):
                require(c[f"{label}_{method}_{step}"]==1386,"forward counts")
        require(c[label+"_four_output_words_verified"]==4*1386,"outputs")
    require(c["prefix_preserving_actions_verified"]==c["state_pairs_verified"]==1386 and
            v["gates"]["full_Actor_equivalence_verified"] is True,"claims")
    return dict(states=1386,actor_predictions=2772,verified_words=11088,weights_replayed=False)


def counts(v,baseline):
    categories=Counter()
    front=[]
    rows=v["all_classifications"]
    require(len(rows)==v["curve_cells"]==887 and v["radius_feasible_cells"]==885,"scope")
    for i,row in enumerate(rows):
        require(row["cell_index"]==i and row["within_predeclared_radius"]==(i<885),"radius")
        weak=all(row[key] for key in ("mean_ge","risk_le","calls_le"))
        strict=weak and row["J_gt"]
        require(weak==row["weak_component_pareto"] and strict==row["component_pareto_and_strict_J"],
                "classification")
        if i<885:
            categories.update({k:int(row[k]) for k in v["counts"]})
            if strict:
                front.append(i)
    require(categories==v["counts"] and front==[v["best_pareto_cell"]]==[1] and
            v["original_selected_cell"]==160 and not v["adoption_authorized"],"frontier")
    score=last.readpoint(v["best_pareto_saved_metrics"])
    delta=[a-b for a,b in zip(score,baseline,strict=True)]
    require(delta[0]>0 and delta[1]==0 and delta[2]<0 and delta[3]>0,"pareto entry")
    return dict(counts=dict(categories),strict=front,
                first_delta={k:display((x,x)) for k,x in zip(METRICS,delta,strict=True)},
                full_curve_reconstructed=False)

def effects(raw):
    require(raw["pairs"]==1024 and raw["worlds"]==2048 and not raw["production_eligible"],"units")
    rows={}
    for row in raw["rows"]:
        k=row["cohort"],row["law"],row["label"]
        m=metric(row)
        require(k not in rows and m["J"]==value(m,-1) and not row["population_confidence_interval"]
                and row["worlds"]==(2048 if k[0]=="pooled" else 1024),"objective")
        rows[k]=m
    require(set(rows)==set(product(SAMPLES,LAWS,LABELS)),"reference keys")
    delta={}
    for item in raw["differences"]:
        group=item["cohort"],item["law"]
        p,c=[rows[group+(label,)] for label in LABELS]
        d=metric(item["intervals"])
        for k in METRICS:
            expected=sub(c[k],p[k]) if k in ("mean","J") else sub(p[k],c[k])
            require(d[k]==expected,"difference")
        require(group not in delta and d["J"]==value(d,1) and not item["population_quality_claim"],
                "difference identity")
        require(d["mean"][1]<0 and min(d[k][0] for k in ("risk","calls"))>0,"components")
        delta[group]=d
    require(set(delta)==set(product(SAMPLES,LAWS)),"contrast keys")
    return rows,delta


def crossing(d):
    # price must exceed -(mean + risk/4) / calls when risk and calls are improvement oriented.
    a,b=plus(d["mean"],mul(d["risk"],Q(1,4)))
    require(d["calls"][0]>0,"monotone price")
    ratios=[-x/y for x,y in product((a,b),d["calls"])]
    return min(ratios),max(ratios)


def mixtures(rows,delta,law):
    gaps={}
    for label in LABELS:
        a,b,c=[rows[cohort,law,label] for cohort in SAMPLES]
        for k in ("mean","calls"):
            diff=sub(c[k],avg(a[k],b[k]))
            require(diff[0]<=0<=diff[1],"linear component")
        gap=sub(c["risk"],avg(a["risk"],b["risk"]))
        require(gap[0]>0,"observed CVaR gap")
        gaps[label]=gap
    a,b,c=[delta[cohort,law] for cohort in SAMPLES]
    approx=avg(a["J"],b["J"])
    optimism=sub(approx,c["J"])
    theory=mul(sub(gaps["candidate"],gaps["e6"]),Q(1,4))
    # The computed intervals share inputs. Verify overlap, without asserting independence.
    require(optimism[0]>0 and max(optimism[0],theory[0])<=min(optimism[1],theory[1]),"mixture correction")
    return {k:display(x) for k,x in dict(parent_gap=gaps["e6"],candidate_gap=gaps["candidate"],
               naive_J=approx,pooled_J=c["J"],overstatement=optimism).items()}


def confidence(paired,binding,public):
    require(paired["binding"]==binding and binding["family_size"]==paired["interval_coordinates"]==3030
            and paired["pairs"]==1024 and paired["counts"]==dict.fromkeys(SAMPLES,1024) and
            binding["actual_pair_square_includes_cross_term"],"paired units")
    require(binding["confidence_failure_alpha"]==public["confidence_failure_alpha"]=="1/20" and
            public["confirmation_status"]=="INCONCLUSIVE" and not paired["current_population_qualification"]
            and not public["production_adoption"],"adoption")
    visible={(q["cohort"],q["law"]):q for q in public["simultaneous_improvement_bounds"]}
    checked={}
    for item in paired["summaries"]:
        k=item["cohort"],item["law"]
        a={key:Q(x) for key,x in item["lower_bounds"].items()}
        require(a["J"]==a["mean"]+a["risk"]/4+a["calls"]/100 and
                item["independent_observations"]==1024,"lower bound")
        ok=(a["J"]>0 and min(a[x] for x in ("mean","risk","calls"))>=0)
        require(ok==item["finite_sample_inequalities_pass"]==visible[k]["all_components_pass"] and
                visible[k]["improvement_lower_bounds"]=={key:float(x) for key,x in a.items()},"reported gate")
        require(k not in checked,"duplicate")
        checked[k]=dict(passed=ok,positive=[s for s in METRICS if a[s]>0],
                        lower={s:display((a[s],a[s])) for s in METRICS})
    require(set(checked)==set(visible)==set(product(SAMPLES,LAWS)) and
            all(not checked["pooled",law]["passed"] for law in LAWS),"summary coverage")
    return {"_".join(k):v for k,v in checked.items()}


def audit(folder,prior):
    read=materials(folder)
    parent=last.audit(prior)
    identity=parent["proposal_id_reported"]
    public=read(EVAL+"actual_public_v1/PUBLIC_RESULT.json")
    binding=read(EXEC+"STATISTICAL_BINDING.json")
    require(identity==public["candidate_identity"]==binding["candidate_bindings"]["candidate"] and
            public["pairs"]==1024 and public["worlds"]==2048 and public["PMFs"]==8192,"binding")
    initial=json.loads((prior/last.ITEM).read_bytes())
    baseline=last.readpoint(initial["baseline_metrics"])
    rows,delta=effects(read(EXEC+"EMPIRICAL_POOLED_ENCLOSURES.json"))
    confidence_checks=confidence(read(EXEC+"PAIRED_STATISTICS.json"),binding,public)
    contrasts={}
    for key,d in delta.items():
        contrasts["_".join(key)]={k:display(v) for k,v in dict(d,break_even=crossing(d)).items()}
    return dict(main=MAIN,publication=PUBLICATION,inventory=INVENTORY,units="enclosures x 1e-12",
                actor=actors(read(ACTOR),identity),pareto=counts(read(PARETO),baseline),
                mixtures={law:mixtures(rows,delta,law) for law in LAWS},effects=contrasts,
                paired=confidence_checks,raw_moments_recomputed=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
