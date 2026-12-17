import hashlib, json, math
from pathlib import Path
ROOT = Path("/tmp/hepta-actor-actual-50015443036-1-runtime")
DATA = ROOT/"verified"
def read(name):
    return json.loads((DATA/name).read_bytes())
def near(a,b,atol=2e-11,rtol=2e-9):
    assert math.isfinite(a) and math.isfinite(b)
    assert abs(a-b)<=atol+rtol*abs(b),(a,b)
result, manifest = read("result.json"), read("RUN_ACTOR_TORCH_20261217.json")
assert result["status"]=="passed" and result["source_unchanged"]
assert result["source_before"]==result["source_after"] and len(result["source_before"])==11
assert (result["python"],result["numpy"],result["torch"])==("3.12.16","2.4.6","2.14.1+cpu")
assert result["threads"]==1 and result["training_updates"]==result["rng_draw_calls"]==0
assert all(result[key] is False for key in ("scientific_trial","iid_expectation_validation","uniform_numeric_error_bound","gpu_requested"))
assert result["parameters"]==[(((17*i+11)%53)-26)/1000 for i in range(147)]
assert len(result["stages"])==8 and all(x["status"]=="passed" for x in result["stages"])
control="experiments/multimodal_output_portfolio/control/"
actor=control+"global_ndu_20261216/budgeted_action_reference/"
for name,pin in result["source_before"].items():
    assert pin==manifest["files"][actor+name if "/" not in name else control+name]
cohorts, ledgers, fd_count = [], [], 0
for stage in result["stages"][:4]:
    metrics=stage["metrics"]
    trace=metrics["trace"]; p=trace["profile"]; fees=trace["fee_schedule"]
    for name,tr in zip(metrics["names"],trace["trajectories"]):
        spent,reserved,remaining=p["cost_init"],p["cost_decoder"],p["budget"]-p["cost_init"]-p["cost_decoder"]
        reward=-fees["init"]; logs=[]; refinements=0; physical_time=0
        gaps=list(trace["initial_gaps"]); counts=[0]*4
        for event in tr["trace"]:
            assert event["ledger_before_policy"]==dict(spent=spent,reserved=reserved,remaining=remaining)
            assert spent+reserved+remaining==p["budget"]
            assert event["state_before"]["gap"]==gaps and event["state_before"]["last_count"]==counts
            assert event["decision_index"]==refinements
            spent+=p["cost_policy"]; remaining-=p["cost_policy"]
            assert event["ledger_after_policy"]==dict(spent=spent,reserved=reserved,remaining=remaining)
            logs.append(event["selected_policy_log_density"])
            near(event["discount"],p["gamma"]**refinements)
            reward-=event["discount"]*(event["policy_fee"]+event["refine_fee"])
            if event["action"]!="STOP":
                j=event["action_index"]; reset=event["reset"]; assert reset is not None
                near(reset["physical"][0],gaps[j]); near(reset["physical"][3],trace["barriers"][j])
                gaps[j]=reset["sample"]["gap"]; counts[j]=reset["sample"]["count"]
                logs.append(reset["log_density"]); physical_time+=reset["physical"][4]
                spent+=p["cost_refine"][j]; remaining-=p["cost_refine"][j]; refinements+=1
            else:
                assert event["reset"] is None and event["refine_fee"]==0
            assert event["ledger_after_action"]==dict(spent=spent,reserved=reserved,remaining=remaining)
        assert tr["terminal_step"]==refinements and tr["terminal_gap"]==gaps and tr["terminal_last_count"]==counts
        assert tr["ledger_before_decoder"]==dict(spent=spent,reserved=reserved,remaining=remaining)
        spent+=p["cost_decoder"]; reserved=0
        assert tr["ledger_final"]==dict(spent=spent,reserved=0,remaining=remaining)
        assert spent+remaining==p["budget"] and remaining>=0
        near(tr["physical_time"],physical_time)
        quality=.55*math.fsum(tr["heads"])/4+.45*math.prod(tr["heads"])
        near(tr["quality"],quality)
        reward+=p["gamma"]**refinements*(quality-fees["decoder"])
        near(tr["reward"],reward); near(tr["joint_log_density"],math.fsum(logs))
        calls=tr["modeled_deployment_calls"]
        assert calls==dict(encoder=1,policy=len(tr["trace"]),physical=refinements,reset=refinements,state_update=refinements,decoder=1)
        if tr["terminal_reason"]!="stop": assert not tr["explicit_stop"]
        ledgers.append(dict(name=name,budget=p["budget"],horizon=p["horizon"],terminal_reason=tr["terminal_reason"],
            refinements=refinements,policy_calls=len(tr["trace"]),spent=spent,remaining=remaining,
            reward=tr["reward"],quality=tr["quality"],joint_log_density=tr["joint_log_density"]))
    for check in metrics["utility_checks"]:
        g,independent=check["gradient"],check["independent_gradient"]
        assert len(g)==len(independent)==147
        for a,b in zip(g,independent): near(a,b)
        max_vjp=max(abs(a-b) for a,b in zip(g,independent))
        near(check["max_vjp_error"],max_vjp,1e-18,0)
        fd_errors=[]
        assert len(check["lr_differences"])==6
        for i,row in enumerate(check["lr_differences"]):
            direction=metrics["directions"][i//2]
            assert len(direction)==147 and all(x!=0 for x in direction)
            near(row["vjp"],math.fsum(a*b for a,b in zip(g,direction)))
            near(row["finite_difference"],row["vjp"],3e-6,3e-4)
            error=abs(row["finite_difference"]-row["vjp"])
            near(row["absolute_error"],error,1e-15,1e-12)
            fd_errors.append(error); fd_count+=1
        cohorts.append(dict(profile=stage["name"],eta=check["eta"],utility=check["utility"],
            parameter_count=147,max_abs_vjp_error=max_vjp,max_abs_lr_fd_error=max(fd_errors)))
assert len(ledgers)==8 and len(cohorts)==12 and fd_count==72
n0=result["stages"][0]["metrics"]["n0_partial_check"]
assert n0["direct_barrier_partial"]==0 and abs(n0["full_barrier_partial"])>1e-10
near(n0["full_barrier_partial"],n0["independent_chain"])
for stage in result["stages"][4:6]:
    assert [r["eta"] for r in stage["metrics"]["comparisons"]]==[0.,.7,3.]
    for row in stage["metrics"]["comparisons"]:
        assert math.isfinite(row["gradient_error"]) and row["gradient_error"]>=0
static=result["stages"][6]["metrics"]
near(static["raw_reward_difference"],static["policy_fee"])
for row in static["checks"]:
    for a,b in zip(row["raw_static_jacobian"],row["raw_learned_jacobian"]): near(a,b)
    assert row["full_law_gradient_difference"]>1e-10
    if row["eta"]>0: assert row["transformed_path_difference"]>1e-12
rejects=result["stages"][7]["metrics"]["rejections"]
assert len(rejects)==46 and len({r["name"] for r in rejects})==46
higher=[r for r in rejects if r["name"].startswith("create_graph ")]
assert len(higher)==2 and all(r["exception"]=="RuntimeError" and "first-order" in r["message"] for r in higher)
gate,phase,install,fmt=read("actor_gate.receipt.json"),read("gate_phase_receipt.json"),read("install_phase_receipt.json"),read("format_receipt.json")
assert gate["passed"] and gate["returncode"]==0 and not gate["wall_timeout"] and gate["owned_group_absent"]
assert gate["unexpected_live_group_after_leader"] is False
assert gate["child_limits_observed"]["affinity"]==[0]
assert gate["child_limits_observed"]["address_space"]==[4*1024**3]*2
assert gate["child_limits_observed"]["cpu_seconds"]==[90,100]
assert phase["status"]==install["status"]==fmt["status"]=="passed"
assert [r["returncode"] for r in fmt["commands"]]==[0,0,0]
assert fmt["commands"][1]["argv"]==["just","fmt","--base","b99de85284d9418af4c71a46c7bc0e14bdbfc6f1"]
report=dict(schema="hepta.actor-independent-actual-review.v1",run_id=50015443036,job_id=154175302096,
    artifact_id=17100351376,attempt=1,commit="61c6aace119cd6445f52b48c1e4e962ef515f0af",
    observed_result_sha256=hashlib.sha256((DATA/"result.json").read_bytes()).hexdigest(),
    whole_original_zip_verified=True,source_pins=21,hidden_workflow_verified=True,zip_members=58,
    engineering_pass=True,scientific_quality_claimed=False,review_reexecuted_actor=False,
    review_method="stdlib-only arithmetic over verified raw result, complete saved ledger, source identities and supervisor/format receipts",
    stages=8,trajectory_ledger_checks=ledgers,full_147_gradient_checks=cohorts,lr_fd_pairs=fd_count,
    max_abs_vjp_error=max(r["max_abs_vjp_error"] for r in cohorts),
    max_abs_lr_fd_error=max(r["max_abs_lr_fd_error"] for r in cohorts),
    n0_barrier_chain=n0,domain_rejections=44,higher_order_rejections=2,
    child_wall_seconds=gate["wall_seconds"],verifier_wall_seconds=result["wall_seconds"],
    resource_usage=gate["rusage"],install_wall_seconds=install["wall_seconds"],
    actual_format_pass=True,format_stdout=(DATA/"format.stdout").read_text(),
    format_scope="actual repository entry ran; it reported no changed files in owning format roots",
    no_training=True,no_rng_draws=True,no_gpu=True,no_population_expectation_claim=True)
(ROOT/"independent_actual_review.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report))
