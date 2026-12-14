#!/usr/bin/env python3
"""Prospective root-state factor probes; all scientific settings are frozen."""
import argparse
import copy
import hashlib
import importlib.util
import itertools
import json
import os
import time
import traceback
from pathlib import Path
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

BASE_SHA="9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA="ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
BASE_RESULT="4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST="520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
RESIDUAL_RESULT="fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
RESIDUAL_MANIFEST="9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a"
SPLITS={"train":(4096,980101,False),"select":(1024,980202,False),
        "test":(1024,980303,False),"ood":(1024,980404,True)}
INIT_SEEDS=(981011,981023,981037)
EPOCHS=(0,5,10,15,20)
BATCH=256
DIMS=(32,32,36,108)


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):
    tmp=Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+chr(10))
    tmp.replace(path)


def descriptor(path):
    p=Path(path)
    return {"file":p.name,"bytes":p.stat().st_size,"sha256":sha(p)}


def difference(before,after): return {k:after[k]-before[k] for k in before}


def array(value):
    return value.detach().cpu().numpy()


def module(path, expected, name):
    if sha(path) != expected:
        raise ValueError(name + " source SHA mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def frozen(root, result_sha, manifest_sha):
    if sha(root / "result.json") != result_sha or sha(root / "artifact-manifest.json") != manifest_sha:
        raise ValueError("frozen input result/manifest mismatch")
    report = json.loads((root / "result.json").read_text())
    if not report["complete"]:
        raise ValueError("frozen input incomplete")
    members = {r["path"]: r for r in json.loads((root / "artifact-manifest.json").read_text())["files"]}
    if members["result.json"]["sha256"] != result_sha:
        raise ValueError("result binding mismatch")
    return report, members


def checkpoint(root, name, members, device):
    p = root / name
    if sha(p) != members[name]["sha256"] or p.stat().st_size != members[name]["bytes"]:
        raise ValueError("checkpoint binding mismatch")
    return torch.load(p, map_location=device, weights_only=True)


def dictionary(device):
    factors = np.array(list(itertools.product(range(4), repeat=3)))
    a, b, c = factors.T
    amp, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], 1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amp[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amp[:, None, None] * np.exp(-((x - cx[:, None, None]) ** 2 + (y - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amp[:, None, None] * np.exp(-((x - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2 + (y - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    values = [text, audio, image.reshape(64, -1), video.reshape(64, -1)]
    return torch.tensor(tokens, device=device), [torch.tensor(v, dtype=torch.float32, device=device) for v in values]


def decode(predictions, tokens, templates):
    lp = predictions[0].reshape(-1, 4, 8).log_softmax(-1)
    scores = -torch.stack([lp[:, j, tokens[:, j]] for j in range(4)]).mean(0)
    ids = [scores.argmin(1)]
    for m in range(1, 4):
        distance = (predictions[m][:, None] - templates[m][None]).square().mean(-1)
        ids.append(distance.argmin(1))
    return torch.stack(ids, 1).cpu().numpy().astype("uint8")


class Probe(nn.Module):
    def __init__(self,dimension,architecture,seed):
        super().__init__()
        self.dimension,self.architecture=dimension,architecture
        self.layers=nn.ModuleList([nn.Linear(dimension,12)] if architecture=="linear"
                                 else [nn.Linear(dimension,32),nn.Linear(32,12)])
        for index,layer in enumerate(self.layers):
            torch.manual_seed(seed+1000*index)
            layer.reset_parameters()

    def forward(self,x):
        if self.architecture=="linear": return self.layers[0](x)
        return self.layers[1](self.layers[0](x).relu())


def probe_mac(d,architecture):
    return (12*d,24*d,1) if architecture=="linear" else (32*d+384,64*d+1152,2)


def state_arrays(model): return {k:array(v).copy() for k,v in model.state_dict().items()}


def restore(model,values):
    model.load_state_dict({k:torch.as_tensor(v,device=next(model.parameters()).device) for k,v in values.items()})


def normalize(x,mean,std):
    return ((x.astype("float64")-mean)/std).astype("float32")


def labels_from_ids(ids):
    ids=np.asarray(ids,dtype="int64")
    return np.stack([ids//16,(ids//4)%4,ids%4],1)


def classifier_metrics(logits,labels):
    if not bool(torch.isfinite(logits).all().item()): raise ArithmeticError("nonfinite probe logits")
    scores=logits.reshape(-1,3,4)
    loss=F.cross_entropy(scores.reshape(-1,4),labels.reshape(-1),reduction="none").reshape(-1,3)
    chosen=scores.argmax(-1)
    correct=chosen==labels
    return {"logits":array(scores),"factor_cross_entropy":array(loss),
            "predicted_factors":array(chosen).astype("uint8"),
            "predicted_factor_id":array(16*chosen[:,0]+4*chosen[:,1]+chosen[:,2]).astype("uint8"),
            "factor_correct":array(correct),"joint_correct":array(correct.all(1)),
            "mean_factor_cross_entropy_per_request":array(loss.mean(1))}


def classifier_summary(raw):
    return {"requests":len(raw["joint_correct"]),
        "mean_factor_cross_entropy":float(raw["mean_factor_cross_entropy_per_request"].astype("float64").mean()),
        "factor_cross_entropy":raw["factor_cross_entropy"].astype("float64").mean(0).tolist(),
        "factor_accuracy":raw["factor_correct"].mean(0).tolist(),
        "joint_correct":float(raw["joint_correct"].mean())}


def quality_summary(raw):
    return {"utility":float(raw["utility"].astype("float64").mean()),
        "losses":raw["losses"].astype("float64").mean(0).tolist(),
        "modality_factor_accuracy":raw["modality_correct"].mean(0).tolist(),
        "all4correct":float(raw["all4correct"].mean()),
        "all4agree":float(raw["all4agree"].mean())}


def quality_evidence(base,predictions,targets,ids,decoded):
    correct=decoded==ids[:,None]
    return {"utility":array(base.utility(predictions,targets)),
        "losses":array(base.losses(predictions,targets)),"decoded_factor":decoded,
        "modality_correct":correct,"all4correct":correct.all(1),
        "all4agree":(decoded==decoded[:,:1]).all(1)}


def weight_archive(path,checkpoints,optimizer,model):
    arrays={}
    for epoch,weights in checkpoints.items():
        arrays.update({f"epoch_{epoch}__{k}":v for k,v in weights.items()})
    for name,parameter in model.named_parameters():
        for key,value in optimizer.state[parameter].items():
            arrays[f"adam_epoch20__{name}__{key}"]=array(value) if torch.is_tensor(value) else np.asarray(value)
    np.savez_compressed(path,**arrays)



def main(args):
    output=Path(args.output).resolve()
    roots=[Path(args.base_results).resolve(),Path(args.residual_results).resolve()]
    if any(output==r or output.is_relative_to(r) or r.is_relative_to(output) for r in roots):
        raise ValueError("output overlaps frozen input")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be absent or empty")
    output.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter()
    result={"protocol":"frozen-root-factor-probe-v1","complete":False,"source_sha256":sha(__file__),
        "protocol_sha256":sha(args.protocol),"config":vars(args),"splits":SPLITS,
        "probe_initialization_seeds":INIT_SEEDS,"candidate_epochs":EPOCHS,"batch_size":BATCH,
        "epochs":20,"planned_probes":42,"trained_probes":0,"selected_probes":0,
        "completed_heldout_probe_evaluations":0,"test_evaluated":False,"old_sealed_data_opened":False,
        "records":[],"root_checks":[],"data_artifacts":{},"feature_artifacts":{},"original_stop":{},
        "standardized_artifacts":{},"normalization_seconds":{},
        "optimizer":{"name":"AdamW","lr":.003,"weight_decay":1e-4,"betas":[.9,.999],
                     "eps":1e-8,"foreach":False,"gradient_clipping":False},
        "phase":"admission"}
    active_probe=None
    try:
        if not 0<args.max_seconds<=480: raise ValueError("source bound must be <=480 seconds")
        if not torch.cuda.is_available(): raise RuntimeError("CUDA is required")
        device=torch.device("cuda")
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        result.update(torch=torch.__version__,numpy=np.__version__,device="cuda",
            device_name=torch.cuda.get_device_name(device),cpu_threads=torch.get_num_threads(),
            deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
            matmul_tf32=torch.backends.cuda.matmul.allow_tf32,cudnn_tf32=torch.backends.cudnn.allow_tf32)
        base=module(args.base_source,BASE_SHA,"frozen_factor_base")
        residual=module(args.residual_source,RESIDUAL_SHA,"frozen_factor_residual")
        _,base_members=frozen(roots[0],BASE_RESULT,BASE_MANIFEST)
        prior,residual_members=frozen(roots[1],RESIDUAL_RESULT,RESIDUAL_MANIFEST)
        previous={(r["seed"],r["mode"],r["arm"]):r for r in prior["runs"]}
        result["bindings"]={"base_source":BASE_SHA,"residual_source":RESIDUAL_SHA,
            "base_result":BASE_RESULT,"base_manifest":BASE_MANIFEST,
            "residual_result":RESIDUAL_RESULT,"residual_manifest":RESIDUAL_MANIFEST}

        def guard():
            if time.perf_counter()-started>args.max_seconds:
                raise TimeoutError("cooperative 480-second scientific limit reached")

        def measured(fn,meter):
            guard(); before=meter.snap(); base.sync(device); tick=time.perf_counter()
            value=fn()
            base.sync(device); elapsed=time.perf_counter()-tick; guard()
            return value,{"seconds":elapsed,**difference(before,meter.snap())}

        tokens,templates=dictionary(device)
        text_logits=np.log(.9*array(templates[0]).astype("float64")+.1/8).astype("float32")
        emitted=[torch.tensor(text_logits,device=device)]+templates[1:]
        with torch.no_grad():
            if not np.array_equal(decode(emitted,tokens,templates),np.broadcast_to(np.arange(64)[:,None],(64,4))):
                raise AssertionError("shared renderer prototype semantics")
        template_path=output/"semantic_templates.npz"
        np.savez_compressed(template_path,tokens=array(tokens),
            **{f"clean_{m}":array(v) for m,v in enumerate(templates)},
            **{f"emitted_{m}":array(v) for m,v in enumerate(emitted)})
        result["semantic_templates"]=descriptor(template_path)
        groups=[{"name":"raw","dimension":208,"base_seed":None,"mode":None}]
        encoders={}; bound_models=[]; input_checkpoints={}
        for seed in (11,23,37):
            for mode in ("hepta","ordinary"):
                name=f"{seed}_{mode}"
                groups.append({"name":name,"dimension":12,"base_seed":seed,"mode":mode})
                pair=[]
                cp_name=f"checkpoint_{seed}_{mode}.pt"
                cp=checkpoint(roots[0],cp_name,base_members,device)
                if cp["width"]!=12 or cp["mode"]!=mode: raise AssertionError("base encoder identity")
                input_checkpoints[cp_name]=base_members[cp_name]
                for arm in ("latest","initial_only"):
                    generator=base.Generator(12,mode).to(device)
                    generator.load_state_dict(cp["generator"])
                    model=residual.ResidualGenerator(generator,arm).to(device)
                    adapter_name=f"residual_{seed}_{mode}_{arm}.pt"
                    adapter=checkpoint(roots[1],adapter_name,residual_members,device)
                    row=previous[(seed,mode,arm)]
                    if (adapter["seed"],adapter["mode"],adapter["arm"],adapter["selected_step"])!=(seed,mode,arm,row["selected_step"]):
                        raise AssertionError("adapter identity")
                    model.drive.load_state_dict(adapter["drive"]); model.delta.load_state_dict(adapter["delta"])
                    residual.freeze(model)
                    identity=residual.state_hash(model)
                    if identity!=row["frozen_generator_sha256"]: raise AssertionError("frozen model hash")
                    pair.append(model); bound_models.append((name,arm,model,identity))
                    input_checkpoints[adapter_name]=residual_members[adapter_name]
                encoders[name]=pair
        root_meter=base.Meter(*[m for _,_,m,_ in bound_models])
        result["feature_groups"]=groups; result["input_checkpoints"]=input_checkpoints
        data_cache={}; feature_cache={}; baseline_cache={}; normalization={}; standardized={}
        result["frozen_models"]=[{"group":name,"arm":arm,"sha256":h} for name,arm,_,h in bound_models]

        @torch.no_grad()
        def load_split(split):
            guard()
            xs,ys=base.dataset(*SPLITS[split],device)
            factor_tokens=ys[0].reshape(-1,4,8).argmax(-1)[:,:3]
            ids=array(16*factor_tokens[:,0]+4*factor_tokens[:,1]+factor_tokens[:,2]).astype("uint8")
            if not all(torch.equal(y,templates[m][torch.as_tensor(ids.astype("int64"),device=device)]) for m,y in enumerate(ys)):
                raise AssertionError("data factor/template identity")
            data={"target_factor":ids,"factor_labels":labels_from_ids(ids)}
            data.update({f"input_{m}":array(v) for m,v in enumerate(xs)})
            data.update({f"target_{m}":array(v) for m,v in enumerate(ys)})
            path=output/f"data_{split}.npz"; np.savez_compressed(path,**data)
            result["data_artifacts"][split]=descriptor(path)
            data_cache[split]=(xs,ys,ids,torch.tensor(data["factor_labels"],device=device))
            feature_cache[split]={"raw":np.concatenate([data[f"input_{m}"] for m in range(4)],axis=1)}
            baseline_cache[split]={}; feature_arrays={}; result["original_stop"][split]={}
            for group in groups[1:]:
                name=group["name"]; pair=encoders[name]
                states,timing=measured(lambda:[m.initial(xs) for m in pair],root_meter)
                n=len(ids)
                if {k:timing[k] for k in ("forward_dense_macs","training_dense_macs","linear_calls")}!={"forward_dense_macs":2*n*10368,"training_dense_macs":0,"linear_calls":36}:
                    raise AssertionError("both-arm root hook accounting")
                first,second=states
                for arm,state in zip(("latest","initial_only"),states):
                    if any(not torch.equal(z,state[0][0]) for z in state[0]):
                        raise AssertionError("four root modality states differ")
                    if any(not torch.equal(z,anchor) for z,anchor in zip(state[0],state[4])) or torch.count_nonzero(state[3]).item()!=0:
                        raise AssertionError("root anchor/count contract")
                if not torch.equal(first[0][0],second[0][0]) or any(not torch.equal(x,y) for x,y in zip(first[2],second[2])):
                    np.savez_compressed(output/f"root_mismatch_{name}_{split}.npz",
                        latest_z=array(first[0][0]),initial_only_z=array(second[0][0]))
                    raise AssertionError("two adapter roots/outputs differ")
                for a_state,b_state in zip(first[1],second[1]):
                    if any(not torch.equal(x,y) for x,y in zip(a_state,b_state)):
                        raise AssertionError("two adapter core states differ")
                z=array(first[0][0]).copy()
                feature_cache[split][name]=z
                feature_arrays[name+"__z"]=z
                feature_arrays[name+"__verification_other_arm_z"]=array(second[0][0])
                result["root_checks"].append({"group":name,"split":split,"requests":n,"both_arms_equal":True,
                    "all_four_modality_roots_equal":True,"root_z_sha256":hashlib.sha256(z.tobytes()).hexdigest(),
                    "execution":timing})
                if split!="train":
                    tick=time.perf_counter()
                    decoded=decode(first[2],tokens,templates)
                    raw=quality_evidence(base,first[2],ys,ids,decoded)
                    baseline_cache[split][name]=raw
                    feature_arrays.update({name+"__original__"+k:v for k,v in raw.items()})
                    feature_arrays.update({name+f"__original__output_{m}":array(v) for m,v in enumerate(first[2])})
                    base.sync(device)
                    result["original_stop"][split][name]={"metrics":quality_summary(raw),
                        "semantic_seconds":time.perf_counter()-tick,"dense_macs_per_request":10368}
                del states,first,second
            path=output/f"root_features_{split}.npz"
            np.savez_compressed(path,**feature_arrays); result["feature_artifacts"][split]=descriptor(path)
            save(output/"result.json",result)
            return data_cache[split]

        result["phase"]="train_and_select_input_extraction"
        load_split("train"); load_split("select")
        norm_arrays={}
        normalization_tick=time.perf_counter()
        for group in groups:
            name=group["name"]; raw=feature_cache["train"][name].astype("float64")
            mean=raw.mean(0); variance=np.square(raw-mean).mean(0); std=np.maximum(np.sqrt(variance),1e-5)
            normalization[name]=(mean,std)
            norm_arrays.update({name+"__mean":mean,name+"__variance":variance,name+"__std":std})
        result["normalization_seconds"]["training_moments"]=time.perf_counter()-normalization_tick
        for split in ("train","select"):
            normalization_tick=time.perf_counter()
            normalized={name:normalize(x,*normalization[name]) for name,x in feature_cache[split].items()}
            standardized[split]={name:torch.tensor(x,device=device) for name,x in normalized.items()}
            path=output/f"standardized_{split}.npz"; np.savez_compressed(path,**normalized)
            result["standardized_artifacts"][split]=descriptor(path)
            base.sync(device)
            result["normalization_seconds"][split]=time.perf_counter()-normalization_tick
        path=output/"normalization.npz"; np.savez_compressed(path,**norm_arrays)
        result["normalization"]=descriptor(path)
        result["normalization_scope"]="Training-only float64 moments; explicit subtract/divide and float32 inputs."
        fitted=[]; evidence_cache={}; counters={"optimizer_steps":0,"parameter_update_entries":0}

        result["phase"]="all_probe_training"
        result["shuffle_order_hashes"]={str(seed):[hashlib.sha256(
            np.random.default_rng(seed+100000+epoch).permutation(4096).astype("int64").tobytes()).hexdigest()
            for epoch in range(1,21)] for seed in INIT_SEEDS}
        for group in groups:
            for architecture in ("linear","mlp"):
                for probe_seed in INIT_SEEDS:
                    guard()
                    name=f"{group['name']}_{architecture}_{probe_seed}"
                    model=Probe(group["dimension"],architecture,probe_seed).to(device)
                    model.train()
                    meter=base.Meter(model)
                    optimizer=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=1e-4,
                        betas=(.9,.999),eps=1e-8,foreach=False)
                    states={0:state_arrays(model)}
                    mac,training_mac,calls=probe_mac(group["dimension"],architecture)
                    parameters=sum(v.numel() for v in model.parameters())
                    expected_parameters=(group["dimension"]*12+12 if architecture=="linear"
                                         else group["dimension"]*32+32+384+12)
                    if parameters!=expected_parameters: raise AssertionError("probe parameter count")
                    record={"name":name,"feature_group":group["name"],"base_seed":group["base_seed"],
                        "mode":group["mode"],"architecture":architecture,"probe_seed":probe_seed,
                        "shuffle_seed_base":probe_seed+100000,"dimension":group["dimension"],
                        "parameters":parameters,"forward_macs_per_request":mac,
                        "training_macs_per_request_including_forward":training_mac,
                        "epochs":[],"candidate_weight_hashes":{"0":residual.state_hash(model)},
                        "evaluation":{}}
                    result["records"].append(record)
                    active_probe={"name":name,"model":model,"meter":meter,"record":record}
                    x=standardized["train"][group["name"]]
                    labels=data_cache["train"][3]
                    if x.requires_grad: raise AssertionError("frozen probe input must be detached")

                    def train_all_epochs():
                        with torch.enable_grad():
                            for epoch in range(1,21):
                                order=np.random.default_rng(probe_seed+100000+epoch).permutation(4096).astype("int64")
                                order_hash=hashlib.sha256(order.tobytes()).hexdigest()
                                if order_hash!=result["shuffle_order_hashes"][str(probe_seed)][epoch-1]:
                                    raise AssertionError("shared shuffle map")
                                losses=[]; epoch_tick=time.perf_counter()
                                for begin in range(0,4096,BATCH):
                                    guard()
                                    ids=torch.tensor(order[begin:begin+BATCH],device=device)
                                    optimizer.zero_grad(set_to_none=True)
                                    logits=model(x[ids])
                                    loss=F.cross_entropy(logits.reshape(-1,4),labels[ids].reshape(-1))
                                    loss.backward()
                                    if any(v.grad is None for v in model.parameters()):
                                        raise AssertionError("missing trained gradient")
                                    if not all(bool(torch.isfinite(v.grad).all().item()) for v in model.parameters()):
                                        raise ArithmeticError("nonfinite trained gradient")
                                    value=float(loss.detach().item())
                                    if not np.isfinite(value): raise ArithmeticError("nonfinite train CE")
                                    optimizer.step()
                                    counters["optimizer_steps"]+=1
                                    counters["parameter_update_entries"]+=parameters
                                    losses.append(value)
                                base.sync(device)
                                record["epochs"].append({"epoch":epoch,"mean_online_batch_factor_ce":float(np.mean(losses)),
                                    "batch_losses":losses,"permutation_sha256":order_hash,
                                    "seconds":time.perf_counter()-epoch_tick})
                                if epoch in EPOCHS:
                                    states[epoch]=state_arrays(model)
                                    record["candidate_weight_hashes"][str(epoch)]=residual.state_hash(model)
                        return None

                    _,training=measured(train_all_epochs,meter)
                    expected={"forward_dense_macs":81920*mac,"training_dense_macs":81920*training_mac,"linear_calls":320*calls}
                    if {k:training[k] for k in expected}!=expected: raise AssertionError("complete probe training ledger")
                    record["training"]=training
                    record["training"]["backward_dense_macs"]=training["training_dense_macs"]-training["forward_dense_macs"]
                    path=output/f"weights_{name}.npz"
                    weight_archive(path,states,optimizer,model)
                    record["weights"]=descriptor(path)
                    record["optimizer_state_checkpoint_epoch"]=20
                    fitted.append({"group":group,"model":model,"meter":meter,"states":states,"record":record})
                    evidence_cache[name]={}
                    result["trained_probes"]+=1
                    active_probe=None
                    save(output/"result.json",result)
                    del optimizer
        if result["trained_probes"]!=42 or counters!={"optimizer_steps":13440,"parameter_update_entries":14784000}:
            raise AssertionError("all-probe training coverage")
        result["optimizer_counters"]=counters
        result["training_complete_before_selection"]=True
        result["phase"]="all_probe_selection"
        save(output/"result.json",result)

        @torch.no_grad()
        def evaluate_logits(item,split):
            model,meter,record=item["model"],item["meter"],item["record"]
            model.eval()
            x=standardized[split][record["feature_group"]]
            logits,phase=measured(lambda:model(x),meter)
            mac,_,calls=probe_mac(record["dimension"],record["architecture"])
            if {k:phase[k] for k in ("forward_dense_macs","training_dense_macs","linear_calls")}!={"forward_dense_macs":len(x)*mac,"training_dense_macs":0,"linear_calls":calls}:
                raise AssertionError("probe evaluation ledger")
            tick=time.perf_counter()
            raw=classifier_metrics(logits,data_cache[split][3])
            base.sync(device)
            return raw,phase,time.perf_counter()-tick

        @torch.no_grad()
        def selected_quality(item,split,raw):
            base.sync(device); semantic_tick=time.perf_counter()
            record=item["record"]; saved=evidence_cache[record["name"]]
            _,ys,true,_=data_cache[split]
            choice=raw["predicted_factor_id"]
            selected=torch.as_tensor(choice.astype("int64"),device=device)
            predictions=[v[selected] for v in emitted]
            decoded=np.broadcast_to(choice[:,None],(len(choice),4)).copy()
            quality=quality_evidence(base,predictions,ys,true,decoded)
            saved.update({split+"__"+k:v for k,v in raw.items()})
            saved.update({split+"__rendered__"+k:v for k,v in quality.items()})
            report={"factor":classifier_summary(raw),"rendered":quality_summary(quality),"paired_original_stop":{}}
            baseline_groups=groups[1:] if record["feature_group"]=="raw" else [item["group"]]
            for group in baseline_groups:
                name=group["name"]; original=baseline_cache[split][name]
                delta_u=quality["utility"].astype("float64")-original["utility"].astype("float64")
                delta_c=quality["all4correct"].astype("int8")-original["all4correct"].astype("int8")
                delta_a=quality["all4agree"].astype("int8")-original["all4agree"].astype("int8")
                prefix=split+"__minus_original_"+name+"__"
                saved.update({prefix+"utility_difference":delta_u,prefix+"all4correct_difference":delta_c,
                              prefix+"all4agree_difference":delta_a})
                report["paired_original_stop"][name]={"mean_utility_difference":float(delta_u.mean()),
                    "all4correct_difference":float(delta_c.mean()),"all4agree_difference":float(delta_a.mean())}
            base.sync(device)
            report["rendered_and_paired_metric_seconds"]=time.perf_counter()-semantic_tick
            return report

        for item in fitted:
            guard()
            record=item["record"]; model=item["model"]; scores=[]; candidates=[]; phases=[]
            for epoch in EPOCHS:
                restore(model,item["states"][epoch])
                if residual.state_hash(model)!=record["candidate_weight_hashes"][str(epoch)]:
                    raise AssertionError("candidate checkpoint restored incorrectly")
                raw,phase,semantic_seconds=evaluate_logits(item,"select")
                candidates.append(raw); phases.append({**phase,"semantic_seconds":semantic_seconds})
                scores.append(float(raw["mean_factor_cross_entropy_per_request"].astype("float64").mean()))
                evidence_cache[record["name"]].update({f"select_epoch_{epoch}__"+k:v for k,v in raw.items()})
            selected_index=int(np.argmin(scores)); selected_epoch=EPOCHS[selected_index]
            record["selected_epoch"]=selected_epoch
            record["selection_scores"]=scores; record["selection_executions"]=phases
            restore(model,item["states"][selected_epoch])
            record["selected_weight_sha256"]=residual.state_hash(model)
            evidence_cache[record["name"]]["selection_scores"]=np.asarray(scores,dtype="float64")
            evidence_cache[record["name"]]["selected_epoch"]=np.asarray(selected_epoch,dtype="int64")
            record["evaluation"]["select"]=selected_quality(item,"select",candidates[selected_index])
            result["selected_probes"]+=1
            path=output/f"evidence_{record['name']}.npz"
            np.savez_compressed(path,**evidence_cache[record["name"]])
            record["evidence"]=descriptor(path)
            save(output/"result.json",result)
        if result["selected_probes"]!=42: raise AssertionError("all-probe selection coverage")
        selection={"records":[{k:r[k] for k in ("name","candidate_weight_hashes","selection_scores","selected_epoch","selected_weight_sha256")}
                              for r in result["records"]],
                   "heldout_not_generated":not any(k in data_cache for k in ("test","ood"))}
        if not selection["heldout_not_generated"]: raise AssertionError("heldout generated before selection freeze")
        path=output/"selection_frozen.json"; save(path,selection); result["selection_freeze"]=descriptor(path)
        result["selection_frozen_before_heldout_generation"]=True
        result["phase"]="heldout"
        save(output/"result.json",result)

        for split in ("test","ood"):
            guard()
            load_split(split)
            normalization_tick=time.perf_counter()
            normalized={name:normalize(x,*normalization[name]) for name,x in feature_cache[split].items()}
            standardized[split]={name:torch.tensor(x,device=device) for name,x in normalized.items()}
            path=output/f"standardized_{split}.npz"; np.savez_compressed(path,**normalized)
            result["standardized_artifacts"][split]=descriptor(path)
            base.sync(device)
            result["normalization_seconds"][split]=time.perf_counter()-normalization_tick
            for item in fitted:
                record=item["record"]
                if residual.state_hash(item["model"])!=record["selected_weight_sha256"]:
                    raise AssertionError("selected probe changed before heldout")
                raw,execution,semantic_seconds=evaluate_logits(item,split)
                report=selected_quality(item,split,raw)
                report.update(execution=execution,classifier_metric_seconds=semantic_seconds)
                record["evaluation"][split]=report
                result["completed_heldout_probe_evaluations"]+=1
                path=output/f"evidence_{record['name']}.npz"
                np.savez_compressed(path,**evidence_cache[record["name"]])
                record["evidence"]=descriptor(path)
                save(output/"result.json",result)
                guard()
        if result["completed_heldout_probe_evaluations"]!=84:
            raise AssertionError("both heldout splits require every probe")
        result["test_evaluated"]=True
        result["phase"]="paired_summaries_and_ledger"
        paired_arrays={}; paired_summaries={}
        index={(r["feature_group"],r["architecture"],r["probe_seed"]):r for r in result["records"]}

        def ensemble_arrays(group,architecture,split):
            values=[evidence_cache[index[(group,architecture,s)]["name"]] for s in INIT_SEEDS]
            return {key:np.stack([v[split+"__"+suffix].astype("float64") for v in values]).mean(0)
                    for key,suffix in (("joint_correct","joint_correct"),("factor_ce","mean_factor_cross_entropy_per_request"),
                                       ("rendered_utility","rendered__utility"))}

        for split in ("test","ood"):
            cases=[]
            for group in groups[1:]:
                for architecture in ("linear","mlp"):
                    cases.append((f"{group['name']}_{architecture}_minus_raw",
                        ensemble_arrays(group["name"],architecture,split),ensemble_arrays("raw",architecture,split),
                        {"base_seed":group["base_seed"],"mode":group["mode"],"architecture":architecture}))
            for group in groups:
                cases.append((f"{group['name']}_mlp_minus_linear",
                    ensemble_arrays(group["name"],"mlp",split),ensemble_arrays(group["name"],"linear",split),
                    {"base_seed":group["base_seed"],"mode":group["mode"]}))
            for name,left,right,metadata in cases:
                prefix=split+"__"+name
                deltas={k:left[k]-right[k] for k in left}
                paired_arrays.update({prefix+"__"+k+"_difference":v for k,v in deltas.items()})
                paired_summaries[prefix]={**metadata,"requests":1024,"probe_seed_average_count":3,
                    "left":{k:float(v.mean()) for k,v in left.items()},
                    "right":{k:float(v.mean()) for k,v in right.items()},
                    "difference":{k:float(v.mean()) for k,v in deltas.items()}}
        path=output/"paired_probe_comparisons.npz"
        np.savez_compressed(path,**paired_arrays); result["paired_probe_comparisons"]=descriptor(path)
        result["paired_summary"]=paired_summaries
        result["statistical_scope"]="Shared requests; probe seeds averaged within each base seed/mode. Three base training seeds, not 42 independent encoders. Descriptive paired summaries, no gate or significance claim."
        for name,arm,model,before_hash in bound_models:
            if residual.state_hash(model)!=before_hash or any(v.requires_grad or v.grad is not None for v in model.parameters()):
                raise AssertionError("original encoder/refiner changed or accumulated gradients")
        result["frozen_encoder_hashes_unchanged"]=True
        forward=root_meter.snap()["forward_dense_macs"]
        total_training=0; training_forward=0; calls=root_meter.snap()["linear_calls"]
        for item in fitted:
            record=item["record"]; observed=item["meter"].snap()
            mac,training_mac,layers=probe_mac(record["dimension"],record["architecture"])
            expected={"forward_dense_macs":(81920+7*1024)*mac,
                "training_dense_macs":81920*training_mac,"linear_calls":(320+7)*layers}
            if observed!=expected: raise AssertionError("complete probe forward/backward accounting")
            record["meter_final"]=observed
            if residual.state_hash(item["model"])!=record["selected_weight_sha256"]:
                raise AssertionError("selected probe changed during assessment")
            forward+=observed["forward_dense_macs"]; total_training+=observed["training_dense_macs"]
            training_forward+=record["training"]["forward_dense_macs"]; calls+=observed["linear_calls"]
        if root_meter.snap()!={"forward_dense_macs":891813888,"training_dense_macs":0,"linear_calls":864}:
            raise AssertionError("global both-arm root extraction accounting")
        backward=total_training-training_forward
        result["dense_ledger"]={"root_extraction_and_arm_verification":root_meter.snap(),
            "probe_training_forward":training_forward,"probe_training_including_forward":total_training,
            "probe_backward":backward,"all_forward":forward,"all_forward_plus_backward":forward+backward,
            "all_forward_linear_calls":calls}
        if (training_forward,total_training,backward,forward,forward+backward,calls)!=(3688366080,8037335040,4348968960,4902912000,9251880960,21465):
            raise AssertionError("whole-experiment dense ledger")
        result["pointwise_work_scope"]={
            "standardized_coordinate_values":7168*(208+6*12),
            "normalization_subtractions":7168*(208+6*12),
            "normalization_divisions":7168*(208+6*12),
            "training_moment_coordinate_values":4096*(208+6*12),
            "classifier_logit_entries_training":42*81920*12,
            "classifier_logit_entries_selection_and_heldout":42*7*1024*12,
            "renderer_output_coordinates":42*3*1024*sum(DIMS),
            "original_stop_template_continuous_coordinate_entries":(6*3*1024+64)*64*sum(DIMS[1:]),
            "original_stop_template_text_token_entries":(6*3*1024+64)*64*4,
            "optimizer_parameter_update_entries":14784000,
            "scope":"Array/parameter work units, not total hardware instructions. ReLU, CE, AdamW arithmetic, biases, copies, hashing, renderer and reductions are nonzero work outside dense MAC; phase and total wall time are measured."}
        result["scope"]={"probe":"Finite supervised readout families on fixed root states, not full NDU training or global information-loss proof.",
            "renderer":"Known analytic synthetic dictionary; shared-factor agreement is constructed.",
            "ood":"No heldout support prior, masked60 classifier, analytic posterior, or OOD target enters training/selection.",
            "baseline":"Original STOP outputs and all probes evaluated on the same new request arrays.",
            "arithmetic":"Float32 CUDA probes and metrics; float64 CPU training-only normalization moments; no AMP."}
        result["complete"]=True
        result["phase"]="complete"
        result["outcome"]="all42_probes_all_predeclared_splits_completed_without_test_selection"
    except Exception as error:
        if "root_meter" in locals(): result["partial_root_meter"]=root_meter.snap()
        if "fitted" in locals(): result["partial_completed_probe_meters"]={v["record"]["name"]:v["meter"].snap() for v in fitted}
        if "counters" in locals(): result["partial_optimizer_counters"]=counters.copy()
        result["failure"]=type(error).__name__+": "+str(error)
        result["failure_traceback"]=traceback.format_exc()
        if active_probe is not None:
            path=output/f"partial_{active_probe['name']}.npz"
            np.savez_compressed(path,**state_arrays(active_probe["model"]))
            result["partial_active_probe"]={"name":active_probe["name"],"weights":descriptor(path),
                "meter":active_probe["meter"].snap(),"completed_epochs":len(active_probe["record"]["epochs"])}
    result["elapsed_seconds"]=time.perf_counter()-started
    save(output/"result.json",result)
    files=[{"path":q.name,"bytes":q.stat().st_size,"sha256":sha(q)}
        for q in sorted(output.iterdir()) if q.is_file() and q.name!="artifact-manifest.json"]
    if result["complete"] and len(files)!=101:
        result["complete"]=False; result["failure"]="Unexpected completed artifact count: "+str(len(files))
        save(output/"result.json",result)
        files=[{"path":q.name,"bytes":q.stat().st_size,"sha256":sha(q)}
            for q in sorted(output.iterdir()) if q.is_file() and q.name!="artifact-manifest.json"]
    save(output/"artifact-manifest.json",{"schema":"hepta-artifact-manifest-v1","request_id":args.request_id,"files":files})
    print(json.dumps({k:result.get(k) for k in ("complete","trained_probes","selected_probes",
        "completed_heldout_probe_evaluations","test_evaluated","elapsed_seconds","failure")}))
    return 0 if result["complete"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base-source","residual-source","base-results","residual-results","protocol","output","request-id"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--max-seconds",type=float,default=480)
    raise SystemExit(main(parser.parse_args()))
