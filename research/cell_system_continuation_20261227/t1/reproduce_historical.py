"""Exact historical-task reference reconstruction; no new Agentd acknowledgement."""
from collections import Counter
from datetime import datetime,timezone
import json
import resource
import time
from frozen_adapter import ROOT,SOURCE,describe_environment,digest,encode,frozen_modules,reference_ops

def main():
    start_wall,start_cpu=time.perf_counter(),time.process_time()
    roles,delivery,make=frozen_modules()
    output=ROOT/"runs/historical_reference"
    output.mkdir(parents=True,exist_ok=False)
    measurements=[]
    def phase(name,function):
        wall,cpu=time.perf_counter(),time.process_time()
        result=function()
        measurements.append({"phase":name,"wall_seconds":time.perf_counter()-wall,"process_cpu_seconds":time.process_time()-cpu})
        return result
    for stage in ("visible","store","labels"):
        rows=phase("stage_"+stage,lambda s=stage:{name:make(ROOT/"data/raw",name,s) for name in roles.names})
        (output/(stage+".json")).write_bytes(encode(rows))
    historical=json.loads((SOURCE/"seven_live_lock.json").read_text())
    receipt=json.loads((SOURCE/"seven_live_predictions.json").read_text())
    original_score=json.loads((SOURCE/"seven_live_score.json").read_text())
    for stage in ("visible","store","labels"):
        expected=receipt[stage] if stage!="labels" else original_score["labels"]
        if digest((output/(stage+".json")).read_bytes())!=expected:
            raise ValueError("historical input mismatch "+stage)
    trace=[]
    lock,counts,tickets=phase("fit_original_seven_roles_reference",lambda:roles.freeze(output/"visible.json",reference_ops(trace)))
    if lock!=historical:
        raise ValueError("historical policy lock mismatch")
    (output/"reconstructed_lock.json").write_bytes(encode(lock))
    orders=phase("generate_original_orders_reference",lambda:{name:[tickets[name](i) for i in range(42)] for name in roles.names})
    (output/"reconstructed_orders.json").write_bytes(encode(orders))
    order_digest=digest((output/"reconstructed_orders.json").read_bytes())
    if order_digest!=receipt["orders"]:
        raise ValueError("historical order content mismatch")
    args=(output/"visible.json",output/"reconstructed_orders.json",order_digest)
    phase("deliver_requested_paid_columns",lambda:delivery.deliver(*args,output/"store.json",output/"provided.json"))
    if digest((output/"provided.json").read_bytes())!=receipt["provided"]:
        raise ValueError("historical delivered content mismatch")
    phase("predict_with_delivered_columns",lambda:delivery.predict(*args,output/"provided.json",output/"predictions.json"))
    prediction_digest=digest((output/"predictions.json").read_bytes())
    if prediction_digest!=receipt["predictions"]:
        raise ValueError("historical prediction mismatch")
    score=phase("score_original_four_arms",lambda:delivery.score(*args,output/"store.json",output/"labels.json",output/"predictions.json",prediction_digest))
    if score!=original_score:
        raise ValueError("historical aggregate scoring mismatch")
    (output/"score.json").write_bytes(encode(score))
    (output/"numeric_call_trace.json").write_bytes(encode(trace))
    src=json.loads((output/"visible.json").read_text())
    paid=json.loads((output/"store.json").read_text())
    labels=json.loads((output/"labels.json").read_text())
    paired=[]
    for name in roles.names:
        table=src[name]; contract=historical["policy"][name]
        for i,x in enumerate(table["c"]):
            cheap,votes,agrees,radius=delivery.reference(table["bank"],x)
            full=delivery.reference(table["bank"],x+paid[name][i])[0]
            group=4*votes+2*agrees+int(radius>contract["median"])
            target=labels[name][i]; arms={}
            for arm,mask in (("never",0),("always",(1<<32)-1),("parent",contract["parent"]),("chosen",contract["chosen"])):
                buy=(mask>>group)&1; prediction=full if buy else cheap
                arms[arm]={"buy":buy,"prediction":prediction,"correct":int(prediction==target),
                           "utility":16*int(prediction==target)-buy,"paid_bytes":buy*contract["paid_width"]}
            paired.append({"source":name,"future_index":i,"group":group,"truth":target,
                           "cheap_prediction":cheap,"full_prediction":full,"arms":arms})
    (output/"paired_future_rows.json").write_bytes(encode(paired))
    execution={"executed_at_utc":datetime.now(timezone.utc).isoformat(),
      "scope":"retrospective exact public-task reference reconstruction; no fresh confirmation",
      "backend":"independent Python unsigned-integer reference ops passed to unchanged frozen caller",
      "original_data_function":"unchanged seven_inputs.make AST with original FILES constants",
      "historical_policy_and_input_order_provided_prediction_score_matches":True,
      "native_hia_calls_this_run":0,"new_agentd_acknowledgements":0,
      "order_receipt_interpretation":"same order bytes as historical acknowledged run; acknowledgements not reissued",
      "future_rows_scored":len(paired),"role_calls":dict(Counter(row["function"] for row in trace)),
      "phases":measurements,"total_wall_seconds":time.perf_counter()-start_wall,
      "total_process_cpu_seconds":time.process_time()-start_cpu,
      "maximum_resident_set_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      "environment":describe_environment()}
    (output/"execution.json").write_bytes(encode(execution))
    print(json.dumps({"run":"historical_reference","future_rows":len(paired),"exact_original_result_match":True,
                      "role_calls":execution["role_calls"],"total_wall_seconds":execution["total_wall_seconds"]},indent=2))
if __name__=="__main__":
    main()
