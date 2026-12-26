"""Real-edit, near-corner and failure-accounting preflight for the fast qualifier."""
import hashlib
import json
from pathlib import Path
import numpy as np
from fast import solve_fast,Problem
from problem import ContinuousRate


class FaultRate(ContinuousRate):
    def evaluate(self,theta):
        result=super().evaluate(theta)
        self.calls=getattr(self,"calls",0)+1
        if self.calls==2:
            raise ArithmeticError("declared failure after real fast-path rate calculation")
        return result


def run():
    here=Path(__file__).resolve().parent
    out=here/"CHECKS.json"
    if out.exists():
        raise FileExistsError("fresh fast-path preflight required")
    op=ContinuousRate(order=16)
    base=[.5,.3,.6];diagonal=[1,2,.5];lo=[0,0,0];hi=[.8,1,1];corner=np.array([0.,1.,1.])
    maximum=op.evaluate(corner)["log_rate"]
    target=(op.evaluate(np.array(base))["log_rate"]+maximum)/2
    make=lambda operator=op,value=target:Problem(operator,base,diagonal,lo,hi,dict(kind="log_rate",value=value))
    ordinary=solve_fast(make())
    assert ordinary["status"]=="qualified" and ordinary["gap"]<=1e-8
    near=solve_fast(make(value=maximum-1e-11))
    assert near["status"]=="qualified_near_corner" and near["gap"]<=1e-8
    inaccessible=solve_fast(make(value=maximum+1e-11))
    assert inaccessible["status"]=="infeasible" and inaccessible["qualified"]
    failed=solve_fast(make(FaultRate(order=16)))
    assert failed["status"]=="failed" and failed["parameters"] is not None
    assert failed["evaluation_attempts"]==2 and failed["evaluation_completed"]==1
    assert failed["history"][-1]["call_seconds"]>0
    capped=solve_fast(make(),max_calls=1)
    assert capped["status"]=="full_evaluation_cap" and not capped["qualified"] and capped["parameters"] is not None
    wall=solve_fast(make(),max_seconds=.001)
    assert wall["status"]=="wall_cap" and not wall["qualified"]
    report=dict(status="passed",ordinary=ordinary,near_corner=near,inaccessible=inaccessible,
        real_work_failure=failed,call_cap=capped,wall_cap=wall,
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["fast.py","PROTOCOL.json","check_fast.py"]})
    out.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"status":"passed","ordinary_gap":ordinary["gap"],"near_corner_gap":near["gap"],
                      "ordinary_seconds":ordinary["seconds"]}))


if __name__=="__main__":
    run()
