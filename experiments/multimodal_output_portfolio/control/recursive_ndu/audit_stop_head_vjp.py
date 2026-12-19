#!/usr/bin/env python3
"""Actual frozen STOP-head dJ/dtheta; NumPy only, no update or policy fitting."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import time
import traceback
import numpy as np

DIMS = (32,32,36,108)
ETAS = (0.,4.,8.)
STEPS = (1e-4,1e-5)
BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
V2_MANIFEST = "e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c"
V2_RESULT = "457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365"
READER_SHA = "b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path,value):
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")

def bound(path,record):
    path=Path(path)
    if path.stat().st_size!=record["bytes"] or sha(path)!=record["sha256"]:
        raise ValueError("input manifest mismatch: "+path.name)
    return path

def error(actual,expected,tolerance,label):
    a=np.asarray(actual,dtype="float64"); b=np.asarray(expected,dtype="float64")
    if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise AssertionError("shape/finite: "+label)
    value=float(np.max(np.abs(a-b),initial=0.))
    if value>tolerance: raise AssertionError(label+": "+str(value))
    return value

def targets(n,seed,ood):
    g=np.random.default_rng(seed); factors=[]
    while len(factors)<n:
        a,b,c=g.integers(0,4,size=3)
        if bool(a==3 and b==3)==ood: factors.append((a,b,c))
    f=np.array(factors); a,b,c=f.T; amp=.4+.15*c; phase=b/4
    tokens=np.stack([a,b,c,(a+b+c)%8],1)
    text=np.eye(8,dtype="float32")[tokens].reshape(n,32)
    t=np.arange(32)/32
    audio=amp[:,None]*np.sin(2*np.pi*((a[:,None]+1)*t+phase[:,None]))
    y,x=np.mgrid[-1:1:6j,-1:1:6j]; cx=(a-1.5)/2; cy=(b-1.5)/2
    image=amp[:,None,None]*np.exp(-((x-cx[:,None,None])**2+(y-cy[:,None,None])**2)/.25)
    video=np.stack([amp[:,None,None]*np.exp(-((x-cx[:,None,None]-.15*k*(c[:,None,None]-1.5))**2+(y-cy[:,None,None])**2)/.25) for k in range(3)],1)
    values=(text,audio,image.reshape(n,-1),video.reshape(n,-1))
    return [v.astype("float32").astype("float64") for v in values],f

def head_parameters(state):
    blocks=[]; fixed=[]
    for m,d in enumerate(DIMS):
        vals=[state[f"heads.{m}.{layer}.{kind}"].astype("float64") for layer in (0,2) for kind in ("weight","bias")]
        w,b,v,c=vals
        if (w.shape,b.shape,v.shape,c.shape)!=((24,12),(24,),(d,24),(d,)):
            raise ValueError("head geometry")
        if not all(np.isfinite(a).all() for a in vals): raise ValueError("head nonfinite")
        fixed.append((w,b)); blocks.extend((v.ravel(),c))
    theta=np.concatenate(blocks)
    if theta.shape!=(5200,): raise ValueError("parameter count")
    return theta,fixed

def split_parameters(theta):
    result=[]; offset=0
    for d in DIMS:
        w=theta[offset:offset+d*24].reshape(d,24); offset+=d*24
        b=theta[offset:offset+d]; offset+=d
        result.append((w,b))
    if offset!=len(theta): raise ValueError("parameter length")
    return result

def vectorized(z,fixed,theta,target):
    features=[np.tanh(z@w.T+b) for w,b in fixed]
    raw=[h@w.T+b for h,(w,b) in zip(features,split_parameters(theta))]
    logits=raw[0].reshape(-1,4,8)
    shift=logits.max(2,keepdims=True); exp=np.exp(logits-shift)
    prob=exp/exp.sum(2,keepdims=True)
    label=target[0].reshape(-1,4,8).argmax(2)
    selected=np.take_along_axis(logits,label[:,:,None],2)[:,:,0]
    text_loss=(np.log(exp.sum(2))+shift[:,:,0]-selected).mean(1)/math.log(8)
    pred=[raw[0],np.tanh(raw[1])]+[1/(1+np.exp(-a)) for a in raw[2:]]
    losses=np.stack([text_loss]+[((pred[m]-target[m])**2).mean(1)/(1. if m==1 else .25) for m in range(1,4)],1)
    q=np.exp(-losses); product=q.prod(1)
    u=.55*q.mean(1)+.45*product
    dloss0=prob.copy()
    n=np.arange(len(z))[:,None]; k=np.arange(4)[None,:]
    dloss0[n,k,label]-=1.
    dloss=[dloss0.reshape(-1,32)/(4*math.log(8))]
    dloss.append(2/DIMS[1]*(pred[1]-target[1])*(1-pred[1]**2))
    for m in (2,3):
        dloss.append(8/DIMS[m]*(pred[m]-target[m])*pred[m]*(1-pred[m]))
    du_dloss=-(.55/4*q+.45*product[:,None])
    parts=[]
    for m in range(4):
        g=du_dloss[:,m,None]*dloss[m]
        parts.extend(((g[:,:,None]*features[m][:,None,:]).reshape(len(z),-1),g))
    jac=np.concatenate(parts,1)
    if not np.isfinite(jac).all(): raise ValueError("nonfinite true-quality Jacobian")
    return u,losses,features,jac,pred

def scalar_features(z,fixed):
    return [[[math.tanh(math.fsum(float(x)*float(y) for x,y in zip(row,w[k]))+float(b[k]))
               for k in range(24)] for row in z] for w,b in fixed]

def scalar_utility(features,theta,target):
    layers=split_parameters(theta); layers=[(w.tolist(),b.tolist()) for w,b in layers]
    out=[]
    for i in range(len(target[0])):
        losses=[]
        for m,d in enumerate(DIMS):
            w,b=layers[m]
            raw=[math.fsum(w[j][k]*features[m][i][k] for k in range(24))+b[j] for j in range(d)]
            if m==0:
                ce=[]
                for k in range(4):
                    row=raw[8*k:8*(k+1)]; high=max(row)
                    label=max(range(8),key=lambda j:target[0][i,8*k+j])
                    ce.append(high+math.log(math.fsum(math.exp(v-high) for v in row))-row[label])
                losses.append(math.fsum(ce)/(4*math.log(8)))
            else:
                if m==1: pred=[math.tanh(v) for v in raw]
                else: pred=[1/(1+math.exp(-v)) if v>=0 else math.exp(v)/(1+math.exp(v)) for v in raw]
                losses.append(math.fsum((v-float(t))**2 for v,t in zip(pred,target[m][i]))/(d*(1. if m==1 else .25)))
        q=[math.exp(-v) for v in losses]
        out.append(.55*math.fsum(q)/4+.45*math.prod(q))
    return np.asarray(out)

def empirical_ce(values,eta):
    if eta==0: return math.fsum(float(v) for v in values)/len(values)
    low=min(float(v) for v in values)
    return low-math.log(math.fsum(math.exp(-eta*(float(v)-low)) for v in values)/len(values))/eta

def empirical_weights(values,eta):
    w=np.exp(-eta*(values-values.min()))
    return w/w.sum()

def directions():
    result=[]; offset=0
    for m,d in enumerate(DIMS):
        for kind,count in (("weight",d*24),("bias",d)):
            v=np.zeros(5200); v[offset:offset+count]=np.sin(np.arange(count)+1.)
            v/=np.linalg.norm(v); result.append((f"head{m}_{kind}",v)); offset+=count
    for name,fn in (("dense_sin",np.sin),("dense_cos",np.cos)):
        v=fn(np.arange(5200)+1.); result.append((name,v/np.linalg.norm(v)))
    return result

def main(args):
    begin=time.perf_counter(); output=Path(args.output).resolve()
    roots=(Path(args.v2_results).resolve(),Path(args.base_results).resolve())
    if any(output==r or output.is_relative_to(r) or r.is_relative_to(output) for r in roots):
        raise ValueError("output must not overlap immutable inputs")
    if output.exists() and any(output.iterdir()): raise ValueError("output must be absent or empty")
    output.mkdir(parents=True,exist_ok=True)
    report=dict(schema="real-stop-head-parameter-vjp-audit-v1",complete=False,
                python=platform.python_version(),numpy=np.__version__,
                source_sha256=sha(__file__),protocol_sha256=sha(args.protocol),
                new_training_steps=0,torch_calls=0,seed=11,rows=32,parameters=5200,
                etas=ETAS,steps=STEPS,cells=[],failures=[],input_bindings={},
                limits=["Only final affine heads; saved z and first head layers fixed.",
                        "Empirical cross-request CE, not full conditional recursive NDU.",
                        "Already-open test/ood; not a new sealed performance evaluation.",
                        "Float64 real-valued audit, not differentiation of float32 rounding.",
                        "No training, model comparison, global optimum or calibration claim."])
    try:
        for path,expected in ((args.base_source,BASE_SHA),(args.checkpoint_reader,READER_SHA),
                              (roots[0]/"artifact-manifest.json",V2_MANIFEST),
                              (roots[0]/"result.json",V2_RESULT),
                              (roots[1]/"artifact-manifest.json",BASE_MANIFEST)):
            if sha(path)!=expected: raise ValueError("frozen source/result mismatch")
            report["input_bindings"][str(path)]=expected
        vr=json.loads((roots[0]/"result.json").read_text())
        if not vr["complete"] or vr["old_sealed_data_opened"]: raise ValueError("v2 provenance")
        if vr["bindings"]["base_source"]!=BASE_SHA: raise ValueError("base source lineage")
        vm={v["path"]:v for v in json.loads((roots[0]/"artifact-manifest.json").read_text())["files"]}
        bm={v["path"]:v for v in json.loads((roots[1]/"artifact-manifest.json").read_text())["files"]}
        bound(roots[0]/"result.json",vm["result.json"])
        spec=importlib.util.spec_from_file_location("bound_checkpoint_numpy",args.checkpoint_reader)
        reader=importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)
        ds=directions(); report["direction_names"]=[name for name,_ in ds]

        maxima=dict(reconstructed_losses=0.,reconstructed_utility=0.,scalar_utility=0.,
                    scalar_features=0.,parameter_directional_derivative=0.,weight_mass=0.,
                    text_shift_gradient=0.,text_shift_objective=0.)
        cell_count=0; derivative_count=0; artifact_names=[]
        for mode in ("hepta","ordinary"):
            cpname=f"checkpoint_11_{mode}.pt"; cp=bound(roots[1]/cpname,bm[cpname])
            state=reader.load_checkpoint(cp)["generator"]
            theta,fixed=head_parameters(state)
            for split,seed,ood in (("test",920505,False),("ood",920606,True)):
                name=f"evidence_11_{mode}_latest_{split}.npz"
                evidence=bound(roots[0]/name,vm[name])
                report["input_bindings"][str(cp)]=bm[cpname]["sha256"]
                report["input_bindings"][str(evidence)]=vm[name]["sha256"]
                with np.load(evidence,allow_pickle=False) as ev:
                    root=ev["all_open__root_features"]
                    if root.shape!=(1024,60) or root.dtype!=np.dtype("float32"): raise ValueError("root feature geometry")
                    z=root[:32,:12].astype("float64")
                    error(root[:32],ev["text_open__root_features"][:32],0.,"root feature identity")
                    target,factors=targets(1024,seed,ood); target=[v[:32] for v in target]
                    u,loss,features,jac,pred=vectorized(z,fixed,theta,target)
                    for actual,ref,label in ((loss,ev["none__losses"][:32],"reconstructed_losses"),
                                             (loss,ev["path_losses"][:32,0],"reconstructed_losses"),
                                             (u,ev["none__utility"][:32],"reconstructed_utility"),
                                             (u,ev["path_utility"][:32,0],"reconstructed_utility")):
                        maxima[label]=max(maxima[label],error(actual,ref,3e-6,label))
                    saved_u=ev["none__utility"][:32].copy()
                    saved_loss=ev["none__losses"][:32].copy()
                sf=scalar_features(z,fixed); independent_u=scalar_utility(sf,theta,target)
                maxima["scalar_utility"]=max(maxima["scalar_utility"],error(u,independent_u,2e-12,"scalar utility"))
                for m in range(4):
                    maxima["scalar_features"]=max(maxima["scalar_features"],error(features[m],sf[m],2e-12,"scalar fixed features"))

                fd_values={}
                for direction_name,direction in ds:
                    for step in STEPS:
                        fd_values[direction_name,step]=(
                            scalar_utility(sf,theta+step*direction,target),
                            scalar_utility(sf,theta-step*direction,target))
                null=np.zeros(5200); null[32*24:32*25]=1/math.sqrt(32)
                null_u=scalar_utility(sf,theta+.25*null,target)
                maxima["text_shift_objective"]=max(maxima["text_shift_objective"],error(null_u,u,2e-12,"text common shift"))
                arrays=dict(theta=theta,z=z,factors=factors[:32],utility=u,losses=loss,
                            saved_float32_utility=saved_u,saved_float32_losses=saved_loss,
                            scalar_utility=independent_u,
                            directions=np.asarray([d for _,d in ds]),
                            finite_difference_utilities=np.asarray([[fd_values[name,h] for h in STEPS] for name,_ in ds]))
                for m in range(4):
                    arrays[f"feature_{m}"]=features[m]; arrays[f"target_{m}"]=target[m]
                    arrays[f"prediction_{m}"]=pred[m]
                values=[]
                for eta in ETAS:
                    weights=empirical_weights(u,eta); grad=weights@jac
                    if not np.isfinite(grad).all() or not (weights>0).all(): raise AssertionError("finite gradient / positive weights")
                    maxima["weight_mass"]=max(maxima["weight_mass"],error(np.array(weights.sum()),np.array(1.),2e-12,"weight mass"))
                    if eta==0: error(grad,jac.mean(0),2e-12,"mean utility gradient")
                    maxima["text_shift_gradient"]=max(maxima["text_shift_gradient"],error(np.array(grad@null),np.array(0.),2e-12,"text shift gradient"))
                    value=float(u.mean()) if eta==0 else float(u.min()-np.log(np.exp(-eta*(u-u.min())).mean())/eta)
                    error(np.array(value),np.array(empirical_ce(independent_u,eta)),2e-12,"scalar objective")
                    values.append(value); rows=[]
                    for direction_name,direction in ds:
                        analytic=float(grad@direction)
                        for step in STEPS:
                            plus,minus=fd_values[direction_name,step]
                            fd=(empirical_ce(plus,eta)-empirical_ce(minus,eta))/(2*step)
                            err=abs(fd-analytic); tol=5e-9+1e-6*abs(analytic)
                            if err>tol: raise AssertionError("parameter VJP central difference")
                            maxima["parameter_directional_derivative"]=max(maxima["parameter_directional_derivative"],err)
                            rows.append(dict(direction=direction_name,step=step,analytic=analytic,finite_difference=fd,error=err,tolerance=tol))
                            derivative_count+=1

                    norms=[]; pos=0
                    for m,d in enumerate(DIMS):
                        width=d*25; norms.append(float(np.linalg.norm(grad[pos:pos+width]))); pos+=width
                    report["cells"].append(dict(mode=mode,split=split,data_seed=seed,eta=eta,
                                               objective=value,mean_utility=float(u.mean()),
                                               gradient_norm=float(np.linalg.norm(grad)),head_gradient_norms=norms,
                                               risk_weight_min=float(weights.min()),risk_weight_max=float(weights.max()),
                                               directional_checks=rows))
                    key=str(int(eta)); arrays["gradient_eta"+key]=grad; arrays["risk_weights_eta"+key]=weights
                    cell_count+=1
                if not values[0]+2e-12>=values[1]>=values[2]-2e-12: raise AssertionError("eta ordering")
                filename=f"stop_head_vjp_11_{mode}_{split}.npz"
                np.savez_compressed(output/filename,**arrays); artifact_names.append(filename)
        if cell_count!=12 or derivative_count!=240 or len(artifact_names)!=4:
            raise AssertionError("fixed grid coverage")
        report.update(complete=True,maximum_errors=maxima,cells_count=cell_count,
                      directional_derivatives=derivative_count,gradient_file_count=4,
                      parameter_derivatives_saved=12*5200,
                      numpy_vectorized_head_batches=4,independent_scalar_head_batches=4*42,
                      scalar_head_sample_evaluations=4*42*32,
                      seconds=time.perf_counter()-begin)
        save(output/"analysis.json",report)
        summary={k:v for k,v in report.items() if k!="cells"}
        summary["cells"]=[{k:v for k,v in c.items() if k!="directional_checks"} for c in report["cells"]]
        summary["analysis_sha256"]=sha(output/"analysis.json")
        save(output/"summary.json",summary)
        files=[dict(path=n,bytes=(output/n).stat().st_size,sha256=sha(output/n))
               for n in artifact_names+["analysis.json","summary.json"]]
        save(output/"artifact-manifest.json",dict(schema="real-stop-head-vjp-artifact-manifest-v1",
             source_sha256=report["source_sha256"],protocol_sha256=report["protocol_sha256"],
             input_bindings=report["input_bindings"],files=files))
        print(json.dumps(summary,allow_nan=False))
    except Exception:
        report["seconds"]=time.perf_counter()-begin; report["failures"].append(traceback.format_exc())
        save(output/"analysis.json",report)
        raise

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("v2-results","base-results","base-source","checkpoint-reader","protocol","output"):
        p.add_argument("--"+key,required=True)
    main(p.parse_args())

