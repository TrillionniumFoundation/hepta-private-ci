"""Freeze existing equity/abandonment-option curves and independently check Green values."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import torch
from scipy.optimize import brentq

PINNED = {
    "quotes.py":"1925c61303c6fca5fd5d86b1bf00be91bc64a130f278e4bc85d16e90a5faf8dc",
    "paired.py":"d08132ff5aab1578c1144f65f30d275a505a759d8ec2a526e8947852e996642d",
    "curve.json":"87ce94b0d27c38a26c5c0fbfb9bfe7ee01c90817a6b618b26a7a4c028345fae6",
    "active/abandonment.py":"f22ed607b3f48aa3ee3a7d5830a8e62dca23defc33b016114e9f89217b3d581e",
    "active/option_check.py":"4a7b702b278219b726f6aa0f1266b4ac5241163ea51551edeab61b4d8d1b8d1b",
    "active/OPTION_ZH.md":"968598613cd9c5c7ce7e8b5841cfa0e5efc4cc0907c2707d15b46114acf9bbd6",
    "REPRICING_ZH.md":"a2e996d8fe82cd7e80cdf87a535d976d71a1cae9042e033d968c399aab2e866b",
}


def prepare(source_root, output):
    if output.exists():
        raise FileExistsError("fresh frozen curve destination required")
    folder = source_root/"tools/hcsn/paired_renewal_20261225"
    for name,digest in PINNED.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("financial source identity differs: "+name)
    sys.path[:0] = [str(folder/"active"),str(folder)]
    from abandonment import contract, put_level
    from option_check import green
    from quotes import Q0, GAMMA, R, DELTA, ALPHA, TAX, C, SIGMA
    torch.set_num_threads(1)
    q = torch.tensor(Q0,dtype=torch.float64)
    x = torch.arange(9,dtype=torch.float64)/10
    x.requires_grad_()
    e,p,forced,b = contract(x,q)
    pb = put_level(b)[0]
    call,put = e/b,p/pb
    call_slope = torch.autograd.grad(call.sum(),x,retain_graph=True)[0]
    put_slope = torch.autograd.grad(put.sum(),x)[0]
    arrays = [v.detach().numpy() for v in (x,call,put,call_slope,put_slope)]
    x_np,a,pi,da,dpi = arrays
    assert a[0] == 0 and da[0] == 0 and pi[0] == 1
    assert np.all(a[1:] > 0) and np.all(da[1:] > 0) and np.all(dpi < 0)
    b_ref,mandatory,equity,*_ = green(Q0)
    pb_ref = -mandatory(0)
    ref_e = np.array([equity(v) for v in x_np])
    ref_p = ref_e-np.array([mandatory(v) for v in x_np])
    checks = dict(boundary_error=abs(float(b)-b_ref),
        equity_amount_error=float(np.max(abs(e.detach().numpy()-ref_e))),
        option_amount_error=float(np.max(abs(p.detach().numpy()-ref_p))),
        mandatory_amount_error=float(np.max(abs(forced.detach().numpy()-(ref_e-ref_p)))),
        option_level_error=abs(float(pb)-pb_ref),
        normalized_put_error=float(np.max(abs(pi-np.exp(-GAMMA*x_np)))),
        normalized_put_slope_error=float(np.max(abs(dpi+GAMMA*pi))))
    assert max(checks.values()) < 2e-10
    def drift(distance):
        amount,option,_,level = contract(torch.tensor(distance,dtype=torch.float64),q)
        return float(.52-.4*amount/level-.7*option/put_level(level)[0])
    roots = [brentq(drift,*interval,xtol=1e-13) for interval in [(0.,.3),(.4,.8)]]
    slope = -.4*da+.7*GAMMA*pi
    assert slope[0] > 0 and slope[-1] < 0 and roots[0] < roots[1]
    result = dict(schema="hepta.hcsn.coupled-force.frozen-financial-curves.v1",
        source_commit="829c8f4e7397e323ebed94058566d423aaaa2a6f",source_sha256=PINNED,
        producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        physical_contract=dict(q=Q0,r=R,delta=DELTA,alpha=ALPHA,tax=TAX,coupon=C,
                               financial_sigma=SIGMA,principal=1.,maturity=1.,boundary=float(b),
                               option_boundary_amount=float(pb),gamma=GAMMA),
        meaning="A=original equity E/b; Pi=counterfactual mandatory-financing abandonment option P/p_b. The below-boundary financing assumption is an extension, not a vanilla put in the original article.",
        neural_scope="Fixed curves borrowed as forces; new neural drift/noise do not reprice these financial contracts.",
        spacing=.1,cells=8,nodes=x_np[1:].tolist(),call=a[1:].tolist(),put=pi[1:].tolist(),
        call_slope=da[1:].tolist(),put_slope=dpi[1:].tolist(),
        boundary_contact=dict(call=a[0],call_slope=da[0],put=pi[0],put_slope=dpi[0]),
        checks=checks,example=dict(input=.52,kappa=.4,rho=.7,drift_roots=roots,
             drift_slopes_at_nodes=slope[1:].tolist(),boundary_drift_slope=float(slope[0])),
        environment=dict(torch=torch.__version__,numpy=np.__version__))
    output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({"checks":checks,"example":result["example"]},indent=2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    prepare(args.source_root,args.out)
