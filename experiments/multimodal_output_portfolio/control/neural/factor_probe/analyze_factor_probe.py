#!/usr/bin/env python3
"""Independent NumPy replay of frozen-root factor probes, selection and ledgers."""
import argparse,hashlib,itertools,json,math,traceback
from pathlib import Path
import numpy as np
from checkpoint_numpy import load_checkpoint,state_hash
SOURCE_SHA="b2c993e7b261a37dfdc5ef893ec83bc9302b8ac35e01cdb109e093dc1fc02a63"
PROTOCOL_SHA="b9df48999674fdac1911b095f98c421d7204406442d2fbf0f03f562fa38ef818"
READER_SHA="b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5"
BASE_RESULT="4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST="520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
RESIDUAL_RESULT="fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
RESIDUAL_MANIFEST="9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
SPLITS={"train":(4096,980101,False),"select":(1024,980202,False),"test":(1024,980303,False),"ood":(1024,980404,True)}
SEEDS=(981011,981023,981037)
EPOCHS=(0,5,10,15,20)
DIMS=(32,32,36,108)
TOTALS={"root_rows":0,"probe_rows":0,"factor_argmins":0,"float64_factor_disagreements":0,
"original_stop_portfolios":0,"rendered_portfolios":0,"max_root_error":0.,"max_probe_error":0.,"max_probe_bound":0.}
DIFFERENCES={}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact(a, b, label):
    # NumPy array_equal returns False for identical ragged Python paths in 2.3.
    # Compare JSON/Python containers directly; numeric arrays retain exact equality.
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        equal = a == b
    else:
        equal = np.array_equal(a, b)
    if not equal:
        raise AssertionError(label)


def members(folder, expected=None):
    manifest = folder / "artifact-manifest.json"
    if expected and sha(manifest) != expected:
        raise AssertionError("manifest identity")
    values = json.loads(manifest.read_text())["files"]
    if len({v["path"] for v in values}) != len(values) or any(Path(v["path"]).name != v["path"] for v in values):
        raise AssertionError("manifest geometry")
    return {v["path"]: v for v in values}


def bind(folder, name, table):
    p = folder / name
    if name not in table or p.stat().st_size != table[name]["bytes"] or sha(p) != table[name]["sha256"]:
        raise AssertionError("artifact binding: " + name)
    return p


def archive(path):
    with np.load(path, allow_pickle=False) as value:
        return {k: value[k] for k in value.files}


def templates():
    factor = np.asarray(list(itertools.product(range(4), repeat=3)))
    a, b, c = factor.T
    amplitude, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], -1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amplitude[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    yy, xx = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amplitude[:, None, None] * np.exp(-((xx - cx[:, None, None]) ** 2 + (yy - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amplitude[:, None, None] * np.exp(-((xx - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2 + (yy - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    return tokens, [text, audio, image.reshape(64, 36), video.reshape(64, 108)]


def regenerate(n, seed, ood, clean):
    rng = np.random.default_rng(seed)
    ids = []
    while len(ids) < n:
        a, b, c = rng.integers(0, 4, size=3)
        if bool(a == 3 and b == 3) == ood:
            ids.append(a * 16 + b * 4 + c)
    ids = np.asarray(ids, dtype="uint8")
    target = [v[ids] for v in clean]
    inputs = [v + rng.normal(size=v.shape) * rng.uniform(.03, .45, size=(n, 1)) for v in target]
    for v in inputs:
        v *= rng.uniform(size=(n, 1)) > .15
    return ids, [v.astype("float32") for v in inputs], [v.astype("float32") for v in target]



def descriptor(path):
    return {"file":Path(path).name,"bytes":Path(path).stat().st_size,"sha256":sha(path)}


def close(a,b,label,atol=2e-6,rtol=2e-6):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise AssertionError(label+": geometry/nonfinite")
    error=float(np.max(np.abs(a-b),initial=0))
    if not np.allclose(a,b,atol=atol,rtol=rtol): raise AssertionError(label+": "+str(error))
    return error


def json_equal(a,b,label):
    if isinstance(b,dict):
        if set(a)!=set(b): raise AssertionError(label+" keys")
        for k in b: json_equal(a[k],b[k],label+"/"+k)
    elif isinstance(b,list): close(a,b,label,2e-12,2e-12)
    elif isinstance(b,float): close(a,b,label,2e-12,2e-12)
    elif a!=b: raise AssertionError(label)


def sigmoid(x):
    x=np.asarray(x); out=np.empty_like(x); pos=x>=0
    out[pos]=1/(1+np.exp(-x[pos])); ex=np.exp(x[~pos]); out[~pos]=ex/(1+ex)
    return out


def log_ndtr(x):
    flat=np.asarray(x,dtype="float64").ravel(); out=np.empty_like(flat)
    for i,v in enumerate(flat):
        if v>=-37: out[i]=math.log(.5*math.erfc(-float(v)/math.sqrt(2)))
        else:
            inv=1/(v*v); term=1.; series=1.
            for k in range(1,15): term*=-(2*k-1)*inv; series+=term
            out[i]=-.5*v*v-math.log(-float(v))-.5*math.log(2*math.pi)+math.log(series)
    return out.reshape(np.shape(x))


def root_forward(xs,weights,mode):
    w={k:v.astype("float64") for k,v in weights.items()}
    def affine(x,key,bias=True):
        out=x@w[key+".weight"].T
        return out+w[key+".bias"] if bias else out
    encoded=np.concatenate([np.tanh(affine(x.astype("float64"),f"enc.{m}")) for m,x in enumerate(xs)],1)
    h=np.tanh(affine(encoded,"fuse"))
    centered=h-h.mean(1,keepdims=True)
    signal=centered/np.sqrt(np.square(centered).mean(1,keepdims=True)+1e-5)
    signal=signal*w["core.norm.weight"]+w["core.norm.bias"]
    mu=w["core.bias"]+np.tanh(affine(signal,"core.drift",False))
    sigma=np.logaddexp(0,w["core.diffusion"])+1e-4
    barrier=np.logaddexp(0,w["core.boundary"])+1e-4
    if mode=="hepta":
        scale=sigma*math.sqrt(.5)
        a=(.5*mu-barrier)/scale; b=(-.5*mu-barrier)/scale
        event=np.exp(np.minimum(np.logaddexp(log_ndtr(a),2*mu*barrier/(sigma*sigma)+log_ndtr(b)),0))
    else: event=sigmoid((.5*mu-barrier)/(sigma*math.sqrt(.5)))
    candidate=np.tanh(affine(signal,"core.cin")+affine(h,"core.cs",False))
    write=1-(1-event)*np.exp(-np.logaddexp(0,w["core.rate"])*.5)
    cell=(1-write)*h+write*candidate
    return h+affine(cell,"core.out",False)


def gamma(n):
    eps=np.finfo(np.float32).eps
    return n*eps/(1-n*eps)


def replay_probe(x,weights,architecture):
    x=x.astype("float64"); w0=weights["layers.0.weight"].astype("float64")
    b0=weights["layers.0.bias"].astype("float64"); first=x@w0.T+b0
    e0=gamma(x.shape[1]+1)*(np.abs(x)@np.abs(w0).T+np.abs(b0))+2*np.finfo(np.float32).eps
    if architecture=="linear": return first,e0
    hidden=np.maximum(first,0); w1=weights["layers.1.weight"].astype("float64"); b1=weights["layers.1.bias"].astype("float64")
    output=hidden@w1.T+b1
    error=e0@np.abs(w1).T+gamma(33)*((np.abs(hidden)+e0)@np.abs(w1).T+np.abs(b1))+2*np.finfo(np.float32).eps
    return output,error


def checked_logits(native,x,weights,architecture,key):
    expected,bound=replay_probe(x,weights,architecture)
    observed=np.asarray(native).reshape(-1,12).astype("float64"); error=np.abs(observed-expected)
    if error.shape!=bound.shape or not np.isfinite(error).all() or np.any(error>bound):
        raise AssertionError("probe native/float64 output comparison "+key)
    TOTALS["max_probe_error"]=max(TOTALS["max_probe_error"],float(error.max()))
    TOTALS["max_probe_bound"]=max(TOTALS["max_probe_bound"],float(bound.max()))
    a=expected.reshape(-1,3,4); b=observed.reshape(-1,3,4); tolerance=bound.reshape(-1,3,4)
    chosen=a.argmax(2); actual=b.argmax(2); rows,factors=np.nonzero(chosen!=actual)
    rr=np.arange(len(a))[:,None]; ff=np.arange(3)[None,:]
    regret=a[rr,ff,chosen]-a[rr,ff,actual]
    allowance=tolerance[rr,ff,chosen]+tolerance[rr,ff,actual]
    if np.any(regret>allowance): raise AssertionError("probe decision exceeds comparison allowance")
    if len(rows):
        DIFFERENCES.update({key+"__"+name:value for name,value in {
            "request":rows,"factor":factors,"native_choice":actual[rows,factors],
            "float64_choice":chosen[rows,factors],"regret":regret[rows,factors],
            "allowance":allowance[rows,factors]}.items()})
    TOTALS["probe_rows"]+=len(a); TOTALS["factor_argmins"]+=3*len(a)
    TOTALS["float64_factor_disagreements"]+=len(rows)


def class_check(e,prefix,labels):
    logits=e[prefix+"logits"].astype("float64")
    if logits.shape!=(len(labels),3,4): raise AssertionError("three independent factor logits")
    lp=logits-np.logaddexp.reduce(logits,axis=-1,keepdims=True)
    losses=-lp[np.arange(len(labels))[:,None],np.arange(3)[None,:],labels]
    choice=logits.argmax(2).astype("uint8"); correct=choice==labels
    close(e[prefix+"factor_cross_entropy"],losses,"factor CE",3e-6,3e-6)
    close(e[prefix+"mean_factor_cross_entropy_per_request"],losses.mean(1),"mean factor CE",3e-6,3e-6)
    exact(e[prefix+"predicted_factors"],choice,"native factor argmax")
    exact(e[prefix+"predicted_factor_id"],16*choice[:,0]+4*choice[:,1]+choice[:,2],"composed factor")
    exact(e[prefix+"factor_correct"],correct,"factor correctness")
    exact(e[prefix+"joint_correct"],correct.all(1),"joint factor correctness")
    return {"requests":len(labels),"mean_factor_cross_entropy":float(e[prefix+"mean_factor_cross_entropy_per_request"].astype("float64").mean()),
        "factor_cross_entropy":e[prefix+"factor_cross_entropy"].astype("float64").mean(0).tolist(),
        "factor_accuracy":correct.mean(0).tolist(),"joint_correct":float(correct.all(1).mean())}


def head_replay(z,weights,m):
    z=z.astype("float64")
    w0=weights[f"heads.{m}.0.weight"].astype("float64"); b0=weights[f"heads.{m}.0.bias"].astype("float64")
    w1=weights[f"heads.{m}.2.weight"].astype("float64"); b1=weights[f"heads.{m}.2.bias"].astype("float64")
    hidden=np.tanh(z@w0.T+b0)
    e0=gamma(13)*(np.abs(z)@np.abs(w0).T+np.abs(b0))+8*np.finfo(np.float32).eps
    pre=hidden@w1.T+b1
    e=e0@np.abs(w1).T+gamma(25)*((np.abs(hidden)+e0)@np.abs(w1).T+np.abs(b1))+2*np.finfo(np.float32).eps
    if m==0: return pre,e
    if m==1: return np.tanh(pre),e+8*np.finfo(np.float32).eps
    return sigmoid(pre),.25*e+8*np.finfo(np.float32).eps


def quality_check(e,prefix,outputs,targets,true,tokens,clean,key,rendered=False):
    n=len(true); logits=outputs[0].astype("float64").reshape(n,4,8)
    lp=logits-np.logaddexp.reduce(logits,axis=-1,keepdims=True)
    target_tokens=targets[0].reshape(n,4,8).argmax(-1)
    ce=-lp[np.arange(n)[:,None],np.arange(4)[None,:],target_tokens].mean(1)/math.log(8)
    losses=[ce]
    for m in range(1,4):
        losses.append(np.square(outputs[m].astype("float64")-targets[m].astype("float64")).mean(1)/(1. if m==1 else .25))
    losses=np.stack(losses,1); q=np.exp(-losses); utility=.55*q.mean(1)+.45*q.prod(1)
    close(e[prefix+"losses"],losses,"output losses",3e-6,3e-6)
    close(e[prefix+"utility"],utility,"output utility",3e-6,3e-6)
    ids=e[prefix+"decoded_factor"].astype("int64")
    if ids.shape!=(n,4) or ids.min()<0 or ids.max()>=64: raise AssertionError("original decoded factor range")
    if rendered:
        expected=e[key+"predicted_factor_id"]
        exact(ids,np.broadcast_to(expected[:,None],(n,4)),"shared renderer factor")
        TOTALS["rendered_portfolios"]+=n
    else:
        for m in range(4):
            if m==0:
                scores=-sum(lp[:,j,tokens[:,j]] for j in range(4))/4.
                allowance=3e-6*(1+np.abs(scores))
            else:
                distance=outputs[m].astype("float64")[:,None]-clean[m].astype("float32").astype("float64")[None]
                scores=np.square(distance).mean(-1)
                allowance=2*gamma(DIMS[m]+2)*scores+8*np.finfo(np.float32).eps*(1+scores)
            chosen=scores.argmin(1); observed=ids[:,m]; rr=np.arange(n)
            regret=scores[rr,observed]-scores[rr,chosen]
            bound=allowance[rr,observed]+allowance[rr,chosen]
            if np.any(regret>bound): raise AssertionError("native semantic argmin exceeds arithmetic envelope")
            different=np.flatnonzero(chosen!=observed)
            if len(different):
                tag=key+f"__head{m}"
                DIFFERENCES.update({tag+"__"+name:value for name,value in {
                    "request":different,"native_choice":observed[different],"float64_choice":chosen[different],
                    "regret":regret[different],"allowance":bound[different]}.items()})
            TOTALS["original_stop_factor_disagreements"]=TOTALS.get("original_stop_factor_disagreements",0)+len(different)
        TOTALS["original_stop_portfolios"]+=n
    correct=ids==true[:,None]; agree=(ids==ids[:,:1]).all(1)
    exact(e[prefix+"modality_correct"],correct,"modality correctness")
    exact(e[prefix+"all4correct"],correct.all(1),"four-output correctness")
    exact(e[prefix+"all4agree"],agree,"four-output agreement")
    return {"utility":float(e[prefix+"utility"].astype("float64").mean()),
        "losses":e[prefix+"losses"].astype("float64").mean(0).tolist(),
        "modality_factor_accuracy":correct.mean(0).tolist(),"all4correct":float(correct.all(1).mean()),
        "all4agree":float(agree.mean())}


def check_execution(value,mac,training,calls):
    if value["forward_dense_macs"]!=mac or value["training_dense_macs"]!=training or value["linear_calls"]!=calls:
        raise AssertionError("observed Linear ledger")
    if "seconds" in value and value["seconds"]<0: raise AssertionError("negative execution time")


def probe_mac(d,a):
    return (12*d,24*d,1) if a=="linear" else (32*d+384,64*d+1152,2)


def labels_for(ids):
    v=ids.astype("int64")
    return np.stack([v//16,(v//4)%4,v%4],1)


def audit(args):
    folder,base_folder,residual_folder=Path(args.result_directory),Path(args.base_results),Path(args.residual_results)
    for path,want in ((args.source,SOURCE_SHA),(args.protocol,PROTOCOL_SHA),
                      (Path(__file__).with_name("checkpoint_numpy.py"),READER_SHA)):
        if sha(path)!=want: raise AssertionError("audited source binding")
    if sha(folder/"result.json")!=args.expected_result_sha: raise AssertionError("provider result identity")
    report=json.loads((folder/"result.json").read_text())
    if report["protocol"]!="frozen-root-factor-probe-v1" or not report["complete"] or not report["test_evaluated"]:
        raise AssertionError("incomplete experiment")
    if report["source_sha256"]!=SOURCE_SHA or report["protocol_sha256"]!=PROTOCOL_SHA:
        raise AssertionError("scientific source receipts")
    if report["device"]!="cuda" or report["matmul_tf32"] or report["cudnn_tf32"] or not report["deterministic_algorithms"]:
        raise AssertionError("CUDA numerical contract")
    if report["old_sealed_data_opened"] or not report["selection_frozen_before_heldout_generation"] or not report["training_complete_before_selection"]:
        raise AssertionError("causal phase contract")
    if (report["trained_probes"],report["selected_probes"],report["completed_heldout_probe_evaluations"])!=(42,42,84):
        raise AssertionError("all-probe coverage")
    exact(report["candidate_epochs"],list(EPOCHS),"frozen candidate epochs")
    exact(report["probe_initialization_seeds"],list(SEEDS),"probe seeds")
    if report["splits"]!={k:list(v) for k,v in SPLITS.items()} or report["batch_size"]!=256 or report["epochs"]!=20:
        raise AssertionError("fresh data and fixed budget")
    json_equal(report["optimizer"],{"name":"AdamW","lr":.003,"weight_decay":1e-4,"betas":[.9,.999],
        "eps":1e-8,"foreach":False,"gradient_clipping":False},"optimizer settings")
    files=members(folder)
    if len(files)!=101 or {q.name for q in folder.iterdir() if q.is_file()}!=set(files)|{"artifact-manifest.json"}:
        raise AssertionError("complete 101-member artifact set")
    for name in files: bind(folder,name,files)
    used={"result.json"}
    def artifact(info):
        path=bind(folder,info["file"],files); used.add(info["file"])
        if descriptor(path)!=info: raise AssertionError("artifact descriptor")
        return archive(path)
    base_files=members(base_folder,BASE_MANIFEST); residual_files=members(residual_folder,RESIDUAL_MANIFEST)
    if sha(base_folder/"result.json")!=BASE_RESULT or sha(residual_folder/"result.json")!=RESIDUAL_RESULT:
        raise AssertionError("original model results")
    previous=json.loads((residual_folder/"result.json").read_text())
    previous={(r["seed"],r["mode"],r["arm"]):r for r in previous["runs"]}
    frozen_map={(v["group"],v["arm"]):v["sha256"] for v in report["frozen_models"]}
    groups=[{"name":"raw","dimension":208,"base_seed":None,"mode":None}]
    encoders={}
    for seed in (11,23,37):
        for mode in ("hepta","ordinary"):
            name=f"{seed}_{mode}"; groups.append({"name":name,"dimension":12,"base_seed":seed,"mode":mode})
            cp_name=f"checkpoint_{seed}_{mode}.pt"
            cp=load_checkpoint(bind(base_folder,cp_name,base_files))
            if cp["width"]!=12 or cp["mode"]!=mode: raise AssertionError("encoder identity")
            encoders[name]=cp["generator"]
            if report["input_checkpoints"][cp_name]!=base_files[cp_name]: raise AssertionError("base checkpoint receipt")
            for arm in ("latest","initial_only"):
                adapter_name=f"residual_{seed}_{mode}_{arm}.pt"
                adapter=load_checkpoint(bind(residual_folder,adapter_name,residual_files))
                state={"base."+k:v for k,v in cp["generator"].items()}
                state.update({"drive."+k:v for k,v in adapter["drive"].items()})
                state.update({"delta."+k:v for k,v in adapter["delta"].items()})
                h=state_hash(state)
                if h!=previous[(seed,mode,arm)]["frozen_generator_sha256"] or h!=frozen_map[(name,arm)]:
                    raise AssertionError("full frozen generator tensor hash")
                if report["input_checkpoints"][adapter_name]!=residual_files[adapter_name]: raise AssertionError("adapter receipt")
    if report["feature_groups"]!=groups or not report["frozen_encoder_hashes_unchanged"]:
        raise AssertionError("six retained encoders")
    tokens,clean=templates()
    emitted=[np.log(.9*clean[0].astype("float64")+.1/8).astype("float32")]+[v.astype("float32") for v in clean[1:]]
    dictionary=artifact(report["semantic_templates"])
    exact(dictionary["tokens"],tokens,"analytic dictionary tokens")
    for m in range(4):
        exact(dictionary[f"clean_{m}"],clean[m].astype("float32"),"clean dictionary")
        exact(dictionary[f"emitted_{m}"],emitted[m],"prototype output")
    data,features,standardized,baselines,root_replays={},{},{},{},{}
    root_checks={(r["group"],r["split"]):r for r in report["root_checks"]}
    if len(root_checks)!=24: raise AssertionError("all six encoders on four splits")
    for split,spec in SPLITS.items():
        data[split]=artifact(report["data_artifacts"][split])
        root=artifact(report["feature_artifacts"][split])
        standardized[split]=artifact(report["standardized_artifacts"][split])
        ids,xs,ys=regenerate(*spec,clean); labels=labels_for(ids)
        exact(data[split]["target_factor"],ids,"independent factor regeneration")
        exact(data[split]["factor_labels"],labels,"three independent target labels")
        for m in range(4):
            exact(data[split][f"input_{m}"],xs[m],"independent noisy input regeneration")
            exact(data[split][f"target_{m}"],ys[m],"independent clean target regeneration")
        features[split]={"raw":np.concatenate(xs,axis=1)}; baselines[split]={}
        for group in groups[1:]:
            name=group["name"]; stored=root[name+"__z"]
            exact(stored,root[name+"__verification_other_arm_z"],"both adapter root values")
            if stored.shape!=(spec[0],12): raise AssertionError("root state geometry")
            reproduced=root_forward(xs,encoders[name],group["mode"])
            error=close(stored,reproduced,"independent root encoder",2e-5,2e-5)
            TOTALS["root_rows"]+=spec[0]; TOTALS["max_root_error"]=max(TOTALS["max_root_error"],error)
            root_replays[name+"__"+split+"__float64_z"]=reproduced
            root_replays[name+"__"+split+"__difference"]=stored.astype("float64")-reproduced
            features[split][name]=stored
            receipt=root_checks[(name,split)]
            if not receipt["both_arms_equal"] or not receipt["all_four_modality_roots_equal"] or receipt["requests"]!=spec[0]:
                raise AssertionError("root branch receipt")
            if hashlib.sha256(np.ascontiguousarray(stored).tobytes()).hexdigest()!=receipt["root_z_sha256"]:
                raise AssertionError("stored root state receipt")
            check_execution(receipt["execution"],2*spec[0]*10368,0,36)
            if split!="train":
                prefix=name+"__original__"; outputs=[root[prefix+f"output_{m}"] for m in range(4)]
                for m in range(4):
                    expected,bound=head_replay(stored,encoders[name],m)
                    delta=np.abs(outputs[m].astype("float64")-expected)
                    if not np.isfinite(delta).all() or np.any(delta>bound): raise AssertionError("original head forward envelope")
                metrics=quality_check(root,prefix,outputs,ys,ids,tokens,clean,split+"__"+name)
                json_equal(report["original_stop"][split][name]["metrics"],metrics,"original STOP metrics")
                if report["original_stop"][split][name]["dense_macs_per_request"]!=10368: raise AssertionError("original STOP cost")
                baselines[split][name]={k:root[prefix+k] for k in ("utility","all4correct","all4agree")}
        if set(standardized[split])!={g["name"] for g in groups}: raise AssertionError("all standardized feature groups")
    normalization=artifact(report["normalization"])
    for group in groups:
        name=group["name"]; x=features["train"][name].astype("float64")
        mean=x.mean(0); variance=np.square(x-mean).mean(0); std=np.maximum(np.sqrt(variance),1e-5)
        for key,value in (("mean",mean),("variance",variance),("std",std)):
            close(normalization[name+"__"+key],value,"training-only normalization moment",1e-12,1e-12)
        for split in SPLITS:
            expected=((features[split][name].astype("float64")-normalization[name+"__mean"])/normalization[name+"__std"]).astype("float32")
            exact(standardized[split][name],expected,"stored normalized input")
    freeze_path=bind(folder,report["selection_freeze"]["file"],files)
    used.add(freeze_path.name); freeze=json.loads(freeze_path.read_text())
    if not freeze["heldout_not_generated"]: raise AssertionError("pre-heldout selection freeze")
    frozen_selections={r["name"]:r for r in freeze["records"]}
    expected_config={(g["name"],a,s) for g in groups for a in ("linear","mlp") for s in SEEDS}
    if {(r["feature_group"],r["architecture"],r["probe_seed"]) for r in report["records"]}!=expected_config or len(report["records"])!=42:
        raise AssertionError("42 predeclared readout configurations")
    traces={str(seed):[hashlib.sha256(np.random.default_rng(seed+100000+epoch).permutation(4096).astype("int64").tobytes()).hexdigest()
             for epoch in range(1,21)] for seed in SEEDS}
    if report["shuffle_order_hashes"]!=traces: raise AssertionError("fixed shared shuffle mapping")
    stored_evidence={}; initial_second_layers={}; paired_endpoints={}; forward=891813888; training=0; training_forward=0; calls=864

    for record in report["records"]:
        name,group,architecture,seed=record["name"],record["feature_group"],record["architecture"],record["probe_seed"]
        definition=next(g for g in groups if g["name"]==group); dimension=definition["dimension"]
        if name!=f"{group}_{architecture}_{seed}" or record["base_seed"]!=definition["base_seed"] or record["mode"]!=definition["mode"] or record["dimension"]!=dimension:
            raise AssertionError("probe identity")
        if record["shuffle_seed_base"]!=seed+100000 or record["optimizer_state_checkpoint_epoch"]!=20:
            raise AssertionError("shuffle/optimizer checkpoint epoch")
        weights=artifact(record["weights"]); e=artifact(record["evidence"]); stored_evidence[name]=e
        shapes={"layers.0.weight":((12 if architecture=="linear" else 32),dimension),
                "layers.0.bias":((12 if architecture=="linear" else 32),)}
        if architecture=="mlp": shapes.update({"layers.1.weight":(12,32),"layers.1.bias":(12,)})
        parameters=sum(int(np.prod(v)) for v in shapes.values())
        if record["parameters"]!=parameters: raise AssertionError("parameter count")
        candidates={}; expected_keys=set()
        for epoch in EPOCHS:
            checkpoint={k:weights[f"epoch_{epoch}__"+k] for k in shapes}
            candidates[epoch]=checkpoint
            for k,shape in shapes.items():
                expected_keys.add(f"epoch_{epoch}__"+k)
                if checkpoint[k].shape!=shape or checkpoint[k].dtype!=np.float32 or not np.isfinite(checkpoint[k]).all():
                    raise AssertionError("probe checkpoint geometry")
            if state_hash(checkpoint)!=record["candidate_weight_hashes"][str(epoch)]:
                raise AssertionError("candidate tensor hash")
        if architecture=="mlp":
            pair=[candidates[0]["layers.1.weight"],candidates[0]["layers.1.bias"]]
            if seed in initial_second_layers:
                for x,y in zip(pair,initial_second_layers[seed]): exact(x,y,"shared common-layer initialization")
            else: initial_second_layers[seed]=pair
        for key,shape in shapes.items():
            for field in ("step","exp_avg","exp_avg_sq"):
                label=f"adam_epoch20__{key}__{field}"; expected_keys.add(label); value=weights[label]
                if field=="step": exact(value,320,"320 AdamW updates")
                elif value.shape!=shape or not np.isfinite(value).all(): raise AssertionError("optimizer state geometry")
                if field=="exp_avg_sq" and np.any(value<0): raise AssertionError("negative optimizer second moment")
        if set(weights)!=expected_keys: raise AssertionError("unexpected weight/optimizer arrays")
        if len(record["epochs"])!=20: raise AssertionError("complete epoch trace")
        for epoch,row in enumerate(record["epochs"],1):
            if row["epoch"]!=epoch or row["permutation_sha256"]!=traces[str(seed)][epoch-1]:
                raise AssertionError("epoch order trace")
            values=np.asarray(row["batch_losses"])
            if values.shape!=(16,) or not np.isfinite(values).all() or np.any(values<0) or row["seconds"]<0:
                raise AssertionError("online training loss trace")
            close(row["mean_online_batch_factor_ce"],values.mean(),"epoch CE receipt",1e-12,1e-12)
        mac,total_mac,layers=probe_mac(dimension,architecture)
        if record["forward_macs_per_request"]!=mac or record["training_macs_per_request_including_forward"]!=total_mac:
            raise AssertionError("per-request dense contractions")
        check_execution(record["training"],81920*mac,81920*total_mac,320*layers)
        if record["training"]["backward_dense_macs"]!=81920*(total_mac-mac): raise AssertionError("backward accounting")
        check_execution(record["meter_final"],(81920+7*1024)*mac,81920*total_mac,327*layers)
        forward+=(81920+7*1024)*mac; training+=81920*total_mac; training_forward+=81920*mac; calls+=327*layers
        scores=[]; labels=data["select"]["factor_labels"]
        if len(record["selection_executions"])!=5: raise AssertionError("all select candidates")
        for i,epoch in enumerate(EPOCHS):
            prefix=f"select_epoch_{epoch}__"
            checked_logits(e[prefix+"logits"],standardized["select"][group],candidates[epoch],architecture,name+f"__select_epoch{epoch}")
            class_check(e,prefix,labels)
            scores.append(float(e[prefix+"mean_factor_cross_entropy_per_request"].astype("float64").mean()))
            check_execution(record["selection_executions"][i],1024*mac,0,layers)
        chosen=EPOCHS[int(np.argmin(scores))]
        close(record["selection_scores"],scores,"native complete selection scores",1e-12,1e-12)
        close(e["selection_scores"],scores,"raw selection scores",1e-12,1e-12)
        exact(e["selected_epoch"],chosen,"raw checkpoint selection")
        if record["selected_epoch"]!=chosen or record["selected_weight_sha256"]!=state_hash(candidates[chosen]):
            raise AssertionError("earliest minimum-CE selection")
        freeze_row={k:record[k] for k in ("name","candidate_weight_hashes","selection_scores","selected_epoch","selected_weight_sha256")}
        if frozen_selections[name]!=freeze_row: raise AssertionError("persisted before-heldout selection")
        for split in ("select","test","ood"):
            prefix=split+"__"; labels=data[split]["factor_labels"]; true=data[split]["target_factor"]
            if split=="select":
                for suffix in ("logits","factor_cross_entropy","predicted_factors","predicted_factor_id","factor_correct","joint_correct","mean_factor_cross_entropy_per_request"):
                    exact(e[prefix+suffix],e[f"select_epoch_{chosen}__"+suffix],"selected candidate cached output")
            else:
                checked_logits(e[prefix+"logits"],standardized[split][group],candidates[chosen],architecture,name+"__"+split)
                check_execution(record["evaluation"][split]["execution"],1024*mac,0,layers)
            factor_summary=class_check(e,prefix,labels)
            json_equal(record["evaluation"][split]["factor"],factor_summary,"reported factor metrics")
            selected=e[prefix+"predicted_factor_id"].astype("int64")
            outputs=[v[selected] for v in emitted]
            targets=[data[split][f"target_{m}"] for m in range(4)]
            rendered=quality_check(e,prefix+"rendered__",outputs,targets,true,tokens,clean,prefix,True)
            json_equal(record["evaluation"][split]["rendered"],rendered,"rendered metrics")
            relevant=groups[1:] if group=="raw" else [definition]
            if set(record["evaluation"][split]["paired_original_stop"])!={g["name"] for g in relevant}:
                raise AssertionError("all paired original STOP comparisons")
            for original_group in relevant:
                other=original_group["name"]; baseline=baselines[split][other]
                du=e[prefix+"rendered__utility"].astype("float64")-baseline["utility"].astype("float64")
                dc=e[prefix+"rendered__all4correct"].astype("int8")-baseline["all4correct"].astype("int8")
                da=e[prefix+"rendered__all4agree"].astype("int8")-baseline["all4agree"].astype("int8")
                stem=prefix+"minus_original_"+other+"__"
                for field,value in (("utility_difference",du),("all4correct_difference",dc),("all4agree_difference",da)):
                    exact(e[stem+field],value,"raw paired STOP difference")
                json_equal(record["evaluation"][split]["paired_original_stop"][other],
                    {"mean_utility_difference":float(du.mean()),"all4correct_difference":float(dc.mean()),"all4agree_difference":float(da.mean())},
                    "paired STOP summary")
        paired_endpoints[(group,architecture,seed)]=e

    paired=artifact(report["paired_probe_comparisons"])
    expected_pair_keys=set()
    def ensemble(group,architecture,split):
        values=[paired_endpoints[(group,architecture,s)] for s in SEEDS]
        return {k:np.stack([v[split+"__"+suffix].astype("float64") for v in values]).mean(0)
            for k,suffix in (("joint_correct","joint_correct"),("factor_ce","mean_factor_cross_entropy_per_request"),
                             ("rendered_utility","rendered__utility"))}
    for split in ("test","ood"):
        cases=[]
        for group in groups[1:]:
            for architecture in ("linear","mlp"):
                cases.append((f"{group['name']}_{architecture}_minus_raw",
                    ensemble(group["name"],architecture,split),ensemble("raw",architecture,split),
                    {"base_seed":group["base_seed"],"mode":group["mode"],"architecture":architecture}))
        for group in groups:
            cases.append((f"{group['name']}_mlp_minus_linear",
                ensemble(group["name"],"mlp",split),ensemble(group["name"],"linear",split),
                {"base_seed":group["base_seed"],"mode":group["mode"]}))
        for name,left,right,metadata in cases:
            prefix=split+"__"+name; deltas={k:left[k]-right[k] for k in left}
            for k,value in deltas.items():
                field=prefix+"__"+k+"_difference"; expected_pair_keys.add(field)
                exact(paired[field],value,"paired within-base probe-seed average")
            expected={**metadata,"requests":1024,"probe_seed_average_count":3,
                "left":{k:float(v.mean()) for k,v in left.items()},
                "right":{k:float(v.mean()) for k,v in right.items()},
                "difference":{k:float(v.mean()) for k,v in deltas.items()}}
            json_equal(report["paired_summary"][prefix],expected,"paired probe summary")
    if set(paired)!=expected_pair_keys or len(report["paired_summary"])!=38:
        raise AssertionError("complete paired comparisons")
    ledger={"root_extraction_and_arm_verification":{"forward_dense_macs":891813888,"training_dense_macs":0,"linear_calls":864},
        "probe_training_forward":training_forward,"probe_training_including_forward":training,
        "probe_backward":training-training_forward,"all_forward":forward,
        "all_forward_plus_backward":forward+training-training_forward,"all_forward_linear_calls":calls}
    if (training_forward,training,forward,forward+training-training_forward,calls)!=(3688366080,8037335040,4902912000,9251880960,21465):
        raise AssertionError("independent all-model contraction sum")
    json_equal(report["dense_ledger"],ledger,"complete dense ledger")
    if report["optimizer_counters"]!={"optimizer_steps":13440,"parameter_update_entries":14784000}:
        raise AssertionError("all optimizer update work")
    units={"standardized_coordinate_values":7168*280,"normalization_subtractions":7168*280,
        "normalization_divisions":7168*280,"training_moment_coordinate_values":4096*280,
        "classifier_logit_entries_training":42*81920*12,"classifier_logit_entries_selection_and_heldout":42*7*1024*12,
        "renderer_output_coordinates":42*3*1024*208,
        "original_stop_template_continuous_coordinate_entries":(6*3*1024+64)*64*176,
        "original_stop_template_text_token_entries":(6*3*1024+64)*64*4,
        "optimizer_parameter_update_entries":14784000}
    for key,value in units.items(): exact(report["pointwise_work_scope"][key],value,"non-Linear work unit")
    if used!=set(files): raise AssertionError("unexamined numerical artifact")
    expected_counts={"root_rows":43008,"probe_rows":301056,"factor_argmins":903168,
                     "original_stop_portfolios":18432,"rendered_portfolios":129024}
    for key,value in expected_counts.items(): exact(TOTALS[key],value,"audit coverage "+key)
    difference_path=Path(args.output).with_name("factor_probe_numeric_differences.npz")
    np.savez_compressed(difference_path,**DIFFERENCES)
    root_path=Path(args.output).with_name("factor_probe_root_replay.npz")
    np.savez_compressed(root_path,**root_replays)
    primary={}
    index={(r["feature_group"],r["architecture"],r["probe_seed"]):r for r in report["records"]}
    def endpoint(group,architecture,split):
        rows=[index[(group,architecture,s)]["evaluation"][split] for s in SEEDS]
        return {"factor_accuracy":np.mean([r["factor"]["factor_accuracy"] for r in rows],axis=0).tolist(),
            "joint_correct":float(np.mean([r["factor"]["joint_correct"] for r in rows])),
            "factor_ce":float(np.mean([r["factor"]["mean_factor_cross_entropy"] for r in rows])),
            "rendered_utility":float(np.mean([r["rendered"]["utility"] for r in rows])),
            "selected_epochs":[index[(group,architecture,s)]["selected_epoch"] for s in SEEDS]}
    for split in ("test","ood"):
        block={"raw":{a:endpoint("raw",a,split) for a in ("linear","mlp")},"by_mode_architecture":{}}
        for mode in ("hepta","ordinary"):
            for architecture in ("linear","mlp"):
                rows=[]
                for base_seed in (11,23,37):
                    group=f"{base_seed}_{mode}"; ep=endpoint(group,architecture,split); raw=block["raw"][architecture]
                    rows.append({"base_seed":base_seed,**ep,
                        "paired_joint_correct_minus_raw":ep["joint_correct"]-raw["joint_correct"],
                        "paired_factor_ce_minus_raw":ep["factor_ce"]-raw["factor_ce"],
                        "original_stop":report["original_stop"][split][group]["metrics"]})
                fields=("joint_correct","factor_ce","rendered_utility","paired_joint_correct_minus_raw","paired_factor_ce_minus_raw")
                block["by_mode_architecture"][mode+"_"+architecture]={"three_base_seed_rows":rows,
                    "mean_over_three_base_seeds":{k:float(np.mean([r[k] for r in rows])) for k in fields},
                    "joint_correct_min_over_base_seeds":min(r["joint_correct"] for r in rows),
                    "joint_correct_max_over_base_seeds":max(r["joint_correct"] for r in rows)}
        primary[split]=block
    return {"complete":True,"schema":"factor-probe-independent-audit-v1",
        "analyzer_sha256":sha(__file__),"result_sha256":sha(folder/"result.json"),
        "manifest_sha256":sha(folder/"artifact-manifest.json"),"source_sha256":SOURCE_SHA,"protocol_sha256":PROTOCOL_SHA,
        "manifest_members":len(files),"totals":TOTALS,"dense_ledger":ledger,"primary":primary,
        "numeric_differences":{"path":str(difference_path),**descriptor(difference_path),"arrays":len(DIFFERENCES)},
        "independent_root_replay":{"path":str(root_path),**descriptor(root_path)},
        "limits":[
            "All fresh noisy inputs and targets were regenerated independently; all six frozen encoders' initial z states were recomputed in float64 NumPy.",
            "At the root v=a=e=0, recovery/regeneration gate multipliers vanish. The independent root calculation simplifies these zero terms; actual producer work still charges all gates and both adapter arms.",
            "Root comparison uses a stated engineering tolerance of atol=rtol=2e-5, not a universal floating-point proof. Probe replays condition on the stored actual float32 standardized inputs.",
            "All five candidate readouts and both heldout readouts were recomputed with explicit affine/ReLU arithmetic envelopes; native versus float64 argmax differences are retained.",
            "Checkpoint hashes, optimizer final states, sample-order hashes and update counts were checked. The full gradient/AdamW training trajectory was not independently reexecuted.",
            "Primary rows average three probe seeds within each of three base seeds; raw controls and requests are shared. No 42-independent-model significance claim is made.",
            "Known analytic rendering is privileged synthetic structure. Shared agreement is constructed, and finite probe failure does not prove information-theoretic loss.",
            "No old gate, hyperparameter, split, model, or scientific output was modified by this audit."]}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("result-directory","base-results","residual-results","source","protocol","expected-result-sha","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    if Path(args.output).exists(): raise ValueError("audit output already exists")
    try: result=audit(args)
    except Exception as error:
        result={"complete":False,"failure":type(error).__name__+": "+str(error),"traceback":traceback.format_exc(),"totals":TOTALS}
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+chr(10))
    print(json.dumps({"complete":result["complete"],"failure":result.get("failure"),"totals":result.get("totals"),
        "output":args.output,"bytes":Path(args.output).stat().st_size,"sha256":sha(args.output)}))
    raise SystemExit(0 if result["complete"] else 4)
