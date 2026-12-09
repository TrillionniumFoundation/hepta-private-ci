"""Independent outer network adjoints with isolated local Hepta-core VJPs."""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_hepta_core_v3 import SampledHeptaCore


MODES=("image","audio","video","text")


def load(path):
    return torch.load(path,map_location="cpu",weights_only=True)


def read(path):
    return json.loads(path.read_bytes())


def array(t):
    return t.detach().cpu().numpy()


def pin(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


class Pass:
    def __init__(self,weights,config,names):
        self.tensors=weights
        self.W={k:array(v) for k,v in weights.items()}
        self.grad={}
        self.names=set(names)
        self.WIDTH=self.W["initial_slots.weight"].shape[1]
        self.core=SampledHeptaCore(self.WIDTH,config["depth"],config["mode"],config["boundary"]).double()
        self.core.load_state_dict({k[5:]:v for k,v in weights.items() if k.startswith("core.")},strict=True)
        for k,p in self.core.named_parameters():p.requires_grad_("core."+k in self.names)
        self.core_calls=0
        self.forward_error=0.
        self.core_error=0.

    def accumulate(self,k,v):
        if k not in self.names:
            return
        if k not in self.grad:self.grad[k]=np.zeros_like(self.W[k])
        self.grad[k]+=v

    def linear(self,p,x):
        y=x@self.W[p+".weight"].T
        if p+".bias" in self.W:y=y+self.W[p+".bias"]
        return y

    def reverse_linear(self,p,x,dy):
        x=x.reshape(-1,x.shape[-1])
        dy=dy.reshape(-1,dy.shape[-1])
        self.accumulate(p+".weight",dy.T@x)
        if p+".bias" in self.W:self.accumulate(p+".bias",dy.sum(axis=0))
        return dy@self.W[p+".weight"]

    def good_forward(self,actual,expected):
        self.forward_error=max(self.forward_error,float(np.max(np.abs(actual-expected))))
        assert self.forward_error<1e-11,("forward",self.forward_error)

    def decoder(self,leaf,head,coefficient):
        path=read(leaf/"PATH.json")
        s=load(leaf/path["stopped_state"]["path"])["state"]
        dec=load(leaf/path["decoder"]["path"])["decoder_raw"]
        emit=load(leaf/path["emission"]["path"])["raw_latents"]
        shared,slots=array(s["shared"]),array(s["slots"])
        ds=np.zeros_like(shared)
        dv=np.zeros_like(slots)
        for j,k in enumerate(MODES):
            x=np.concatenate([shared,slots[:,j,:]],axis=1)
            base="emissions."+k
            if k=="text":
                pred=self.linear(base,x)
                self.good_forward(pred,np.concatenate([array(t) for t in dec[k]],axis=1))
                delta=np.concatenate([array(t) for t in head],axis=1)
                dx=self.reverse_linear(base,x,delta)
            else:
                h=np.tanh(self.linear(base+".0",x))
                pred=self.linear(base+".2",h)
                original=array(dec[k]).reshape(1,-1)
                self.good_forward(pred,original)
                # The noise draw is detached in the registered likelihood score.
                delta=coefficient*(array(emit[k]).reshape(1,-1)-original)/(.035**2)
                dh=self.reverse_linear(base+".2",h,delta)
                dx=self.reverse_linear(base+".0",x,dh*(1-h*h))
            ds+=dx[:,:self.WIDTH]
            dv[:,j,:]+=dx[:,self.WIDTH:]
        return ds,dv

    def outer_step(self,leaf,index,shared_grad,slot_grad,context_grad,core_grad,coefficient):
        packet=load(leaf/f"CORE-{index:02d}.pt")
        prior=packet["before_state"]
        after=packet["after_state"]
        aux=packet["auxiliary"]
        c,old_s,old_v=array(prior["context"]),array(prior["shared"]),array(prior["slots"])
        new_s=array(after["shared"])
        ds=shared_grad.copy()
        previous_slots=slot_grad.copy()
        for j,k in enumerate(MODES):
            x=np.concatenate([new_s,old_v[:,j,:],c],axis=1)
            p="adapters."+k+".0"
            h=np.tanh(self.linear(p,x))
            self.good_forward(old_v[:,j,:]+.25*h,array(after["slots"])[:,j,:])
            dx=self.reverse_linear(p,x,.25*slot_grad[:,j,:]*(1-h*h))
            a,b,cc=np.split(dx,3,axis=1)
            ds+=a
            previous_slots[:,j,:]+=b
            context_grad+=cc
        context_in=np.concatenate([c,old_s,old_v.mean(1)],axis=1)
        feedback=array(prior["feedback"])
        # The original linear primitives produce bit-exact core inputs; all
        # network Jacobian products outside the local core use explicit NumPy.
        t=self.tensors
        linear=torch.nn.functional.linear
        sig=linear(torch.cat([prior["context"],prior["shared"],prior["slots"].mean(1)],dim=1),
                   t["transition_input.weight"],t["transition_input.bias"])
        sig=sig+t["action_embedding.weight"][0]+linear(prior["feedback"],t["feedback_projection.weight"],t["feedback_projection.bias"])
        sig=sig.detach().requires_grad_()
        pst=[{k:v.detach().clone().requires_grad_() for k,v in row.items()} for row in prior["core"]]
        noise=[{k:trace[k] for k in ("gaussian","uniform")} for trace in aux["trace"]]
        out,next_states,live=self.core.step(sig,pst,.5,innovations=noise)
        self.core_calls+=1
        self.core_error=max(self.core_error,float(np.max(abs(array(out.tanh())-new_s))))
        for a,b in zip(next_states,after["core"],strict=True):
            for k in a:self.core_error=max(self.core_error,float(np.max(abs(array(a[k])-array(b[k])))))
        assert self.core_error<1e-11
        objective=(out*torch.as_tensor(ds*(1-new_s*new_s))).sum()+coefficient*live["kernel_log_mass"].sum()
        for a,b in zip(next_states,core_grad,strict=True):
            for k in a:objective=objective+(a[k]*torch.as_tensor(b[k])).sum()
        old_tensors=[v for row in pst for v in row.values()]
        names,params=zip(*[(k,p) for k,p in self.core.named_parameters() if p.requires_grad])
        deriv=torch.autograd.grad(objective,[sig,*old_tensors,*params],allow_unused=True)
        sig_grad=array(deriv[0])
        offset=1
        old_core=[]
        for row in pst:
            g={}
            for k,v in row.items():
                g[k]=np.zeros_like(array(v)) if deriv[offset] is None else array(deriv[offset])
                offset+=1
            old_core.append(g)
        for k,v in zip(names,deriv[offset:],strict=True):
            if v is not None:self.accumulate("core."+k,array(v))
        self.reverse_linear("feedback_projection",feedback,sig_grad)
        action=np.zeros_like(self.W["action_embedding.weight"])
        action[0]=sig_grad[0]
        self.accumulate("action_embedding.weight",action)
        dx=self.reverse_linear("transition_input",context_in,sig_grad)
        cc,previous_shared,slot_mean=np.split(dx,3,axis=1)
        context_grad+=cc
        previous_slots+=slot_mean[:,None,:]/4
        return previous_shared,previous_slots,old_core

    def encoder(self,prior,shared_grad,slots_grad,context_grad,core_grad):
        c=array(prior["context"])
        public={k:array(v) for k,v in prior["public_input"].items()}
        z=array(prior["slots"]).reshape(1,-1)
        context_grad+=self.reverse_linear("initial_slots",c,slots_grad.reshape(1,-1)*(1-z*z))
        context_grad+=shared_grad+core_grad[0]["content"]*(1-np.tanh(c)**2)
        group=[]
        image=np.concatenate([public["image"],public["image_mask"]],axis=1).reshape(1,-1)
        group.append(np.tanh(self.linear("image_encoder.0",image)))
        audio=np.concatenate([public["audio"],public["audio_mask"]],axis=-1).reshape(1,-1)
        group.append(np.tanh(self.linear("audio_encoder.0",audio)))
        frames=np.concatenate([public["video"].reshape(4,3,16,16),public["video_mask"].reshape(4,3,16,16)],axis=1).reshape(4,-1)
        h_frames=np.tanh(self.linear("image_encoder.0",frames))
        group.append(np.tanh(self.linear("video_encoder.0",h_frames.reshape(1,-1))))
        ids=public["tokens"][0]
        group.append(self.W["token_encoder.weight"][ids].mean(axis=0,keepdims=True))
        x=np.concatenate(group,axis=1)
        self.good_forward(np.tanh(self.linear("encoder_fusion.0",x)),c)
        dx=self.reverse_linear("encoder_fusion.0",x,context_grad*(1-c*c))
        di,da,dv,dt=np.split(dx,4,axis=1)
        self.reverse_linear("image_encoder.0",image,di*(1-group[0]**2))
        self.reverse_linear("audio_encoder.0",audio,da*(1-group[1]**2))
        df=self.reverse_linear("video_encoder.0",h_frames.reshape(1,-1),dv*(1-group[2]**2)).reshape(4,-1)
        self.reverse_linear("image_encoder.0",frames,df*(1-h_frames*h_frames))
        embedding=np.zeros_like(self.W["token_encoder.weight"])
        for index in ids:embedding[index]+=dt[0]/len(ids)
        self.accumulate("token_encoder.weight",embedding)

    def particle(self,path,heads,coef):
        ds,dv=self.decoder(path,heads,coef)
        c=np.zeros((1,self.WIDTH))
        last=load(path/"CORE-02.pt")["after_state"]
        dcore=[{k:np.zeros_like(array(v)) for k,v in r.items()} for r in last["core"]]
        for step in reversed(range(3)):
            ds,dv,dcore=self.outer_step(path,step,ds,dv,c,dcore,coef)
        prior=load(path/"CORE-00.pt")["before_state"]
        self.encoder(prior,ds,dv,c,dcore)


def main(root,output):
    assert not output.exists()
    output.mkdir()
    torch.manual_seed(0)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    results=[]
    for slot in ("slot-00","slot-01"):
        s=root/slot
        before=load(s/"INITIAL.pt")
        config=before["execution"]["config"]
        weights=before["model"].copy()
        for d in sorted(s.glob("update-*")):
            path=d/"task"
            info=read(path/"TASK.json")
            assert info["training"]
            arm,est=info["arm"],info["estimator"]
            form=next(f for f in read(path/"LOSS.json")["new_forms"] if (f["arm"],f["estimator"])==(arm,est))
            coefs=list(map(float.fromhex,form["actual_coefficient_hex"]))
            target=load(path/"GRADIENT-selected.pt")
            ordered=target["parameter_order"]
            assert len(ordered)==55
            obj=Pass(weights,config,ordered)
            for particle,coef in enumerate(coefs):
                head=target["head_logit_gradients"][2*particle:2*particle+2]
                obj.particle(path/f"particle-{particle:02d}",head,coef)
            report=[]
            for k in ordered:
                g=target["parameters"][k]
                if g is None or k not in obj.grad:
                    report.append({"parameter":k,"correct_presence":(g is None)==(k not in obj.grad),
                                   "original_none":g is None,"reproduced_none":k not in obj.grad})
                else:
                    original=array(g)
                    independent=obj.grad[k]
                    diff=abs(original-independent)
                    ratio=diff/(2e-8+2e-9*abs(original))
                    report.append({"parameter":k,"correct_presence":True,"scalars":original.size,
                                   "maximum_absolute_error":float(diff.max()),"max_error_ratio":float(ratio.max()),
                                   "relative_l2":float(np.linalg.norm(independent-original)/max(1e-30,np.linalg.norm(original)))})
            assert obj.core_calls==12
            row={"slot":slot,"update":d.name,"arm":arm,"estimator":est,"physical_parameter_gradient_sha":pin(path/"GRADIENT-selected.pt"),
                 "actual_isolated_core_vjps":obj.core_calls,"forward_max_error":obj.forward_error,"core_state_max_error":obj.core_error,
                 "parameter_blocks":report,"all_within_gate":all(r["correct_presence"] and r.get("max_error_ratio",0)<=1 for r in report)}
            results.append(row)
            (output/(slot+"-"+d.name+".json")).write_text(json.dumps(row,indent=2)+"\n")
            print(slot,d.name,row["all_within_gate"],max(r.get("max_error_ratio",0) for r in report),flush=True)
            post=load(d/"POST_UPDATE.pt")
            weights.update(post["parameters"])
    result={"updates":len(results),"all_passed":all(r["all_within_gate"] for r in results),"isolated_core_vjps":sum(r["actual_isolated_core_vjps"] for r in results),
            "parameter_comparisons":sum(len(r["parameter_blocks"]) for r in results),"updates_or_new_trajectories":0,
            "terminal_categorical_inputs":"48 previously independently verified categorical logit derivatives",
            "local_core_dependency":"registered sampled core and its local bridge/ordinary backward, with the original recorded innovations",
            "rows":results}
    (output/"REVIEW.json").write_text(json.dumps(result,indent=2)+"\n")
    assert len(results)==6 and result["all_passed"]


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
