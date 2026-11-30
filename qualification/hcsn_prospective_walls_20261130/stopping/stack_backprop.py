"""Train precisely the same nonlinear physical two-layer graph by BP or supervised writes."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
import torch

from ordinary_label_write import deployment, features, inputs, metrics, response, ridge
from stack_label_write import channels, load_prices, second_fit, write
from transition_timing import Layer


SEEDS = (151,307,619)
ADAM = (1,4,16,64,256)
LBFGS = (1,4,16,64)
SCALE = 1/256
timer = time.perf_counter


class WallStack(torch.nn.Module):
    def __init__(self,layer,price,seed,weights=None):
        super().__init__()
        self.layer = layer
        self.base_logits = torch.from_numpy(np.log(np.eye(4)+layer.q/layer.gamma))
        self.base_response = response(layer,self.base_logits).detach()
        self.price_values = torch.from_numpy(price[1])
        self.gamma = price[2]
        left,right = np.triu_indices(6,1)
        self.left,self.right = torch.from_numpy(left),torch.from_numpy(right)
        rng=torch.Generator().manual_seed(seed)
        pars=[]
        for j,(groups,inputs_) in enumerate(((188,562),(23,67))):
            if weights is None:
                tensor=torch.randn((groups,2,4,4),generator=rng,dtype=torch.float64)/np.sqrt(inputs_)
            else:
                tensor=(weights[j]-self.base_logits)/SCALE
            pars.append(torch.nn.Parameter(tensor))
        self.coords = torch.nn.ParameterList(pars)

    def effective(self,i,inputs):
        delta=(response(self.layer,self.base_logits+SCALE*self.coords[i])-self.base_response)/SCALE
        return delta[...,:3].permute(0,3,1,2).reshape(-1,8)[:inputs,:6]

    def kernels(self):
        return self.effective(0,562),self.effective(1,67)

    def forward(self,x,kernels=None):
        first,last=self.kernels() if kernels is None else kernels
        s=x@first
        margin=.45*torch.tanh(s[:,self.left]-s[:,self.right])
        margin=torch.cat((margin,-margin),1)
        pos=margin.clamp(0,.45)*((len(self.price_values)-1)/.45)
        index=pos.long().clamp(0,len(self.price_values)-2)
        t=pos-index
        equity=(1-t)*self.price_values[index]+t*self.price_values[index+1]
        put=torch.where(margin<=0,1+1/self.gamma-margin.exp(),(-self.gamma*margin).exp()/self.gamma)
        data=torch.cat((s,equity,put,torch.ones((len(s),1),dtype=s.dtype)),dim=1)
        return data@last


def direct(layer,price,x,y,subjects,xe):
    start=timer()
    # The physical source comparison and all submodules use the same fixed architecture.
    ref=torch.from_numpy(np.log(np.eye(4)+layer.q/layer.gamma))
    oof=np.empty((len(y),6))
    seeds=np.unique(subjects)
    phase=np.zeros(3)
    for fold in (0,1,2,None):
        mask=(np.isin(subjects,seeds[fold::3]) if fold is not None else np.zeros(len(y),dtype=bool))
        tic=timer()
        w=ridge(x[~mask],y[~mask]) if fold is not None else ridge(x,y)
        phase[0]+=timer()-tic
        tic=timer()
        first,a,_=write(layer,w,ref)
        if a!=SCALE:
            raise ValueError("first layer required a different deployment scale")
        phase[1]+=timer()-tic
        tic=timer()
        if fold is not None:
            oof[mask]=deployment(layer,first,ref,a,x[mask],torch.float64)
        else:
            stage1=deployment(layer,first,ref,a,xe,torch.float64)
        phase[2]+=timer()-tic
    tic=timer()
    ordinary=channels(oof,"dual",price)
    candidates=channels(stage1,"dual",price)
    w=second_fit(ordinary,y)
    phase[0]+=timer()-tic
    tic=timer()
    last,a,receipt=write(layer,w,ref)
    if a!=SCALE:
        raise ValueError("second layer required a different deployment scale")
    phase[1]+=timer()-tic
    tic=timer()
    direct_scores=deployment(layer,last,ref,a,features(candidates,False),torch.float64)
    phase[2]+=timer()-tic
    return (first,last),direct_scores,dict(solver_and_price_input_s=phase[0],
            physical_write_s=phase[1],physical_evaluation_s=phase[2],total_s=timer()-start,
            second_write=receipt)


def learn(layer,price,seed,name,lr,steps,x,y,xe,ye,weights=None,ckpt=None):
    all_start=timer()
    start=timer()
    model=WallStack(layer,price,seed,weights)
    initial_coords=[p.detach().clone() for p in model.coords]
    if name=="adam":
        opt=torch.optim.Adam(model.parameters(),lr=lr)
    else:
        opt=torch.optim.LBFGS(model.parameters(),lr=1.,max_iter=1,history_size=20,
                  tolerance_grad=1e-12,tolerance_change=1e-15,line_search_fn="strong_wolfe")
    setup=timer()-start
    tr=torch.from_numpy(x)
    yt=torch.from_numpy(np.eye(6)[y])
    ev=torch.from_numpy(xe)
    validation_target=torch.from_numpy(np.eye(6)[ye])
    rng=torch.Generator().manual_seed(seed+8237)
    opt_s=eval_s=0.
    updates=backwards=0
    rows=[]
    final_scores=None
    if ckpt is not None and ckpt.is_file():
        saved=torch.load(ckpt,map_location="cpu",weights_only=False)
        if saved["identity"]!=(seed,name,lr,tuple(steps),len(x),len(xe)):
            raise ValueError("different restart identity")
        model.load_state_dict(saved["model"])
        opt.load_state_dict(saved["opt"])
        rng.set_state(saved["rng"])
        updates,backwards,opt_s,eval_s,rows=saved["progress"]
        del saved
    resumed_after=updates
    def save():
        if ckpt is not None:
            temp=ckpt.with_suffix(".writing")
            torch.save(dict(identity=(seed,name,lr,tuple(steps),len(x),len(xe)),
                  model=model.state_dict(),opt=opt.state_dict(),rng=rng.get_state(),
                  progress=(updates,backwards,opt_s,eval_s,rows)),temp)
            os.replace(temp,ckpt)
    for milestone in steps:
        if milestone<updates or (rows and rows[-1]["step"]>=milestone):
            continue
        start=timer()
        while updates<milestone:
            if name=="adam":
                ids=torch.randint(len(x),(256,),generator=rng)
                opt.zero_grad(set_to_none=True)
                loss=(model(tr[ids])-yt[ids]).square().mean()
                loss.backward()
                backwards+=1
                opt.step()
            else:
                def closure():
                    nonlocal backwards
                    opt.zero_grad(set_to_none=True)
                    # Same full-batch gradient, summing sample adjoints at the two
                    # physical kernels before a single backward through each graph.
                    kernels=model.kernels()
                    leaves=[k.detach().requires_grad_(True) for k in kernels]
                    loss=torch.zeros((),dtype=tr.dtype)
                    for begin in range(0,len(tr),256):
                        end=begin+256
                        partial=(model(tr[begin:end],leaves)-yt[begin:end]).square().sum()/yt.numel()
                        partial.backward()
                        loss+=partial.detach()
                    torch.autograd.backward(kernels,[leaf.grad for leaf in leaves])
                    backwards+=1
                    return loss
                opt.step(closure)
            updates+=1
            if ckpt is not None and updates%8==0 and updates!=milestone:
                opt_s+=timer()-start
                save()
                start=timer()
        opt_s+=timer()-start
        start=timer()
        with torch.no_grad():
            pred=model(ev)
            mse=float((pred-validation_target).square().mean())
            arr=pred.numpy()
            valid=bool(np.isfinite(arr).all())
            if not valid:
                raise FloatingPointError("nonfinite held scores")
            rows.append(dict(step=updates,backwards=backwards,loss=mse,accuracy=float(np.mean(arr.argmax(1)==ye)),
                            cumulative_optimizer_s=opt_s))
            final_scores=arr
        eval_s+=timer()-start
        save()
    if final_scores is None:
        with torch.no_grad():
            final_scores=model(ev).numpy()
    return rows,final_scores,dict(setup_s=setup,total_optimizer_s=opt_s,all_held_evaluations_s=eval_s,
                  total_s=setup+opt_s+eval_s,current_attempt_wall_s=timer()-all_start,
                  resumed_after_updates=resumed_after,backwards=backwards,
                  physical_logit_change_l2=[float((p.detach()-v).norm()*SCALE)
                                            for p,v in zip(model.coords,initial_coords)])


def measured(scores,truth,subjects):
    out=metrics(scores,truth,subjects)
    out["mse"]=float(np.mean((scores-np.eye(6)[truth])**2))
    return out


def main(input_archive,price_path,category,single_seed,phase,validation_path,resume_dir):
    start=timer()
    (train,y,people),(test,yt,held)=inputs(input_archive)
    x,xe=(features(v,False) for v in (train,test))
    del train,test
    io=timer()-start
    start=timer()
    price=load_prices(price_path)
    price_s=timer()-start
    start=timer()
    layer=Layer()
    layer.prepare_direct()
    contract_s=timer()-start
    subject_mask=np.isin(people,np.unique(people)[::4])
    xt,xv=x[~subject_mask],x[subject_mask]
    ytr,yv=y[~subject_mask],y[subject_mask]
    ptr,pv=people[~subject_mask],people[subject_mask]
    result=dict(category=category,common_input_s=io,common_price_s=price_s,common_layer_and_contour_s=contract_s,
                inner_train_subjects=len(set(ptr)),inner_validation_subjects=len(set(pv)),
                inner_train_samples=len(ytr),inner_validation_samples=len(yv),full_train_samples=len(y),
                test_samples=len(yt))
    mixed=category=="warm_lbfgs"
    if category in ("direct","warm_lbfgs"):
        if resume_dir is not None:
            resume_dir.mkdir(parents=True,exist_ok=True)
        direct_cache=None if resume_dir is None else resume_dir/"analytic-start.npz"
        if direct_cache is not None and direct_cache.is_file():
            with np.load(direct_cache,allow_pickle=False) as data:
                wv=[torch.from_numpy(data["v"+str(i)]) for i in range(2)]
                wt=[torch.from_numpy(data["t"+str(i)]) for i in range(2)]
                result["analytic"]=json.loads(str(data["receipt"]))
        else:
            with torch.no_grad():
                wv,sv,cv=direct(layer,price,xt,ytr,ptr,xv)
                wt,st,ct=direct(layer,price,x,y,people,xe)
                model=WallStack(layer,price,0,wt)
                replay=model(torch.from_numpy(xe)).numpy()
            diff=float(np.max(abs(replay-st)))
            if diff>1e-7:
                raise ValueError("gradient model and direct physical stack disagree")
            result["analytic"]=dict(inner_fit=cv,inner_validation=measured(sv,yv,pv),full_fit=ct,
                                    test=measured(st,yt,held),deployed_score_difference_to_bp_model=diff)
            if direct_cache is not None:
                temp=direct_cache.with_suffix(".saving.npz")
                np.savez(temp,v0=wv[0].numpy(),v1=wv[1].numpy(),t0=wt[0].numpy(),t1=wt[1].numpy(),
                         receipt=json.dumps(result["analytic"]))
                os.replace(temp,direct_cache)
    else:
        wv=wt=None
    if category=="direct":
        return result
    result["seeds"]={}
    if resume_dir is not None:
        resume_dir.mkdir(parents=True,exist_ok=True)
    def artifact(label):
        return None if resume_dir is None else resume_dir/(label+".pt")
    for seed in ((single_seed,) if single_seed is not None else ((SEEDS[0],) if mixed else SEEDS)):
        runs=[]
        spec=([(.01,ADAM),(.05,ADAM)] if category=="adam" else
              [(1.,((0,)+LBFGS if mixed else LBFGS))])
        if phase=="final":
            cached=json.loads(validation_path.read_bytes())
            if cached["category"]!=category or str(seed) not in cached["seeds"]:
                raise ValueError("different validation method or seed")
            runs=cached["seeds"][str(seed)]["validation_candidates"]
            if [[r["lr"],[v["step"] for v in r["validation"]]] for r in runs]!=[[lr,list(steps)] for lr,steps in spec]:
                raise ValueError("incomplete validation checkpoint")
        else:
            for lr,steps in spec:
                rows,_,cost=learn(layer,price,seed,category,lr,steps,xt,ytr,xv,yv,wv,
                                  artifact(f"{category}-{seed}-{lr}-validation"))
                runs.append(dict(lr=lr,validation=rows,cost=cost))
                print("validation",category,seed,lr,"maxrss_KiB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      file=sys.stderr,flush=True)
        candidates=[(row["loss"],row["step"],r["lr"]) for r in runs for row in r["validation"]]
        _,step,lr=min(candidates)
        record=dict(validation_candidates=runs,chosen_step=step,chosen_lr=lr,
                    total_validation_search_s=sum(r["cost"]["total_s"] for r in runs))
        if phase!="validation":
            rows,held_scores,final_cost=learn(layer,price,seed,category,lr,[step],x,y,xe,yt,wt,
                                  artifact(f"{category}-{seed}-{lr}-{step}-full"))
            record.update(final_fit=final_cost,official_test=measured(held_scores,yt,held))
        result["seeds"][str(seed)]=record
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("upstream_pricer",type=Path)
    parser.add_argument("method",choices=("direct","adam","lbfgs","warm_lbfgs"))
    parser.add_argument("--seed",type=int,choices=SEEDS)
    parser.add_argument("--phase",choices=("both","validation","final"),default="both")
    parser.add_argument("--validation-file",type=Path)
    parser.add_argument("--resume-dir",type=Path)
    args=parser.parse_args()
    if any(os.environ.get(k)!="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")):
        raise RuntimeError("use one CPU thread")
    torch.set_num_threads(1)
    print(json.dumps(main(args.archive,args.upstream_pricer,args.method,args.seed,args.phase,args.validation_file,args.resume_dir),
                     indent=2,allow_nan=False))
