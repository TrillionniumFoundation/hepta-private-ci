"""Independent checks of box profiling and end-to-end analytical curvature Jacobian."""
import importlib.util
import json
import sys
from pathlib import Path
import numpy as np


def bench_impl(path,out):
    import base64,io,torch
    spec=importlib.util.spec_from_file_location("gpu_fit",path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    fixture=np.load(io.BytesIO(base64.b85decode(mod.FIXTURE)))
    mod.torch.set_num_threads(1)
    fit=mod.Study(fixture,"cpu");s=fit.T(fixture["S"]);rng=np.random.default_rng(34589)
    y=fit.T(3*np.sin(7*s.numpy())-4*np.cos(4*s.numpy())+rng.normal(0,1,49))
    w=fit.T(np.exp(rng.normal(0,.7,49)))
    value,pars=fit.profiles(fit.grid,s,y,w)
    pars0=fit.T(np.array([.81,.127,-1.345,.862,1.694])).requires_grad_(True)
    reverse=mod.torch.autograd.functional.jacobian(lambda x: fit.graph(x,s)[0],pars0,vectorize=True)
    lp,J=fit.graph(pars0,s,True)
    d=dict(target=y.tolist(),weights=w.tolist(),all_sse=value.detach().tolist(),solutions=pars.detach().tolist(),jacobian=reverse.detach().tolist(),theta=pars0.detach().tolist(),analytic_vs_reverse=float((reverse-J[0]).abs().max().detach()))
    Path(out).write_text(json.dumps(d))
    print("batched profiles",len(pars),"gradient shape",list(reverse.shape))


def native_replay(path,out):
    from scipy.optimize import lsq_linear
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"deep-native-direct"))
    from native_graph import graph,prices,BASE_LOSS
    from study import S,BOUNDS
    raw=json.loads(Path(path).read_bytes());errs=[];co=[];active=0
    target=np.array(raw["target"]);weight=np.array(raw["weights"]);box=BOUNDS[2:].T
    for par,sse in zip(raw["solutions"],raw["all_sse"]):
        a,t,*coef=par;e,l=prices(a*(S-t));X=np.column_stack([np.ones_like(S),e,l-BASE_LOSS])*weight[:,None]
        ref=lsq_linear(X,target*weight,bounds=box,method='bvls',tol=1e-14)
        errs.append(abs(2*ref.cost-sse));co.append(max(abs(ref.x-coef)))
        active+=int(any(abs(ref.active_mask)>0))
    _,j=graph(raw["theta"],S,True)
    ans=dict(compared_box_candidates=len(co),candidates_with_active_bounds=active,max_sse_vs_scipy_bvls=max(errs),max_coef_vs_scipy_bvls=max(co),max_reverse_vs_gpu_analytic_jacobian=raw["analytic_vs_reverse"],max_reverse_vs_original_closed_form_jacobian=float(np.max(abs(np.array(raw["jacobian"])-j))))
    assert len(co)==315 and active>0 and max(errs)<1e-6 and max(co)<1e-6 and ans["max_reverse_vs_original_closed_form_jacobian"]<1e-5
    Path(out).write_text(json.dumps(ans,indent=2)+"\n");print(ans)

if __name__=="__main__":
    (bench_impl if sys.argv[1]=="pytorch" else native_replay)(*sys.argv[2:])
