"""Independently reconstruct every recorded Q32 update and assessment loss."""
import hashlib
import json
from pathlib import Path
import statistics
import sys

S=1<<32

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def multiply(a,b):
    product=a*b
    value=abs(product)//S
    result=-value if product<0 else value
    if not -(1<<63)<=result<(1<<63):
        raise OverflowError("Intermediate Q32 result")
    return result

def forward(theta,controls):
    x=y=0.0
    for u,v in controls:
        x,y=theta[0]*x+0.20*y+u,-0.15*x+theta[1]*y+v
    return x,y

def loss(theta,episodes):
    values=[]
    for row in episodes:
        x,y=forward(theta,row["controls"]); a,b=row["target"]
        values.append(((x-a)**2+(y-b)**2)/2)
    return sum(values)/len(values)

def main():
    root=Path(sys.argv[1])
    p=json.loads((root/"PROTOCOL.json").read_text())
    result=json.loads((root/"results/RESULT.json").read_text())
    native=json.loads((root/"results/NATIVE_RECEIPT.json").read_text())
    fits=json.loads((root/"results/FIT_RESULTS.json").read_text())
    assessment=json.loads((root/"results/ASSESSMENT_INPUTS.json").read_text())
    keys={(seed,method) for seed in p["replicate_seeds"] for method in p["learning_methods"]}
    counters={k:0 for k in keys}; current={k:[0,0] for k in keys}
    directions={k:[0,0] for k in keys}; trace=hashlib.sha256(); rows=0
    for line in (root/"results/TRAINING_CURVES.jsonl").open():
        row=json.loads(line); key=(row["seed"],row["method"])
        assert key in keys and row["iteration"]==counters[key]
        assert row["parameters_q32"]==current[key]
        deltas=[]
        for gradient in row["gradient"]:
            assert abs(gradient)<=p["gradient_absolute_limit"]
            args=[round(gradient*S),-S,p["learning_rate_q32"],S,
                  -p["delta_bound_q32"],p["delta_bound_q32"]]
            value=multiply(multiply(multiply(args[0],args[1]),args[2]),args[3])
            value=max(args[4],min(args[5],value)); deltas.append(value)
            trace.update((json.dumps([args,value],separators=(",",":"))+"\n").encode())
        assert row["native_delta_q32"]==deltas
        bound=p["parameter_bound_q32"]
        updated=[max(-bound,min(bound,current[key][j]+deltas[j])) for j in range(2)]
        assert updated==row["next_parameters_q32"]
        dot=sum(row["reference_gradient"][j]*(updated[j]-current[key][j])/S for j in range(2))
        assert dot==row["reference_dot_actual_update"]
        directions[key][0]+=row["gradient_dot_reference"]<0
        directions[key][1]+=dot>0
        current[key]=updated; counters[key]+=1; rows+=1
    assert set(counters.values())=={p["iterations"]}
    assert len(fits)==len(keys) and {(f["seed"],f["method"]) for f in fits}==keys
    for fit in fits:
        key=(fit["seed"],fit["method"])
        assert fit["parameters_q32"]==current[key]
        assert fit["parameters"]==[v/S for v in current[key]]
        assert [fit["gradient_direction_errors"],fit["actual_first_order_ascent_directions"]]==directions[key]
    assert native["calls"]==2*rows and native["trace_sha256"]==trace.hexdigest() and native["mismatches"]==0
    residuals=[]; paired={}
    for row in result["source_rows"]:
        seed=row["seed"]; data=assessment[str(seed)]
        assert len(data)==p["assessment_episodes"]
        residuals.append(abs(loss((0,0),data)-row["frozen_initial"]))
        for method in p["learning_methods"]:
            theta=[v/S for v in current[(seed,method)]]
            residuals.append(abs(loss(theta,data)-row["methods"][method]["loss"]))
    assert max(residuals)<=1e-12
    for method in p["learning_methods"]:
        values=[r["methods"]["exact_adjoint"]["loss"]-r["methods"][method]["loss"] for r in result["source_rows"]]
        paired[method]={"mean_exact_minus_method":statistics.mean(values),
            "exact_wins":sum(v<0 for v in values),"ties":sum(v==0 for v in values),
            "exact_losses":sum(v>0 for v in values),"worst_exact_minus_method":max(values)}
    report={"schema":"hepta.cell.T3.record-audit.v1","fits":len(fits),"curve_rows":rows,
        "reconstructed_native_calls":2*rows,"trace_sha256":trace.hexdigest(),
        "all_parameter_chains_and_fits_match":True,"all_direction_counts_match":True,
        "maximum_independent_assessment_loss_residual":max(residuals),
        "assessment_loss_tolerance":1e-12,"paired_comparisons":paired,
        "source_sha256":digest(Path(__file__)),
        "scope":"Independent audit of retained cloud records; no new native calls, training or assessment data."}
    print(json.dumps(report,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
