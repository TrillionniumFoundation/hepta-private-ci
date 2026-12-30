"""Sampled qualification of the separate closed-boundary/Taylor candidate."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT / "tools/hcsn/native_contact_20261213"))
import tensor_kernel as original
import polynomial_contact as candidate
import recall_benchmark as recall


def value_jac(function, points):
    inputs = points.detach().clone().requires_grad_()
    values = function(inputs)
    jac = torch.stack([torch.autograd.grad(values[:,i].sum(),inputs,retain_graph=i<3)[0]
                       for i in range(4)],1)
    return values.detach(),jac.detach()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new evidence path required")
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    low,high = torch.tensor(original.LOWER),torch.tensor(original.UPPER)
    corners = torch.tensor(list(itertools.product([0.,1.],repeat=8)))
    generator = torch.Generator().manual_seed(2026121404)
    physical = low+(high-low)*torch.cat((corners,torch.rand(64,8,generator=generator)))
    profiles,checks = [],{}
    for degree,margins in [(16,[-.08,-.01,0.,1e-12,1e-8,1e-5,.001,.01,.04,.08]),
                            (32,[-.1,-.01,0.,1e-12,1e-8,1e-5,.001,.01,.04,.12,.2,.3])]:
        x = torch.tensor(margins)
        points = torch.cat((physical[:,None,:].expand(-1,len(x),-1),x[None,:,None].expand(len(physical),-1,-1)),-1).reshape(-1,9)
        baseline,j0 = value_jac(original.contact_values,points)
        values,j1 = value_jac(lambda p:candidate.contact_values(p,degree),points)
        value_errors = (values-baseline).abs().max(0).values
        jac_error = float(((j1-j0).abs()/(1+j0.abs())).max())
        small = (points[:,8]>0)&(points[:,8]<=1e-5)
        relative = float(((values[small,2]/baseline[small,2])-1).abs().max())
        checks[f"degree_{degree}_values"] = bool(value_errors[0]<1e-10 and (value_errors[1:]<1e-12).all())
        checks[f"degree_{degree}_jacobian"] = jac_error < 1e-9
        checks[f"degree_{degree}_near_zero_call"] = relative < 1e-10
        profiles.append({"degree":degree,"rows":len(points),"jacobian_entries":j1.numel(),
            "max_absolute_value_error":value_errors.tolist(),"max_scaled_jacobian_error":jac_error,
            "max_near_zero_call_relative_error":relative,"margins":margins})
    config = json.loads((HERE/"recall_protocol.json").read_text())
    inputs,targets = (v[:32] for v in recall.datasets(config["seeds"][0],config)["train"])
    torch.manual_seed(2026121404)
    model = recall.RecallModel("financial_endogenous_ridge",config)
    with torch.no_grad():
        model.physical_q.copy_(torch.linspace(-.4,.4,model.units))
    def trajectory_gradient():
        features = model.features(inputs)
        w = recall.ridge_head(features,targets,.2)
        objective = (features@w-targets).square().sum()+.2*w.square().sum()
        gradient = torch.cat([v.reshape(-1) for v in torch.autograd.grad(objective,tuple(model.parameters()))])
        return features.detach(),gradient.detach()
    t0=time.perf_counter()
    feature0,gradient0=trajectory_gradient()
    reference_seconds=time.perf_counter()-t0
    recall.contact = SimpleNamespace(LOWER=original.LOWER,UPPER=original.UPPER,
        _model=lambda p:candidate.prepare(p,16),_channels=candidate.channels)
    try:
        t0=time.perf_counter()
        feature1,gradient1=trajectory_gradient()
        candidate_seconds=time.perf_counter()-t0
    finally:
        recall.contact=original
    feature_error=float((feature1-feature0).abs().max())
    gradient_error=float(((gradient1-gradient0).abs()/(1+gradient0.abs())).max())
    checks["same_weights_recurrent_features"]=feature_error<1e-11
    checks["same_weights_recurrent_gradient"]=gradient_error<1e-9
    try:
        candidate.contact_values(torch.cat(((low+high)/2,torch.zeros(1))).float())
        checks["fp32_remains_rejected"]=False
    except ValueError:
        checks["fp32_remains_rejected"]=True
    report={"status":"pass" if all(checks.values()) else "fail","checks":checks,
        "torch":torch.__version__,"dtype":"float64","device":"cpu","cuda_tested":False,
        "scope":"sampled values and derivatives; no uniform truncation or rounding certificate",
        "budgets":{"boundary_absolute":1e-10,"other_values_absolute":1e-12,"jacobian_scaled":1e-9,"near_call_relative":1e-10},
        "profiles":profiles,"recurrent_feature_max_error":feature_error,
        "recurrent_gradient_max_scaled_error":gradient_error,
        "single_observation_seconds":{"original":reference_seconds,"candidate":candidate_seconds,
            "scope":"one derivative integration check, no speed conclusion"},
        "sources":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),Path(candidate.__file__),Path(original.__file__),Path(recall.__file__),HERE/"recall_protocol.json"]}}
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report,indent=2))
    if report["status"]!="pass":raise SystemExit(1)


if __name__=="__main__":main()
