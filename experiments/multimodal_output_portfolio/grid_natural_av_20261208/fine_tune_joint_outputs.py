"""Matched updates of all original media heads on a frozen physical Hepta transition law."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import torch
import torch.nn.functional as F

from native_grid_model import delta, integrated, load_model, native_features, owned, packet, probs, require, sha, write


def raw_heads(model, modes, features):
    raw = {}
    for i,m in enumerate(modes):
        z = model.emissions[m](features[:,i])
        if m == "text":
            raw[m] = z.split((63,17),dim=-1)
        else:
            shape = {"image":(3,16,16), "audio":(1024,), "video":(4,3,16,16)}[m]
            raw[m] = z.reshape(-1,*shape)
    return raw


def supervised(raw, target):
    value = 0.
    for name in ("image","audio","video"):
        a = target[name].astype(np.float64)
        y = np.arctanh(np.clip(a/32767.,-.995,.995)) if name == "audio" else np.log((a+.5)/(255.5-a))
        y = torch.from_numpy(y)[None].expand_as(raw[name])
        value = value + (raw[name]-y).square().mean()
    for i,h in enumerate(raw["text"]):
        goal = torch.full((len(h),),int(target["text"][i]),dtype=torch.long)
        value = value + F.cross_entropy(h,goal)
    return value


def main(a):
    started=time.monotonic()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    spec=json.loads(a.protocol.read_bytes())
    require(sha(Path(__file__))==spec["source_sha256"],"fine-tuning source seal")
    baseproto=json.loads(a.parent_protocol.read_bytes())
    require(sha(a.parent_protocol)==spec["parent_protocol_sha256"],"natural study protocol")
    parent=json.loads((a.parent/"RESULT.json").read_bytes())
    data=json.loads((a.data/"PACKETS.json").read_bytes())
    require(parent["protocol_sha256"]==sha(a.parent_protocol) and parent["data_sha256"]==sha(a.data/"PACKETS.json"),
            "completed natural parent and source population")
    files={r["file"]:r for r in json.loads((a.parent/"FILES.json").read_bytes())}
    for name in ("TRAINED_EMISSIONS.pt","CONTENT_FEATURES.pt","SELECTION.json"):
        require(sha(a.parent/name)==files[name]["sha256"],"original parent boundary")
    model,q,k,codec,modes=load_model(a.prior)
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import kernel_control_variate_v4 as cv
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_score_torch_v4 import text_rb_terms
    best=parent["selected_fixed"]
    idx=baseproto["second_actions"].index(best)
    selected=json.loads((a.parent/"SELECTION.json").read_bytes())
    require(selected["selected_fixed"]==best,"fixed schedule selected without evaluation")
    a.out.mkdir(exist_ok=False)
    origin=torch.load(a.parent/"TRAINED_EMISSIONS.pt",map_location="cpu",weights_only=True)
    feat=torch.load(a.parent/"CONTENT_FEATURES.pt",map_location="cpu",weights_only=True)[:,:,idx]
    require(feat.shape==(96,2,4,64),"original physical frozen features")
    rows={}
    for split in ("fit","evaluation"):
        rows[split]=[]
        for rec in data["cases"]:
            if rec["split"]==split:
                pub,target,_=packet(a.data/"PACKETS"/rec["packet"],rec,codec)
                rows[split].append({"id":q.tensor_digest(pub),"public":pub,"target":target,"speaker":rec["speaker"]})
    signatures={}
    def set_heads(weights):
        for m in modes:
            model.emissions[m].load_state_dict(weights[m],strict=True)
    def detach_heads():
        return {m:{n:v.detach().clone() for n,v in model.emissions[m].state_dict().items()} for m in modes}
    def frozen():
        return q.tensor_digest({"rest":{n:v for n,v in model.state_dict().items() if not n.startswith("emissions.")},
                                "buffers":dict(model.named_buffers())})
    fixed=frozen()
    require(len(rows["fit"])==96 and len(rows["evaluation"])==64,"complete cohorts")
    # Every upstream state and action probability is independent of the eight trained tensors.
    model.emissions.requires_grad_(True)
    params=list(model.emissions.parameters())
    expected_num=sum(p.numel() for p in params)
    require(len(params)==8,"four native affine heads only")
    counts={"updates":0,"fit_particle_draws":0,"evaluation_native_core_steps":0,"evaluation_media_files":0}
    snapshots={"initial":origin}
    for criterion in ("supervised","proper"):
        set_heads(origin)
        opt=torch.optim.Adam(params,lr=.001)
        records=[]
        for step in range(24):
            opt.zero_grad(set_to_none=True)
            # Each consecutive twelve updates uses all 96 utterances exactly once.
            indices=[(37*((step*8+j)%96))%96 for j in range(8)]
            batch=[]
            for i in indices:
                row=rows["fit"][i]
                raw=raw_heads(model,modes,feat[i])
                value=supervised(raw,row["target"]) if criterion=="supervised" else None
                item={"id":row["id"]}
                if criterion=="proper":
                    particles=[]
                    for rep in range(2):
                        raw_one={m:raw[m][rep:rep+1] for m in ("image","audio","video")}
                        raw_one["text"]=tuple(h[rep:rep+1] for h in raw["text"])
                        particles.append(cv.registered_emission_particle(raw_one,owned(row["id"],"joint-refine-train-"+str(step),rep)))
                    counts["fit_particle_draws"]+=2
                    pars=[p["text_probabilities"] for p in particles]
                    canonical=text_rb_terms([p["observation"] for p in particles],pars,row["target"])
                    zero=cv.continuous_proxy_terms([p["fixed_continuous_media"] for p in particles],pars,row["target"])
                    path=cv.continuous_proxy_terms([p["pathwise_continuous_media"] for p in particles],pars,row["target"])
                    coef=(canonical["score_coefficients"]-zero["score_coefficients"]).detach()
                    raw_score=torch.stack([p["media_gaussian_log_probability"] for p in particles])
                    surrogate=canonical["objective"]-zero["objective"]+path["objective"]+(coef*raw_score).sum()
                    # Match the true forward value, retain the exact-law first-order surrogate gradient.
                    value=(5-(canonical["objective"].detach()+surrogate-surrogate.detach()))/6
                    item.update(true_q=float(((5-canonical["objective"])/6).detach()),
                                residuals=coef.tolist(),raw_latent_sha256=[q.tensor_digest(p["raw_latents"]) for p in particles])
                item["optimized_value"]=float(value.detach())
                batch.append(item)
                (value/8).backward()
            norm=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
            opt.step()
            counts["updates"]+=1
            records.append({"step":step+1,"gradient_norm":float(norm),"cases":batch})
        snapshots[criterion]=detach_heads()
        torch.save(snapshots[criterion],a.out/(criterion+"_HEADS.pt"))
        signatures[criterion]=q.tensor_digest(snapshots[criterion])
        write(a.out/(criterion+"_UPDATES.json"),records)
    require(frozen()==fixed,"frozen native path changed")
    summaries={}
    with torch.no_grad():
        for arm,weights in snapshots.items():
            set_heads(weights)
            per=[]
            for row in rows["evaluation"]:
                laws=[]
                target_kernels=[]
                text=[]
                # New two-sibling proper estimate plus a separate materialized deployment.
                for rep in range(3):
                    state=model.encode(row["public"])
                    for depth,act in enumerate(("shared",best)):
                        state,_=model.advance(state,act,row["public"],core_generator=owned(row["id"],"refine-eval-core-"+str(depth),rep))
                        counts["evaluation_native_core_steps"]+=1
                    raw=model.outputs(state)
                    emit=cv.registered_emission_particle(raw,owned(row["id"],"refine-eval-emission",rep))
                    obs,_=codec.write_observation(emit["observation"],a.out/"media"/arm/row["id"]/str(rep))
                    require(q.array_identity(obs)==q.array_identity(emit["observation"]),"canonical delivery")
                    counts["evaluation_media_files"]+=4
                    law=(obs,probs(emit))
                    if rep<2:
                        laws.append(law)
                        target_kernels.append(integrated(k,law,delta(row["target"])))
                    else:
                        delivered=k.kernel(obs,row["target"])
                        text=[int(u) for u in obs["text"]]
                collision=integrated(k,*laws)
                reciprocal=(5-sum(target_kernels)+collision)/6
                per.append({"id":row["id"],"speaker":row["speaker"],"q":reciprocal,"target_kernels":target_kernels,
                            "collision_kernel":collision,"third_delivery_kernel":delivered,"third_text":text,
                            "correct_text":text==row["target"]["text"].tolist()})
            mean_q=float(np.mean([v["q"] for v in per]))
            summaries[arm]={"mean_q":mean_q,"H_plugin":1/mean_q,"third_mean_kernel":float(np.mean([v["third_delivery_kernel"] for v in per])),
                            "third_correct_text":sum(v["correct_text"] for v in per),
                            "q_by_speaker":{s:float(np.mean([v["q"] for v in per if v["speaker"]==s])) for s in ("s3","s4")}}
            write(a.out/(arm+"_EVALUATION.json"),per)
    require(counts=={"updates":48,"fit_particle_draws":384,"evaluation_native_core_steps":1152,"evaluation_media_files":2304},"counts")
    write(a.out/"RESULT.json",{"protocol_sha256":sha(a.protocol),"parent_result_sha256":sha(a.parent/"RESULT.json"),
          "counts":counts,"native_trainables":expected_num,"fixed_action":best,"final_heads":signatures,"frozen_state_sha256":fixed,
          "outcomes":summaries,"wall_seconds":time.monotonic()-started})
    files=sorted(v for v in a.out.rglob("*") if v.is_file())
    write(a.out/"FILES.json",[{"file":str(v.relative_to(a.out)),"bytes":v.stat().st_size,"sha256":sha(v)} for v in files])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("data","out","parent","prior","protocol","parent-protocol"):p.add_argument("--"+name,type=Path,required=True)
    main(p.parse_args())
