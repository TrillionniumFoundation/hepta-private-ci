#!/usr/bin/env python3
"""Synthetic operator checks before opening any new actual derivative outputs."""
import argparse,hashlib,importlib.util,json,math,pathlib,time
import numpy as np
import torch
from frozen_numpy_forward import FrozenForward,head_features,quality,request_head_vjp
from audit_stop_head_vjp import head_parameters,split_parameters,directions
from audit_h2_head_vjp import torch_quality,TorchHeads
def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
parser=argparse.ArgumentParser()
for key in ("base-source","residual-source","recursive-source","output"):
    parser.add_argument("--"+key,required=True)
args=parser.parse_args()
base=module(args.base_source,"preflight_base")
residual=module(args.residual_source,"preflight_residual")
runner=module(args.recursive_source,"preflight_runner")
torch.set_num_threads(1);torch.set_grad_enabled(False)
started=time.perf_counter();rng=np.random.default_rng(930199);nodes,children=runner.graph()
source={p.name:__import__("hashlib").sha256(p.read_bytes()).hexdigest() for p in pathlib.Path(__file__).parent.glob("*.py")}
state_errors=[]
for mode in ("hepta","ordinary"):
    torch.manual_seed(930199)
    generator=base.Generator(12,mode); model=residual.ResidualGenerator(generator,"latest")
    for layer in model.delta:
        layer.weight.copy_(torch.randn_like(layer.weight)*.03);layer.bias.copy_(torch.randn_like(layer.bias)*.03)
    xs=[rng.normal(size=(3,d)).astype("float32") for d in (32,32,36,108)]
    ds=np.stack([np.cos((m+1)*(np.arange(12)+.5)*np.pi/12)*math.sqrt(2/12) for m in range(4)])
    frozen=FrozenForward({k:v.numpy() for k,v in generator.state_dict().items()},
        {"drive":{k:v.numpy() for k,v in model.drive.state_dict().items()},"delta":{k:v.numpy() for k,v in model.delta.state_dict().items()}},mode,"latest")
    zz,cc=frozen.tree(xs,ds,nodes)
    states=[model.initial([torch.from_numpy(x) for x in xs])]
    dirs=torch.from_numpy(ds.astype("float32"))
    for row in nodes[1:]:
        states.append(runner.transition(model,states[row["parent"]],row["action"],row["sign"]*.2*dirs[row["action"]]))
    tz=np.stack([np.stack([x.numpy() for x in s[0]],1) for s in states])
    tc=np.stack([np.stack([np.stack([x.numpy() for x in c],1) for c in s[1]],1) for s in states])
    err=max(float(np.max(np.abs(zz-tz))),float(np.max(np.abs(cc-tc))));assert err<3e-6
    state_errors.append(dict(mode=mode,maximum_error=err))

state={k:v.numpy() for k,v in generator.state_dict().items()}
theta,_=head_parameters(state);z=zz[0];feat=head_features(z,state)
tokens=rng.integers(0,8,size=(5,4))
target=[np.eye(8)[tokens].reshape(5,32),rng.uniform(-1,1,size=(5,32)),
        rng.uniform(0,1,size=(5,36)),rng.uniform(0,1,size=(5,108))]
u,loss,pred=quality(feat,theta,target,split_parameters)
cot=rng.uniform(.1,1,size=(3,5));cot/=cot.sum(1,keepdims=True)
g=request_head_vjp(feat,pred,loss,target,cot)
oracle=TorchHeads(base,z,state,target);tu,tl=oracle.evaluate(theta,split_parameters)
quality_error=float(np.max(np.abs(tu-u)));loss_error=float(np.max(np.abs(tl-loss)))
assert max(quality_error,loss_error)<2e-12
derivatives=[]
for name,d in directions():
    plus,_=oracle.evaluate(theta+1e-5*d,split_parameters)
    minus,_=oracle.evaluate(theta-1e-5*d,split_parameters)
    finite=((cot*plus).sum(1)-(cot*minus).sum(1))/(2e-5)
    analytic=g@d;error=float(np.max(np.abs(finite-analytic)));assert error<5e-9
    derivatives.append(dict(direction=name,maximum_error=error,requests=3))
record=dict(schema="h2-neural-head-operator-preflight-v1",complete=True,seed=930199,
    synthetic_state_checks=state_errors,quality_error=quality_error,loss_error=loss_error,
    derivatives=derivatives,maximum_derivative_error=max(r["maximum_error"] for r in derivatives),
    seconds=time.perf_counter()-started,source_hashes=source,
    scope="Random synthetic models and targets, not the actual frozen checkpoint study.")
pathlib.Path(args.output).write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
