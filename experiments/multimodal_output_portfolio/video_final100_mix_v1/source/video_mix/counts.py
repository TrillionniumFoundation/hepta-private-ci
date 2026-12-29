"""Passive nn.Module hooks, without replacing or replaying any model method."""
import hashlib
import torch
from . import config

def snapshot(model):
    result=[]
    for name,p in model.named_parameters():
        raw=p.detach().cpu().contiguous().numpy().tobytes()
        result.append({"name":name,"shape":list(p.shape),"dtype":str(p.dtype),
            "object_id":str(id(p)),"version":p._version,"requires_grad":p.requires_grad,
            "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"gradient_is_none":p.grad is None})
    return result

class Counter:
    def __init__(self,evidence):
        self.evidence=evidence;self.handles=[];self.pending={}
        self.totals={k:0 for k in config.EXPECTED};self.attempts=dict(self.totals)
        self.calls=[];self.split=None

    def begin(self,key,n=1):
        self.evidence.checkpoint();self.attempts[key]+=n

    def end(self,key,n=1):
        self.totals[key]+=n

    def attach(self,model,arm):
        def pre(name,kind):
            def hook(module,args):
                self.evidence.checkpoint();x=args[0]
                row={"arm":arm,"split":self.split,"name":name,"kind":kind,
                     "started":True,"returned":False,"input_shape":list(x.shape)}
                self.calls.append(row);self.pending.setdefault(id(module),[]).append(row)
                if kind=="linear":
                    n=x.numel()//module.in_features
                    row.update(rows=n,in_features=module.in_features,out_features=module.out_features,
                        dense_macs=n*module.in_features*module.out_features,
                        bias_adds=n*module.out_features if module.bias is not None else 0)
                    self.begin("linear_calls");self.begin("dense_macs",row["dense_macs"])
                    self.begin("bias_adds",row["bias_adds"])
                else:
                    row["sample_tokens"]=int(x.shape[0]*x.shape[1])
                    self.begin("hcsn_stem_calls");self.begin("hcsn_sample_tokens",row["sample_tokens"])
            return hook
        def post(module,args,output):
            row=self.pending[id(module)].pop();row["returned"]=True
            if row["kind"]=="linear":
                self.end("linear_calls");self.end("dense_macs",row["dense_macs"])
                self.end("bias_adds",row["bias_adds"])
            else:
                self.end("hcsn_stem_calls");self.end("hcsn_sample_tokens",row["sample_tokens"])
            self.evidence.checkpoint()
        for name,module in model.named_modules():
            kind="linear" if isinstance(module,torch.nn.Linear) else (
                "stem" if arm=="residual_hcsn_state" and name=="stem" else None)
            if kind:
                self.handles.append(module.register_forward_pre_hook(pre(name,kind)))
                self.handles.append(module.register_forward_hook(post))

    def predict(self,model,context,arm,split):
        self.split=split;pieces=[]
        for start in range(0,len(context),config.BATCH):
            x=context[start:start+config.BATCH]
            row={"arm":arm,"split":split,"start":start,"windows":len(x),
                 "kind":"full_forward","started":True,"returned":False}
            self.calls.append(row);self.begin("full_forwards")
            self.begin("window_presentations",len(x));self.begin("predicted_frames",4*len(x))
            out=model(x);value=out["prediction"]
            self.evidence.require(value.dtype==torch.float32
                and list(value.shape)==[len(x),4,3,32,32]
                and bool(torch.isfinite(value).all()) and bool((value>=0).all())
                and bool((value<=1).all()),arm+":"+split+":actual prediction domain")
            row["returned"]=True;self.end("full_forwards")
            self.end("window_presentations",len(x));self.end("predicted_frames",4*len(x))
            pieces.append(value);self.evidence.checkpoint()
        return torch.cat(pieces).contiguous()

    def close(self):
        for h in reversed(self.handles):
            try:h.remove()
            except BaseException as exc:self.evidence.error(exc,"remove-module-hook",True)
        self.handles.clear()
