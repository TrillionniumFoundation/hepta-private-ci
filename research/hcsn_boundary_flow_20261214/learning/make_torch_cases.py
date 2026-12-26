"""Freeze independent analytic-oracle cases before any Torch/cloud execution."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np

from independent_review import IndependentField


HERE = Path(__file__).resolve().parent
GRAPH = np.array([[0.,0.],[1.,0.]])
DT = 1/128


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def oracle_one(field, initial, theta, steps, drive):
    y = np.array(initial, dtype=np.float64)
    n = len(y)
    d = np.hstack((np.eye(n),np.zeros((n,3))))
    def derivative(j,p,sensitivity):
        return j@sensitivity+np.hstack((np.zeros((n,n)),p))
    for _ in range(steps):
        f,j,p = field.evaluate(y,theta,drive)
        y1,d1 = y+DT*f,d+DT*derivative(j,p,d)
        f,j,p = field.evaluate(y1,theta,drive)
        y2,d2 = .75*y+.25*(y1+DT*f),.75*d+.25*(d1+DT*derivative(j,p,d1))
        f,j,p = field.evaluate(y2,theta,drive)
        y,d = y/3+(2/3)*(y2+DT*f),d/3+(2/3)*(d2+DT*derivative(j,p,d2))
    loss,gy,gp = field.terminal(y,theta)
    gradient = gy@d
    gradient[n:] += gp
    return y,loss,gradient[:n],gradient[n:]


def add_oracle(field, case):
    initial = np.asarray(case["initial_state"],dtype=np.float64)
    theta = np.asarray(case["theta"],dtype=np.float64)
    single = initial.ndim == 1
    states = initial.reshape(-1,initial.shape[-1])
    parameters = np.broadcast_to(theta,states.shape[:-1]+(3,))
    drives = np.broadcast_to(np.asarray(case.get("drive",0.),dtype=np.float64),(len(states),2))
    results = [oracle_one(field,y,p,case["steps"],v) for y,p,v in zip(states,parameters,drives)]
    count = len(states)
    final = np.stack([r[0] for r in results]).reshape(initial.shape)
    initial_grad = (np.stack([r[2] for r in results])/count).reshape(initial.shape)
    parameter_grad = np.stack([r[3] for r in results])/count
    if theta.ndim==1:
        parameter_grad = parameter_grad.sum(axis=0)
    else:
        parameter_grad = parameter_grad.reshape(theta.shape)
    case["expected"] = {"final_state":final.tolist(),"mean_terminal_loss":float(np.mean([r[1] for r in results])),
                        "initial_state_gradient":initial_grad.tolist(),"theta_gradient":parameter_grad.tolist()}
    return case


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--table",type=Path,default=HERE.parent/"reference/liquidity_field_table_v1.json")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a new frozen case file is required")
    theta=[.2,.7,.0004]
    initial=[.018,0.,.3,-.012,0.,-.2]
    exterior=[-.9,.2,-1.5,.29,.9,.5]
    contact=[0.,.2,.3,0.,.4,-.2]
    core_edge=[-.12,.3,-.5,.2,.9,.4]
    cases=[
        {"name":"nominal_32","initial_state":initial,"theta":theta,"steps":32},
        {"name":"nominal_128","initial_state":initial,"theta":theta,"steps":128},
        {"name":"joint_C1_contact","initial_state":contact,"theta":theta,"steps":32},
        {"name":"restoring_core_join","initial_state":core_edge,"theta":theta,"steps":32},
        {"name":"both_exterior_strips","initial_state":exterior,"theta":theta,"steps":128},
        {"name":"negative_coupling_and_amplitude","initial_state":[-.4,1.2,-1.6,.25,.4,.4],
         "theta":[-.4,1.1,-.00045],"drive":[.02,-.03],"steps":128},
        {"name":"zero_amplitude_sensitivity","initial_state":initial,"theta":[.2,.7,0.],"steps":32},
        {"name":"admitted_domain_faces","initial_state":[-1.,0.,-2.,.3,1.62,.6],
         "theta":[.5,1.2,.00049],"steps":32},
        {"name":"shared_parameter_batch","initial_state":[initial,exterior,contact],"theta":theta,
         "drive":[.02,-.03],"steps":32},
        {"name":"paired_parameter_batch","initial_state":[initial,exterior,core_edge],
         "theta":[theta,[-.3,1.1,-.00045],[.1,.4,.0001]],
         "drive":[[0.,.01],[-.03,.02],[.01,-.02]],"steps":32},
    ]
    field=IndependentField(args.table,GRAPH,4.)
    cases=[add_oracle(field,c) for c in cases]
    result={"schema":"hcsn-torch-crosscheck-cases-v1",
        "frozen_before_torch_execution":True,"created_utc":datetime.now(timezone.utc).isoformat(),
        "graph":GRAPH.tolist(),"dt":DT,"dtype":"float64",
        "initial_policy":"fixed margin/h/z; loss in a=x+b(z,theta),h,z",
        "objective":"mean over samples of 0.5*sum([1,.3,.2] repeated * (absolute-[0,.1,0] repeated)^2)",
        "oracle":"independent direct polynomial evaluation, analytic RHS derivatives, forward sensitivities through the exact SSPRK3 computational graph",
        "uses_root_complex_step":False,"uses_torch_or_autograd":False,
        "tolerances":{"state":{"absolute":2e-11,"relative":2e-11},
                      "loss":{"absolute":2e-11,"relative":2e-11},
                      "gradient":{"absolute":2e-8,"relative":2e-9}},
        "cases":cases,
        "benchmark":{"steps":128,"batch_size":32,"warmup":1,"repeats":3,
                     "theta":theta,"drive":[0.,0.],"initial_cycle":[initial,exterior,contact,core_edge]},
        "source_sha256":{"table":digest(args.table),"oracle":digest(HERE/"independent_review.py"),
                         "case_generator":digest(__file__)},
        "scope":"finite derivative qualification; benchmark is 128-step forward plus backward, with no optimizer update or comparative training claim"}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"cases":len(cases),"output_sha256":digest(args.output),"source_sha256":result["source_sha256"]}))


if __name__=="__main__":
    main()
