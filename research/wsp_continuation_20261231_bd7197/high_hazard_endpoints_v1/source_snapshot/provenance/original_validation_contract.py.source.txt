"""Frozen finite-panel contract with explicit field roles; no fitting API."""
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import numpy as np
from . import admission as A

HERE, ROOT = A.HERE, A.ROOT
PARENTS, CONTROLS, PRIMARY = A.PARENTS, A.CONTROLS, A.PRIMARY
SEED_BASE, PAIRS, BOOTSTRAPS = 2026123100, 128, 2000
BOOTSTRAP_BASE = 2036123100
SEED_NAMESPACE = "posterior_nonnegative_old24_minchange_validation_v1_bd7197"
SEED_LIST_SHA = "f50c12f567b24658a6e7b29a65d4cfecd0434f409ed84f21956d85177541029f"
SCHEDULE_FILE_SHA = "228c383db28d178223d1a4ade90ca451c2d6715599134f6b855212e7de88ffd9"
SCENARIOS = (
    ("static_iid", "static", 64, .65, 0., ()),
    ("markov_iid", "markov", 64, .8, .125, ()),
    ("forced_iid", "forced", 64, .8, 0., (48,)),
    ("static_long_shift", "static", 128, .6, 0., ()),
    ("markov_high_hazard", "markov", 64, .8, .25, ()),
    ("double_switch", "forced", 96, .8, 0., (32, 80)),
)
MODES = ("erase_fast", "erase_slow", "erase_both", "reset_belief", "erase_both_reset_belief")
BASELINE_PARENTS = {
    "hcsn_fast":"hcsn_parent", "hcsn_slow":"hcsn_parent", "hcsn_equal":"hcsn_parent",
    "clock_gate":"hcsn_parent", "unknown_bayes":"hcsn_parent", "known_process_bayes":"hcsn_parent",
    "ewma_fast":"ewma_parent", "ewma_slow":"ewma_parent", "last":"hcsn_parent",
    "majority":"hcsn_parent", "uniform":"hcsn_parent",
}
fingerprint = A.fingerprint


def write_json(path, value):
    path=Path(path)
    temporary=path.with_name(path.name+".pending")
    temporary.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")
    temporary.replace(path)


def load_schedule():
    raw=(HERE/"SEED_SCHEDULE.json").read_bytes()
    if A.digest(raw)!=SCHEDULE_FILE_SHA:
        raise ValueError("Predeclared integer seed schedule changed")
    schedule=json.loads(raw)
    nested=[s["seeds"] for s in schedule["scenarios"]]
    expected=[[SEED_BASE+100000*g+j for j in range(PAIRS)] for g in range(6)]
    if nested!=expected or schedule["namespace"]!=SEED_NAMESPACE or schedule["ordered_mirrors"]!=[1,-1]:
        raise ValueError("Exactly the predeclared mirror pairs are required")
    if A.digest(json.dumps(nested,separators=(",",":")).encode())!=SEED_LIST_SHA:
        raise ValueError("Seed-list identity changed")
    for g,(s,spec) in enumerate(zip(schedule["scenarios"],SCENARIOS)):
        actual=(s["name"],s["kind"],s["length"],s["reliability"],s["hazard"],tuple(s["switches"]))
        if actual!=spec or s["index"]!=g or s["bootstrap_seed"]!=BOOTSTRAP_BASE+g or s["independent_pairs"]!=PAIRS:
            raise ValueError("A frozen scenario or bootstrap seed changed")
    return nested


def load_fields(path):
    manifest,payloads,identity=A.load_admission(path)
    arrays={}
    for archive,(relative,_) in A.ARCHIVES.items():
        expected=set(A.ARCHIVE_ARRAY_KEYS[archive])
        with np.load(io.BytesIO(payloads[relative]),allow_pickle=False) as data:
            if set(data.files)!=expected:
                raise ValueError("Exact archive array inventory required")
            for name in data.files:
                a=np.array(data[name],copy=True)
                if a.dtype!=np.dtype("<f4") or a.shape!=(2,48) or not np.isfinite(a).all():
                    raise ValueError("Finite stored little-endian two-by-48 F32 field required")
                if not np.array_equal(a[0],-a[1]):
                    raise ValueError("Stored rows must remain exactly centered")
                a.flags.writeable=False
                arrays[(archive,name)]=a
    fields={}
    for method,(archive,key,sha) in A.ARRAYS.items():
        a=arrays[(archive,key)]
        if A.digest(a.tobytes(order="C"))!=sha:
            raise ValueError("All 96 stored F32 words must match the admitted array")
        fields[method]=a
    F=Fraction.from_float
    for r in A.REPRESENTATIONS:
        parent,new=fields[PARENTS[r]],fields[PRIMARY[r]]
        if arrays[(r,r+"_prior")].tobytes(order="C")!=parent.tobytes(order="C"):
            raise ValueError("The new archive's attached parent must preserve all original 384 F32 bytes")
        if not np.array_equal(parent[:,24:],np.zeros((2,24),dtype=np.float32)):
            raise ValueError("Frozen parent must have no posterior columns")
        if not np.array_equal(new[:,24::2],-new[:,25::2]):
            raise ValueError("New q plus/minus columns must be opposite")
        effective=[F(float(new[1,j]))-F(float(new[0,j])) for j in range(48)]
        a=effective[24::2]
        if any(v<0 for v in a) or effective[25::2]!=[-v for v in a]:
            raise ValueError("New stored q effective coefficients must be nonnegative")
        check=json.loads(payloads[A.EVIDENCE[r][0]])["stored_check"]
        if a!=[Fraction(v) for v in check["effective_q_a_exact"]]:
            raise ValueError("Stored q words differ from the completed admission")
        old=[effective[j]-(F(float(parent[1,j]))-F(float(parent[0,j]))) for j in range(24)]
        if old!=[Fraction(v) for v in check["actual_old_score_update_exact"]]:
            raise ValueError("Stored old24 change differs from the completed admission")
    return fields


def method_roles():
    result={name:dict(role="fixed_baseline",parent_method=parent,full_method=name,
                      representation=("ewma" if parent==PARENTS["ewma"] else "hcsn"),ablation_mode=None)
            for name,parent in BASELINE_PARENTS.items()}
    for r in A.REPRESENTATIONS:
        for role,name in (("parent",PARENTS[r]),("fixed_old_mixed_sign_control",CONTROLS[r]),("primary_new",PRIMARY[r])):
            result[name]=dict(role=role,representation=r,parent_method=PARENTS[r],full_method=name,ablation_mode=None)
        for mode in MODES:
            result[PRIMARY[r]+"_"+mode]=dict(role="new_ablation",representation=r,
                parent_method=PARENTS[r],full_method=PRIMARY[r],ablation_mode=mode)
    return result


def cold_score_names():
    return {name for name,role in method_roles().items()
            if role["role"]!="new_ablation" and name!="known_process_bayes"}


def gate_pass(scenario,comparison):
    difference=comparison["repairs"]-comparison["regressions"]
    if comparison["mean_accuracy_change"]!=difference/(2*PAIRS):
        raise ValueError("Finite repair/regression counts do not match the paired mean")
    required=13 if scenario in ("static_iid","static_long_shift") else -5
    decision=difference>=required
    original=comparison["mean_accuracy_change"]>=(.05 if required==13 else -.02)
    if decision!=original:
        raise ValueError("The integer gate must equal the original +5pp/-2pp gate")
    return decision

def score(field, h):
    values = np.asarray(h, dtype=np.float64) @ field.astype(np.float64).T
    return float(values[1]-values[0])


def joint(bayes):
    mass = np.exp(bayes.log_weights)
    mass /= mass.sum()
    q = np.stack((mass*np.exp(-np.logaddexp(0.,-bayes.log_odds)),
                  mass*np.exp(-np.logaddexp(0.,bayes.log_odds))), axis=1).reshape(24)
    if not np.isfinite(q).all() or np.any(q<=0) or abs(float(q.sum())-1)>1e-12:
        raise ValueError("Finite interior posterior required")
    return q


def comparisons(methods):
    roles=method_roles()
    if set(methods)!=set(roles):
        raise ValueError("All and only the frozen explicit methods are required")
    pairs=[]
    for name,parent in BASELINE_PARENTS.items():
        pairs.append((name,parent))
    for r in A.REPRESENTATIONS:
        parent,control,primary=PARENTS[r],CONTROLS[r],PRIMARY[r]
        pairs.extend((primary,base) for base in (parent,control,"unknown_bayes","known_process_bayes"))
        pairs.extend((control,base) for base in (parent,"unknown_bayes","known_process_bayes"))
        pairs.extend((primary+"_"+mode,primary) for mode in MODES)
    pairs.append((PRIMARY["hcsn"],PRIMARY["ewma"]))
    if len(pairs)!=len(set(pairs)):
        raise ValueError("Comparison roles must be unique")
    return pairs


def summarize(rows, scenario_index):
    labels = np.asarray([r["label"] for r in rows])
    methods = sorted(rows[0]["scores"])
    predictions = {m:np.asarray([r["scores"][m]>0 for r in rows])*2-1 for m in methods}
    correct = {m:predictions[m]==labels for m in methods}
    indices = np.random.Generator(np.random.PCG64(BOOTSTRAP_BASE+scenario_index)).integers(
        PAIRS,size=(BOOTSTRAPS,PAIRS))
    result = dict(independent_pairs=PAIRS, episodes=2*PAIRS, methods={}, comparisons={})
    for m in methods:
        result["methods"][m] = dict(correct=int(correct[m].sum()),accuracy=float(correct[m].mean()),
            zero_scores=sum(r["scores"][m]==0 for r in rows))
    for name, base in comparisons(methods):
        a,b = correct[name],correct[base]
        delta = (a.astype(float)-b.astype(float)).reshape(PAIRS,2).mean(axis=1)
        mean = float(delta.mean())
        radius = math.sqrt(2*math.log(40)/PAIRS)
        simultaneous = math.sqrt(2*math.log(480)/PAIRS)
        result["comparisons"][name+"__vs__"+base] = dict(
            repairs=int(np.sum(~b&a)), regressions=int(np.sum(b&~a)),
            both_correct=int(np.sum(b&a)), both_wrong=int(np.sum(~b&~a)),
            mean_accuracy_change=mean, paired_accuracy_change=delta.tolist(),
            descriptive_bootstrap_95=np.quantile(delta[indices].mean(axis=1),(.025,.975),method="linear").tolist(),
            pointwise_hoeffding_95=[max(-1.,mean-radius),min(1.,mean+radius)],
            simultaneous_primary_12_hoeffding_95=(
                [max(-1.,mean-simultaneous),min(1.,mean+simultaneous)]
                if (name,base) in [(PRIMARY[r],PARENTS[r]) for r in PRIMARY] else None))
    b = np.asarray([r["scores"]["unknown_bayes"] for r in rows])
    result["bank_model_disagreement_penalty"] = {
        PRIMARY[r]:float(np.mean(abs(b)*(predictions[PRIMARY[r]]!=predictions["unknown_bayes"]))) for r in PRIMARY}
    return result
