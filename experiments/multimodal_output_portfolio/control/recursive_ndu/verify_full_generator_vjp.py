#!/usr/bin/env python3
"""Predeclared synthetic checks of frozen primal, no_grad repair, and full VJP."""
import argparse,json,math,time,traceback
from pathlib import Path
import numpy as np
import torch
import audit_h2_head_vjp as previous
import full_generator_vjp as chain

def main(args):
    started=time.perf_counter(); stage=Path(__file__).parent
    report=dict(schema="full-generator-vjp-preflight-v1",complete=False,models=[],seed=930299)
    try:
        torch.set_num_threads(1); torch.manual_seed(930299)
        base=previous.module(args.base_source,previous.BASE,"preflight_base")
        residual=previous.module(args.residual_source,previous.RESIDUAL,"preflight_residual")
        runner=previous.module(stage/"frozen_recursive_runner.py",previous.RUNNER,"preflight_runner")
        stop=previous.module(stage/"audit_stop_head_vjp.py",previous.STOP,"preflight_stop")
        nodes,children=runner.graph(); depth=np.asarray([r["depth"] for r in nodes]); rng=np.random.default_rng(930299)
        xs,ys=base.dataset(3,930299,False,torch.device("cpu"))
        data={f"observation_{m}":x.numpy().astype("float64") for m,x in enumerate(xs)}
        data.update({f"templates_{m}":y.numpy().astype("float64") for m,y in enumerate(ys)})
        data["directions"]=rng.normal(size=(4,12)); data["directions"]/=np.linalg.norm(data["directions"],axis=1)[:,None]
        posterior=np.array([[.2,.3,.5],[.7,.2,.1],[.1,.2,.7]])
        policy=np.full((73,3),-1,dtype="int8")
        policy[0,1]=0; policy[children[0,0],1]=1
        policy[0,2]=3; policy[children[0,3],2]=2
        active,terminal=chain.schedule([policy],children,depth); etas=(2.,4.,8.)
        maxerr=0.; checks=0
        for mode in ("hepta","ordinary"):
            for arm in ("latest","initial_only"):
                model=residual.ResidualGenerator(base.Generator(12,mode),arm).double()
                # Nonzero residual deltas make drive/anchor paths observable.
                with torch.no_grad():
                    for j,p in enumerate(model.delta.parameters()):
                        p.copy_(torch.sin(torch.arange(p.numel(),dtype=torch.float64).reshape(p.shape)+j+1)*.03)
                for p in model.parameters(): p.requires_grad_(True)
                rows=chain.layout(model); theta=chain.flatten(model); ledger=chain.LinearLedger(model)
                with torch.no_grad():
                    old,old_u,_=chain.torch_tree(model,base,residual,runner,data,nodes,active,terminal,False)
                new,u,bound=chain.torch_tree(model,base,residual,runner,data,nodes,active,terminal,True)
                primal=0.
                for n in old:
                    for a,b in zip(old[n][0]+old[n][4],new[n][0]+new[n][4]):
                        primal=max(primal,previous.close(a.numpy(),b.detach().numpy(),2e-12,"wrapper primal"))
                roots=chain.torch_roots(u,terminal,policy,etas,posterior,children,depth,10368,previous.A,previous.PRICE)
                grad,none=chain.gradient(roots.mean(),model)
                if any(name.startswith("base.enc.") for name in none): raise AssertionError("encoder remains disconnected")
                unused=[r for r in rows if r["name"].startswith("base.refine.")]
                for r in unused: previous.close(grad[r["start"]:r["stop"]],np.zeros(r["stop"]-r["start"]),0.,"unused refine")
                nu,_,nb,_=chain.numpy_tree(theta,rows,mode,arm,data,nodes,active,terminal,stop.split_parameters)
                previous.close(roots.detach().numpy(),previous.fixed_values(nu,posterior,policy,etas,children,depth),2e-12,"independent primal")
                chosen=("base.enc.0.weight","base.fuse.weight","base.core.diffusion","base.core.boundary",
                        "base.core.drift.weight","base.core.norm.weight","base.refine.0.weight",
                        "base.heads.0.0.weight","base.heads.3.2.weight","drive.0.weight","delta.3.weight",
                        "dense_sin","dense_cos")
                errors=[]
                for name,d in chain.directions(rows):
                    if name not in chosen: continue
                    for step in (1e-5,1e-6):
                        pm=[]
                        for sign in (-1.,1.):
                            uu,_,_,_=chain.numpy_tree(theta+sign*step*d,rows,mode,arm,data,nodes,active,terminal,stop.split_parameters)
                            pm.append(previous.fixed_values(uu,posterior,policy,etas,children,depth).mean())
                        fd=(pm[1]-pm[0])/(2*step); ad=float(grad@d); error=abs(fd-ad)
                        errors.append(dict(name=name,step=step,ad=ad,fd=float(fd),error=error))
                        if error>2e-9+2e-6*max(abs(fd),abs(ad)): raise AssertionError("independent full gradient FD")
                        checks+=1; maxerr=max(maxerr,error)
                report["models"].append(dict(mode=mode,arm=arm,parameters=len(theta),tensors=len(rows),
                    wrapper_primal_error=primal,boundaries=bound.summary(),errors=errors,ledger=ledger.snapshot(),
                    unused_base_refine_parameters=sum(r["stop"]-r["start"] for r in unused)))
                ledger.remove()
        report.update(complete=True,directional_checks=checks,max_fd_error=maxerr)
    except Exception as error:
        report.update(failure=type(error).__name__+": "+str(error),traceback=traceback.format_exc())
    report["elapsed_seconds"]=time.perf_counter()-started
    previous.save(args.output,report)
    print(json.dumps({k:report.get(k) for k in ("complete","directional_checks","max_fd_error","elapsed_seconds","failure")}))
    return 0 if report["complete"] else 4

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("base-source","residual-source","output"): p.add_argument("--"+name,required=True)
    raise SystemExit(main(p.parse_args()))
