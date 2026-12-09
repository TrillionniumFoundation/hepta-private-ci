"""Exact code-choice and emission integration for two frozen physical core draws."""
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

from native_code_bank import coded_initial, codebook, load_native, owned, public, transition
from speech_features import check, read, sha, write


ARMS=("original_frozen_encoder","frozen_template_encoder","learned_initial_encoder")


def clone(state):
    return {k:v.detach().clone() for k,v in state.items()}


def weights(logits):
    v=logits.log_softmax(-1).exp()
    return v/v.sum(-1,keepdim=True)


def compute(arm, state, features, acoustic, template, y):
    bank=features[:,0:1] if arm==ARMS[0] else features[:,1:]
    if arm==ARMS[0]:
        pi=acoustic.new_ones((len(acoustic),1))
    else:
        pi=weights(template+acoustic@state["gate_w"]+state["gate_b"])
    logits=F.linear(bank,state["head_w"],state["head_b"])
    a,b=(weights(h) for h in logits.split((63,17),-1))
    t=a.gather(-1,y[:,None,None,None].expand(-1,bank.shape[1],2,1)).squeeze(-1)*b[:,:,:,0]
    hit=torch.einsum("nk,nkr->nr",pi,t)
    overlap=(a[:,:,0]@a[:,:,1].transpose(1,2))*(b[:,:,0]@b[:,:,1].transpose(1,2))
    collision=torch.einsum("nk,nkl,nl->n",pi,overlap,pi)
    q=(5-hit.sum(-1)+collision)/6
    check(bool((hit>0).all() and torch.isfinite(q).all()),"Positive probability and finite paired q")
    return {"pi":pi,"head_a":a,"head_b":b,"target_by_code":t,"collision_by_codes":overlap,
            "hit":hit,"q":q,"ce":-hit.log().mean()}


def verify_gate_analytic(d,loss,state,acoustic,proper):
    with torch.no_grad():
        pi,t,ov=d["pi"],d["target_by_code"],d["collision_by_codes"]
        if proper:
            g=(-t.sum(-1)+torch.einsum("nl,nkl->nk",pi,ov+ov.transpose(1,2)))/6
        else:
            g=-(t/d["hit"][:,None,:]).mean(-1)
        local=pi*(g-(g*pi).sum(-1,keepdim=True))
        expected_w=acoustic.T@local/len(pi)
        expected_b=local.mean(0)
    analytic=torch.autograd.grad(loss,(state["gate_w"],state["gate_b"]),retain_graph=True)
    error=max(float((analytic[0]-expected_w).abs().max()),float((analytic[1]-expected_b).abs().max()))
    check(error<2e-13,"Softmax code-choice analytic score differs")
    return error


def optimize(arm, initial, f, x, z, y, folder):
    state={k:torch.nn.Parameter(v.clone(),requires_grad=(k.startswith("head") or arm==ARMS[2])) for k,v in initial.items()}
    log=[];checks=[];snapshots={"initial":clone(state)}
    for phase, steps in (("warm_ce",40),("final_ce",60),("final_proper",60)):
        if phase!="warm_ce":
            with torch.no_grad():
                for k,v in state.items():v.copy_(snapshots["warm_ce"][k])
        learn=[v for v in state.values() if v.requires_grad]
        groups=[{"params":[state["head_w"],state["head_b"]],"lr":.025}]
        if arm==ARMS[2]:
            groups.append({"params":[state["gate_w"],state["gate_b"]],"lr":.0125})
        opt=torch.optim.Adam(groups)
        for step in range(steps):
            opt.zero_grad(set_to_none=True)
            d=compute(arm,state,f,x,z,y)
            proper=phase=="final_proper"
            loss=d["q"].mean() if proper else d["ce"]
            if arm==ARMS[2] and step in (0,steps-1):
                checks.append({"phase":phase,"step":step,"max_abs_gate_gradient_error":verify_gate_analytic(d,loss,state,x,proper)})
            loss.backward()
            norm=torch.nn.utils.clip_grad_norm_(learn,4.,error_if_nonfinite=True)
            opt.step()
            log.append({"phase":phase,"step":step,"loss":float(loss.detach()),"gradient_norm":float(norm)})
        snapshots[phase]=clone(state)
    torch.save(snapshots,folder/"CHECKPOINTS.pt")
    write(folder/"UPDATE_LOG.json",log);write(folder/"ANALYTIC_GATE_CHECKS.json",checks)
    return snapshots


def summarize(arm,state,f,x,z,y):
    d=compute(arm,state,f,x,z,y)
    pi=d["pi"]
    joint=torch.einsum("nk,nkri,nkrj->nij",pi,d["head_a"],d["head_b"])/2
    check(float((joint.sum((1,2))-1).abs().max())<2e-12,"Joint 1071-class probability mass")
    lookup=joint.flatten(1).argmax(1)
    return d,torch.stack((lookup//17,lookup%17),dim=1)


def fit_and_deliver(args, out, protocol):
    templates=args.workspace/"TEMPLATES";row=read(templates/"COMPLETE.json")
    check(row["input_sha256"]==protocol["data_manifest_sha256"] and sha(templates/"ACOUSTIC_TEMPLATES.npz")==row["features_sha256"],"Template complete")
    with np.load(templates/"ACOUSTIC_TEMPLATES.npz",allow_pickle=False) as arrays:
        spectra=arrays["features"];template=torch.from_numpy(arrays["template_logits"]);nearest=arrays["nearest"];y=torch.from_numpy(arrays["labels"])
    cases=read(templates/"CASES.json")
    x=torch.from_numpy(spectra.copy()).reshape(420,1024)/16
    parts=[]
    for j in range(4):
        src=args.workspace/f"CACHE-{j}";r=read(src/"COMPLETE.json")
        check(r["protocol_sha256"]==sha(args.protocol) and r["shard"]==j and r["begin"]==j*105 and r["stop"]==(j+1)*105
              and r["template_receipt_sha256"]==sha(templates/"COMPLETE.json") and r["transitions_sha256"]==sha(src/"TRANSITIONS.json")
              and r["cache_file_sha256"]==sha(src/"FEATURES.pt") and r["actual_physical_transitions"]==2310,"Original physical feature block")
        parts.append(torch.load(src/"FEATURES.pt",map_location="cpu",weights_only=True))
    f=torch.cat(parts);check(f.shape==(420,11,2,64),"Feature bank")
    m,q=load_native(args.prior);book=codebook()
    raw=m.emissions["text"].state_dict()
    initial={"head_w":raw["weight"].clone(),"head_b":raw["bias"].clone(),"gate_w":x.new_zeros(1024,10),"gate_b":x.new_zeros(10)}
    frozen=lambda:q.tensor_digest({"other":{k:v for k,v in m.state_dict().items() if not k.startswith("emissions.text.")},
                                   "all_buffers":dict(m.named_buffers())})
    prior=frozen()
    results={};counts={"physical_eval_replays":0,"media_files":0,"emission_calls":0,"actual_updates":0,"choice_draws":0,
                       "eval_origin_encodes":0,"actual_eval_code_reconstructions":0}
    # Direct DTW reference has the same two-label ontology and registered codec.
    for arm in (*ARMS,"external_dtw_reference"):
        folder=out/arm;folder.mkdir();grid={}
        if arm in ARMS:
            snapshots=optimize(arm,initial,f[:320],x[:320],template[:320],y[:320],folder)
            counts["actual_updates"]+=160
        else:
            snapshots={"template_reference":initial}
        with torch.no_grad():
            for stage,state in snapshots.items():
                m.emissions["text"].load_state_dict({"weight":state["head_w"],"bias":state["head_b"]},strict=True)
                if arm in ARMS:
                    nd,greedy=summarize(arm,state,f[320:],x[320:],template[320:],y[320:])
                    tr=compute(arm,state,f[:320],x[:320],template[:320],y[:320])
                    training_q=float(tr["q"].mean());qvals=nd["q"];pvals=nd["hit"].mean(-1);policy=nd["pi"]
                else:
                    # The external method places support on legal digit labels only under FP64.
                    s=weights(template[320:]);pvals=s.gather(1,y[320:,None]).squeeze(1)
                    qvals=(5-2*pvals+s.square().sum(1))/6;training_q=None;policy=None
                    greedy=torch.stack((s.argmax(1),torch.zeros(100,dtype=torch.long)),dim=1)
                records=[]
                for n,case in enumerate(cases[320:]):
                    i=n+320;vis=public(spectra[i]);start=m.encode(vis);counts["eval_origin_encodes"]+=1
                    if arm in ARMS[1:]:
                        selected=int(torch.multinomial(policy[n],1,generator=owned(case,"initial-code")).item())
                        counts["choice_draws"]+=1
                    else:selected=-1
                    before=coded_initial(m,start,selected,book)
                    counts["actual_eval_code_reconstructions"]+=int(selected>=0)
                    end,feature,receipt=transition(m,before,vis,case,0);counts["physical_eval_replays"]+=1
                    check(torch.equal(feature,f[i,selected+1,0]),"Delivered physical state must match the selected original cache")
                    raw=m.outputs(end)
                    if arm=="external_dtw_reference":
                        # Matched registered four-media delivery; the sound recognizer supplies only the text logits.
                        first=x.new_full((1,63),-1000.);first[0,:10]=template[i]-template[i].max()
                        second=x.new_full((1,17),-1000.);second[0,0]=0
                        raw={**raw,"text":(first,second)}
                    sample=q.registered_emission_particle(raw,owned(case,"emission"))
                    media=folder/stage/case["git_blob"];media.parent.mkdir(parents=True,exist_ok=True)
                    decoded,hashes=q.write_observation(sample["observation"],media)
                    check(q.array_identity(decoded)==q.array_identity(sample["observation"]),"Actual complete codec")
                    counts["emission_calls"]+=1;counts["media_files"]+=len(hashes)
                    records.append({"git_blob":case["git_blob"],"speaker":case["speaker"],"rep":case["rep"],"digit":case["digit"],
                        "initial_code":selected,"policy":policy[n].tolist() if policy is not None else None,
                        "paired_q":float(qvals[n]),"target_probability":float(pvals[n]),"mixture_greedy":greedy[n].tolist(),
                        "native_selected_greedy":[int(a.argmax()) for a in raw["text"]],
                        "delivered":np.asarray(decoded["text"]).reshape(-1).tolist(),"media_sha256":hashes,"native":receipt})
                correct=lambda rr,key:sum(r[key]==[r["digit"],0] for r in rr)
                stats={"n":len(records),"mean_q":float(qvals.mean()),"H_plugin":1/float(qvals.mean()),"train_q":training_q,
                       "mean_target_probability":float(pvals.mean()),"mixture_greedy_correct":correct(records,"mixture_greedy"),
                       "sampled_correct":correct(records,"delivered"),"original_head_route":arm!="external_dtw_reference",
                       "per_speaker":{s:{"actual":correct([r for r in records if r["speaker"]==s],"delivered"),
                       "mean_q":np.mean([r["paired_q"] for r in records if r["speaker"]==s]).item()} for s in ("theo","yweweler")}}
                grid[stage]=stats
                write(folder/f"{stage}.json",{"statistics":stats,"rows":records})
        results[arm]=grid
        check(frozen()==prior,"Frozen non-head model and all buffers changed")
    check((counts["physical_eval_replays"],counts["media_files"],counts["actual_updates"],counts["choice_draws"])==(1300,5200,480,800),"Complete original population")
    return {"phase":"fit_and_deliver","counts":counts,"frozen_nonhead_identity":prior,"results":results,
        "DTW_one_nearest_training_utterance_correct_of_100":int(np.sum(nearest[320:]==y[320:].numpy())),
        "source_profile":"finite-categorical acoustic initial state; trainable encoder and original native text head, fixed conditional Hepta dynamics"}
