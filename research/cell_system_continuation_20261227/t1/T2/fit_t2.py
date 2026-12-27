"""Freeze A/B-only T2 policies and match original complete action-byte identities."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import resource
import time
from frozen_temporal import ROOT,SOURCE,COHORTS,ReferenceChoice,ReferenceStep,check,digest,encode,load_system,read_source,save
from t2_methods import a_descriptions,b_descriptions,build_choices

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-name",default="t2_local")
    args=parser.parse_args()
    check(args.run_name and all(c.isalnum() or c in "_-" for c in args.run_name),"run name")
    output=ROOT/"runs"/args.run_name
    output.mkdir(parents=True,exist_ok=False)
    started_wall,started_cpu=time.perf_counter(),time.process_time()
    lock=json.loads((ROOT/"protocol/CODE_LOCK.json").read_text())
    for name,pin in lock["files"].items():
        check(digest((ROOT/name).read_bytes())==pin,"frozen code "+name)
    system=load_system()
    policies,costs,metadata={},{},{}
    for cohort,names in COHORTS.items():
        original_rows={};policies[cohort]={};costs[cohort]={}
        for name in names:
            seq,meta=read_source(system,name)
            metadata[name]=meta
            known,train=seq[:meta["b"]],seq[:meta["a"]]
            original_rows[name]=[];policies[cohort][name]=[];costs[cohort][name]=[]
            for start,parent in enumerate(system.BASE):
                api=ReferenceStep(system);selector=ReferenceChoice(system)
                wall,cpu=time.perf_counter(),time.process_time()
                fitted=system.fit_parent(known,meta["a"],parent,api,selector)
                base_cost={"wall_seconds":time.perf_counter()-wall,"cpu_seconds":time.process_time()-cpu,
                           "integer_recurrence_calls":api.calls,"integer_selector_calls":selector.calls,
                           "integer_selector_rounding_flips":selector.rounding,
                           "gradient_steps_executed":14,"nonhold_models_fitted":22}
                original_rows[name].append(fitted)
                candidates={int(index):model for index,model in fitted["candidates"].items()}
                before=api.calls;wall,cpu=time.perf_counter(),time.process_time()
                a_stats=a_descriptions(system,train,candidates,api)
                a_cost={"wall_seconds":time.perf_counter()-wall,"cpu_seconds":time.process_time()-cpu,
                        "integer_recurrence_calls":api.calls-before}
                before=api.calls;wall,cpu=time.perf_counter(),time.process_time()
                b_stats=b_descriptions(system,known,meta["a"],candidates,api)
                b_cost={"wall_seconds":time.perf_counter()-wall,"cpu_seconds":time.process_time()-cpu,
                        "integer_recurrence_calls":api.calls-before}
                wall,cpu=time.perf_counter(),time.process_time()
                choices,diagnostic=build_choices(system,cohort,fitted,a_stats,b_stats,selector)
                select_cost={"wall_seconds":time.perf_counter()-wall,"cpu_seconds":time.process_time()-cpu}
                policies[cohort][name].append({"start":start,"choices":choices,"diagnostic":diagnostic})
                costs[cohort][name].append({"start":start,"common_full_pool_generation":base_cost,
                                            "A_coverage_statistics":a_cost,"B_stability_statistics":b_cost,
                                            "all_selectors":select_cost,
                                            "legacy_shortlist_only_gradient_steps":5,
                                            "cost_scope":"measured shared diagnostic workflow; not unmeasured standalone per-arm wall time"})
        raw=encode(original_rows)
        original_lock=json.loads((SOURCE/("lineage_"+cohort+"_lock.json")).read_text())
        check(digest(raw)==original_lock["mask"],"original complete candidate/actions digest "+cohort)
        (output/("historical_"+cohort+"_actions.json")).write_bytes(raw)
    bounds={}
    for cohort,names in COHORTS.items():
        actions=json.loads((output/("historical_"+cohort+"_actions.json")).read_text())
        bounds[cohort]={}
        for arm in ("G0S0","G1S0","G0S1","G1S1"):
            for prior in ("G0S0","old_parent","reset","fixed_rule3","hold","full_union_s0"):
                per_start=[]
                for start in range(2):
                    different=[]
                    for name in names:
                        item=policies[cohort][name][start]
                        def signature(label):
                            index=item["choices"][label]
                            matrix,weights=actions[name][start]["candidates"][str(index)]
                            return ("last_value",) if weights==[0,0] else tuple(matrix+weights)
                        if signature(arm)!=signature(prior):
                            different.append(name)
                    per_start.append({"sources_with_different_signatures":different,"strict_win_upper_bound":len(different),
                                      "original_four_source_gate_not_ruled_out":len(different)>=4})
                bounds[cohort][arm+"_vs_"+prior]=per_start
    save(output/"pre_C_signature_bounds.json",bounds)
    save(output/"policies.json",policies)
    save(output/"fit_costs.json",costs)
    save(output/"source_metadata.json",metadata)
    result={"scope":"retrospective A/B fit; same exposed historical sources, no fresh confirmation",
            "finished_at_utc":datetime.now(timezone.utc).isoformat(),
            "code_lock_sha256":digest((ROOT/"protocol/CODE_LOCK.json").read_bytes()),
            "policy_sha256":digest((output/"policies.json").read_bytes()),
            "original_complete_action_hashes_match":True,
            "initial_D_meta_selection":"frozen historical rules 1 and 5 reused; D generation not rerun",
            "native_hia_calls":0,"new_agentd_acknowledgements":0,
            "wall_seconds":time.perf_counter()-started_wall,"cpu_seconds":time.process_time()-started_cpu,
            "max_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "input_custody":"controller reads full raw bytes for identity/scaling; candidate generation only receives A/B; not OS-isolated custody",
            "total_sources":12,"starts_per_source":2}
    save(output/"fit_execution.json",result)
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    main()
