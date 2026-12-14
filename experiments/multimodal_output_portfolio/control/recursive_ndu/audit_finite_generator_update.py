#!/usr/bin/env python3
"""Independent finite full-parameter candidates; fixed histories/law/eta/fees."""
import argparse,hashlib,json,platform,time,traceback
from pathlib import Path
import numpy as np
import scipy
import torch
import audit_h2_head_vjp as previous
import full_generator_vjp as chain

FULL_MANIFEST="cf0ff9ef504df587b347028410a1a71421251cb5f287798f82bd073a5ac55739"
CHAIN_SOURCE="91e3bf6cb0e0ecdd5d8782018346eccc166335cad4dcc8bc0e0b7a0e92e31ae5"
CURVATURE_SOURCE="83b2bc090de0e8e5fa4c082b4a262556f5c98c9715ad25c1510024bf5ae6ea6d"
PROTOCOL_SOURCE="a9125ef7e7aa91c4be21b82528dc0b08d4d665d540caf2e0296396f61ff35dab"
ALPHAS=(.01,.05,.1)
ATOL,RTOL=2e-12,2e-10
FIELDS=("root_value","directional_derivative","negative_directional_curvature",
        "curvature_decomposition","leaf_tilted_variance","conditional_variance_sum",
        "eta_max","curvature_variance_upper_bound","supported_direction_min",
        "supported_direction_max","oscillation","global_quadratic_remainder_bound",
        "change_lower_bound","change_upper_bound")

def tolerance(*values): return ATOL+RTOL*max([abs(float(x)) for x in values]+[0.])
def close_relative(a,b,label):
    error=abs(float(a)-float(b))
    if not np.isfinite(error) or error>tolerance(a,b): raise AssertionError(label+": "+str(error))
    return error

def load_vector(model,theta,rows):
    with torch.no_grad():
        for (name,p),row in zip(model.named_parameters(),rows):
            if name!=row["name"] or list(p.shape)!=row["shape"]: raise ValueError("parameter layout changed")
            p.copy_(torch.from_numpy(theta[row["start"]:row["stop"]].reshape(row["shape"])))

def difference(after,before): return {k:after[k]-before[k] for k in after}

def replay(model,meter,base,residual,runner,stop,theta,rows,mode,arm,data,nodes,active,terminal):
    start=time.perf_counter(); before=meter.snap()
    with torch.no_grad():
        states,tu,tb=chain.torch_tree(model,base,residual,runner,data,nodes,active,terminal,False)
    torch_seconds=time.perf_counter()-start; observed=difference(meter.snap(),before)
    expected=32*previous.INITIAL+sum(len(active[n])*previous.A[row["action"]]
        for n,row in enumerate(nodes) if n and len(active[n]))
    expected_calls=18+9*(sum(bool(len(a)) for a in active)-1)
    if observed!={"forward_dense_macs":expected,"training_dense_macs":0,"linear_calls":expected_calls}:
        raise AssertionError("executed Torch forward ledger")
    tick=time.perf_counter()
    nu,ns,nb,ncost=chain.numpy_tree(theta,rows,mode,arm,data,nodes,active,terminal,stop.split_parameters)
    numpy_seconds=time.perf_counter()-tick
    z=[];core=[];terminal_u=[];errors=dict(latent=0.,core=0.,anchor=0.,utility=0.)
    for n,ids in enumerate(active):
        if not len(ids): continue
        nz=np.stack(ns[n][0],1); tz=np.stack([v.numpy() for v in states[n][0]],1)
        nc=np.stack([np.stack(v,1) for v in ns[n][1]],1)
        tc=np.stack([np.stack([v.numpy() for v in c],1) for c in states[n][1]],1)
        na=np.stack(ns[n][2],1); ta=np.stack([v.numpy() for v in states[n][4]],1)
        for label,a,b in (("latent",nz,tz),("core",nc,tc),("anchor",na,ta)):
            errors[label]=max(errors[label],previous.close(a,b,2e-12,"Torch/NumPy "+label))
        z.append(tz);core.append(tc)
        if len(terminal[n]):
            arr=tu[n].numpy()
            errors["utility"]=max(errors["utility"],previous.close(arr,nu[n,terminal[n]],2e-12,"Torch/NumPy terminal U"))
            terminal_u.append(arr)
    # Count explicit NumPy affine operations; diagnostic linears are separate.
    ncost["latent_linear_calls"]=10+7*(sum(bool(len(a)) for a in active)-1)
    ncost["head_linear_calls"]=8*sum(bool(len(a)) for a in terminal)
    ncost["diagnostic_linear_calls"]=2*sum(bool(len(a)) for a in active) if mode=="hepta" else 0
    return dict(utility_sparse=nu,terminal_utility=np.concatenate(terminal_u),
        latent=np.concatenate(z),core=np.concatenate(core),errors=errors,
        torch_ledger=observed,numpy_ledger=ncost,torch_seconds=torch_seconds,numpy_seconds=numpy_seconds,
        torch_boundary=tb.summary(),numpy_boundary=nb.summary())

def main(args):
    started=time.perf_counter(); stage=Path(__file__).parent; task=Path(args.task_root).resolve()
    out=Path(args.output).resolve()
    roots=[task/"frozen/inputs/original",task/"frozen/inputs/residual",
        task/"outputs/recursive_specialization_v1/outputs/recursive",
        task/"recursive-audit-theory-20261214/fixed_settlement_actual_v1"]
    fullroot=task/"full-generator-vjp-theory-20261214-v1/actual_v1"
    if any(out==r or out.is_relative_to(r) or r.is_relative_to(out) for r in roots+[fullroot]):
        raise ValueError("output overlaps immutable input")
    if out.exists() and any(out.iterdir()): raise ValueError("nonempty output")
    out.mkdir(parents=True,exist_ok=True)
    report=dict(schema="finite-generator-update-v1",complete=False,models=[],failures=[],
        source_sha256=previous.sha(__file__),curvature_source_sha256=CURVATURE_SOURCE,
        protocol_sha256=previous.sha(args.protocol),python=platform.python_version(),
        numpy=np.__version__,scipy=scipy.__version__,torch=torch.__version__,device="cpu",
        alphas=ALPHAS,profiles=previous.PROFILES,requests=32,parameters=16792,registered_tensors=67,
        atol=ATOL,rtol=RTOL,new_backward_passes=0,optimizer_steps=0,policy_reoptimizations=0,
        learning_rate_selections=0,cumulative_trajectory=False,input_bindings={})
    def guard():
        if time.perf_counter()-started>300: raise TimeoutError("300-second scientific bound")
    arrays=None; array_path=None
    try:
        torch.set_num_threads(1);torch.set_grad_enabled(False);torch.use_deterministic_algorithms(True)
        if previous.sha(args.protocol)!=PROTOCOL_SOURCE or previous.sha(stage/"full_generator_vjp.py")!=CHAIN_SOURCE:
            raise ValueError("frozen protocol/full-forward binding")
        for name,expected in (("audit_h2_head_vjp.py","012bc9ddb03383ccd47d84f3e519691d1c6841cf11601d7e831544265fb68020"),
                              ("frozen_numpy_forward.py","8cb91c2bd48b2b90cc5300ec39127af4da1f9f752105da54fe205fa178009e83")):
            if previous.sha(stage/name)!=expected: raise ValueError("numerical dependency identity")
        base=previous.module(args.base_source,previous.BASE,"update_base")
        residual=previous.module(args.residual_source,previous.RESIDUAL,"update_residual")
        runner=previous.module(stage/"frozen_recursive_runner.py",previous.RUNNER,"update_runner")
        stop=previous.module(stage/"audit_stop_head_vjp.py",previous.STOP,"update_stop")
        adj=previous.module(stage/"recursive_adjoint.py",previous.ADJOINT,"update_adjoint")
        curvature=previous.module(stage/"frozen_recursive_curvature.py",CURVATURE_SOURCE,"update_curvature")
        if previous.sha(stage/"risk_reference.py")!=previous.RISK: raise ValueError("risk binding")
        manifests=[]
        for root,identity in zip(roots,previous.ROOT_MANIFESTS):
            p=root/"artifact-manifest.json"
            if previous.sha(p)!=identity: raise ValueError("frozen input manifest")
            manifests.append({r["path"]:r for r in json.loads(p.read_text())["files"]})
            report["input_bindings"][str(p)]=identity
        if previous.sha(fullroot/"artifact-manifest.json")!=FULL_MANIFEST: raise ValueError("original full-VJP manifest")
        members={r["path"]:r for r in json.loads((fullroot/"artifact-manifest.json").read_text())["files"]}
        report["input_bindings"][str(fullroot/"artifact-manifest.json")]=FULL_MANIFEST
        ap=previous.bound(fullroot,"analysis.json",members); audit=json.loads(ap.read_text())
        if not audit["complete"] or audit["cells"]!=12 or audit["full_mean_parameter_partials"]!=201504:
            raise ValueError("prior full parameter VJP incomplete")
        report["input_bindings"][str(ap)]=previous.sha(ap)
        data_path=previous.bound(roots[2],"conditional_data.npz",manifests[2])
        report["input_bindings"][str(data_path)]=previous.sha(data_path)
        with np.load(data_path,allow_pickle=False) as f: data={k:f[k] for k in f.files}
        posterior,children,depth=data["posterior"],data["children"],data["node_depth"]
        nodes,check=runner.graph()
        if not np.array_equal(children,check) or posterior.shape!=(32,60): raise ValueError("graph/data geometry")
        previous.close(posterior.sum(1),np.ones(32),2e-15,"posterior mass")
        candidates=0; all_requests=0

        for mode in ("hepta","ordinary"):
            cp_path=previous.bound(roots[0],f"checkpoint_11_{mode}.pt",manifests[0])
            cp=torch.load(cp_path,map_location="cpu",weights_only=True)
            for arm in ("latest","initial_only"):
                guard()
                adapter_path=previous.bound(roots[1],f"residual_11_{mode}_{arm}.pt",manifests[1])
                adapter=torch.load(adapter_path,map_location="cpu",weights_only=True)
                fp=previous.bound(roots[3],f"fixed_settlement_tree_11_{mode}_{arm}_0p2.npz",manifests[3])
                prior_path=previous.bound(fullroot,f"full_generator_vjp_11_{mode}_{arm}.npz",members)
                for path in (cp_path,adapter_path,fp,prior_path): report["input_bindings"][str(path)]=previous.sha(path)
                with np.load(prior_path,allow_pickle=False) as f: old={k:f[k] for k in f.files}
                with np.load(fp,allow_pickle=False) as f: saved={k:f[k] for k in f.files}
                prior_rows=[m for m in audit["models"] if m["mode"]==mode and m["arm"]==arm]
                if len(prior_rows)!=1: raise ValueError("prior model row identity")
                prior_row=prior_rows[0]; rows=prior_row["parameter_layout"]
                generator=base.Generator(12,mode);generator.load_state_dict(cp["generator"])
                model=residual.ResidualGenerator(generator,arm);model.drive.load_state_dict(adapter["drive"])
                model.delta.load_state_dict(adapter["delta"]);model.double();residual.freeze(model)
                if len(rows)!=67 or rows[-1]["stop"]!=16792: raise ValueError("all registered parameter coverage")
                for current,row in zip(chain.layout(model),rows):
                    if any(current[k]!=row[k] for k in ("name","shape","start","stop")):
                        raise ValueError("registered parameter layout mismatch")
                theta=old["theta"]
                previous.close(theta,chain.flatten(model),0.,"original parameter values")
                identity=residual.state_hash(model)
                policies=[old[p+"__policy"] for p in previous.PROFILES]
                for p,policy in zip(previous.PROFILES,policies):
                    if not np.array_equal(policy,saved[p+"_25184__action"]): raise ValueError("saved history policy changed")
                active,terminal=chain.schedule(policies,children,depth)
                active_pairs=np.asarray([(n,int(r)) for n,ids in enumerate(active) for r in ids])
                terminal_pairs=np.asarray([(n,int(r)) for n,ids in enumerate(terminal) for r in ids])
                if not np.array_equal(active_pairs,old["active_pairs"]) or not np.array_equal(terminal_pairs,old["terminal_pairs"]):
                    raise ValueError("prior sparse schedule changed")
                ai=tuple(active_pairs.T); ti=tuple(terminal_pairs.T); u0=old["utility"]
                meter=base.Meter(model)
                baseline=replay(model,meter,base,residual,runner,stop,theta,rows,mode,arm,data,nodes,active,terminal)
                checks=dict(baseline_latent=previous.close(baseline["latent"],old["node_z"][ai],2e-12,"saved baseline latent"),
                    baseline_core=previous.close(baseline["core"],old["node_core"][ai],2e-12,"saved baseline core"),
                    baseline_terminal_u=previous.close(baseline["terminal_utility"],u0[ti],2e-12,"saved baseline utility"))

                modelrow=dict(mode=mode,arm=arm,parameter_layout=rows,parameter_groups=prior_row["parameter_groups"],
                    active_pairs=len(active_pairs),terminal_pairs=len(terminal_pairs),checks=checks,
                    baseline_replay={k:v for k,v in baseline.items() if k not in ("utility_sparse","terminal_utility","latent","core")},
                    candidates=[])
                report["models"].append(modelrow)
                arrays=dict(theta_original=theta,active_pairs=active_pairs,terminal_pairs=terminal_pairs,
                    baseline_terminal_utility=u0[ti],baseline_active_latent=baseline["latent"],baseline_active_core=baseline["core"],
                    mean_gradients=np.stack([old[p+"__mean_gradient"] for p in previous.PROFILES]),
                    alphas=np.asarray(ALPHAS),posterior=posterior,policies=np.stack(policies),
                    theta_candidates=np.zeros((3,3,16792)),
                    candidate_terminal_utility=np.zeros((3,3,len(terminal_pairs),60)),
                    candidate_active_latent=np.zeros((3,3,len(active_pairs),4,12)),
                    candidate_active_core=np.zeros((3,3,len(active_pairs),4,4,12)),
                    candidate_complete=np.zeros((3,3),dtype=bool),
                    root_before=np.zeros((3,32)),root_after=np.zeros((3,3,32)),
                    actual_change=np.zeros((3,3,32)),parameter_tangent=np.zeros((3,3)),
                    local_variances=np.zeros((3,3,32,73)),
                    local_directional_derivatives=np.zeros((3,3,32,73)),
                    node_adjoint=np.zeros((3,3,32,73)),visited_mask=np.zeros((3,3,32,73),dtype=bool),
                    expected_generation_macs=np.zeros((3,32)),maximum_generation_macs=np.zeros((3,32)))
                for field in FIELDS: arrays["curvature__"+field]=np.zeros((3,3,32))
                array_path=out/f"finite_update_11_{mode}_{arm}.npz"
                for pi,(profile,etas) in enumerate(previous.PROFILES.items()):
                    policy=policies[pi];g=old[profile+"__mean_gradient"]
                    if g.shape!=(16792,) or not np.isfinite(g).all(): raise ValueError("saved gradient geometry")
                    prior_profile=next(p for p in prior_row["profiles"] if p["profile"]==profile)
                    previous.close(np.linalg.norm(g),prior_profile["mean_gradient_norm"],2e-12,"saved mean gradient norm")
                    zero=(g==0.)
                    refine=[i for r in rows if r["name"].startswith("base.refine.") for i in range(r["start"],r["stop"])]
                    previous.close(g[refine],np.zeros(624),0.,"registered uncalled refine gradient")
                    roots0=previous.fixed_values(u0,posterior,policy,etas,children,depth)
                    previous.close(roots0,old[profile+"__root_value"],2e-12,"saved root baseline")
                    arrays["root_before"][pi]=roots0
                    for si,alpha in enumerate(ALPHAS):
                        guard(); tick=time.perf_counter()
                        candidate=theta+alpha*g
                        if not np.isfinite(candidate).all(): raise ArithmeticError("nonfinite candidate")
                        previous.close(candidate[zero],theta[zero],0.,"zero-coordinate invariance")
                        load_vector(model,candidate,rows)
                        previous.close(chain.flatten(model),candidate,0.,"candidate installed")
                        new=replay(model,meter,base,residual,runner,stop,candidate,rows,mode,arm,data,nodes,active,terminal)
                        # Only marked terminal pairs are newly evaluated. Other
                        # entries are baseline placeholders, never reached as leaves.
                        up=u0.copy();un=u0.copy()
                        up[ti]=new["terminal_utility"];un[ti]=new["utility_sparse"][ti]
                        delta=up-u0
                        roots1=previous.fixed_values(up,posterior,policy,etas,children,depth)
                        numpy_roots=previous.fixed_values(un,posterior,policy,etas,children,depth)
                        root_error=previous.close(roots1,numpy_roots,2e-12,"independent candidate root")

                        candidate_row=dict(profile=profile,etas=etas,alpha=alpha,complete=False,
                            step_norm=float(np.linalg.norm(candidate-theta)),
                            parameter_tangent=float(alpha*np.dot(g,g)),
                            changed_coordinates=int(np.count_nonzero(candidate!=theta)),
                            nonzero_gradient_coordinates=int(np.count_nonzero(g)),
                            zero_gradient_coordinates=int(zero.sum()),zero_coordinates_unchanged=True,
                            exactly_zero_gradient_tensors=[r["name"] for r in rows if not np.any(g[r["start"]:r["stop"]])],
                            theta_sha256=hashlib.sha256(candidate.tobytes()).hexdigest(),
                            replay={k:v for k,v in new.items() if k not in ("utility_sparse","terminal_utility","latent","core")},
                            independent_root_error=root_error,requests=[])
                        modelrow["candidates"].append(candidate_row);candidates+=1
                        arrays["theta_candidates"][pi,si]=candidate
                        arrays["candidate_terminal_utility"][pi,si]=new["terminal_utility"]
                        arrays["candidate_active_latent"][pi,si]=new["latent"]
                        arrays["candidate_active_core"][pi,si]=new["core"]
                        arrays["root_after"][pi,si]=roots1
                        arrays["actual_change"][pi,si]=roots1-roots0
                        arrays["parameter_tangent"][pi,si]=candidate_row["parameter_tangent"]
                        for request in range(32):
                            c=curvature.fixed_policy_curvature(u0[:,request],delta[:,request],
                                posterior[request],policy[:,request],children,depth,etas,previous.A,
                                budget=25184,initial_mac=previous.INITIAL,price=previous.PRICE)
                            r=adj.fixed_policy_adjoint(up[:,request],posterior[request],policy[:,request],
                                children,depth,etas,previous.A,budget=25184,
                                initial_mac=previous.INITIAL,price=previous.PRICE)
                            previous.close(c["root_value"],roots0[request],2e-12,"generic baseline root")
                            previous.close(r["root_value"],roots1[request],2e-12,"generic candidate root")
                            variance_error=close_relative(c["conditional_variance_sum"],c["leaf_tilted_variance"],"total variance identity")
                            curvature_error=close_relative(c["curvature_decomposition"],c["negative_directional_curvature"],"curvature decomposition")
                            k=c["negative_directional_curvature"]; upper=c["curvature_variance_upper_bound"]
                            if k < -tolerance(k) or k>upper+tolerance(k,upper): raise AssertionError("curvature bound")
                            change=float(roots1[request]-roots0[request])
                            lower,higher=c["change_lower_bound"],c["change_upper_bound"]
                            allowance=tolerance(change,lower,higher)
                            if change<lower-allowance or change>higher+allowance:
                                raise AssertionError("finite actual utility-change interval")
                            physical=r["expected_generation_mac"];maximum=r["maximum_generation_mac"]
                            if physical!=saved[profile+"_25184__expected_generation_mac"][request] or maximum!=saved[profile+"_25184__maximum_generation_mac"][request] or maximum>25184:
                                raise AssertionError("fixed physical generation budget")
                            request_row={key:c[key] for key in FIELDS}
                            request_row.update(request=request,root_after=float(roots1[request]),actual_change=change,
                                lower_margin=change-lower,upper_margin=higher-change,
                                positive_lower_numerical_margin=lower-tolerance(lower),
                                numerical_lower_positive=bool(lower>tolerance(lower)),
                                variance_identity_error=variance_error,curvature_identity_error=curvature_error,
                                expected_generation_macs=physical,maximum_generation_macs=maximum)
                            candidate_row["requests"].append(request_row); all_requests+=1
                            for field in FIELDS: arrays["curvature__"+field][pi,si,request]=c[field]
                            arrays["local_variances"][pi,si,request]=c["local_variances"]
                            arrays["local_directional_derivatives"][pi,si,request]=[0. if x is None else x for x in c["local_directional_derivatives"]]
                            arrays["node_adjoint"][pi,si,request]=c["node_adjoint"]
                            arrays["visited_mask"][pi,si,request,list(r["visited_nodes"])]=True
                            arrays["expected_generation_macs"][pi,request]=physical
                            arrays["maximum_generation_macs"][pi,request]=maximum

                        rr=candidate_row["requests"]
                        mean_change=float(np.mean([x["actual_change"] for x in rr]))
                        mean_lower=float(np.mean([x["change_lower_bound"] for x in rr]))
                        mean_upper=float(np.mean([x["change_upper_bound"] for x in rr]))
                        lower_allowance=float(np.mean([tolerance(x["change_lower_bound"]) for x in rr]))
                        candidate_row.update(complete=True,mean_before=float(roots0.mean()),
                            mean_after=float(roots1.mean()),mean_change=mean_change,
                            mean_change_lower_bound=mean_lower,mean_change_upper_bound=mean_upper,
                            mean_lower_margin=mean_change-mean_lower,mean_upper_margin=mean_upper-mean_change,
                            mean_positive_lower_numerical_margin=mean_lower-lower_allowance,
                            mean_numerical_lower_positive=bool(mean_lower>lower_allowance),
                            negative_request_changes=sum(x["actual_change"]<0 for x in rr),
                            positive_request_lower_bounds=sum(x["numerical_lower_positive"] for x in rr),
                            max_variance_identity_error=max(x["variance_identity_error"] for x in rr),
                            max_curvature_identity_error=max(x["curvature_identity_error"] for x in rr),
                            expected_generation_macs=float(np.mean([x["expected_generation_macs"] for x in rr])),
                            maximum_generation_macs=max(x["maximum_generation_macs"] for x in rr),
                            elapsed_seconds=time.perf_counter()-tick)
                        arrays["candidate_complete"][pi,si]=True
                        previous.save(out/"analysis.partial.json",report)
                load_vector(model,theta,rows)
                if residual.state_hash(model)!=identity: raise AssertionError("baseline parameter restoration failed")
                if not arrays["candidate_complete"].all(): raise AssertionError("model candidate coverage")
                np.savez_compressed(array_path,**arrays)
                modelrow["arrays"]=dict(path=array_path.name,bytes=array_path.stat().st_size,sha256=previous.sha(array_path))
                modelrow["torch_ledger_total"]=meter.snap()
                modelrow["original_parameter_values_restored"]=True
                arrays=None;array_path=None
        if (len(report["models"]),candidates,all_requests)!=(4,36,1152): raise AssertionError("all36 coverage")
        for path,identity in report["input_bindings"].items():
            if previous.sha(path)!=identity: raise AssertionError("immutable input changed")
        report.update(complete=True,candidates=candidates,request_candidate_checks=all_requests,
            candidate_parameter_values=36*16792,original_gradients_reused=12,
            strictly_positive_mean_numerical_lower_bounds=sum(c["mean_numerical_lower_positive"] for m in report["models"] for c in m["candidates"]),
            negative_mean_changes=sum(c["mean_change"]<0 for m in report["models"] for c in m["candidates"]))
    except Exception as error:
        report["complete"]=False
        report["failure"]=type(error).__name__+": "+str(error);report["traceback"]=traceback.format_exc()
        if arrays is not None and array_path is not None:
            np.savez_compressed(array_path,**arrays)
            report["partial_arrays"]=dict(path=array_path.name,bytes=array_path.stat().st_size,sha256=previous.sha(array_path))
    report["elapsed_seconds"]=time.perf_counter()-started
    previous.save(out/"analysis.json",report)
    summary={k:v for k,v in report.items() if k not in ("models","traceback")}
    summary["models"]=[{k:v for k,v in m.items() if k not in ("parameter_layout","candidates")}
        |dict(candidates=[{k:v for k,v in c.items() if k!="requests"} for c in m["candidates"]]) for m in report["models"]]
    previous.save(out/"summary.json",summary)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=previous.sha(p)) for p in sorted(out.iterdir())
        if p.is_file() and p.name!="artifact-manifest.json"]
    previous.save(out/"artifact-manifest.json",dict(schema="hepta-artifact-manifest-v1",files=files,
        protocol_sha256=report["protocol_sha256"],source_sha256=report["source_sha256"],
        source_bindings=json.loads((stage/"source_manifest.json").read_text())))
    print(json.dumps({k:report.get(k) for k in ("complete","candidates","request_candidate_checks",
        "strictly_positive_mean_numerical_lower_bounds","negative_mean_changes","elapsed_seconds","failure")}))
    return 0 if report["complete"] else 4

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("task-root","base-source","residual-source","protocol","output"):
        p.add_argument("--"+name,required=True)
    raise SystemExit(main(p.parse_args()))
