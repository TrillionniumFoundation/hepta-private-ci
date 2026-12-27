"""Score frozen T2 policies on already exposed C; retain every forecast and control."""
import argparse
from datetime import datetime,timezone
from fractions import Fraction
import gzip
import json
from pathlib import Path
import resource
import time
from frozen_temporal import ROOT,SOURCE,COHORTS,ReferenceStep,check,digest,load_system,read_source,save

COMPARATORS=("G0S0","old_parent","reset","fixed_rule3","hold","full_union_s0")
ARMS=("G0S0","G1S0","G0S1","G1S1")

def compare(rows,arm,prior,start):
    delta={name:values[start][arm]-values[start][prior] for name,values in rows.items()}
    mean=sum(delta.values())/len(delta)
    wins=sum(value<0 for value in delta.values())
    ties=sum(value==0 for value in delta.values())
    worst=max(delta.values())
    return {"mean":float(mean),"wins":wins,"ties":ties,"losses":len(delta)-wins-ties,
            "worst":float(worst),"passed_original_heuristic_gate":mean<0 and wins>=4 and worst<=Fraction(1,100),
            "delta":{name:float(value) for name,value in delta.items()}}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-name",default="t2_local")
    args=parser.parse_args()
    output=ROOT/"runs"/args.run_name
    wall,cpu=time.perf_counter(),time.process_time()
    lock=json.loads((ROOT/"protocol/CODE_LOCK.json").read_text())
    for name,pin in lock["files"].items():
        check(digest((ROOT/name).read_bytes())==pin,"frozen code "+name)
    fit_record=json.loads((output/"fit_execution.json").read_text())
    check(digest((output/"policies.json").read_bytes())==fit_record["policy_sha256"],"frozen T2 choices")
    policies=json.loads((output/"policies.json").read_text())
    system=load_system();api=ReferenceStep(system)
    results={};all_tests={};historical_checks={};candidate_losses={};means={};origin_counts={}
    forecasts=output/"future_forecasts.jsonl.gz"
    check(not forecasts.exists(),"forecast output absent")
    with gzip.open(forecasts,"wt",encoding="utf-8") as stream:
        for cohort,names in COHORTS.items():
            actions=json.loads((output/("historical_"+cohort+"_actions.json")).read_text())
            results[cohort]={};candidate_losses[cohort]={};original_scores={}
            for name in names:
                seq,meta=read_source(system,name)
                start_index=meta["b"]
                results[cohort][name]=[];candidate_losses[cohort][name]=[];original_scores[name]=[]
                origin_counts[name]=[len(seq)-delay-start_index for delay in system.DELAYS]
                for start in range(2):
                    fitted=actions[name][start]
                    candidates={int(index):model for index,model in fitted["candidates"].items()}
                    losses={};predictions={}
                    for index,(matrix,weights) in candidates.items():
                        states=system.signal(seq,matrix,api)
                        losses[index]=system.score(seq,states,weights,start_index)
                        predictions[index]=[
                            [seq[t]+system.trunc(weights[j]*(states[t][j]-seq[t]),system.W)
                             for t in range(start_index,len(seq)-delay)]
                            for j,delay in enumerate(system.DELAYS)]
                    choices=policies[cohort][name][start]["choices"]
                    results[cohort][name].append({arm:losses[index] for arm,index in choices.items()})
                    candidate_losses[cohort][name].append({str(index):str(value) for index,value in losses.items()})
                    original_scores[name].append([losses[fitted["chosen"][str(rule)]] for rule in range(16)]+[losses[-1]])
                    for j,delay in enumerate(system.DELAYS):
                        for offset,t in enumerate(range(start_index,len(seq)-delay)):
                            row={"cohort":cohort,"source":name,"start":start,"origin":t,"delay":delay,
                                 "current_q24":seq[t],"truth_q24":seq[t+delay],
                                 "predictions_q24":{arm:predictions[index][j][offset] for arm,index in choices.items()}}
                            stream.write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
            if cohort=="E":
                comparisons={"inherited_vs_parent":(1,0),"inherited_vs_fixed":(1,3),"inherited_vs_hold":(1,16)}
            else:
                comparisons={"second_vs_inherited":(5,1),"second_vs_reset":(5,2),"second_vs_original":(5,0),
                             "second_vs_fixed":(5,3),"second_vs_hold":(5,16)}
            reproduced={name:system.compare(original_scores,*indices) for name,indices in comparisons.items()}
            expected=json.loads((SOURCE/("lineage_"+cohort+"_scores.json")).read_text())["tests"]
            check(reproduced==expected,"all original source-paired comparisons "+cohort)
            historical_checks[cohort]=reproduced
            all_tests[cohort]={arm+"_vs_"+prior:[compare(results[cohort],arm,prior,start) for start in range(2)]
                               for arm in ARMS for prior in COMPARATORS}
            arm_names=next(iter(results[cohort].values()))[0].keys()
            means[cohort]=[{arm:float(sum(row[start][arm] for row in results[cohort].values())/len(names))
                           for arm in arm_names} for start in range(2)]
    save(output/"historical_comparisons_reproduced.json",historical_checks)
    save(output/"candidate_C_losses_rational.json",candidate_losses)
    save(output/"paired_comparisons.json",all_tests)
    save(output/"scores.json",{"scope":"retrospective exposed C mechanism experiment; no confirmatory claims",
                              "source_losses_rational":{cohort:{name:[{arm:str(v) for arm,v in item.items()} for item in rows]
                                                               for name,rows in sources.items()}
                                                       for cohort,sources in results.items()},
                              "source_losses":{cohort:{name:[{arm:float(v) for arm,v in item.items()} for item in rows]
                                                       for name,rows in sources.items()}
                                               for cohort,sources in results.items()},
                              "means_by_cohort_and_start":means,"future_origins_per_delay":origin_counts,
                              "original_comparisons_exactly_reproduced":True,
                              "native_hia_calls":0,"new_agentd_acknowledgements":0})
    record={"finished_at_utc":datetime.now(timezone.utc).isoformat(),
            "wall_seconds":time.perf_counter()-wall,"cpu_seconds":time.process_time()-cpu,
            "integer_reference_recurrence_calls":api.calls,
            "max_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "forecast_artifact_sha256":digest(forecasts.read_bytes()),
            "historical_comparisons_exact_match":True,"future_truth_is_new":False}
    save(output/"score_execution.json",record)
    print(json.dumps({"run":args.run_name,"means":means,"execution":record},indent=2))
if __name__=="__main__":
    main()
