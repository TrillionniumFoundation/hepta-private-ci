"""Independent flow oracle, filtration checks and total trajectory gradients."""
import argparse,json,time
from pathlib import Path
import numpy as np
from scipy.linalg import expm
import torch
from model import InitialStatePortfolio,PATHS,root_loss
from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients

def qualification():
    torch.set_num_threads(1)
    started=time.perf_counter()
    rng=np.random.default_rng(20261228)
    max_flow_error=0.
    for _ in range(80):
        drive,duration=rng.normal(size=2)
        q=affine_coefficients(torch.tensor(drive,dtype=torch.float64),torch.tensor(duration,dtype=torch.float64),.05,.8)
        c,p,h,dt=(float(q[k]) for k in ("call","put","hit","dt"))
        matrix=np.array([[-.75,.75*h/4,.75*(3*c+9*p)/16],[0,-(.5+h),.5],[0,0,0]])
        b,a=rng.uniform(size=2)
        expected=expm(matrix*dt)@np.array([b,a,1.])
        actual=np.array([float(q["db"])*b+float(q["g"])*a+float(q["rb"]),float(q["da"])*a+float(q["ra"])])
        max_flow_error=max(max_flow_error,float(np.max(np.abs(expected[:2]-actual))))
        assert np.all(actual>=-1e-13) and np.all(actual<=1+1e-13)
    assert max_flow_error<1e-12
    model=InitialStatePortfolio(7,width=3,seed=28).double()
    features=torch.tensor(rng.normal(size=(4,4,7)),dtype=torch.float64)
    observed=torch.arange(4)
    predictions,log_probs=model.enumerate(features,observed)
    mass_error=float((log_probs.exp().sum(-1)-1).abs().max().detach())
    assert mass_error<1e-13
    causal_max=0.
    for index,path in enumerate(PATHS):
        for row in range(4):
            actual,actions=model.run(features[row:row+1],observed[row:row+1],path)
            causal_max=max(causal_max,float((actual-predictions[row:row+1,index]).abs().max().detach()))
            assert actions==path
    assert causal_max<1e-13
    altered=features.clone()
    for row in range(4):
        for mode in range(4):
            if row!=mode: altered[row,mode]+=1000
    changed_predictions,changed_probs=model.enumerate(altered,observed)
    assert torch.equal(predictions,changed_predictions) and torch.equal(log_probs,changed_probs)
    context,initial=model.encode(features,observed)
    for mode in range(4):
        after=model.refine(context,initial,mode,0)
        assert all(torch.equal(after[:,m],initial[:,m]) for m in range(4) if m!=mode)
        assert after.min()>=0 and after.max()<=1
    sampled_counts={str(path):0 for path in PATHS}
    sample_generator=torch.Generator().manual_seed(2901)
    for trial in range(256):
        row=trial%4
        actual,actions=model.run(features[row:row+1],observed[row:row+1],
                                 policy="sample",generator=sample_generator)
        assert actions in PATHS
        assert torch.allclose(actual,predictions[row:row+1,PATHS.index(actions)],
                              rtol=0,atol=1e-13)
        sampled_counts[str(actions)]+=1
    for row in range(4):
        first=torch.Generator().manual_seed(4700+row)
        second=torch.Generator().manual_seed(4700+row)
        y1,a1=model.run(features[row:row+1],observed[row:row+1],
                        policy="sample",generator=first)
        y2,a2=model.run(altered[row:row+1],observed[row:row+1],
                        policy="sample",generator=second)
        assert a1==a2 and torch.equal(y1,y2)
    costs,log_probs,_=model.costs(features,observed,.03)
    root_loss(costs,log_probs,1.2).backward()
    records=[]
    selections=[("initializer.weight",(2,0)),("encoders.0.weight",(0,1)),("rates.2.weight",(0,1)),
                ("readouts.1.weight",(1,0)),("actor.weight",(1,0))]
    parameters=dict(model.named_parameters())
    for name,index in selections:
        parameter=parameters[name]; analytic=float(parameter.grad[index]); old=float(parameter[index].detach())
        values=[]
        for shift in (1e-5,-1e-5):
            with torch.no_grad():
                parameter[index]=old+shift
                c,lp,_=model.costs(features,observed,.03)
                values.append(float(root_loss(c,lp,1.2)))
        with torch.no_grad(): parameter[index]=old
        finite_difference=(values[0]-values[1])/2e-5
        error=abs(analytic-finite_difference)
        assert error<2e-9,(name,analytic,finite_difference)
        records.append(dict(parameter=name,analytic=analytic,finite_difference=finite_difference,absolute_error=error))
    law_gradient=float(parameters["actor.weight"].grad.norm())
    assert law_gradient>1e-9
    model.zero_grad(set_to_none=True)
    c,lp,_=model.costs(features,observed,.03)
    root_loss(c,lp.detach(),1.2).backward()
    assert parameters["actor.weight"].grad is None
    c=torch.tensor([[0.,0.],[2.,2.]],dtype=torch.float64)
    lp=torch.full_like(c,-np.log(2))
    nonlinear=float(root_loss(c,lp,1)); neutral=float(root_loss(c,lp,0))
    assert abs(nonlinear-np.log((1+np.exp(2))/2))<1e-14
    assert neutral==1 and nonlinear>neutral
    return dict(schema="hepta.initial-state-bridge.qualification.v3",passed=True,
        scope="synthetic functional and numerical qualification, no natural-task efficacy",
        flow_cases=80,flow_oracle_max_absolute_error=max_flow_error,path_count=len(PATHS),
        probability_mass_max_error=mass_error,actual_vs_enumerated_max_error=causal_max,
        hidden_target_invariance=True,unrelated_state_preserved=True,total_gradient_checks=records,
        sampled_causal_trajectories=256,sampled_path_counts=sampled_counts,
        sampled_hidden_target_invariance=True,
        actor_law_gradient_norm=law_gradient,detached_law_omits_actor_gradient=True,
        root_vs_conditional_distinguished=True,torch_version=torch.__version__,
        elapsed_seconds=time.perf_counter()-started)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();result=qualification();args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,allow_nan=False))
