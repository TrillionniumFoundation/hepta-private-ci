"""Independent replay of saved rational amplitude results; no model or NPZ reads."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import time

EXPECTED_RESULT="33a43e7c7cdbf4dfd563072bc6a7c105657410f05fa66c828d5f3f9e502d3e20"
EXPECTED_SOURCE="a0171a405b8594ed6464df65bad26004c03fb861ed95bc043974084801e111fe"
EXPECTED_DELIVERY="c6366ca3c3bb641a4ad93319a70a0a1a2394adc9eecb52ca6b9de41e683fb6be"
EXPECTED_INPUTS={
"field":"14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c",
"candidate":"e6d46c38ec0a88f7f6240236b22f835b1ca46bf47fb6c852d24160758e4e2429",
"fit_result":"f905a194c48b4695737f08a0361b55caa02833f93e6350a3f9c11e101701afc2",
"head_bound":"9e5ec640c6ecf5c6f67d639b3661b25c2f93ed260a102315454875af49a7f9a4"}
checks=[]
read_files={}

def ck(name, condition):
    checks.append({"name":name,"passed":bool(condition)})

def load(base, relative, expected=None):
    p=base/relative
    b=p.read_bytes()
    sha=hashlib.sha256(b).hexdigest()
    read_files[relative]={"bytes":len(b),"sha256":sha}
    if expected is not None and sha!=expected:
        raise ValueError("input identity mismatch: "+relative)
    return json.loads(b)

def frac(r):
    q=Q(int(r["numerator"]),int(r["denominator"]))
    if r["denominator"]!=str(q.denominator) or r["numerator"]!=str(q.numerator):
        raise ValueError("noncanonical rational record")
    if float(q)!=r["approximate_f64"]:
        raise ValueError("rational display differs")
    return q

def record(q):
    return {"numerator":str(q.numerator),"denominator":str(q.denominator),
            "approximate_f64":float(q)}

def replay(base):
    a=load(base,"run_v1/RESULTS.json",EXPECTED_RESULT)
    m=load(base,"SOURCE_MANIFEST.json",EXPECTED_SOURCE)
    d=load(base,"DELIVERABLE_MANIFEST.json",EXPECTED_DELIVERY)
    ex=load(base,"run_v1/EXECUTION.json")
    pre=load(base,"PREPARATION_CHECKS.json")
    source_map={}
    for f in m["files"]:
        b=(base/f["path"]).read_bytes()
        h=hashlib.sha256(b).hexdigest()
        read_files[f["path"]]={"bytes":len(b),"sha256":h}
        ck("source:"+f["path"],h==f["sha256"] and len(b)==f["size_bytes"])
        source_map[f["path"]]=h
    ck("source_count_five",len(source_map)==5)
    ck("source_before_after",a["source_before"]==a["source_after"]==source_map)
    ck("source_manifest_binding",a["source_manifest_sha256"]==EXPECTED_SOURCE)
    ck("recorded_input_before_after",a["input_before"]==a["input_after"]==EXPECTED_INPUTS)
    ck("completed_arithmetic",a["completed"] is True and a["all_exact_arithmetic_checks_passed"] is True)
    ck("candidate_identity",a["candidate_key"]=="dense_mixed" and
       a["candidate_array_sha256"]=="c1eb003c71960bb5da58512f1a02819f5f01017935ba2505a4f0e4ae451e37c9")
    ck("candidate_shape_bytes",a["coefficient_shape"]==[33,50304] and
       a["coefficient_dtype"]=="float64" and a["coefficient_bytes"]==33*50304*8)
    ck("original_failure_not_replaced",a["old_designated_primary_scientific_success"] is False and
       a["old_primary_replaced"] is False and a["new_candidate_fit"] is False)
    ck("zero_calls",all(a[k]==0 for k in
       ["model_forward_calls","new_corpus_reads","iid_arrays_read","candidate_fits","coefficient_writes"]))
    ck("no_new_actual_claim",a["new_actual_model_evaluation"] is False and
       a["actual_runtime_quality_and_distribution_acceptance_proved"] is False)
    ck("global_condition_receipt",all(v is True for v in a["global_checks"].values()))
    ck("pair_receipt_only",a["expanded_pairs_checked"]==528 and a["expanded_pair_failures"]==[])
    ck("minimum_coefficient",frac(a["minimum_nonzero_coefficient"])>=Q(1,2**256))
    rows=a["rows"]
    ck("rows33",len(rows)==33 and [r["cell"] for r in rows]==list(range(33)))
    oscs=[];reals=[];natives=[];absolutes=[];effectives=[]
    for i,r in enumerate(rows):
        mn,mx=frac(r["coefficient_min"]),frac(r["coefficient_max"])
        osc=frac(r["coefficient_oscillation"])
        realg=frac(r["real_reference_gain_upper"])
        nativeg=frac(r["native_gain_and_vector_rounding_upper"])
        real=frac(r["real_reference_oscillation_upper"])
        native=frac(r["native_pre_store_oscillation_upper"])
        absolute=frac(r["native_pre_store_absolute_coordinate_upper"])
        effective=frac(r["native_effective_oscillation_upper"])
        ck(str(i)+":signed_extrema",mn<0<mx and max(-mn,mx)<=64)
        ck(str(i)+":oscillation",osc==mx-mn)
        ck(str(i)+":positive_gains",realg>0 and 0<nativeg<4)
        ck(str(i)+":real_product",real==realg*osc)
        ck(str(i)+":native_product",native==nativeg*osc)
        ck(str(i)+":absolute_product",absolute==nativeg*max(-mn,mx) and absolute<256)
        ck(str(i)+":condition_receipts",all(v is True for v in r["checks"].values()))
        oscs.append(osc);reals.append(real);natives.append(native)
        absolutes.append(absolute);effectives.append(effective)
    ceiling=math.ceil(max(absolutes))
    M=Q(513+ceiling)
    eps=M/Q(2**53)+Q(1,2**1074)+(M+1)/Q(2**24)+Q(1,2**149)
    ck("coordinate_ceiling",ceiling==a["coordinate_ceiling_for_addition_envelope"])
    ck("store_error",eps==frac(a["per_coordinate_two_stage_store_error_upper"]))
    ck("addition_envelope",M/Q(2**53)+Q(1,2**1074)<1)
    for i,(native,effective) in enumerate(zip(natives,effectives)):
        ck(str(i)+":two_endpoint_store_error",effective==native+2*eps)
    for key,computed in [
       ("maximum_coefficient_oscillation",max(oscs)),
       ("maximum_real_reference_oscillation_upper",max(reals)),
       ("maximum_native_pre_store_absolute_coordinate_upper",max(absolutes)),
       ("maximum_native_effective_oscillation_upper",max(effectives))]:
        ck(key,frac(a[key])==computed)
    G=max(1,math.ceil(max(effectives)))
    ck("G18_recomputed",G==18==a["global_native_oscillation_integer_upper"])
    ck("G17_not_inherited",a["old_scalar_G17_reused"] is False and
       a["G17_covers_new_computed_upper"] is False and 17<max(effectives)<=18)
    nd=a["iid_zero_hit_design_arithmetic_only"]
    n=nd["minimum_n"];den=100*G
    passed=lambda k:20*pow(den-1,k)<=pow(den,k)
    ck("sample_n5391",n==5391 and nd["denominator"]==den)
    ck("exact_n_passes",passed(n) and nd["selected_n_passes"] is True)
    ck("exact_previous_fails",not passed(n-1) and nd["previous_n_fails"] is True)
    ck("exact_5092_fails",not passed(5092) and nd["old_5092_sufficient_at_this_G"] is False)
    ck("no_new_observations",nd["new_observed_samples"]==nd["existing_iid_arrays_read"]==0)
    # Root enclosure by integer powers: no floating logarithms or exp.
    scale=10**16
    pl=Q(5881483149504,scale);pu=Q(5881483149505,scale)
    ck("pU_exact_lower_enclosure",20*pow(scale-pl.numerator*(scale//pl.denominator),5092)>=pow(scale,5092))
    ck("pU_exact_upper_enclosure",20*pow(scale-pu.numerator*(scale//pu.denominator),5092)<=pow(scale,5092))
    ck("G18_upper_limit_exceeds_001",18*pl>Q(1,100))
    ck("G17_upper_limit_below_001",17*pu<Q(1,100))
    display=d["old5092_comparison_display_only"]
    ck("display_pU_enclosed",float(pl)<=display["pU_approx"]<=float(pu))
    ck("display_G18_enclosed",float(18*pl)<=display["G18_times_pU_approx"]<=float(18*pu))
    ck("display_G17_enclosed",float(17*pl)<=display["G17_times_pU_approx"]<=float(17*pu))
    ck("two_preparation_groups",len(pre["groups"])==2 and pre["all_checks_passed"] is True
       and all(all(v is True for v in g.values()) for g in pre["groups"]))
    ck("execution_source",ex["source_manifest_sha256"]==EXPECTED_SOURCE and
       ex["source_commit"]==d["source_commit"]=="d3d0cf05378ac502b90d44c75bab07d20f5b7516")
    ck("two_recorded_terminal_jobs",len(ex["jobs"])==2 and all(
       j["status"]["exit_code"]==0 and j["status"]["state"]=="succeeded" and
       j["status"]["timed_out"] is False and j["status"]["automatic_retry"] is False and
       j["status"]["output_complete"] is True and j["status"]["output_durable"] is True for j in ex["jobs"]))
    for f in d["files"]:
        if f["path"] in read_files:
            ck("delivery:"+f["path"],read_files[f["path"]]==
               {"bytes":f["size_bytes"],"sha256":f["sha256"]})
    return {"G":G,"minimum_fixed_zero_hit_n":n,
       "maximum_native_effective_oscillation_upper":record(max(effectives)),
       "pU5092_enclosure":{"lower":record(pl),"upper":record(pu)},
       "G18_times_pU5092_enclosure":{"lower":record(18*pl),"upper":record(18*pu)},
       "G17_times_pU5092_enclosure":{"lower":record(17*pl),"upper":record(17*pu)},
       "interval_meaning":"Enclosure of the conditional 95% statistical upper limit; not a lower bound on actual population loss.",
       "scope":["Saved rational rows recomputed without original helpers or NPZ access.",
          "Original coefficient extrema, geometry and head-norm truth rely on bound-input checker receipts and prior source review.",
          "Recorded source/input identities match the frozen source constants; original NPZ archives were not reopened.",
          "No new distribution observations, model execution, fitting, or reinterpretation of the old failed designated primary."]}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    if a.output.exists():
        raise SystemExit("output exists; no overwrite or retry")
    t0,c0=time.perf_counter(),time.process_time()
    result={"schema":"dense_amplitude_independent_saved_result_review_v1",
            "model_calls":0,"optimization_calls":0,"NPZ_archives_read":0,
            "new_samples":0,"new_corpus_reads":0}
    try:
        result["arithmetic"]=replay(a.root)
        result["completed"]=True
    except Exception as e:
        result.update(completed=False,error_type=type(e).__name__,error=str(e))
    result.update(checks=checks,checks_passed=sum(x["passed"] for x in checks),
                  checks_total=len(checks),files_read=read_files,
                  wall_seconds=time.perf_counter()-t0,cpu_seconds=time.process_time()-c0)
    result["all_checks_passed"]=result["completed"] and bool(checks) and all(x["passed"] for x in checks)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
    print(json.dumps({"completed":result["completed"],"passed":result["all_checks_passed"],
                      "checks_passed":result["checks_passed"],"checks_total":len(checks),
                      "sha256":hashlib.sha256(a.output.read_bytes()).hexdigest()}))
    return 0 if result["all_checks_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
