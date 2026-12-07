"""Read-only scalar check of already sealed predictions, without labels."""
import ctypes
import hashlib
import json
import math
import pathlib
import struct
import sys
import time
import warnings
import numpy as np

ROOT=pathlib.Path("/Users/qianqi/hepta-sparse-circuit-5ff3")
SRC=ROOT/"source/qualification/decentralized_learning_20261206/sparse_memory_circuit_20261207"
sys.path.insert(0,str(SRC))
import data as D
import heads as H
started=time.perf_counter()
out=ROOT/"runs/numeric-warning-review-attempt01"
out.mkdir()
pred=ROOT/"runs/predict-attempt01"
fit=ROOT/"runs/fit-attempt01"
fresh=ROOT/"runs/prepare-attempt01"
records=json.loads((pred/"PREDICTIONS.json").read_text())
selected=json.loads((fit/"SELECTION.json").read_text())
data_records={x["prefix"]:x for x in json.loads((fresh/"DATASETS.json").read_text())}
total=0;maximum_difference=0.;maximum_operand=0.;maximum_coefficient=0.
worst=None;reports=[];actual_warnings=[];first_inputs=None
for row in records:
    saved=D.load_npz(pred/row["prediction"])
    receiver=saved["receiver_q24"];observed=saved["prediction"]
    _,query=D.source_only(fresh/data_records[row["dataset"]]["source"])
    weights=D.load_npz(fit/selected[str(row["template"])]["weights"])["heads"]
    head=weights[row["candidate"]["head_index"]]
    independent=[]
    for i,sign in enumerate(query):
        h=head[0 if sign==-1 else 1]
        terms=[]
        for j in range(4):
            normalized=(int(receiver[i,j])/(1<<24)-float(h[j]))/float(h[4+j])
            maximum_operand=max(maximum_operand,abs(normalized))
            terms.append(normalized*float(h[8+j]))
        value=math.fsum(terms)+float(h[12])
        if not math.isfinite(value):raise ArithmeticError("nonfinite independent scalar")
        independent.append(value)
    delta=np.abs(observed-np.asarray(independent))
    error=float(delta.max())
    if error>maximum_difference:
        maximum_difference=error
        worst={"dataset":row["dataset"],"id":row["candidate"]["id"],"fault":row["fault"],"error":error}
    if error>1e-10:raise ArithmeticError("stored prediction differs from independent scalar")
    maximum_coefficient=max(maximum_coefficient,float(abs(head[:,8:]).max()))
    total+=len(query)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        replay=H.predict(head,receiver,query)
    replay_delta=float(abs(replay-observed).max())
    if replay_delta>1e-10:raise ArithmeticError("read-only replay differs")
    actual_warnings.extend({"dataset":row["dataset"],"id":row["candidate"]["id"],"fault":row["fault"],
                            "category":type(x.message).__name__,"message":str(x.message)} for x in caught)
    reports.append({"dataset":row["dataset"],"id":row["candidate"]["id"],"fault":row["fault"],
                    "scalar_maximum_absolute_difference":error,"replay_maximum_absolute_difference":replay_delta})
    if first_inputs is None:first_inputs=(head.copy(),receiver.copy(),query.copy())
D.write_json(out/"PER_VIEW.json",reports)
D.write_json(out/"WARNINGS.json",actual_warnings)
summary={"schema":"hepta.research.sparse-circuit-numeric-warning-review.v1",
 "original_prediction_closure_sha256":D.digest(pred/"CLOSURE.json"),
 "source_sha256":D.digest(__file__),"prediction_rows":total,"views":len(records),
 "maximum_scalar_absolute_difference":maximum_difference,"worst":worst,
 "maximum_absolute_normalized_operand":maximum_operand,"maximum_absolute_coefficient":maximum_coefficient,
 "all_observed_and_scalar_outputs_finite":True,"mismatch_tolerance":1e-10,
 "matmul_replay_warnings":len(actual_warnings),"fresh_labels_read":False,
 "fresh_model_selection":False,"new_fit_count":0,"backward_calls":0,
 "wall_seconds":time.perf_counter()-started,
 "root_cause_of_original_numpy_floating_status_warnings":"not established by this check",
 "scope":"Independent Python float64 scalar/f-sum check of every saved row; not exact-rational or compiler proof"}
D.write_json(out/"SUMMARY.json",summary)
print(json.dumps(summary,indent=2),flush=True)
