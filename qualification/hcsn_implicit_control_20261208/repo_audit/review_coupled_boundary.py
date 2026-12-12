"""Independent extension of coupled-QVI checks into the release-stop regime."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/"math_work/coupled_boundary"
sys.path.insert(0,str(SOURCE))
from qualify import fixture,flatten_result
import oracle


def main():
    layer,gains,links=fixture()
    floors=np.array([c.minimum_cost for c in layer.cells])
    rng=np.random.default_rng(120841)
    cases=[]
    for third_drive in (-8.,-12.,-18.):
        drive=np.array([-2.,-.5,third_drive,1.])
        laws=tuple(rng.dirichlet(np.full(n,3.)) for n in layer.state_sizes)
        actual=layer.solve(drive,laws,gains,links)
        independent=oracle.solve(layer.cells,drive,laws,gains,links,floors)
        assert actual["local"][2]["regime"]=="release_into_stopping_region"
        primal_error=float(np.max(abs(flatten_result(actual)-flatten_result(independent))))
        assert primal_error<1e-10
        cot=rng.normal(size=16);cot/=np.linalg.norm(cot)
        vjp=layer.adjoint(actual,cot[:4],cot[4:8],cot[8:].reshape(4,2))
        gradients=[]
        for name in ("drive","gains","links","minimum_costs","laws"):
            direction={"drive":np.zeros(4),"gains":np.zeros((4,2)),"links":np.zeros((4,4)),
                       "minimum_costs":np.zeros(4),"laws":[np.zeros(n) for n in layer.state_sizes]}
            if name=="laws":
                for value in direction["laws"]:
                    value[:]=rng.normal(size=len(value));value-=value.mean()
                norm=np.sqrt(sum(v@v for v in direction["laws"]))
                direction["laws"]=[v/norm for v in direction["laws"]]
                analytic=sum(a@b for a,b in zip(vjp["laws"],direction["laws"]))
            else:
                direction[name]=rng.normal(size=direction[name].shape)
                direction[name]/=np.linalg.norm(direction[name])
                analytic=float(np.sum(vjp[name]*direction[name]))
            for h in (1e-4,1e-5):
                values=[]
                for sign in (-1,1):
                    out=oracle.solve(layer.cells,drive+sign*h*direction["drive"],
                                     tuple(a+sign*h*b for a,b in zip(laws,direction["laws"])),
                                     gains+sign*h*direction["gains"],links+sign*h*direction["links"],
                                     floors+sign*h*direction["minimum_costs"])
                    values.append(float(cot@flatten_result(out)))
                finite_difference=(values[1]-values[0])/(2*h)
                error=abs(finite_difference-analytic)
                assert error<1e-6
                gradients.append(dict(parameter=name,step=h,analytic=float(analytic),
                                      independent_fd=finite_difference,error=error))
        cases.append(dict(drive=drive.tolist(),regimes=[x["regime"] for x in actual["local"]],
                          primal_error=primal_error,gradient_checks=gradients))
    paths=[SOURCE/"layer.py",SOURCE/"oracle.py",SOURCE/"UPSTREAM_MANIFEST.json",Path(__file__)]
    report=dict(scope="Independent review extension: simultaneous coupled layer in a release-stop branch, fixed current laws",
                cases=cases,max_primal_error=max(x["primal_error"] for x in cases),
                max_vjp_error=max(g["error"] for x in cases for g in x["gradient_checks"]),
                source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (HERE/"COUPLED_BOUNDARY_REVIEW.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("cases","source_sha256")},indent=2))


if __name__=="__main__":main()
