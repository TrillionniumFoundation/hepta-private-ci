"""Exact static witness: same future observation law, opposite current readout.

No model is instantiated. Two rational transition products check the algebraic
witness; no canonical-history reachability or scientific sample is claimed.
"""
import argparse
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path

import numpy as np


WEIGHTS_SHA = "b4439dd4cbd682358ca20cc799e58259cf57402f86ce5ec093e192a81559fb9e"
BASE_SHA = "6b7c3b48c0550632a8d1b38d3d8afe1d2f3735bd4df00814cb8310ea9631bab7"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(weights):
    raw = weights.read_bytes()
    assert sha(raw) == WEIGHTS_SHA
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        base = z["base_npz"].tobytes()
        rt = tuple(tuple(F(float(v)) for v in row) for row in z["transition"])
        re = tuple(tuple(F(float(v)) for v in row) for row in z["emission"])
        clock = tuple(F(float(v)) for v in z["clock"])
        rr = tuple(tuple(F(float(v)) for v in row) for row in z["readout"])
    assert sha(base) == BASE_SHA
    with np.load(io.BytesIO(base),allow_pickle=False) as z:
        bt = tuple(tuple(tuple(F(float(v)) for v in row) for row in item) for item in z["transition"])
        be = tuple(tuple(tuple(F(float(v)) for v in row) for row in item) for item in z["emission"])
        br = tuple(tuple(F(float(v)) for v in row) for row in z["readout"])
    t = [[F(0) for _ in range(152)] for _ in range(152)]
    ep = [F(0) for _ in range(152)]
    sign = [F(0) for _ in range(152)]
    expected = []
    for k in range(12):
        h,p = bt[k][0][1],be[k][1][0]
        assert bt[k] == ((1-h,h),(h,1-h))
        assert be[k] == ((1-p,p),(p,1-p))
        for u in range(2):
            for v in range(2):t[2*k+u][2*k+v] = bt[k][u][v]
            ep[2*k+u] = be[k][1][u]
            sign[2*k+u] = br[0][2*k+u]-br[1][2*k+u]
        expected.append((2*p-1)*(1-2*h))
    for u in range(128):
        for v in range(128):t[24+u][24+v] = rt[u][v]
        ep[24+u] = re[1][u]
        sign[24+u] = rr[0][u]-rr[1][u]
    for u in range(0,128,2):
        p = re[1][u]
        assert re[1][u+1] == 1-p and clock[u+1] == clock[u]
        expected.append((2*p-1)*(1-clock[u]))
    assert sign == [F(1 if i%2==0 else -1) for i in range(152)]
    assert all(sum(row[v] for row in t)==1 for v in range(152))
    coefficients = [sum((2*ep[u]-1)*t[u][v] for u in range(152)) for v in range(152)]
    assert coefficients[::2] == expected
    assert coefficients[1::2] == [-c for c in expected]
    assert min(expected)==0 and max(expected)==F(1905,2048)
    # These are normalized positive beliefs at a positive observation cursor.
    # The B/R weights stay 1/2 each; only one R pair at clock=1 is perturbed.
    baseline = [F(1,48)]*24 + [F(1,256)]*128
    qa,qb = list(baseline),list(baseline)
    delta = F(1,512)
    qa[24] += delta; qa[25] -= delta
    qb[24] -= delta; qb[25] += delta
    assert sum(qa)==sum(qb)==1 and min(qa)>0 and min(qb)>0
    assert clock[0]==clock[1]==1
    assert [row[24] for row in t] == [row[25] for row in t]
    pa = [sum(x*y for x,y in zip(row,qa)) for row in t]
    pb = [sum(x*y for x,y in zip(row,qb)) for row in t]
    assert pa==pb
    read_a = sum(x*y for x,y in zip(sign,qa))
    read_b = sum(x*y for x,y in zip(sign,qb))
    forecast_a = sum(x*y for x,y in zip(ep,pa))
    forecast_b = sum(x*y for x,y in zip(ep,pb))
    assert read_a==F(1,256) and read_b==-F(1,256)
    assert forecast_a==forecast_b==F(1,2)
    # A common positive emission update therefore leaves exactly equal future
    # states for either observation; induction gives equal laws for all suffixes.
    assert all(0 < value < 1 for value in ep)
    return dict(schema="hepta.renewal-query-forecast-static-witness.v1",status="passed",
        weights_sha256=WEIGHTS_SHA,original_base_sha256=BASE_SHA,
        exact_fraction_forecast_coefficients=[str(x) for x in expected],
        coefficient_min=str(min(expected)),coefficient_max=str(max(expected)),
        forecast_mean_sign_sufficient_absolute_margin=str((max(expected)-min(expected))/2),
        strictly_positive_belief_a=[str(x) for x in qa],
        strictly_positive_belief_b=[str(x) for x in qb],
        current_latent_signed_readout_a=str(read_a),current_latent_signed_readout_b=str(read_b),
        next_plus_forecast_a=str(forecast_a),next_plus_forecast_b=str(forecast_b),
        full_next_predicted_joint_states_equal=True,
        all_future_observation_laws_equal_by_induction=True,
        branch_gates_unchanged=["1/2","1/2"],state_cursor_domain="strictly positive cursor",
        canonical_genesis_reachability_claim=False,
        arbitrary_owner_history_admission_claim=False,
        rational_static_transition_products=2,model_step_calls=0,model_forecast_calls=0,
        scientific_samples=0,native_calls=0,parameter_edits=0,
        source_sha256=sha(Path(__file__).read_bytes()))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report=verify(args.weights)
    with args.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps({k:v for k,v in report.items() if k not in
        ("strictly_positive_belief_a","strictly_positive_belief_b","exact_fraction_forecast_coefficients")},indent=2))
