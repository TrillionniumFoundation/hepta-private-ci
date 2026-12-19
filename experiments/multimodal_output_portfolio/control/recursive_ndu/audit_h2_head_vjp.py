#!/usr/bin/env python3
"""Frozen H2 policy -> conditional CE adjoint -> real last-head parameter VJP."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
import scipy
import torch
from frozen_numpy_forward import FrozenForward,head_features,quality,request_head_vjp

BASE="9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL="ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
RUNNER="047a55c954ef0aee7e0748e07202e4f2026cb68cb5f13fed21961f4c8efb13f6"
READER="b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"
STOP="732933c6b8bfacf027b5dd464da6b15115415d1558fe5d491abaa523fc025639"
ADJOINT="ae228ee9057389905bfe0ea8ef293161b439e54c21abf5d22f50de3ddf600c87"
RISK="dfcc5a541a51e7507f897a31c5ebaa95c8929b7c761f45ba748161ac77261825"
ROOT_MANIFESTS=("520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d",
"9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a",
"038ca6c0b4526e295544ee43bdc7e11da3cf593a0584bcb1e511d929136c3b80",
"79b1bee04251ba26a872a746797a3fb4e7cefd2a8861bc00e0929d6a6999ab2d")
INITIAL,A,PRICE,BUDGET=10368,(3504,3504,3600,5328),.01/18336,25184
PROFILES={"neutral":(0.,0.,0.),"constant":(4.,4.,4.),"increasing":(2.,4.,8.)}
STEPS=(1e-4,1e-5)

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,obj): Path(path).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
def module(path,expected,name):
    if sha(path)!=expected: raise ValueError("source binding: "+name)
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m
def bound(root,name,records):
    p=Path(root)/name; row=records[name]
    if p.stat().st_size!=row["bytes"] or sha(p)!=row["sha256"]: raise ValueError("input member binding: "+name)
    return p
def close(a,b,tol,label):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all(): raise AssertionError(label+" geometry/finite")
    e=float(np.max(np.abs(a-b),initial=0.))
    if e>tol: raise AssertionError(label+": "+str(e))
    return e
def ce(value,eta,p=None):
    value=np.asarray(value,dtype="float64")
    p=np.full(value.shape[-1],1/value.shape[-1]) if p is None else np.asarray(p)
    if eta==0: return (value*p).sum(-1)
    anchor=value.min(-1,keepdims=True)
    return anchor[...,0]-np.log((p*np.exp(-eta*(value-anchor))).sum(-1))/eta
def fixed_values(u,posterior,policy,etas,children,depth):
    value=ce(u,etas[-1],posterior[None]).copy()
    for i in reversed(range(len(value))):
        for action in range(4):
            ids=np.flatnonzero(policy[i]==action)
            if len(ids):
                pair=children[i,action]
                if np.any(pair<0): raise ValueError("selected missing action")
                value[i,ids]=ce(value[pair][:,ids].T,etas[int(depth[i])])-PRICE*A[action]
    return value[0]-PRICE*INITIAL

def torch_quality(base,pred,target):
    n,h=len(pred[0]),len(target[0])
    yy=[v.repeat_interleave(h,dim=0) for v in pred]
    tt=[v.repeat(n,1) for v in target]
    loss=base.losses(yy,tt).reshape(n,h,4)
    u=base.utility(yy,tt).reshape(n,h)
    return u.cpu().numpy(),loss.cpu().numpy()

class TorchHeads:
    def __init__(self,base,z,state,target):
        self.base=base; self.target=[torch.from_numpy(v) for v in target]; self.features=[]
        for m in range(4):
            zz=torch.from_numpy(np.ascontiguousarray(z[:,m]))
            w=torch.from_numpy(np.asarray(state[f"heads.{m}.0.weight"],dtype="float64"))
            b=torch.from_numpy(np.asarray(state[f"heads.{m}.0.bias"],dtype="float64"))
            self.features.append(torch.tanh(torch.nn.functional.linear(zz,w,b)))
        self.linear_macs=len(z)*4*12*24; self.evaluations=0
    def evaluate(self,theta,split):
        pred=[]
        for m,((w,b),f) in enumerate(zip(split(theta),self.features)):
            v=torch.nn.functional.linear(f,torch.from_numpy(w),torch.from_numpy(b))
            pred.append(v if m==0 else (torch.tanh(v) if m==1 else torch.sigmoid(v)))
            self.linear_macs+=len(f)*w.shape[0]*w.shape[1]
        self.evaluations+=1
        return torch_quality(self.base,pred,self.target)

def cpu_replay(base,residual,runner,cp,adapter,arm,data,nodes):
    model=base.Generator(12,cp["mode"]); model.load_state_dict(cp["generator"])
    wrapped=residual.ResidualGenerator(model,arm)
    wrapped.drive.load_state_dict(adapter["drive"]); wrapped.delta.load_state_dict(adapter["delta"])
    residual.freeze(wrapped); identity=residual.state_hash(wrapped); meter=base.Meter(wrapped)
    xs=[torch.from_numpy(data[f"observation_{m}"].astype("float32")) for m in range(4)]
    dirs=torch.from_numpy(data["directions"].astype("float32"))
    states=[wrapped.initial(xs)]
    for row in nodes[1:]:
        eps=row["sign"]*.2*dirs[row["action"]]
        states.append(runner.transition(wrapped,states[row["parent"]],row["action"],eps))
    z=np.stack([np.stack([x.numpy() for x in s[0]],1) for s in states])
    cores=np.stack([np.stack([np.stack([x.numpy() for x in c],1) for c in s[1]],1) for s in states])
    target=[torch.from_numpy(data[f"templates_{m}"].astype("float32")) for m in range(4)]
    u=np.stack([torch_quality(base,s[2],target)[0] for s in states])
    if residual.state_hash(wrapped)!=identity: raise AssertionError("frozen CPU replay changed weights")
    if meter.snap()["forward_dense_macs"]!=32*(INITIAL+18*sum(A)) or meter.snap()["training_dense_macs"]!=0:
        raise AssertionError("frozen CPU Linear-hook ledger")
    return z,cores,u,identity,meter.snap()

def main(args):
    started=time.perf_counter(); out=Path(args.output).resolve(); stage=Path(__file__).parent
    roots=[Path(v).resolve() for v in (args.base_results,args.residual_results,args.recursive_results,args.fixed_results)]
    if any(out==r or out.is_relative_to(r) or r.is_relative_to(out) for r in roots):
        raise ValueError("output overlaps immutable input")
    if out.exists() and any(out.iterdir()): raise ValueError("output must be absent or empty")
    out.mkdir(parents=True,exist_ok=True)
    report=dict(schema="h2-fixed-policy-real-head-vjp-v1",complete=False,
        source_sha256=sha(__file__),forward_source_sha256=sha(stage/"frozen_numpy_forward.py"),
        protocol_sha256=sha(args.protocol),python=platform.python_version(),numpy=np.__version__,
        scipy=scipy.__version__,torch=torch.__version__,device="cpu",seed=11,noise=.2,budget=BUDGET,
        requests=32,hidden_states=60,nodes=73,head_parameters=5200,profiles=PROFILES,steps=STEPS,
        models=[],failures=[],input_bindings={},training_steps=0,policy_reoptimizations=0,
        limits=["Fixed-T H2 saved policies, fixed known posterior/coins/fees.",
                "Only5200 last-head parameters; encoder/core/refiner and first heads fixed.",
                "Arithmetic mean across requests of conditional recursive NDU.",
                "Float64 interpretation, not differentiation of machine rounding.",
                "No deployment-cost, training-gain, calibration or neural-global-optimum claim."])
    try:
        torch.set_num_threads(1); torch.set_grad_enabled(False)
        base=module(args.base_source,BASE,"h2_base")
        residual=module(args.residual_source,RESIDUAL,"h2_residual")
        runner=module(args.recursive_source,RUNNER,"h2_runner")
        reader=module(args.checkpoint_reader,READER,"h2_reader")
        stop=module(stage/"audit_stop_head_vjp.py",STOP,"h2_stop")
        if sha(stage/"risk_reference.py")!=RISK: raise ValueError("risk reference identity")
        adj=module(stage/"recursive_adjoint.py",ADJOINT,"h2_adjoint")
        manifests=[]
        for root,identity in zip(roots,ROOT_MANIFESTS):
            p=root/"artifact-manifest.json"
            if sha(p)!=identity: raise ValueError("manifest identity")
            manifests.append({r["path"]:r for r in json.loads(p.read_text())["files"]})
            report["input_bindings"][str(p)]=identity
        if sha(roots[2]/"result.json")!="61980a77e711e395d1a2118851f5e5f94af5f0cfd761c8cecf9e821393128091":
            raise ValueError("original recursive identity")
        if sha(roots[3]/"analysis.json")!="92da24f2810eb76441ee492030d6db107b70a72718400839024df5b5827fbef8":
            raise ValueError("fixed-T analysis identity")
        original=json.loads((roots[2]/"result.json").read_text())
        if not original["complete"]: raise ValueError("original run incomplete")
        data_path=bound(roots[2],"conditional_data.npz",manifests[2])
        with np.load(data_path,allow_pickle=False) as archive: data={k:archive[k] for k in archive.files}
        posterior,children,depth=data["posterior"],data["children"],data["node_depth"]
        if posterior.shape!=(32,60) or np.min(posterior)<0: raise ValueError("posterior geometry")
        close(posterior.sum(1),np.ones(32),2e-15,"posterior mass")
        nodes,check_children=runner.graph()
        if nodes!=original["nodes"] or not np.array_equal(children,check_children):
            raise ValueError("frozen graph identity")
        close(depth,np.asarray([n["depth"] for n in nodes]),0.,"node depth")
        target=[data[f"templates_{m}"] for m in range(4)]
        observations=[data[f"observation_{m}"] for m in range(4)]
        directions=stop.directions(); null=np.zeros(5200); null[768:800]=1/math.sqrt(32)
        report["direction_names"]=[k for k,_ in directions]
        total_request_checks=0; total_mean_checks=0; files=[]

        report["frozen_source_hashes"]={"base":BASE,"residual":RESIDUAL,"recursive_runner":RUNNER,
            "checkpoint_reader":READER,"stop_head_vjp":STOP,"recursive_adjoint":ADJOINT,"risk_reference":RISK}
        report["input_bindings"][str(data_path)]=sha(data_path)
        for mode in ("hepta","ordinary"):
            cpname=f"checkpoint_11_{mode}.pt"
            cppath=bound(roots[0],cpname,manifests[0]); cp_np=reader.load_checkpoint(cppath)
            cp_torch=torch.load(cppath,map_location="cpu",weights_only=True)
            if (cp_np["mode"],cp_np["width"])!=(mode,12): raise ValueError("base model identity")
            theta,fixed_heads=stop.head_parameters(cp_np["generator"])
            for arm in ("latest","initial_only"):
                name=f"residual_11_{mode}_{arm}.pt"
                apath=bound(roots[1],name,manifests[1]); ad_np=reader.load_checkpoint(apath)
                ad_torch=torch.load(apath,map_location="cpu",weights_only=True)
                if (ad_np["seed"],ad_np["mode"],ad_np["arm"])!=(11,mode,arm): raise ValueError("adapter identity")
                tree_name=f"tree_11_{mode}_{arm}_0p2.npz"
                treepath=bound(roots[2],tree_name,manifests[2])
                fixedpath=bound(roots[3],"fixed_settlement_"+tree_name,manifests[3])
                for p in (cppath,apath,treepath,fixedpath): report["input_bindings"][str(p)]=sha(p)
                with np.load(treepath,allow_pickle=False) as archive: saved_u=archive["utility"]
                with np.load(fixedpath,allow_pickle=False) as archive: saved={k:archive[k] for k in archive.files}
                model_row=dict(mode=mode,arm=arm,checks={},profiles=[])
                report["models"].append(model_row); checks=model_row["checks"]
                forward=FrozenForward(cp_np["generator"],ad_np,mode,arm)
                z,core=forward.tree(observations,data["directions"],nodes,.2)
                tz,tc,tu,identity,meter=cpu_replay(base,residual,runner,cp_torch,ad_torch,arm,data,nodes)
                expected=[r for r in original["runs"] if (r["seed"],r["mode"],r["arm"])==(11,mode,arm)]
                if len(expected)!=1 or identity!=expected[0]["tensor_sha256"]: raise ValueError("frozen tensor hash")
                checks["latent_vs_cpu"]=close(z,tz,3e-6,"NumPy/CPU latent")
                checks["core_vs_cpu"]=close(core,tc,3e-6,"NumPy/CPU core")
                checks["cpu_vs_original_utility"]=close(tu,saved_u,3e-6,"CPU/original GPU utility")
                if forward.linear_macs!=32*(4224+72*2448): raise AssertionError("NumPy latent linear ledger")
                model_row["numpy_latent_linear_macs"]=forward.linear_macs
                model_row["frozen_cpu_meter"]=meter
                features=[]; predictions=[]; losses=[]; us=[]
                double_target=[torch.from_numpy(v) for v in target]
                checks["new_loss_vs_frozen_double"]=0.; checks["new_u_vs_frozen_double"]=0.
                for node in range(73):
                    feat=head_features(z[node],cp_np["generator"])
                    u,loss,pred=quality(feat,theta,target,stop.split_parameters)
                    uu,ll=torch_quality(base,[torch.from_numpy(v) for v in pred],double_target)
                    checks["new_loss_vs_frozen_double"]=max(checks["new_loss_vs_frozen_double"],close(loss,ll,2e-12,"new loss formula"))
                    checks["new_u_vs_frozen_double"]=max(checks["new_u_vs_frozen_double"],close(u,uu,2e-12,"new utility formula"))
                    features.append(feat); predictions.append(pred); losses.append(loss); us.append(u)
                utility=np.stack(us); all_loss=np.stack(losses)
                checks["numpy_vs_original_utility"]=close(utility,saved_u,3e-6,"NumPy/original GPU utility")
                checks["numpy_vs_cpu_utility"]=close(utility,tu,3e-6,"NumPy/CPU utility")
                model_row["numpy_all_node_head_linear_macs"]=73*32*6144
                del core,tc,tz,tu

                arrays=dict(node_z=z,utility=utility,modality_losses=all_loss,theta=theta,
                            directions=np.stack([d for _,d in directions]),posterior=posterior)
                selected=np.zeros((73,32),dtype=bool); groups=[]
                for profile,etas in PROFILES.items():
                    prefix=f"{profile}_{BUDGET}"; policy=saved[prefix+"__action"]
                    if policy.shape!=(73,32) or np.any((policy<-1)|(policy>3)): raise ValueError("fixed policy domain")
                    w=np.zeros((73,32,60)); values=np.zeros(32); physical=np.zeros(32); maximum=np.zeros(32)
                    for request in range(32):
                        r=adj.fixed_policy_adjoint(utility[:,request],posterior[request],policy[:,request],
                            children,depth,etas,A,budget=BUDGET,initial_mac=INITIAL,price=PRICE)
                        values[request]=r["root_value"]; w[:,request]=np.asarray(r["utility_weights"])
                        physical[request]=r["expected_generation_mac"]; maximum[request]=r["maximum_generation_mac"]
                        if set(r["terminal_nodes"])!=set(saved[prefix+"__terminals"][request].tolist()):
                            raise AssertionError("terminal policy identity")
                        selected[list(r["terminal_nodes"]),request]=True
                    if np.any(w<0): raise AssertionError("negative risk weight")
                    mass_error=close(w.sum((0,2)),np.ones(32),2e-12,"adjoint mass")
                    own=fixed_values(utility,posterior,policy,etas,children,depth)
                    value_error=close(values,own,2e-12,"independent fixed policy value")
                    original_values=saved[prefix+"__value"][0]-PRICE*INITIAL
                    reconstruction_error=close(values,original_values,3e-6,"saved fixed-T root")
                    close(fixed_values(saved_u,posterior,policy,etas,children,depth),original_values,2e-12,"saved policy contract")
                    close(physical,saved[prefix+"__expected_generation_mac"],0.,"physical expected MAC")
                    close(maximum,saved[prefix+"__maximum_generation_mac"],0.,"physical maximum MAC")
                    if np.max(maximum)>BUDGET: raise AssertionError("path budget")
                    flatten_error=None
                    if etas[0]==etas[1]==etas[2]:
                        terminal=saved[prefix+"__terminals"]
                        terminal_u=utility[terminal,np.arange(32)[:,None],:]
                        cost=saved[prefix+"__generation_mac_by_coin"]
                        flat=(terminal_u-PRICE*cost[:,:,None]).reshape(32,-1)
                        p=np.broadcast_to(posterior[:,None,:]/4,terminal_u.shape).reshape(32,-1)
                        flatten_error=close(values,ce(flat,etas[0],p),2e-12,"constant-eta flat value")
                    grad=np.zeros((32,5200))
                    for node in range(73):
                        ids=np.flatnonzero(w[node].sum(1)>0)
                        if len(ids):
                            grad[ids]+=request_head_vjp([v[ids] for v in features[node]],
                                [v[ids] for v in predictions[node]],all_loss[node,ids],target,w[node,ids])
                    if not np.isfinite(grad).all(): raise AssertionError("nonfinite parameter VJP")
                    null_error=close(grad@null,np.zeros(32),2e-12,"text shift gradient")
                    projected=np.stack([grad@d for _,d in directions],1)
                    mean_grad=grad.mean(0)
                    prow=dict(profile=profile,etas=etas,mean_value=float(values.mean()),
                        mean_parameter_gradient_norm=float(np.linalg.norm(mean_grad)),
                        request_gradient_norm_min=float(np.linalg.norm(grad,axis=1).min()),
                        request_gradient_norm_max=float(np.linalg.norm(grad,axis=1).max()),
                        weight_mass_error=mass_error,independent_value_error=value_error,
                        reconstructed_saved_value_error=reconstruction_error,constant_flat_error=flatten_error,
                        text_shift_gradient_error=null_error,directions=[])
                    model_row["profiles"].append(prow)
                    arrays[profile+"__policy"]=policy; arrays[profile+"__root_value"]=values
                    arrays[profile+"__mean_gradient"]=mean_grad
                    arrays[profile+"__request_direction_projection"]=projected
                    arrays[profile+"__request_gradient_norm"]=np.linalg.norm(grad,axis=1)
                    arrays[profile+"__weight_mass"]=w.sum((0,2))
                    groups.append(dict(profile=profile,etas=etas,policy=policy,values=values,
                                       projection=projected,row=prow,mean_gradient=mean_grad))
                    del w,grad

                ni,ri=np.nonzero(selected); count=len(ni)
                oracle=TorchHeads(base,z[ni,ri],cp_np["generator"],target)
                checks["terminal_fixed_feature"]=0.
                for m in range(4):
                    feat=np.stack([features[i][m][r] for i,r in zip(ni,ri)])
                    checks["terminal_fixed_feature"]=max(checks["terminal_fixed_feature"],
                        close(feat,oracle.features[m].numpy(),2e-12,"independent first-head feature"))
                reference_u,reference_loss=oracle.evaluate(theta,stop.split_parameters)
                checks["terminal_true_quality"]=close(reference_u,utility[ni,ri],2e-12,"independent terminal quality")
                checks["terminal_true_loss"]=close(reference_loss,all_loss[ni,ri],2e-12,"independent terminal loss")
                null_u,_=oracle.evaluate(theta+.25*null,stop.split_parameters)
                shifted=utility.copy(); shifted[ni,ri]=null_u
                for group in groups:
                    group["row"]["text_shift_value_error"]=close(
                        fixed_values(shifted,posterior,group["policy"],group["etas"],children,depth),
                        group["values"],2e-12,"text shift fixed-policy value")
                fd_roots=np.empty((3,10,2,2,32))
                for j,(direction_name,direction) in enumerate(directions):
                    for k,step in enumerate(STEPS):
                        for sign_index,sign in enumerate((1.,-1.)):
                            changed_u,_=oracle.evaluate(theta+sign*step*direction,stop.split_parameters)
                            trial=utility.copy(); trial[ni,ri]=changed_u
                            for g,group in enumerate(groups):
                                fd_roots[g,j,k,sign_index]=fixed_values(
                                    trial,posterior,group["policy"],group["etas"],children,depth)
                        for g,group in enumerate(groups):
                            positive,negative=fd_roots[g,j,k]
                            finite=(positive-negative)/(2*step); analytic=group["projection"][:,j]
                            delta=np.abs(finite-analytic); tolerance=5e-9+1e-6*np.abs(analytic)
                            if np.any(delta>tolerance): raise AssertionError("request parameter derivative")
                            finite_mean=float((positive.mean()-negative.mean())/(2*step))
                            analytic_mean=float(group["mean_gradient"]@direction)
                            mean_error=abs(finite_mean-analytic_mean)
                            if mean_error>5e-9+1e-6*abs(analytic_mean): raise AssertionError("mean parameter derivative")
                            group["row"]["directions"].append(dict(name=direction_name,step=step,
                                request_maximum_error=float(delta.max()),request_checks=32,
                                analytic_mean=analytic_mean,finite_difference_mean=finite_mean,mean_error=mean_error))
                            total_request_checks+=32; total_mean_checks+=1
                arrays["fd_root_values"]=fd_roots
                arrays["terminal_union_node"]=ni; arrays["terminal_union_request"]=ri
                model_row["terminal_union_pairs"]=count
                model_row["fd_oracle_linear_macs"]=oracle.linear_macs
                model_row["fd_oracle_batches"]=oracle.evaluations
                filename=f"h2_head_vjp_11_{mode}_{arm}.npz"
                np.savez_compressed(out/filename,**arrays); files.append(filename)
                model_row["artifact"]=dict(path=filename,bytes=(out/filename).stat().st_size,sha256=sha(out/filename))
                save(out/"analysis.json",report)
                if time.perf_counter()-started>300: raise TimeoutError("declared CPU source bound")

        if total_request_checks!=7680 or total_mean_checks!=240 or len(files)!=4:
            raise AssertionError("complete predeclared grid")
        rows=[p for m in report["models"] for p in m["profiles"]]
        report.update(complete=True,request_policy_count=384,profile_cells=12,
            request_directional_checks=total_request_checks,mean_directional_checks=total_mean_checks,
            mean_parameter_derivatives_saved=62400,seconds=time.perf_counter()-started,
            maximum_request_directional_error=max(d["request_maximum_error"] for p in rows for d in p["directions"]),
            maximum_mean_directional_error=max(d["mean_error"] for p in rows for d in p["directions"]),
            maximum_forward_errors={k:max(m["checks"][k] for m in report["models"]) for k in report["models"][0]["checks"]},
            cost_scope="Actual frozen-source Linear hooks and shape-counted NumPy/FD Linear MACs; excludes scalar/memory/VJP work, no deployment saving.")
        save(out/"analysis.json",report)
        summary=json.loads(json.dumps(report))
        for model in summary["models"]:
            for row in model["profiles"]:
                row["maximum_request_directional_error"]=max(d["request_maximum_error"] for d in row["directions"])
                row["maximum_mean_directional_error"]=max(d["mean_error"] for d in row["directions"])
                del row["directions"]
        summary["analysis_sha256"]=sha(out/"analysis.json"); save(out/"summary.json",summary)
        manifest=dict(schema="h2-real-head-vjp-artifact-manifest-v1",
            source_sha256=report["source_sha256"],forward_source_sha256=report["forward_source_sha256"],
            protocol_sha256=report["protocol_sha256"],input_bindings=report["input_bindings"],
            frozen_source_hashes=report["frozen_source_hashes"],
            files=[dict(path=n,bytes=(out/n).stat().st_size,sha256=sha(out/n)) for n in files+["analysis.json","summary.json"]])
        save(out/"artifact-manifest.json",manifest)
        print(json.dumps({k:summary[k] for k in ("complete","seconds","request_policy_count",
             "request_directional_checks","mean_directional_checks","maximum_request_directional_error",
             "maximum_mean_directional_error","maximum_forward_errors")}))
    except Exception:
        report["failures"].append(traceback.format_exc()); report["seconds"]=time.perf_counter()-started
        save(out/"analysis.json",report)
        raise

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base-source","residual-source","recursive-source","checkpoint-reader","base-results",
                 "residual-results","recursive-results","fixed-results","protocol","output"):
        parser.add_argument("--"+name,required=True)
    main(parser.parse_args())
