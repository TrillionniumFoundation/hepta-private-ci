"""Separate retrospective T1 fit, request, delivery, prediction, and scoring stages."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import resource
import time
from frozen_adapter import ROOT,SOURCE,check,describe_environment,digest,encode,frozen_modules
from t1_policy import ARMS,buy,features,fit_one

def load(path):
    return json.loads(path.read_text())

def save(path,value):
    check(not path.exists(),"output must not preexist: "+path.name)
    path.write_bytes(encode(value))

def validate_code():
    lock=load(ROOT/"protocol/CODE_LOCK.json")
    for path,pin in lock["files"].items():
        check(digest((ROOT/path).read_bytes())==pin,"frozen executable/protocol "+path)
    return digest((ROOT/"protocol/CODE_LOCK.json").read_bytes())

def fit(out,inputs,roles,protocol):
    visible=load(inputs/"visible.json")
    policies,costs,traces={},{},{}
    for arm in ARMS:
        policies[arm]={}; costs[arm]={}; traces[arm]={}
        for name in roles.names:
            policy,trace,cost=fit_one(visible[name],arm,roles.neighbors,protocol)
            policies[arm][name]=policy; costs[arm][name]=cost; traces[arm][name]=trace
    original=load(SOURCE/"seven_live_lock.json")
    for name in roles.names:
        record=policies["G0S0"][name]
        check(record["selected"]=={"kind":"table32","mask":original["policy"][name]["chosen"]},
              "G0S0 is original selected behavior")
        check(record["median"]==original["policy"][name]["median"],"original median")
        check(record["parent"]["mask"]==original["policy"][name]["parent"],"original parent")
        check(record["proposal"]["mask"]==original["policy"][name]["proposal"],"original group proposal")
    save(out/"policies.json",policies)
    save(out/"fit_costs.json",costs)
    save(out/"head_training_traces.json",traces)

def request(out,inputs,roles,protocol):
    visible=load(inputs/"visible.json"); policies=load(out/"policies.json")
    orders={}; costs={}
    for arm in ARMS:
        orders[arm]={}; costs[arm]={}
        for name in roles.names:
            wall,cpu=time.perf_counter(),time.process_time()
            source=visible[name]; fitted=policies[arm][name]; chosen=fitted["selected"]
            rows=[]; queries=0; remaining=42*fitted["paid_width"]
            for index,free in enumerate(source["c"]):
                if chosen["kind"]=="constant" and chosen["buy"]==1:
                    cheap=group=None; wanted=1
                else:
                    cheap,votes,agrees,radius=roles.neighbors(source["bank"],free)
                    queries+=1
                    if chosen["kind"]=="constant":
                        group=None; wanted=0
                    else:
                        group=4*votes+2*agrees+int(radius>fitted["median"])
                        row={"group":group,"phi":features(free,votes,agrees,radius,fitted["median"])}
                        wanted=buy(chosen,row)
                amount=wanted*fitted["paid_width"]
                check(amount<=remaining,"bounded acquisition budget")
                remaining-=amount
                rows.append({"index":index,"group":group,"cheap_prediction":cheap,"buy":wanted,"paid_bytes":amount})
            orders[arm][name]=rows
            costs[arm][name]={"wall_seconds":time.perf_counter()-wall,"process_cpu_seconds":time.process_time()-cpu,
                             "cheap_queries_C":queries,"paid_numeric_bytes":sum(r["paid_bytes"] for r in rows)}
    save(out/"orders.json",orders)
    save(out/"request_costs.json",costs)

def deliver(out,inputs,roles,protocol):
    orders=load(out/"orders.json"); store=load(inputs/"store.json")
    provided={}; costs={}
    for arm in ARMS:
        wall,cpu=time.perf_counter(),time.process_time()
        provided[arm]={}
        for name in roles.names:
            provided[arm][name]={}
            for i,row in enumerate(orders[arm][name]):
                check(row["index"]==i and row["buy"] in (0,1),"ordered index")
                if row["buy"]:
                    data=store[name][i]
                    check(len(data)==row["paid_bytes"] and all(type(v) is int and 0<=v<256 for v in data),"exact paid bytes")
                    provided[arm][name][str(i)]=data
                else:
                    check(row["paid_bytes"]==0,"no unordered paid bytes")
        costs[arm]={"wall_seconds":time.perf_counter()-wall,"process_cpu_seconds":time.process_time()-cpu,
                    "serialized_payload_bytes":len(encode(provided[arm]))}
    save(out/"provided.json",provided)
    save(out/"delivery_costs.json",costs)

def predict(out,inputs,roles,protocol):
    visible=load(inputs/"visible.json"); orders=load(out/"orders.json"); provided=load(out/"provided.json")
    predictions={}; costs={}
    for arm in ARMS:
        predictions[arm]={}; costs[arm]={}
        for name in roles.names:
            wall,cpu=time.perf_counter(),time.process_time()
            table=visible[name]; received=provided[arm][name]; rows=orders[arm][name]
            check(set(received)=={str(r["index"]) for r in rows if r["buy"]},"only requested rows delivered")
            output=[]; full_queries=0
            for row in rows:
                i=row["index"]
                if row["buy"]:
                    paid=received[str(i)]
                    check(len(paid)==row["paid_bytes"],"request size")
                    prediction=roles.neighbors(table["bank"],table["c"][i]+paid)[0]
                    full_queries+=1
                else:
                    prediction=row["cheap_prediction"]
                check(type(prediction) is int,"prediction type")
                output.append(prediction)
            predictions[arm][name]=output
            costs[arm][name]={"wall_seconds":time.perf_counter()-wall,"process_cpu_seconds":time.process_time()-cpu,
                             "full_queries_C":full_queries}
    save(out/"predictions.json",predictions)
    save(out/"prediction_costs.json",costs)

def score(out,inputs,roles,protocol):
    labels=load(inputs/"labels.json"); guesses=load(out/"predictions.json"); orders=load(out/"orders.json")
    fit_costs=load(out/"fit_costs.json"); request_costs=load(out/"request_costs.json")
    prediction_costs=load(out/"prediction_costs.json"); policies=load(out/"policies.json")
    summaries={}; pairs=[]
    for arm in ARMS:
        summaries[arm]={}
        for name in roles.names:
            rows=[]
            for i,target in enumerate(labels[name]):
                prediction=guesses[arm][name][i]; order=orders[arm][name][i]
                rows.append({"source":name,"index":i,"arm":arm,"truth":target,"prediction":prediction,
                             "buy":order["buy"],"paid_bytes":order["paid_bytes"],"correct":int(prediction==target),
                             "net":16*int(prediction==target)-order["buy"]})
            correct=sum(r["correct"] for r in rows); buys=sum(r["buy"] for r in rows)
            phases=(fit_costs[arm][name],request_costs[arm][name],prediction_costs[arm][name])
            summaries[arm][name]={"rows":len(rows),"correct":correct,"reads":buys,
              "bytes":sum(r["paid_bytes"] for r in rows),"net":16*correct-buys,
              "training_paid_rows":policies[arm][name]["training_paid_rows"],
              "training_paid_bytes":policies[arm][name]["training_paid_bytes"],
              "compute_wall_seconds":sum(p["wall_seconds"] for p in phases),
              "compute_cpu_seconds":sum(p["process_cpu_seconds"] for p in phases)}
            pairs.extend(rows)
    original=load(SOURCE/"seven_live_score.json")["scores"]
    for name in roles.names:
        for arm,old in (("G0S0","chosen"),("never","never"),("always","always"),("parent","parent")):
            for key in ("correct","reads","bytes","net"):
                check(summaries[arm][name][key]==original[name][old][key],"historical control outcome")
    totals={arm:{key:sum(summary[key] for summary in sources.values())
                  for key in ("rows","correct","reads","bytes","net","training_paid_rows","training_paid_bytes",
                              "compute_wall_seconds","compute_cpu_seconds")} for arm,sources in summaries.items()}
    comparisons={}
    for arm,prior in (("G1S0","G0S0"),("G0S1","G0S0"),("G1S1","G0S0"),("G1S1","never")):
        comparisons[arm+"_minus_"+prior]={name:summaries[arm][name]["net"]-summaries[prior][name]["net"]
                                         for name in roles.names}
    save(out/"paired_future_rows.json",pairs)
    save(out/"scores.json",{"scope":"retrospective development on exposed C; no confirmatory p-values",
                           "per_source":summaries,"totals":totals,"paired_net_differences":comparisons,
                           "compute_cost_note":"fit+request+prediction in-process costs; delivery, interpreter startup, source integrity I/O and stage serialization are separately retained",
                           "new_agentd_acknowledgements":0,"native_hia_execution":False})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=("fit","request","deliver","predict","score"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--inputs",type=Path,default=ROOT/"data/staged")
    args=parser.parse_args()
    started_wall,started_cpu=time.perf_counter(),time.process_time()
    code_pin=validate_code()
    roles,_,_=frozen_modules()
    protocol=load(ROOT/"protocol/T1.json")
    for filename,pin in protocol["staged_inputs"].items():
        check(digest((args.inputs/filename).read_bytes())==pin,"staged input identity "+filename)
    globals()[args.stage](args.output,args.inputs,roles,protocol)
    observation={"stage":args.stage,"finished_at_utc":datetime.now(timezone.utc).isoformat(),
                 "code_lock_sha256":code_pin,"phase_wall_seconds":time.perf_counter()-started_wall,
                 "phase_cpu_seconds":time.process_time()-started_cpu,
                 "process_user_cpu_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                 "process_system_cpu_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                 "max_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "source_integrity_io_note":"frozen-module qualification hashes original source/data; no OS-level label custody claim",
                 "environment":describe_environment()}
    save(args.output/(args.stage+"_execution.json"),observation)
    print(json.dumps({"stage":args.stage,"phase_wall_seconds":observation["phase_wall_seconds"]}))
if __name__=="__main__":
    main()
