"""Read saved main630 results only. No native binary, model, solver, ODE or matrix exponential execution."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,statistics,time
ROOT=Path(__file__).resolve().parent
SRC=ROOT/"source"
H=SRC/"tools/hcsn"
def read(p):return json.loads(p.read_text())
def require(v,m):
    if not v:raise ValueError(m)
def digest(b):return hashlib.sha256(b).hexdigest()
def q(v):return F(int(v["n"],16),int(v["d"],16))
def matrix(v):return [[q(x) for x in row] for row in v]
def interval(s):
    a,b=s.strip("[]").split(",")
    return F(a.strip()),F(b.strip())
start=time.perf_counter()
ids=read(ROOT/"IDENTITIES.json")
for item in ids:
    b=(SRC/item["path"]).read_bytes()
    require(len(b)==item["bytes"] and digest(b)==item["sha256"],"original bytes "+item["path"])
    require(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==item["git_blob"],"git blob")
report={"source_main":"63013c416ce53a464de2d071e6891b1d03b87e1d","identified_files":len(ids),
        "identified_bytes":sum(v["bytes"] for v in ids),"new_model_calls":0,"new_native_calls":0,
        "new_solver_calls":0,"new_ODE_calls":0,"matrix_exponentials_recomputed":False}
v=read(H/"hia_gaussian_fixed_20261230_r2/PAIRED_LATENCY.json")
for name,row in v["cases"].items():
    values=row["raw_batch_ns"];n=row["samples"]
    require(len(values)==row["repetitions"]==9 and n==2048,"fixed timing sample")
    require(statistics.median(values)/n==row["median_ns_per_scalar"],"stored median")
    require(min(values)/n==row["minimum_ns_per_scalar"] and max(values)/n==row["maximum_ns_per_scalar"],"stored extrema")
    require(statistics.median(abs(x-statistics.median(values)) for x in values)==row["median_absolute_deviation_batch_ns"],"stored MAD")
med=lambda name:v["cases"][name]["median_ns_per_scalar"]
for kind,library in [("cdf","scipy_cdf_scalar"),("derivative","numpy_density_scalar")]:
    expected={"old_over_new_public":med("old_"+kind+"_public")/med("new_"+kind+"_public"),
              "old_over_new_u64_abi":med("old_"+kind+"_u64_abi")/med("new_"+kind+"_u64_abi"),
              "new_over_library_public":med("new_"+kind+"_public")/med(library),
              "old_over_library_public":med("old_"+kind+"_public")/med(library)}
    require(expected==v["ratios"][kind],"paired timing ratios")
num=read(H/"hia_gaussian_fixed_20261230_r2/NATIVE_NUMERICS.json")
require(num["acceptance"] and all(num["checks"].values()) and len(num["checks"])==7,"original native status")
report["hia"]={"timing_rows_reconstructed":len(v["cases"]),"ratios":v["ratios"],
               "original_native_checks":7,"original_native_calls":num["native_calls"],
               "new_native_execution":False,"scope":v["scope"]}
v=read(H/"first_passage_reset_20261230_r2/RESULTS.json")
require(v["accepted"] and len(v["panel"])==13 and len(v["checks"])==10 and all(v["checks"].values()),"first-passage status")
worst=F(0)
for panel in v["panel"]:
    r=panel["interval"];require(r["status"]=="accepted" and r["cutoff"]==24,"fixed first-passage cutoff")
    for name in v["labels"]:
        lo,hi=interval(r["enclosures"][name]);x=F(r["outputs"][name]);bound=F(r["absolute_error_upper"][name])
        require(lo<=hi and max(abs(x-lo),abs(x-hi))<=bound<=F(1,10**12),"serialized interval and returned F64 error")
        worst=max(worst,bound)
    require(r["outputs"]["m_t"]==r["outputs"]["j"],"count derivative is intensity")
    require(panel["reference"]["passed"],"original high precision comparison")
require(all(x["passed"] for x in v["negative_controls"].values()),"original negative controls")
report["first_passage"]={"serialized_scalar_error_bounds_checked":130,"maximum_f64_error_upper":float(worst),
 "original_counts":v["counts"],"original_seconds":v["elapsed_seconds"],"underlying_enclosure_not_recomputed":True}
v=read(H/"feature_fast_inverse_20261230_r2/results/RESULTS.json")
require(v["accepted"] and all(v["checks"].values()) and len(v["checks"])==10 and not v["truth_files_accessed"],"fast inverse status")
summaries=[];total_strict=total_fast=0
for mode in v["modes"]:
    require(len(mode["results"])==7 and len(mode["summary"])==7,"fast complete targets")
    for wrapped,summary in zip(mode["results"],mode["summary"]):
        row=wrapped["result"]
        require(wrapped["name"]==summary["name"] and row["status"]==summary["status"],"fast row binding")
        if summary["accepted"]:
            lo,hi=interval(row["root_distance_upper"])
            require(lo<=hi<=F(1,10**10) and row["updates"]==2,"original strict root bound")
            require(F(summary["root_distance_simple_upper"])>=hi,"outward displayed bound")
        else:
            require(row["updates"]==0 and row["status"] in ("self_map_not_verified","proved_no_root_in_box"),"admission controls")
    require(sum(x["accepted"] for x in mode["summary"])==5,"five positive targets")
    require(len(mode["strict_calls"])==mode["strict_completed_calls"] and len(mode["fast_calls"])==mode["fast_completed_calls"],"complete strict/fast logs")
    total_strict+=mode["strict_completed_calls"];total_fast+=mode["fast_completed_calls"]
    summaries.append({"mode":mode["mode"],"seconds_including_shared_centers":mode["seconds_including_shared_centers"],
       "strict":mode["strict_completed_calls"],"fast":mode["fast_completed_calls"],
       "maximum_root_distance":max(x["root_distance_simple_upper"] or 0 for x in mode["summary"])})
negative=v["negative_control"];row=negative["result"]
require(row["status"]=="rejected_by_strict_residual" and not row["applied"],"biased proposal refused")
require(all(F(x)==0 for x in row["committed_coordinates"]),"biased proposal not applied")
require(F(row["root_distance_simple_upper"])>F(1,10**10) and F(negative["approximate_preconditioned_endpoint_residual"])<F(1,10**10),"apparent fast residual cannot replace strict bound")
total_strict+=negative["strict_completed_calls"];total_fast+=negative["fast_completed_calls"]
require(total_strict==v["strict_completed_requests"]==v["strict_attempted_requests"]==25,"25 original strict calls")
require(total_fast==v["fast_completed_requests"]==v["fast_attempted_requests"]==15,"15 original fast calls")
report["fast_inverse"]={"modes":summaries,"negative_strict_bound":row["root_distance_simple_upper"],
 "negative_apparent_fast_residual":negative["approximate_preconditioned_endpoint_residual"],
 "original_scientific_seconds":v["runtime_seconds"],"source":v["source_commit"],"new_queries":0}
u=SRC/"research/ndu_portfolio_continuation_20261229/uniformization41_actual_v3/originals/actual/science"
rows=[]
for cp in sorted((u/"comparison").glob("*.json")):
    comp=read(cp)
    for kind in ("candidate","reference"):
        b=(u/comp[kind]["path"]).read_bytes();require(len(b)==comp[kind]["bytes"] and digest(b)==comp[kind]["sha256"],"uniformization original binding")
    candidate=read(u/comp["candidate"]["path"])["result"];reference=read(u/comp["reference"]["path"])["result"]
    p,f=matrix(candidate["transition"]),matrix(candidate["direction"])
    pk,fk=matrix(reference["transition_center"]),matrix(reference["direction_center"])
    require(all(min(row)>=0 and sum(row)==1 for row in p) and all(sum(row)==0 for row in f),"stochastic and zero-mass matrices")
    z=q(reference["z"]);h=q(candidate["horizon"]);dnorm=q(reference["d_norm"])
    ep=z**65/F(math.factorial(65))/(1-z/F(66))
    ef=h*dnorm*z**64/F(math.factorial(64))/(1-z/F(65))
    require(ep==q(reference["transition_norm_tail"]) and ef==q(reference["direction_norm_tail"]),"distinct analytic K64 tails")
    pd=max(sum(abs(x-y) for x,y in zip(a,b))/2 for a,b in zip(p,pk))
    fd=max(sum(abs(x-y) for x,y in zip(a,b)) for a,b in zip(f,fk))
    check=comp["comparison"]
    require(pd==q(check["transition_center_distance"]) and fd==q(check["direction_center_distance"]),"saved center distances")
    require(pd+ep/2==q(check["transition_error_upper"]) and fd+ef==q(check["direction_error_upper"]),"upper envelopes")
    require(pd+ep/2<=q(candidate["row_total_variation_bound"]) and fd+ef<=q(candidate["direction_row_l1_bound"]),"strict upper bound coverage")
    require(q(candidate["row_total_variation_bound"])==1-q(candidate["poisson_mass_lower"]),"mass tail")
    require(q(candidate["direction_row_l1_bound"])==dnorm/q(candidate["rate"])*(q(candidate["rate"])*h-q(candidate["poisson_first_moment_lower"])),"direction first moment tail")
    require(candidate["execution_permission"]=="DENY_ALL" and candidate["physical_cost"] is None and candidate["calibration_coverage"] is None,"limited authority")
    rows.append({"case":comp["case_id"],"states":len(p),"upper_envelopes_covered":True})
refusals=[]
for p in sorted((u/"candidate").glob("R*.json")):
    v=read(p);require(v["outcome"]=="RAISE" and v["code"]==v["expected_code"],"fixed refusal code")
    refusals.append({"case":v["case_id"],"code":v["code"]})
require(len(rows)==9 and len(refusals)==23,"fixed9p23r")
report["uniformization"]={"positive_upper_envelopes":rows,"fixed_refusals":refusals,
 "full_reference_matrix_exponential_recomputed":False,"new_candidate_calls":0,"new_reference_calls":0}
report["elapsed_seconds"]=time.perf_counter()-start
report["status"]="SAVED_IDENTITIES_AND_SELECTED_ARITHMETIC_MATCH"
(ROOT/"ROOT_SELECTED_NUMERIC_REVIEW.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({"status":report["status"],"files":len(ids),"hia_timing_rows":10,"first_passage_error_bounds":130,
"fast_targets":21,"uniformization_positives":9,"uniformization_refusals":23,"seconds":report["elapsed_seconds"],"new_models_or_native_calls":0}))

