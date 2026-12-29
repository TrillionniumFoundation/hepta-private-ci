"""Fit/validation/evaluation protocol. Publish AGGREGATE.json only.
Raw features, trained weights and per-context outputs remain private.
"""
import argparse,copy,json,math,time
from pathlib import Path
import numpy as np
import torch
from model import DirectFeatures,InitialStatePortfolio,PATHS,feature_loss,root_loss
from data import load_bank,requests

def aggregate(costs):
    x=torch.as_tensor(costs,dtype=torch.float64)
    return float(torch.logsumexp(x,0)-math.log(x.numel()))

def fit_model(model,training,validation,arm,epochs,price):
    optimizer=torch.optim.Adam(model.parameters(),lr=.01,weight_decay=.001)
    eta=float(arm.endswith("entropic"))
    best,best_score,best_epoch=None,math.inf,-1
    history=[];started=time.perf_counter()
    for epoch in range(epochs+1):
        if epoch%10==0 or epoch==epochs:
            with torch.no_grad():
                if arm.startswith("direct"):score=aggregate(feature_loss(model(*validation),*validation))
                else:
                    costs,lp,_=model.costs(*validation,price);score=float(root_loss(costs,lp,1.))
            history.append(dict(epoch=epoch,validation_negative_root_ce=score))
            if score<best_score:best,best_score,best_epoch=copy.deepcopy(model.state_dict()),score,epoch
        if epoch==epochs:break
        optimizer.zero_grad(set_to_none=True)
        if arm.startswith("direct"):
            errors=feature_loss(model(*training),*training)
            loss=root_loss(errors[:,None],torch.zeros_like(errors[:,None]),eta)
        else:
            costs,lp,_=model.costs(*training,price);loss=root_loss(costs,lp,eta)
        if not torch.isfinite(loss):raise ArithmeticError("nonfinite training objective")
        loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),5.);optimizer.step()
    model.load_state_dict(best)
    return dict(epochs_run=epochs,selected_epoch=best_epoch,validation_negative_root_ce=best_score,
        validation_history=history,training_seconds=time.perf_counter()-started,
        parameter_count=sum(p.numel() for p in model.parameters()),training_eta=eta)

def causal(model,data,price,path=None,direct=False,policy="greedy",seed=4701):
    x,modes=data;errors,costs,counts,times=[],[],[],[]
    generator=torch.Generator().manual_seed(seed)
    with torch.no_grad():
        for _ in range(3):
            if direct:model(x[:1],modes[:1])
            else:model.run(x[:1],modes[:1],path,policy=policy,generator=generator)
        for i in range(len(x)):
            features,observed=x[i:i+1],modes[i:i+1];start=time.perf_counter()
            if direct:prediction,actions=model(features,observed),()
            else:prediction,actions=model.run(features,observed,path,policy=policy,generator=generator)
            times.append(time.perf_counter()-start)
            error=float(feature_loss(prediction,features,observed)[0])
            errors.append(error);costs.append(error+price*len(actions));counts.append(len(actions))
    return dict(mean_feature_mse=float(np.mean(errors)),root_ce=-aggregate(costs),
        mean_refinements=float(np.mean(counts)),refinement_counts=np.bincount(counts,minlength=3).tolist(),
        median_request_seconds=float(np.median(times)),p95_request_seconds=float(np.quantile(times,.95)),
        policy=("direct" if direct else ("fixed" if path is not None else policy)),
        sampling_seed=(seed if policy=="sample" else None),
        measured_requests=len(times),measured_boundary="normalized feature ingress to all readouts, source encoder excluded")

def ridge(bank,fit,valid,test):
    choices=[];started=time.perf_counter()
    for alpha in (.001,.01,.1,1.,10.,100.):
        weights=[]
        for m in range(4):
            x=np.column_stack((bank[fit,m],np.ones(len(fit))))
            weights.append((x,np.linalg.solve(x@x.T+alpha*np.eye(len(x)),bank[fit].reshape(len(fit),-1))))
        errors=[]
        for m in range(4):
            x,dual=weights[m];query=np.column_stack((bank[valid,m],np.ones(len(valid))))
            pred=(query@x.T@dual).reshape(len(valid),4,-1);hidden=[j for j in range(4) if j!=m]
            errors.extend(((pred[:,hidden]-bank[valid][:,hidden])**2).mean((1,2)))
        choices.append((aggregate(errors),alpha,weights))
    _,alpha,weights=min(choices,key=lambda row:row[0]);fit_seconds=time.perf_counter()-started
    errors=[];started=time.perf_counter()
    for m in range(4):
        x,dual=weights[m];query=np.column_stack((bank[test,m],np.ones(len(test))))
        pred=(query@x.T@dual).reshape(len(test),4,-1);hidden=[j for j in range(4) if j!=m]
        errors.extend(((pred[:,hidden]-bank[test][:,hidden])**2).mean((1,2)))
    return dict(selected_alpha=alpha,mean_feature_mse=float(np.mean(errors)),root_ce=-aggregate(errors),
        fit_and_validation_seconds=fit_seconds,batch_prediction_seconds=time.perf_counter()-started,
        latency_comparable_to_single_request=False)

def main(args):
    torch.set_num_threads(1);started=time.perf_counter()
    bank,fit,valid,test,info=load_bank(args.manifest)
    training,validation,evaluation=(requests(bank,ix) for ix in (fit,valid,test))
    args.output.mkdir(parents=True,exist_ok=False)
    results=[]
    for seed in args.seeds:
        for arm in ("direct_mean","direct_entropic","renewal_mean","renewal_entropic"):
            constructor=DirectFeatures if arm.startswith("direct") else InitialStatePortfolio
            model=constructor(bank.shape[-1],args.width,seed).double()
            trained=fit_model(model,training,validation,arm,args.epochs,args.step_cost)
            torch.save(model.state_dict(),args.output/f"private_weights_{arm}_{seed}.pt")
            result=dict(seed=seed,arm=arm,training=trained)
            if arm.startswith("direct"):result["causal"]=causal(model,evaluation,args.step_cost,direct=True)
            else:
                with torch.no_grad():
                    val_cost,_,_=model.costs(*validation,args.step_cost)
                    fixed=min(range(21),key=lambda i:aggregate(val_cost[:,i]))
                    costs,lp,errors=model.costs(*evaluation,args.step_cost)
                    result["stochastic_root_ce"]=-float(root_loss(costs,lp,1.))
                    result["stochastic_mean_feature_mse"]=float((lp.exp()*errors).sum(-1).mean())
                    result["hindsight_path_oracle_root_ce"]=-aggregate(costs.min(-1).values)
                result["causal"]=causal(model,evaluation,args.step_cost)
                result["sampled_causal"]=causal(model,evaluation,args.step_cost,policy="sample",seed=seed+100000)
                result["sampled_causal"]["estimate_scope"]="one realized rollout per request; exact policy expectation is stochastic_root_ce"
                result["validation_selected_fixed_path"]=list(PATHS[fixed])
                result["same_weights_fixed_schedule"]=causal(model,evaluation,args.step_cost,PATHS[fixed])
            results.append(result)
            print(json.dumps(dict(seed=seed,arm=arm,test_root_ce=result["causal"]["root_ce"])),flush=True)
    hidden=1-torch.nn.functional.one_hot(evaluation[1],4)
    mean_cost=(evaluation[0].square().mean(-1)*hidden).sum(-1)/3
    result=dict(schema="hepta.encoder-initial-state.aggregate.v3",data=info,
        scope="frozen encoder-feature prediction; natural provenance requires separate source qualification; no natural media generation",
        protocol=dict(seeds=args.seeds,width=args.width,epochs=args.epochs,step_cost=args.step_cost,
            evaluation_eta=1.,max_refinements=2,path_count=21,
            budget_unit="refinement count; utility price is not measured MAC or latency"),
        mean_baseline=dict(mean_feature_mse=float(mean_cost.mean()),root_ce=-aggregate(mean_cost)),
        ridge_baseline=ridge(bank,fit,valid,test),results=results,
        torch_version=torch.__version__,numpy_version=np.__version__,elapsed_seconds=time.perf_counter()-started,
        independence_note="four input masks share a context; seeds are not new independent contexts",
        private_outputs="raw features, weights and per-context outputs are not public deliverables")
    (args.output/"AGGREGATE.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--seeds",nargs="+",type=int,default=[2801,2802,2803])
    p.add_argument("--width",type=int,default=12);p.add_argument("--epochs",type=int,default=120)
    p.add_argument("--step-cost",type=float,default=.02);args=p.parse_args()
    if not 1<=args.epochs<=500 or not 1<=args.width<=64:raise ValueError("bounded config required")
    main(args)
