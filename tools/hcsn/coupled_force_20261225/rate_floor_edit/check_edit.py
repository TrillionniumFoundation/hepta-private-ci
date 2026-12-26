"""Preflight of real convex edits, independent optimizer and failure accounting."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from problem import ContinuousRate,Problem
from dual import solve


class FaultRate(ContinuousRate):
    def evaluate(self,theta):
        answer=super().evaluate(theta)
        self.calls=getattr(self,"calls",0)+1
        if self.calls==2:
            raise ArithmeticError("declared failure after real rate evaluation")
        return answer


def run():
    here=Path(__file__).resolve().parent
    path=here/"CHECKS.json"
    if path.exists():
        raise FileExistsError("fresh local-edit preflight evidence required")
    operator=ContinuousRate(order=16)
    base=np.array([.5,.3,.6]);lo=np.array([0.,0.,0.]);hi=np.array([.8,1.,1.]);diagonal=np.array([1.,2.,.5])
    corner=np.array([0.,1.,1.])
    target=(operator.evaluate(base)["log_rate"]+operator.evaluate(corner)["log_rate"])/2
    make=lambda op=operator:Problem(op,base,diagonal,lo,hi,dict(kind="log_rate",value=target))
    result=solve(make())
    assert result["status"]=="qualified" and result["gap"]<=1e-8
    problem=make();problem.initialize(operator.evaluate(corner))
    def constraint(x):
        return problem.constraint(operator.evaluate(x))
    oracle=minimize(lambda x:problem.quadratic(x),corner,jac=True,method="SLSQP",bounds=list(zip(lo,hi)),
        constraints=[dict(type="ineq",fun=lambda x:-constraint(x)[0],jac=lambda x:-constraint(x)[1])],
        options=dict(maxiter=200,ftol=1e-13))
    assert oracle.success
    objective=problem.quadratic(oracle.x)[0]
    assert abs(result["quadratic"]-objective)<2e-8
    assert result["lower_bound"]<=objective+1e-11<=result["upper_bound"]+2e-8
    cap=solve(make(),max_calls=1)
    assert cap["status"]=="full_evaluation_cap" and not cap["qualified"]
    assert cap["evaluation_attempts"]==1 and cap["evaluation_completed"]==1 and cap["parameters"] is not None
    fault=solve(make(FaultRate(order=16)))
    assert fault["status"]=="failed" and fault["parameters"] is not None
    assert fault["evaluation_attempts"]==2 and fault["evaluation_completed"]==1
    assert fault["history"][-1]["status"]=="failed" and fault["history"][-1]["call_seconds"]>0
    wall=solve(make(),max_seconds=.001)
    assert wall["status"]=="wall_cap" and not wall["qualified"]
    assert wall["evaluation_attempts"]==wall["evaluation_completed"]
    edge=[]
    for target_spec,expected in [(dict(kind="maximum_corner"),"maximum_corner"),
        (dict(kind="log_rate",value=operator.evaluate(base)["log_rate"]-.1),"already_feasible"),
        (dict(kind="log_rate",value=operator.evaluate(corner)["log_rate"]+.1),"infeasible")]:
        row=solve(Problem(operator,base,diagonal,lo,hi,target_spec))
        assert row["status"]==expected and row["qualified"]
        edge.append(row)
    output=dict(status="passed",ordinary_edit=result,
        independent_oracle=dict(parameters=oracle.x.tolist(),objective=objective,success=bool(oracle.success),constraint=constraint(oracle.x)[0]),
        call_cap=cap,wall_cap=wall,real_work_fault=fault,edge_cases=edge,
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["problem.py","dual.py","interval_bound.py","check_edit.py","PROTOCOL.json"]})
    path.write_text(json.dumps(output,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"status":"passed","gap":result["gap"],"quadratic":result["quadratic"],
        "oracle_difference":result["quadratic"]-objective,"edit_seconds":result["seconds"],
        "failed_attempts":fault["evaluation_attempts"],"wall_completed":wall["evaluation_completed"]}))


if __name__=="__main__":
    run()
