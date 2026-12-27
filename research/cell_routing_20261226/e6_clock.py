"""Rebuild the public five-arm clock study and bound all constant two-cohort routers."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from e6_prices import PARTS,interval,joint

PINS = {
    "CLOCK_NATIVE_PUBLIC_RECEIPT.json": "78d7287ff4a199fe9f5d0ed4c1c244333e72ae21a52477e329fe4d44fc5334c0",
    "CLOCK_RUN_PUBLIC_RECEIPT.json": "152d0fec1d2210c79980bf90386dac414c37d31e8ba81d91e3aa883209e6dc6e",
    "INDEPENDENT_CLOCK_AUDIT.public.json": "4266f0644e9516ad6f6762489d8fba587b4237ae320b7f42a0441cab6999c3cc",
    "EMPIRICAL_POOLED_ENCLOSURES.json": "29af9643ffb7593b42af75d0c7d7afb1f2a6745ff87dc50188667bf4b77780fd",
    "GATED_ADAM.json": "1a895404c1c3b025e8820cd584cab0dad9eb0a81c87c3367795eb9d0adbf85d3",
    "GATED_DIRECT.json": "07c38ab5696d0237c5e483453c78f396d911f7ffd79cfa337b0617a249870548",
    "PAIRED_STATISTICS.json": "182e7f430c4d023eae134a5be1d536700d61f6c3409bf75dbb76aa3fac675f60",
    "THREE_STUDY_ERROR_BUDGET.json": "da878866b8f133c0cd0ee1e3e22701c93e4f3a4656bb1aaa898aa37913eeda64",
    "verify_three_study_error_budget.py": "cb696012ce4820cd0055807712f907df35922324968576872d33eaccafbdcae6"
}
ARMS = ("e6","direct","adam","gated_direct","gated_adam")
LAWS = ("learned","independent")
COHORTS = ("iid","ood","pooled")
PAIRS = (("gated_direct","e6"),("gated_adam","e6"),("gated_direct","gated_adam"),
         ("gated_direct","direct"),("gated_adam","adam"))


def need(x,label):
    if not x:
        raise ValueError(label)


def load(root):
    files = {}
    for name,pin in PINS.items():
        b = (root/name).read_bytes()
        need(sha256(b).hexdigest()==pin,name)
        if name.endswith(".json"):
            files[name] = json.loads(b)
    return files


def totals(d):
    n = d["CLOCK_NATIVE_PUBLIC_RECEIPT.json"]
    run = d["CLOCK_RUN_PUBLIC_RECEIPT.json"]
    review = d["INDEPENDENT_CLOCK_AUDIT.public.json"]
    stats = d["PAIRED_STATISTICS.json"]
    for key in ("GATED_ADAM","GATED_DIRECT","EMPIRICAL_POOLED_ENCLOSURES","PAIRED_STATISTICS"):
        name = key+".json"
        need(PINS[name]==review["source_pins"][name],"source linkage")
    qual = n["qualification"]
    need(qual["native_calls"]==3*7*7+qual["invalid_clock_cases"]+qual["additional_payload_cases"]==255 and
         "observations" not in qual and n["independent_qualification_observation_checks"]==255,
         "native public scope")
    need(run["worlds"]==1024 and run["candidate_frozen_unix_ns"]<run["holdout_started_unix_ns"] and
         run["model_updates"]==run["checkpoint_writes"]==run["old_holdout_reads"]==0 and
         not run["production_eligible"] and set(run["policies"])==set(ARMS),"design")
    for arm in ARMS[3:]:
        name = arm.upper()+".json"
        m = d[name]
        need(m["policy"]==arm and m["target_tick"]==4 and
             m["candidate_checkpoint"]==run["policies"][arm[6:]] and
             m["parent_checkpoint"]==run["policies"]["e6"] and
             m["clock_kernel"]["sha256"]==qual["native_artifact_sha256"] and
             m["clock_core"]["sha256"]==qual["core_file_sha256"] and
             run["policies"][arm]["sha256"]==PINS[name],"bindings")
    need(all(stats["binding"]["candidate_bindings"][a]==run["policies"][a] for a in ARMS[1:]),"models")
    c = run["counts"]
    need(c["complete_conditional_PMFs"]==run["complete_conditional_PMFs"]==5*2*1024 and
         c["native_clock_gate_returns"]==c["native_clock_gate_attempts"]==
         c["gated_candidate_full_word_checks"]+c["gated_parent_full_word_checks"]==
         review["full_prediction_identity_checks"]==15390 and
         c["gated_candidate_full_word_checks"]==2048 and c["gated_parent_full_word_checks"]==13342 and
         run["gated_full_prediction_word_mismatches"]==review["prediction_word_mismatches"]==0,"coverage")
    for a in ARMS:
        need(c[a+"_full_Actor_predict_attempts"]==c[a+"_full_Actor_predict_returns"],"returns")
    need(sum(c[a+"_full_Actor_predict_returns"] for a in ARMS)==c["policy_callback_returns"]==38118 and
         c["gated_reference_full_Actor_returns"]==66 and
         c["repeated_role_state_word_identities"]+66==15390,"extra forwards")
    out = {}
    for clock in ("CPU","wall"):
        tail = "_"+clock+"_ns"
        nested = sum(c[l+"_"+a+"_PMF"+tail] for a,l in product(ARMS,LAWS))
        actor = sum(c[a+"_full_Actor_predict"+tail] for a in ARMS)
        gate = sum(c[a+"_native_clock"+tail] for a in ARMS[3:])
        extra = sum(c[a+"_reference_replay"+tail] for a in ARMS[3:])
        pmf = c["complete_PMF_including_Actor"+tail]
        need(pmf>=nested>=actor+gate+extra and actor==c["full_Actor_predict"+tail] and
             gate==c["native_clock_call"+tail] and extra==c["gated_reference_full_Actor"+tail],"budget")
        out[clock] = dict(pmf=pmf,nested=nested,outside_arm_windows=pmf-nested,
                          actor=actor,gate=gate,extra=extra,remainder=pmf-actor-gate-extra)
    need(out["CPU"]["remainder"]==round(1e9*run["clocks"][
        "PMF_flow_callbacks_excluding_predict_native_and_reference_CPU_seconds"]),"CPU")
    need(review["stored_f64_words_compared_per_prediction"]==53 and
         review["unique_f64_values_per_prediction"]==50,"payload")
    return dict(nanoseconds=out,stored_words=15390*53,unique_per_record_sum=15390*50,
                qualification_observations_independently_read=0)


def empirical(files):
    report = files["EMPIRICAL_POOLED_ENCLOSURES.json"]
    stats = files["PAIRED_STATISTICS.json"]
    need(report["pairs"]==stats["pairs"]==512 and
         stats["binding"]["family_size"]==stats["interval_coordinates"]==15150,"sampling")
    ref = {}
    for r in report["rows"]:
        key = r["law"],r["cohort"],r["label"]
        values = {p:tuple(map(F,r[p])) for p in PARTS}
        need(not r["population_confidence_interval"] and r["worlds"]==(1024 if key[1]=="pooled" else 512)
             and all(len(row)==2 and row[0]<=row[1] for row in values.values()),"enclosures")
        for i in range(2):
            need(values["J"][i]==values["mean"][i]-values["risk"][1-i]/4-
                 values["calls"][1-i]/100,"objective")
        ref[key] = values
    need(len(ref)==len(report["rows"])==30 and set(ref)==set(product(LAWS,COHORTS,ARMS)),"arm grid")
    for l,a in product(LAWS,ARMS):
        for p in ("mean","calls"):
            avg = tuple((x+y)/2 for x,y in zip(ref[l,"iid",a][p],ref[l,"ood",a][p],strict=True))
            z = ref[l,"pooled",a][p]
            need(max(z[0],avg[0])<=min(z[1],avg[1]),"cohort pooling")
        need(ref[l,"pooled",a]["risk"][1]>=(ref[l,"iid",a]["risk"][0]+ref[l,"ood",a]["risk"][0])/2,
             "tail consistency")

    def ident(r):
        return tuple(r[k] for k in ("law","cohort","candidate","parent"))
    indexed = {ident(r):r for r in stats["summaries"]}
    need(set(indexed)=={(l,g,a,b) for l,g in product(LAWS,COHORTS) for a,b in PAIRS}
         and len(indexed)==len(stats["summaries"])==len(report["differences"])==30,"comparisons")
    rows = {}
    for r in report["differences"]:
        l,g,a,b = k = ident(r)
        observed = indexed.pop(k)
        delta = difference(ref,l,g,a,b)
        need(not any(r["identity"].values()) and
             all(delta[p]==tuple(map(F,r["improvement_intervals"][p])) for p in PARTS),"improvement")
        expected = joint({p:delta[p][0] for p in PARTS})
        valid = joint({p:F(observed["lower_bounds"][p]) for p in PARTS})
        need(r["empirical_joint_pass"]==expected and observed["finite_sample_inequalities_pass"]==valid
             and observed["independent_observations"]==512,"joint rule")
        rows["/".join(k)] = dict(empirical=expected,finite=valid,
                                   improvement={p:interval(*delta[p]) for p in PARTS})
    need(not indexed and sum(r["empirical"] for r in rows.values())==4 and
         not any(r["finite"] for r in rows.values()),"totals")
    return ref,rows


def difference(ref,l,g,a,b="e6"):
    if a==b:
        return {p:(F(),F()) for p in PARTS}
    out = {}
    for p in PARTS:
        x,y = (a,b) if p in ("mean","J") else (b,a)
        u,v = ref[l,g,x][p],ref[l,g,y][p]
        out[p] = (u[0]-v[1],u[1]-v[0])
    return out


def selectivity(ref):
    by_law = {}
    for l in LAWS:
        pool = {a:difference(ref,l,"pooled",a) for a in ARMS[1:]}
        need(all(t["mean"][1]<0 for t in pool.values()),"any fixed pooling")
        x = max(difference(ref,l,"iid",a)["mean"][1] for a in ARMS[1:])
        y = max(difference(ref,l,"ood",a)["mean"][1] for a in ARMS[1:])
        need(x>0>y,"separation")
        ratio = -x/y
        by_law[l] = dict(max_ood_to_iid=str(ratio),max_activation=str((1+ratio)/2),
                         pooled={a:{p:interval(*row[p]) for p in PARTS} for a,row in pool.items()})
    return by_law


def bound(ref):
    # The 25 vertices are pure choices in each cohort, selected before seeing the world.
    vertices = {}
    for u,v in product(ARMS,repeat=2):
        vec = []
        for p,l in product(("mean","calls"),LAWS):
            a = difference(ref,l,"iid",u)[p]
            b = difference(ref,l,"ood",v)[p]
            vec.append(tuple((x+y)/2 for x,y in zip(a,b,strict=True)))
        vertices[u,v] = vec
    d,g = ("direct","e6"),("gated_adam","e6")
    first,second = vertices[d],vertices[g]
    # Primal: keep both means nonnegative on lower endpoints.
    weight = second[0][0]/(second[0][0]-first[0][0])
    achieved = [weight*x[0]+(1-weight)*y[0] for x,y in zip(first,second,strict=True)]
    lower = min(achieved[2:])
    need(0<weight<1 and min(achieved[:2])>=0 and lower>0,"primal")
    # Dual: price the learned-law mean constraint against independent-law call savings.
    slope = (first[3][1]-second[3][1])/(second[0][1]-first[0][1])
    value = {"/".join(k):z[3][1]+slope*z[0][1] for k,z in vertices.items()}
    upper = max(value.values())
    tight = [k for k,r in value.items() if r==upper]
    need(slope>=0 and set(tight)=={"/".join(d),"/".join(g)} and
         0<=upper-lower<F(1,10**22),"dual certificate")
    return dict(direct_iid=str(weight),gated_adam_iid=str(1-weight),ood="e6",
                guaranteed_vector=list(map(str,achieved)),price=str(slope),upper=str(upper),
                attainers=tight,slacks={k:str(upper-v) for k,v in value.items()},
                enclosure=interval(lower,upper),gap=str(upper-lower))


def budget(b):
    need(b["source_sha256"]==PINS["verify_three_study_error_budget.py"],"error source")
    allowance = F()
    for row,n,t in zip(b["rows"],(9090,15150,21210),(14,15,15),strict=True):
        value = F(1)
        for k in range(24,0,-1):
            value = 1+value*F(t,k)
        fee = F(row["allocated_failure_allowance"])
        need(row["coordinates"]==n and fee==F(1,60) and row["fixed_log_factor"]==t and
             value==F(row["exp_positive_partial_sum"]) and value>2*n/fee,"series")
        allowance+=fee
    need(allowance==F(b["combined_failure_allowance"])==F(1,20),"three-family budget")
    return str(allowance)


def audit(root):
    data = load(root)
    reference,results = empirical(data)
    return dict(comparisons=results,cost=totals(data),separation=selectivity(reference),
                call_saving=bound(reference),conditional_error=budget(data["THREE_STUDY_ERROR_BUDGET.json"]))


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
