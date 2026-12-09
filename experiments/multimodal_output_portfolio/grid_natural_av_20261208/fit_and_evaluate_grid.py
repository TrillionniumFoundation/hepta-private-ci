"""Train native four-media content heads, then compare equal-horizon schedules on GRID."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import torch
import torch.nn.functional as F

from native_grid_model import (actor_features, delta, integrated, load_model, native_features,
                              owned, packet, probs, require, sha, write)


def fit_heads(model, modes, X, rows, out):
    # Ridges use the frozen native affine coefficients as a prior, and a free intercept.
    losses={}
    for ix,name in enumerate(modes):
        head=model.emissions[name]
        features=X[:,:,:,ix,:].reshape(-1,X.shape[-1])
        if name=="text":
            labels=torch.as_tensor(np.stack([r["target"]["text"] for r in rows]),dtype=torch.long)
            labels=labels[:,None,None,:].expand(-1,2,5,-1).reshape(-1,2)
            head.requires_grad_(True)
            opt=torch.optim.Adam(head.parameters(),lr=.025)
            curve=[]
            for step in range(120):
                opt.zero_grad(set_to_none=True)
                first,second=head(features).split((63,17),-1)
                loss=F.cross_entropy(first,labels[:,0])+F.cross_entropy(second,labels[:,1])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(head.parameters(),4.,error_if_nonfinite=True)
                opt.step()
                curve.append(float(loss.detach()))
            losses[name]={"objective":"two_head_ce","curve":curve}
            head.requires_grad_(False)
        else:
            target=np.stack([r["target"][name].reshape(-1) for r in rows]).astype(np.float64)
            z=np.arctanh(np.clip(target/32767.,-.995,.995)) if name=="audio" else np.log((target+.5)/(255.5-target))
            y=torch.from_numpy(z)[:,None,None,:].expand(-1,2,5,-1).reshape(len(features),-1)
            center=features.mean(0)
            xc=features-center
            yc=y-y.mean(0)
            lam=.01
            with torch.no_grad():
                w0=head.weight.T.clone()
                w=torch.linalg.solve(xc.T@xc/len(xc)+lam*torch.eye(len(center),dtype=xc.dtype),
                                     xc.T@yc/len(xc)+lam*w0)
                head.weight.copy_(w.T)
                head.bias.copy_(y.mean(0)-center@w)
                residual=head(features)-y
                losses[name]={"objective":"native_latent_ridge","ridge":lam,"mean_square_error":float(residual.square().mean())}
    torch.save({m:model.emissions[m].state_dict() for m in modes},out/"TRAINED_EMISSIONS.pt")
    write(out/"CONTENT_FIT.json",losses)


def control_q(h,G,p):
    t=5-(p*h).sum((1,2))+torch.einsum("na,nab,nb->n",p[:,0],G,p[:,1])
    return t/6


def fit_policy(features,h,G):
    ctr=features.mean((0,1))
    scale=features.std((0,1),unbiased=False).clamp_min(.02)
    x=(features-ctr)/scale
    W=torch.zeros(x.shape[-1],5,dtype=x.dtype,requires_grad=True)
    b=torch.zeros(5,dtype=x.dtype,requires_grad=True)
    opt=torch.optim.Adam([W,b],lr=.025)
    losses=[]
    for _ in range(80):
        opt.zero_grad(set_to_none=True)
        prob=(x@W+b).softmax(-1)
        loss=control_q(h,G,prob).mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_([W,b],2.,error_if_nonfinite=True)
        opt.step()
        losses.append(float(loss.detach()))
    return {"center":ctr,"scale":scale,"weight":W.detach(),"bias":b.detach(),"losses":losses}


def policy_law(name,features,policies,best):
    if name=="fixed":
        p=torch.zeros((*features.shape[:-1],5),dtype=features.dtype)
        p[...,best]=1.
        return p
    v=policies[name]
    return (((features-v["center"])/v["scale"])@v["weight"]+v["bias"]).softmax(-1)


def main(a):
    wall=time.monotonic()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    proto=json.loads(a.protocol.read_bytes())
    root=a.data
    manifest=json.loads((root/"PACKETS.json").read_bytes())
    require(sha(Path(__file__))==proto["main_sha256"] and
            sha(Path(__file__).with_name("native_grid_model.py"))==proto["native_sha256"],"source seal")
    require(manifest["prep_source_sha256"]==proto["prep_sha256"] and sha(root/"CASES.json")==proto["cases_sha256"],"data provenance")
    keys=[(r["speaker"],r["stem"],r["split"]) for r in manifest["cases"]]
    selected=json.loads((root/"CASES.json").read_bytes())
    require(keys==[(r["speaker"],r["stem"],r["split"]) for r in selected] and len(set(keys))==192,"all fixed cases")
    m,q,k,codec,modes=load_model(a.prior)
    frozen=lambda:q.tensor_digest({"parameters":{n:v for n,v in m.state_dict().items() if not n.startswith("emissions.")},
                                   "buffers":dict(m.named_buffers())})
    frozen0=frozen()
    actions=proto["second_actions"]
    require(actions==["shared","text","audio","image","video"],"legal second actions")
    a.out.mkdir(exist_ok=False)
    counts={"encodes":0,"first_steps":0,"second_steps":0,"offline_codecs":0,"deployed_native_codecs":0,"persistence_codecs":0}
    data={}
    ids=set()
    for split,n in (("fit",96),("selection",32),("evaluation",64)):
        rows=[]
        for row in manifest["cases"]:
            if row["split"]!=split: continue
            public,target,persist=packet(root/"PACKETS"/row["packet"],row,codec)
            key=q.tensor_digest(public)
            require(key not in ids,"exact public packet overlap")
            ids.add(key)
            rows.append({"id":key,"paper_id":row["speaker"]+"-"+row["stem"],"speaker":row["speaker"],
                         "public":public,"target":target,"persistence":persist,"packet":row["sha256"]})
        require(len(rows)==n,"fixed split size")
        data[split]=rows

    def step(row,rep,parents=False):
        public=row["public"]
        init=m.encode(public)
        counts["encodes"]+=1
        middle,rx=m.advance(init,"shared",public,core_generator=owned(row["id"],"prefix",rep))
        counts["first_steps"]+=1
        if parents:return init,middle
        ends=[];receipts=[]
        for act in actions:
            s,rr=m.advance(middle,act,public,core_generator=owned(row["id"],"completion",rep))
            counts["second_steps"]+=1
            ends.append(s)
            receipts.append(rr["sampled_receipt"])
        return init,middle,ends,{"first":rx["sampled_receipt"],"second":receipts}

    # Fit only the native content emission heads on the preassigned 96 fit cases.
    with torch.no_grad():
        content_features=[]
        records=[]
        for row in data["fit"]:
            f=[]
            for rep in range(2):
                _,_,ends,rr=step(row,rep)
                f.append(torch.stack([native_features(s) for s in ends]))
                records.append({"id":row["id"],"rep":rep,"receipts":rr})
            content_features.append(torch.stack(f))
        X=torch.stack(content_features)
    torch.save(X,a.out/"CONTENT_FEATURES.pt")
    write(a.out/"CONTENT_TRANSITIONS.json",records)
    fit_heads(m,modes,X,data["fit"],a.out)
    require(frozen()==frozen0,"non-emission drift")
    del X
    def score_bank(split):
        start_clock=time.monotonic()
        HH=[];GG=[];FF=[];FD=[];terms=[];rrs=[]
        for index,row in enumerate(data[split]):
            h=np.zeros((2,5))
            laws=[];f=[];d=[]
            dest=a.out/"score_media"/split/row["id"]
            for rep in range(2):
                init,mid,ends,receipts=step(row,rep)
                f.append(actor_features(init));d.append(actor_features(mid))
                rrs.append({"id":row["id"],"rep":rep,"receipts":receipts})
                bank=[]
                for ai,endpoint in enumerate(ends):
                    raw=m.outputs(endpoint)
                    emission=q.registered_emission_particle(raw,owned(row["id"],"emission",rep))
                    obs,_=codec.write_observation(emission["observation"],dest/str(rep)/actions[ai])
                    require(q.array_identity(obs)==q.array_identity(emission["observation"]),"full media readback")
                    counts["offline_codecs"]+=1
                    law=(obs,probs(emission))
                    bank.append(law)
                    h[rep,ai]=integrated(k,law,delta(row["target"]))
                laws.append(bank)
            gram=np.array([[integrated(k,x,y) for y in laws[1]] for x in laws[0]])
            GG.append(gram);HH.append(h);FF.append(torch.stack(f));FD.append(torch.stack(d))
            # Store original full emission weights for alternative exact/kernel audits.
            terms.append({"id":row["id"],"target":[int(v) for v in row["target"]["text"]],
                          "text_probabilities":[[[u.tolist() for u in pred[1]] for pred in ls] for ls in laws]})
        write(a.out/(split+"_RAW_TEXT_LAWS.json"),terms)
        write(a.out/(split+"_TRANSITIONS.json"),rrs)
        result={"h":torch.from_numpy(np.stack(HH)),"G":torch.from_numpy(np.stack(GG)),
                "input":torch.stack(FF),"feedback":torch.stack(FD)}
        torch.save(result,a.out/(split+"_SCORES.pt"))
        return result,time.monotonic()-start_clock

    with torch.no_grad():
        sel,selection_clock=score_bank("selection")
    fixed_q=((5-sel["h"].sum(1)+sel["G"].diagonal(dim1=1,dim2=2))/6).mean(0)
    best=int(fixed_q.argmin())
    policies={n:fit_policy(sel[n],sel["h"],sel["G"]) for n in ("input","feedback")}
    torch.save(policies,a.out/"FROZEN_POLICIES.pt")
    write(a.out/"SELECTION.json",{"selected_fixed":actions[best],"five_q":fixed_q.tolist(),
                                  "fit_seconds_for_readout":selection_clock})
    with torch.no_grad():
        ev,eval_clock=score_bank("evaluation")
        results={}
        for n in ("fixed","input","feedback"):
            p=policy_law(n,ev["input"] if n=="fixed" else ev[n],policies,best)
            qs=control_q(ev["h"],ev["G"],p)
            require(bool((qs>=.5).all()) and bool((qs<=1).all()),"proper score support")
            results[n]={"mean_q":float(qs.mean()),"H_plugin":1/float(qs.mean()),
                        "conditional_laws":p.tolist(),"per_case_q":qs.tolist(),"delivery_rows":[]}
        results["persistence"]={"per_case_q":[],"delivery_rows":[]}
        for row in data["evaluation"]:
            # Every policy pays for its own fresh materialized two-step path.
            for n in ("fixed","input","feedback"):
                start_wall=time.monotonic();start_cpu=time.process_time()
                init,mid=step(row,2,parents=True)
                av=actor_features(init if n=="input" else mid)
                dist=policy_law(n,av,policies,best)
                ai=best if n=="fixed" else int(torch.multinomial(dist,1,generator=owned(row["id"],"route",2)))
                end,rec=m.advance(mid,actions[ai],row["public"],core_generator=owned(row["id"],"completion",2))
                counts["second_steps"]+=1
                em=q.registered_emission_particle(m.outputs(end),owned(row["id"],"emission",2))
                obs,_=codec.write_observation(em["observation"],a.out/"delivery"/n/row["id"])
                require(q.array_identity(obs)==q.array_identity(em["observation"]),"actual media readback")
                counts["deployed_native_codecs"]+=1
                secs=time.monotonic()-start_wall;cput=time.process_time()-start_cpu
                results[n]["delivery_rows"].append({"id":row["id"],"speaker":row["speaker"],"action":actions[ai],
                     "wall_seconds":secs,"cpu_seconds":cput,"target_kernel":k.kernel(obs,row["target"]),
                     "text_correct":bool(np.array_equal(obs["text"],row["target"]["text"])),"receipt":rec["sampled_receipt"]})
            # Cheap external reference: last observed image and previous half-second of sound.
            tick=time.monotonic();cpu=time.process_time()
            laws=[np.r_[np.ones(4)/4,np.zeros(m-4)] for m in (63,17)]
            base_obs=row["persistence"]
            base_law=base_obs,laws
            pq=(5-2*integrated(k,base_law,delta(row["target"]))+integrated(k,base_law,base_law))/6
            results["persistence"]["per_case_q"].append(pq)
            draw=torch.randint(0,4,(2,),generator=owned(row["id"],"persistence-text",2)).numpy()
            obs,_=codec.write_observation({**base_obs,"text":draw},a.out/"delivery"/"persistence"/row["id"])
            counts["persistence_codecs"]+=1
            results["persistence"]["delivery_rows"].append({"id":row["id"],"speaker":row["speaker"],
                 "wall_seconds":time.monotonic()-tick,"cpu_seconds":time.process_time()-cpu,
                 "target_kernel":k.kernel(obs,row["target"]),"text_correct":bool(np.array_equal(obs["text"],row["target"]["text"]))})
        for n,result in results.items():
            mean=float(np.mean(result["per_case_q"]))
            result["mean_q"]=mean;result["H_plugin"]=1/mean
            rr=result["delivery_rows"]
            result["delivery_mean_kernel"]=float(np.mean([r["target_kernel"] for r in rr]))
            result["correct_text_pairs"]=sum(r["text_correct"] for r in rr)
            result["delivery_cpu_seconds"]=sum(r["cpu_seconds"] for r in rr)
            result["delivery_wall_seconds"]=sum(r["wall_seconds"] for r in rr)
            result["per_speaker"]={s:float(np.mean([x for x,r in zip(result["per_case_q"],rr,strict=True) if r["speaker"]==s])) for s in ("s3","s4")}
            write(a.out/(n+"_EVALUATION.json"),result)
    require(counts=={"encodes":576,"first_steps":576,"second_steps":2112,"offline_codecs":960,
                     "deployed_native_codecs":192,"persistence_codecs":64},"complete counts")
    require(frozen()==frozen0,"frozen generator changed")
    summary={n:{k:v for k,v in res.items() if k not in ("delivery_rows","per_case_q","conditional_laws")} for n,res in results.items()}
    write(a.out/"RESULT.json",{"counts":counts,"fit_utterances":96,"selection_utterances":32,"evaluation_utterances":64,
                    "content_text_updates":120,"continuous_media_native_head_solves":3,"actor_updates":160,"selected_fixed":actions[best],
                    "results":summary,"evaluation_score_bank_wall_seconds":eval_clock,"wall_seconds":time.monotonic()-wall,
                    "data_sha256":sha(root/"PACKETS.json"),"protocol_sha256":sha(a.protocol),"frozen_non_emissions":frozen0})
    files=sorted(f for f in a.out.rglob("*") if f.is_file())
    write(a.out/"FILES.json",[{"file":str(f.relative_to(a.out)),"bytes":f.stat().st_size,"sha256":sha(f)} for f in files])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("data","out","prior","protocol"):p.add_argument("--"+k,type=Path,required=True)
    main(p.parse_args())
