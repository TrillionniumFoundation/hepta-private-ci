"""Read-only reconstruction from retained raw rows; does not import experiment.py."""
import csv
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent
DATA=ROOT/"results_new_mac_v1"
def read(name): return json.loads((DATA/name).read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
plan=read("PLAN.json"); run=read("RUN.json"); summary=read("SUMMARY.json")
trials=read("trials.json"); counter=read("counterexamples.json"); inventory=read("ARTIFACT_INVENTORY.json")
checks=[]
def check(name, value): checks.append(dict(name=name,passed=bool(value)))
check("inventory_complete",set(inventory["files"])|{"ARTIFACT_INVENTORY.json"}=={p.name for p in DATA.iterdir() if p.is_file()})
check("all_recorded_file_sizes_and_hashes",all((DATA/n).stat().st_size==v["bytes"] and sha(DATA/n)==v["sha256"] for n,v in inventory["files"].items()))
check("source_plan_run_identity",sha(ROOT/"experiment.py")==plan["generator_source_sha256"]==run["source_sha256"])
weights=list(map(F,plan["domain_weights"])); risk=[[F(v) for v in row] for row in plan["risk_matrix"]]
seeds=plan["seeds"]; ns=plan["counts"]; K=plan["domains"]; M=plan["experts"]; maximum=max(ns)
sums={}; prefixes={}; count=0
with gzip.open(DATA/"raw_component_losses.csv.gz","rt",newline="") as stream:
    reader=csv.reader(stream)
    check("raw_header",next(reader)==["seed","domain","component_index","loss_expert_0","loss_expert_1","loss_expert_2"])
    order_ok=True; values_ok=True
    for row in reader:
        seed,k,i,*values=map(int,row)
        expected=(seeds[count//(K*maximum)],(count//maximum)%K,count%maximum+1)
        order_ok &= (seed,k,i)==expected
        values_ok &= len(values)==M and all(v in (0,1) for v in values)
        key=(seed,k)
        if key not in sums:sums[key]=[0]*M
        sums[key]=[a+b for a,b in zip(sums[key],values)]
        if i in ns:prefixes[(seed,k,i)]=sums[key].copy()
        count+=1
check("raw_component_count_order_and_uniqueness",order_ok and count==len(seeds)*K*maximum==summary["generated_components"])
check("raw_binary_loss_range_and_width",values_ok and count*M==summary["generated_loss_observations"])
check("every_prespecified_trial_present",len(trials)==len(seeds)*len(ns) and {(t["seed"],t["independent_components_per_domain"]) for t in trials}=={(s,n) for s in seeds for n in ns})
oracle=sum((weights[k]*min(risk[k]) for k in range(K)),F(0))
global_risk=min(sum((weights[k]*risk[k][m] for k in range(K)),F(0)) for m in range(M))
check("analytic_population_oracles",oracle==F(63,400) and global_risk==F(8,25))
raw_match=True; decisions_match=True; metrics_match=True; bounds_match=True
truth_rows=[]
for t in trials:
    seed,n=t["seed"],t["independent_components_per_domain"]
    loss_sums=[prefixes[(seed,k,n)] for k in range(K)]
    means=[[F(v,n) for v in row] for row in loss_sums]
    policy=[min(range(M),key=lambda m:(means[k][m],m)) for k in range(K)]
    actual=sum((weights[k]*risk[k][policy[k]] for k in range(K)),F(0))
    empirical_cond=sum((weights[k]*min(means[k]) for k in range(K)),F(0))
    empirical_global=min(sum((weights[k]*means[k][m] for k in range(K)),F(0)) for m in range(M))
    max_error=max(abs(float(means[k][m]-risk[k][m])) for k in range(K) for m in range(M))
    raw_match &= loss_sums==t["sum_losses"] and [[str(v) for v in row] for row in means]==t["empirical_mean_losses"]
    decisions_match &= policy==t["selected_experts"]
    metrics_match &= F(t["true_risk"]["exact"])==actual and F(t["true_oracle_excess"]["exact"])==actual-oracle and F(t["empirical_routing_gap"]["exact"])==empirical_global-empirical_cond
    for prefix,delta in (("pointwise",F(plan["nominal_delta"])),("familywise",F(plan["familywise_per_trial_delta"]))):
        radius=math.sqrt(math.log(2*K*M/float(delta))/(2*n))
        bounds_match &= math.isclose(radius,t[prefix+"_radius"],rel_tol=1e-14)
        bounds_match &= math.isclose(min(1,2*radius),t[prefix+"_oracle_excess_bound"],rel_tol=1e-14)
        bounds_match &= (max_error<=radius)==t[prefix+"_uniform_event"]
        bounds_match &= (float(actual-oracle)<=min(1,2*radius))==t[prefix+"_bound_holds"]
        bounds_match &= (float(empirical_global-empirical_cond)>2*radius)==t["empirical_"+prefix+"_sufficient_condition"]
    truth_rows.append(dict(seed=seed,n=n,risk=actual,excess=actual-oracle,beats=actual<global_risk))
check("every_prefix_sum_and_mean_rebuilt_from_raw",raw_match)
check("all_80_decisions_recomputed",decisions_match)
check("all_80_population_and_empirical_metrics_recomputed",metrics_match)
check("all_80_radii_uniform_events_and_sufficient_conditions_recomputed",bounds_match)
group_ok=True
for group in summary["results_by_component_count"]:
    rows=[r for r in truth_rows if r["n"]==group["n_per_domain"]]
    group_ok &= len(rows)==group["runs"]
    group_ok &= math.isclose(float(sum((r["excess"] for r in rows),F(0))/len(rows)),group["mean_oracle_excess"],abs_tol=1e-15)
    group_ok &= float(max(r["excess"] for r in rows))==group["maximum_oracle_excess"]
    group_ok &= sum(r["beats"] for r in rows)==group["best_global_beaten_count"]
check("summary_groups_keep_failures",group_ok)
reversals=[]
for seed in seeds:
    rows=[r for r in truth_rows if r["seed"]==seed]
    for a,b in zip(rows,rows[1:]):
        if b["risk"]>a["risk"]:reversals.append((seed,a["n"],b["n"],str(a["risk"]),str(b["risk"])))
retained=[(r["seed"],r["from_n"],r["to_n"],r["from_risk"]["exact"],r["to_risk"]["exact"]) for r in summary["realized_nonmonotone_paths"]]
check("all_three_actual_reversals_retained",reversals==retained and len(reversals)==3)
seq=counter["finite_sample_nonmonotonicity"]["all_one_and_two_component_outcomes"]
exact=[]
for n in (1,2):
    current=[r for r in seq if len(r["outcomes"])==n]
    probabilities=[F(r["probability"]["exact"]) for r in current]
    value=sum((F(r["probability"]["exact"])*F(r["true_risk"]["exact"]) for r in current),F(0))
    exact.append(value)
    check("exact_n%d_outcome_probability_sum"%n,len(current)==2**n and sum(probabilities)==1)
check("independent_finite_sample_expected_risk_increase",exact==[F(12,25),F(66,125)] and exact[1]>exact[0])
duplicate_ok=True
for row in counter["pseudo_duplicates"]["multiplicity_results"]:
    n=row["claimed_rows"];bound=min(1,math.sqrt(2*math.log(80)/n))
    probability=F(2,5) if bound<.2 else F(0)
    duplicate_ok &= math.isclose(bound,row["naive_independence_bound"],rel_tol=1e-14) and F(row["naive_bound_violation_probability"]["exact"])==probability
check("all_pseudo_duplicate_claims_and_probabilities",duplicate_ok)
check("alias_counterexample",F(counter["domain_alias"]["latent_oracle"]["exact"])==0 and F(counter["domain_alias"]["observable_oracle"]["exact"])==F(1,2))
c=counter["cost_reversal"]
check("cost_reversal_arithmetic",F(c["conditional_task_risk"])+F(c["incremental_routing_cost"])==F(c["router_total_risk_plus_cost"]) and F(c["global_total_risk_plus_cost"])-F(c["router_total_risk_plus_cost"])==F(c["net_advantage"])<0)
result=dict(schema="hepta.circuit-selection.raw-replay-review.v1",reviewed_at_utc=datetime.now(timezone.utc).isoformat(),
    read_only_result_inputs=True,experiment_reexecuted=False,imports_experiment_module=False,
    checks=checks,passed=sum(r["passed"] for r in checks),total=len(checks),
    raw_rows=count,all_trials_recomputed=len(trials),reversals=reversals,
    source_sha256=sha(ROOT/"experiment.py"),verifier_source_sha256=sha(Path(__file__)),
    limitations="This checks retained numerical evidence; it is not independent real-user provenance or an empirical proof of probability coverage.")
with (ROOT/"RAW_REPLAY_CHECK.json").open("x") as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write("\n")
print(json.dumps(dict(passed=result["passed"],total=result["total"],raw_rows=count,trials=len(trials))))
if result["passed"]!=result["total"]:raise SystemExit(1)
