#!/usr/bin/env python3
"""All registered generator/residual parameters: fixed-policy recursive NDU audit."""
import argparse,hashlib,json,platform,time,traceback,warnings
from pathlib import Path
import numpy as np
import scipy
import torch
import audit_h2_head_vjp as previous
import full_generator_vjp as chain

CORE_NAMES=("encoder","fusion","core","base_refine_unused","first_heads","last_heads","residual_drive","residual_delta")
PROFILES=previous.PROFILES
STEPS=(1e-5,1e-6)
FD_ATOL,FD_RTOL=2e-9,2e-6
H2_MANIFEST="cebc8a4c25739ce2e4b33d09d1e730ecaf24dccb04db6a38196a13edabae9e97"
H2_SOURCE="012bc9ddb03383ccd47d84f3e519691d1c6841cf11601d7e831544265fb68020"
NUMPY_SOURCE="8cb91c2bd48b2b90cc5300ec39127af4da1f9f752105da54fe205fa178009e83"

def group(name):
    if name.startswith("base.enc."): return "encoder"
    if name.startswith("base.fuse."): return "fusion"
    if name.startswith("base.core."): return "core"
    if name.startswith("base.refine."): return "base_refine_unused"
    if name.startswith("base.heads."): return "first_heads" if name.split(".")[3]=="0" else "last_heads"
    if name.startswith("drive."): return "residual_drive"
    if name.startswith("delta."): return "residual_delta"
    raise ValueError("unmapped parameter "+name)

def snapshot_states(states,active):
    z=np.zeros((73,32,4,12)); core=np.zeros((73,32,4,4,12))
    for node,state in states.items():
        z[node,active[node]]=np.stack([v.detach().numpy() for v in state[0]],1)
        core[node,active[node]]=np.stack([np.stack([v.detach().numpy() for v in s],1) for s in state[1]],1)
    return z,core

def main(args):
    started=time.perf_counter(); stage=Path(__file__).parent; task=Path(args.task_root).resolve()
    out=Path(args.output).resolve()
    roots=[task/"frozen/inputs/original",task/"frozen/inputs/residual",
           task/"outputs/recursive_specialization_v1/outputs/recursive",
           task/"recursive-audit-theory-20261214/fixed_settlement_actual_v1"]
    h2root=task/"h2-head-vjp-theory-20261214/actual_v1"
    if any(out==r or out.is_relative_to(r) or r.is_relative_to(out) for r in roots+[h2root]):
        raise ValueError("output overlaps prior evidence")
    if out.exists() and any(out.iterdir()): raise ValueError("output must be absent or empty")
    out.mkdir(parents=True,exist_ok=True)
    report=dict(schema="fixed-policy-full-generator-vjp-v1",complete=False,
        source_sha256=previous.sha(__file__),core_sha256=previous.sha(stage/"full_generator_vjp.py"),
        protocol_sha256=previous.sha(args.protocol),python=platform.python_version(),numpy=np.__version__,
        torch=torch.__version__,scipy=scipy.__version__,device="cpu",dtype="float64",
        steps=STEPS,fd_atol=FD_ATOL,fd_rtol=FD_RTOL,models=[],failures=[],
        optimizer_steps=0,policy_reoptimizations=0,law_parameter_derivatives=False,input_bindings={})
    try:
        torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
        if previous.sha(stage/"audit_h2_head_vjp.py")!=H2_SOURCE or previous.sha(stage/"frozen_numpy_forward.py")!=NUMPY_SOURCE:
            raise ValueError("prior numerical source mismatch")
        base=previous.module(args.base_source,previous.BASE,"full_base")
        residual=previous.module(args.residual_source,previous.RESIDUAL,"full_residual")
        runner=previous.module(stage/"frozen_recursive_runner.py",previous.RUNNER,"full_runner")
        stop=previous.module(stage/"audit_stop_head_vjp.py",previous.STOP,"full_stop")
        adj=previous.module(stage/"recursive_adjoint.py",previous.ADJOINT,"full_adjoint")
        if previous.sha(stage/"risk_reference.py")!=previous.RISK: raise ValueError("risk source mismatch")
        manifests=[]
        for root,identity in zip(roots,previous.ROOT_MANIFESTS):
            if previous.sha(root/"artifact-manifest.json")!=identity: raise ValueError("prior manifest mismatch")
            manifests.append({v["path"]:v for v in json.loads((root/"artifact-manifest.json").read_text())["files"]})
            report["input_bindings"][str(root/"artifact-manifest.json")]=identity
        if previous.sha(h2root/"artifact-manifest.json")!=H2_MANIFEST: raise ValueError("prior H2 VJP manifest mismatch")
        h2members={v["path"]:v for v in json.loads((h2root/"artifact-manifest.json").read_text())["files"]}
        report["input_bindings"][str(h2root/"artifact-manifest.json")]=H2_MANIFEST
        datapath=previous.bound(roots[2],"conditional_data.npz",manifests[2])
        with np.load(datapath,allow_pickle=False) as f: data={k:f[k] for k in f.files}
        report["input_bindings"][str(datapath)]=previous.sha(datapath)
        children,depth,posterior=data["children"],data["node_depth"],data["posterior"]
        nodes,check=runner.graph()
        if not np.array_equal(children,check) or posterior.shape!=(32,60): raise ValueError("graph/data geometry")
        previous.close(posterior.sum(1),np.ones(32),2e-15,"posterior mass")
        total_request=total_mean=0
        for mode in ("hepta","ordinary"):
            cppath=previous.bound(roots[0],f"checkpoint_11_{mode}.pt",manifests[0])
            cp=torch.load(cppath,map_location="cpu",weights_only=True)
            for arm in ("latest","initial_only"):
                apath=previous.bound(roots[1],f"residual_11_{mode}_{arm}.pt",manifests[1])
                adapter=torch.load(apath,map_location="cpu",weights_only=True)
                fixedpath=previous.bound(roots[3],f"fixed_settlement_tree_11_{mode}_{arm}_0p2.npz",manifests[3])
                oldpath=previous.bound(h2root,f"h2_head_vjp_11_{mode}_{arm}.npz",h2members)
                for p in (cppath,apath,fixedpath,oldpath): report["input_bindings"][str(p)]=previous.sha(p)
                with np.load(fixedpath,allow_pickle=False) as f: saved={k:f[k] for k in f.files}
                with np.load(oldpath,allow_pickle=False) as f:
                    old_z,old_u=f["node_z"],f["utility"]; old_grad={p:f[p+"__mean_gradient"] for p in PROFILES}
                model=base.Generator(12,mode); model.load_state_dict(cp["generator"])
                model=residual.ResidualGenerator(model,arm)
                model.drive.load_state_dict(adapter["drive"]); model.delta.load_state_dict(adapter["delta"])
                model.double().eval()
                for p in model.parameters(): p.requires_grad_(True)
                rows=chain.layout(model); theta=chain.flatten(model); original_hash=residual.state_hash(model)
                if len(rows)!=67 or len(theta)!=16792: raise AssertionError("full registered parameter count")
                for r in rows: r["group"]=group(r["name"])
                groups={k:sum(r["stop"]-r["start"] for r in rows if r["group"]==k) for k in CORE_NAMES}
                if groups!={"encoder":2544,"fusion":588,"core":1308,"base_refine_unused":624,
                            "first_heads":1248,"last_heads":5200,"residual_drive":4656,"residual_delta":624}:
                    raise AssertionError("parameter group contract")
                dirs=chain.directions(rows); policies=[saved[p+"_25184__action"] for p in PROFILES]
                active,terminal=chain.schedule(policies,children,depth)
                allids=[np.arange(32) for _ in nodes]; ledger=chain.LinearLedger(model)
                modelrow=dict(mode=mode,arm=arm,parameter_layout=rows,parameter_groups=groups,
                    profiles=[],checks={},sparse_active_pairs=sum(map(len,active)),
                    sparse_terminal_pairs=sum(map(len,terminal)),directions=[n for n,_ in dirs])
                report["models"].append(modelrow); checks=modelrow["checks"]
                with torch.no_grad():
                    dense,dense_u,dense_bounds=chain.torch_tree(model,base,residual,runner,data,nodes,allids,allids,False)
                    full_u=np.stack([dense_u[n].numpy() for n in range(73)])
                    dz,dc=snapshot_states(dense,allids)
                modelrow["original_f64_dense_ledger"]=ledger.snapshot()
                checks["original_f64_vs_prior_numpy_z"]=previous.close(dz,old_z,2e-12,"original F64 / prior NumPy z")
                checks["original_f64_vs_prior_numpy_u"]=previous.close(full_u,old_u,2e-12,"original F64 / prior NumPy U")

                with torch.no_grad():
                    original_sparse,_,_=chain.torch_tree(model,base,residual,runner,data,nodes,active,terminal,False)
                    oz,oc=snapshot_states(original_sparse,active)
                states,utility,torch_bound=chain.torch_tree(model,base,residual,runner,data,nodes,active,terminal,True)
                sz,sc=snapshot_states(states,active)
                for node,ids in enumerate(active):
                    if len(ids):
                        previous.close(sz[node,ids],dz[node,ids],2e-12,"sparse/dense F64 primal z")
                        previous.close(sz[node,ids],oz[node,ids],2e-12,"wrapper/original sparse z")
                        previous.close(sc[node,ids],dc[node,ids],2e-12,"sparse/dense F64 primal core")
                        previous.close(sc[node,ids],oc[node,ids],2e-12,"wrapper/original sparse core")
                checks["wrapper_original_sparse_z_error"]=float(np.max(np.abs(sz-oz)))
                checks["wrapper_original_sparse_core_error"]=float(np.max(np.abs(sc-oc)))
                sparse_u,npstates,np_bound,npcost=chain.numpy_tree(theta,rows,mode,arm,data,nodes,active,terminal,stop.split_parameters)
                checks["sparse_numpy_vs_f64_u"]=max(previous.close(sparse_u[n,ids],utility[n].detach().numpy(),2e-12,"sparse independent U")
                    for n,ids in enumerate(terminal) if len(ids))
                if any(v.requires_grad is False for v in states[0][0]+states[0][4]):
                    raise AssertionError("initial latent/anchor gradient isolation remains")
                modelrow["dense_boundary_summary"]=dense_bounds.summary()
                modelrow["sparse_boundary_summary"]=torch_bound.summary()
                modelrow["softplus_boundary"]=chain.softplus_boundary(theta,rows)
                if modelrow["sparse_boundary_summary"]["genuine_boundary_entries"]:
                    raise ArithmeticError("genuine baseline clamp/boundary equality; derivative interpretation unresolved")
                if modelrow["softplus_boundary"]["minimum_threshold_distance"]==0:
                    raise ArithmeticError("softplus threshold equality")
                branch_compare=torch_bound.compare(np_bound); modelrow["torch_numpy_branch_compare"]=branch_compare
                if branch_compare["genuine_branch_crossings"]: raise AssertionError("Torch/NumPy branch mismatch")
                arrays=dict(theta=theta,posterior=posterior,directions=np.stack([d for _,d in dirs]),
                    utility=full_u,node_z=dz,node_core=dc,
                    active_pairs=np.asarray([(n,int(r)) for n,ids in enumerate(active) for r in ids]),
                    terminal_pairs=np.asarray([(n,int(r)) for n,ids in enumerate(terminal) for r in ids]))
                last_indices=np.concatenate([np.arange(r["start"],r["stop"]) for r in rows if r["group"]=="last_heads"])
                unused_indices=np.concatenate([np.arange(r["start"],r["stop"]) for r in rows if r["group"]=="base_refine_unused"])
                profile_info=[]
                for profile,etas in PROFILES.items():
                    policy=saved[profile+"_25184__action"]
                    roots_t=chain.torch_roots(utility,terminal,policy,etas,posterior,children,depth,
                        previous.INITIAL,previous.A,previous.PRICE)
                    values=roots_t.detach().numpy()
                    checks[profile+"_independent_value"]=previous.close(values,previous.fixed_values(sparse_u,posterior,policy,etas,children,depth),
                        2e-12,"independent root CE")
                    per_request=[]; none_counts={r["name"]:0 for r in rows}
                    for request in range(32):
                        g,none=chain.gradient(roots_t[request],model,True)
                        if not np.isfinite(g).all(): raise ArithmeticError("nonfinite full parameter derivative")
                        per_request.append(g)
                        for name in none: none_counts[name]+=1
                    grad=np.stack(per_request); mean_grad=grad.mean(0)
                    previous.close(grad[:,unused_indices],np.zeros((32,624)),0.,"structurally uncalled base.refine")
                    weights=np.zeros_like(full_u); adj_values=[]
                    for request in range(32):
                        a=adj.fixed_policy_adjoint(full_u[:,request],posterior[request],policy[:,request],
                            children,depth,etas,previous.A,budget=25184,initial_mac=previous.INITIAL,price=previous.PRICE)
                        adj_values.append(a["root_value"]); weights[:,request]=np.asarray(a["utility_weights"])
                    previous.close(values,np.asarray(adj_values),2e-12,"manual recursive adjoint value")
                    scalar=sum((utility[n]*torch.from_numpy(weights[n,ids])).sum() for n,ids in enumerate(terminal) if len(ids))/32
                    manual,_=chain.gradient(scalar,model,True)
                    chain_error=previous.close(mean_grad,manual,2e-12,"manual dV/dU chain / recursive autograd")
                    head_error=previous.close(mean_grad[last_indices],old_grad[profile],2e-12,"prior analytic 5200-head chain")
                    projected=grad@arrays["directions"].T
                    prow=dict(profile=profile,etas=etas,mean_value=float(values.mean()),
                        mean_gradient_norm=float(np.linalg.norm(mean_grad)),
                        request_gradient_norm_min=float(np.linalg.norm(grad,axis=1).min()),
                        request_gradient_norm_max=float(np.linalg.norm(grad,axis=1).max()),
                        adjoint_chain_error=chain_error,prior_head_gradient_error=head_error,
                        unused_parameter_count=624,autograd_none_request_counts=none_counts,
                        tensor_gradient_norms={r["name"]:float(np.linalg.norm(mean_grad[r["start"]:r["stop"]])) for r in rows},
                        tensor_max_request_gradient_norms={r["name"]:float(np.linalg.norm(grad[:,r["start"]:r["stop"]],axis=1).max()) for r in rows},
                        directions=[])
                    modelrow["profiles"].append(prow)
                    arrays[profile+"__mean_gradient"]=mean_grad
                    arrays[profile+"__root_value"]=values
                    arrays[profile+"__request_direction_projection"]=projected
                    arrays[profile+"__request_gradient_norm"]=np.linalg.norm(grad,axis=1)
                    arrays[profile+"__policy"]=policy
                    arrays[profile+"__fd_roots"]=np.zeros((69,2,2,32))
                    profile_info.append((profile,etas,policy,projected,prow))
                modelrow["full_torch_ledger"]=ledger.snapshot(); ledger.remove()
                modelrow["reverse_passes"]=99
                fd_cost={k:0 for k in npcost}; genuine_crossings=equivalent_crossings=0
                boundary_min_d=boundary_min_logcdf=float("inf")
                for j,(direction_name,direction) in enumerate(dirs):
                    errors={p:[] for p in PROFILES}
                    for k,step in enumerate(STEPS):
                        pm=[]
                        for sign in (-1.,1.):
                            perturbed=theta+sign*step*direction
                            b=chain.softplus_boundary(perturbed,rows)
                            if b["threshold_or_above"]!=modelrow["softplus_boundary"]["threshold_or_above"] or b["minimum_threshold_distance"]==0:
                                raise ArithmeticError("softplus perturbation crossing")
                            uu,_,bounds,cost=chain.numpy_tree(perturbed,rows,mode,arm,data,nodes,active,terminal,stop.split_parameters)
                            comparison=np_bound.compare(bounds)
                            genuine_crossings+=comparison["genuine_branch_crossings"]
                            equivalent_crossings+=comparison["equivalent_rz_switch_crossings"]
                            summary=bounds.summary()
                            if summary["calls"]:
                                boundary_min_d=min(boundary_min_d,summary["minimum_abs_d"])
                                boundary_min_logcdf=min(boundary_min_logcdf,summary["minimum_abs_logcdf_before_clamp"])
                            if comparison["genuine_branch_crossings"] or summary["genuine_boundary_entries"]:
                                raise ArithmeticError("genuine kink/clamp branch crossed by declared FD")
                            for key,value in cost.items(): fd_cost[key]+=value
                            pm.append(uu)
                        for profile,etas,policy,projected,prow in profile_info:
                            minus=previous.fixed_values(pm[0],posterior,policy,etas,children,depth)
                            plus=previous.fixed_values(pm[1],posterior,policy,etas,children,depth)
                            fd=(plus-minus)/(2*step); expected=projected[:,j]
                            delta=np.abs(fd-expected); threshold=FD_ATOL+FD_RTOL*np.maximum(np.abs(fd),np.abs(expected))
                            mean_fd=float((plus.mean()-minus.mean())/(2*step)); mean_ad=float(expected.mean())
                            mean_delta=abs(mean_fd-mean_ad)
                            ok=bool(np.all(delta<=threshold) and mean_delta<=FD_ATOL+FD_RTOL*max(abs(mean_fd),abs(mean_ad)))
                            row=dict(step=step,max_request_error=float(delta.max()),mean_error=mean_delta,
                                     mean_ad=mean_ad,mean_fd=mean_fd,passed=ok)
                            errors[profile].append(row)
                            arrays[profile+"__fd_roots"][j,k,0]=minus; arrays[profile+"__fd_roots"][j,k,1]=plus
                            total_request+=32; total_mean+=1
                            if not ok:
                                report["failures"].append(dict(mode=mode,arm=arm,profile=profile,direction=direction_name,**row))
                    for profile,etas,policy,projected,prow in profile_info:
                        prow["directions"].append(dict(name=direction_name,steps=errors[profile]))
                modelrow["numpy_fd_ledger"]=fd_cost
                modelrow["fd_boundary_summary"]=dict(genuine_branch_crossings=genuine_crossings,
                    equivalent_rz_switch_crossings=equivalent_crossings,
                    minimum_abs_d=None if boundary_min_d==float("inf") else boundary_min_d,
                    minimum_abs_logcdf_before_clamp=None if boundary_min_logcdf==float("inf") else boundary_min_logcdf)
                if residual.state_hash(model)!=original_hash or not np.array_equal(chain.flatten(model),theta):
                    raise AssertionError("parameters were changed")
                path=out/f"full_generator_vjp_11_{mode}_{arm}.npz"
                np.savez_compressed(path,**arrays)
                modelrow["arrays"]=dict(path=path.name,bytes=path.stat().st_size,sha256=previous.sha(path))
                previous.save(out/"analysis.partial.json",report)
                del model,states,utility,dense,dense_u,roots_t,scalar
        report.update(request_direction_checks=total_request,mean_direction_checks=total_mean,
            full_mean_parameter_partials=12*16792,registered_parameters=16792,parameter_tensors=67,
            directions_per_cell=69,cells=12,complete=not report["failures"])
        if (total_request,total_mean)!=(52992,1656): raise AssertionError("complete direction coverage")
    except Exception as error:
        report["complete"]=False; report["fatal_error"]=type(error).__name__+": "+str(error)
        report["traceback"]=traceback.format_exc()
    report["elapsed_seconds"]=time.perf_counter()-started
    previous.save(out/"analysis.json",report)
    summary={k:v for k,v in report.items() if k not in ("models","traceback")}
    summary["models"]=[{k:v for k,v in m.items() if k not in ("parameter_layout","directions","profiles")}
        |dict(profiles=[{k:v for k,v in p.items() if k not in ("directions","autograd_none_request_counts","tensor_gradient_norms","tensor_max_request_gradient_norms")}
              |dict(max_request_fd_error=max((r["max_request_error"] for d in p["directions"] for r in d["steps"]),default=None),
                    max_mean_fd_error=max((r["mean_error"] for d in p["directions"] for r in d["steps"]),default=None),
                    failed_directions=sum(not r["passed"] for d in p["directions"] for r in d["steps"]),
                    exactly_zero_mean_tensors=[k for k,v in p["tensor_gradient_norms"].items() if v==0.])
               for p in m["profiles"]]) for m in report["models"]]
    previous.save(out/"summary.json",summary)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=previous.sha(p)) for p in sorted(out.iterdir())
           if p.is_file() and p.name!="artifact-manifest.json"]
    previous.save(out/"artifact-manifest.json",dict(schema="hepta-artifact-manifest-v1",files=files))
    print(json.dumps({k:summary.get(k) for k in ("complete","cells","request_direction_checks","mean_direction_checks","elapsed_seconds","fatal_error")}))
    return 0 if report["complete"] else 4

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("task-root","base-source","residual-source","protocol","output"): p.add_argument("--"+name,required=True)
    raise SystemExit(main(p.parse_args()))
