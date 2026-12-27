"""Offline model with exact in-memory restoration of the only mutable tensor."""
import os,json,hashlib,time,contextlib,io
from pathlib import Path
for k in ['HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY','HF_HUB_DISABLE_PROGRESS_BARS']:
    os.environ[k]='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
import numpy as np
import torch
from acquire import ROOT,REV,WEIGHT,FILES,validate
sha=lambda b:hashlib.sha256(b).hexdigest()
def pack(d):return (json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def store(p,b):
    p=Path(p)
    if p.exists():
        assert p.read_bytes()==b
        return
    with p.open('xb') as f:f.write(b)
def digest(x):return sha(x.detach().contiguous().view(torch.uint8).numpy().tobytes())
def check(init=False):
    m=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
    if m<(9500000 if init else 4600000):raise MemoryError('available memory')
class Net:
    def __init__(self):
        if not __debug__:raise RuntimeError('assertions required')
        check(True)
        for k,v in FILES.items():validate(ROOT/k,*v)
        import transformers
        from transformers import AutoTokenizer,AutoModelForCausalLM
        torch.set_num_threads(2);torch.set_num_interop_threads(1)
        self.tok=AutoTokenizer.from_pretrained(str(ROOT),local_files_only=True,trust_remote_code=False,padding_side='left')
        net,info=AutoModelForCausalLM.from_pretrained(str(ROOT),local_files_only=True,trust_remote_code=False,
          dtype=torch.bfloat16,attn_implementation='eager',output_loading_info=True)
        issues={k:len(v) for k,v in info.items() if v}
        assert not issues,issues
        self.net=net.eval().requires_grad_(False)
        self.layer=net.model.layers[-1]
        self.proj=self.layer.mlp.down_proj
        self.norm=net.model.norm;self.out=net.lm_head
        self.w=self.proj.weight;self.base=self.w.detach().clone()
        self.pin=digest(self.w)
        self.h,self.d=self.w.shape
        self.eps=float(net.config.rms_norm_eps)
        self.meta=dict(rev=REV,sha256=FILES[WEIGHT][1],projection=self.pin,shape=[self.h,self.d],
            dtype=str(self.w.dtype),architecture=type(net).__name__,n=sum(x.numel() for x in net.parameters()),
            torch=str(torch.__version__),transformers=transformers.__version__,numpy=np.__version__,
            depth=len(net.model.layers),rms=self.eps)
        assert self.meta['depth']==24 and self.h==896 and self.w.dtype==torch.bfloat16
    def token(self,s):
        v=self.tok.encode(s,add_special_tokens=False)
        assert len(v)==1,(s,v)
        return v[0]
    def batch(self,texts):
        return self.tok(texts,return_tensors='pt',padding=True,add_special_tokens=False)
    @torch.no_grad()
    def extract(self,texts,all_tokens=False,bs=8):
        # Last MLP input, pre-MLP residual, last residual sum, next IDs.
        result=[]
        for lo in range(0,len(texts),bs):
            check()
            b=self.batch(texts[lo:lo+bs])
            r={}
            def hook(name):
                def f(m,inputs):r[name]=inputs[0].detach().clone()
                return f
            hs=[m.register_forward_pre_hook(hook(k)) for m,k in [(self.layer.post_attention_layernorm,'r'),
                      (self.proj,'x'),(self.norm,'y')]]
            try:
                self.net.model(**b,use_cache=False)
            finally:
                for h in hs:h.remove()
            assert r['r'].shape==r['y'].shape and r['x'].shape[-1]==self.d
            if all_tokens:
                mask=b['attention_mask'].bool()
                ok=mask[:,1:]&mask[:,:-1]
                z=[r[k][:,:-1][ok] for k in ('x','r','y')]+[b['input_ids'][:,1:][ok]]
            else:z=[r[k][:,-1] for k in ('x','r','y')]+[b['input_ids'][:,-1]]
            result.append([a.contiguous() for a in z])
        return tuple(torch.cat(q,dim=0) for q in zip(*result))
    @torch.no_grad()
    def residual(self,z):
        return z[1]+self.proj(z[0])
    @torch.no_grad()
    def logits(self,z):
        return self.out(self.norm(self.residual(z))).float()
    @torch.no_grad()
    def last(self,texts):
        return self.net(**self.batch(texts),use_cache=False,logits_to_keep=1).logits[:,-1].float()
    @torch.no_grad()
    def sample(self,z,text):
        v=self.last([text])
        u=self.logits(tuple(t[:1] for t in z))
        return dict(max=float((v-u).abs().max()),same_top=bool(v.argmax()==u.argmax()),
            equal=bool(torch.equal(v,u)),full=digest(v),replay=digest(u))
    def proposed(self,h,v,gain):
        # All writes rounded once. The result is re-read as 16-bit words.
        d=torch.from_numpy(v.T)@torch.from_numpy(h.T)
        assert d.shape==self.base.shape
        candidate=(self.base.double()+gain*d).bfloat16()
        assert torch.isfinite(candidate).all()
        raw=candidate.view(torch.int16).numpy().tobytes()
        return torch.frombuffer(bytearray(raw),dtype=torch.bfloat16).view_as(self.base)
    @contextlib.contextmanager
    def apply(self,w):
        assert digest(self.w)==self.pin
        try:
            assert w.shape==self.base.shape and w.dtype==torch.bfloat16 and torch.isfinite(w).all()
            self.w.copy_(w)
            assert digest(w)==digest(self.w)
            yield
        finally:
            self.w.copy_(self.base)
            assert digest(self.w)==self.pin
    @torch.no_grad()
    def score(self,rows,targets,words,nll,bs=64):
        target=words[np.asarray(targets)]
        res=[]
        for j in range(0,len(rows[0]),bs):
            res.append(self.logits(tuple(t[j:j+bs] for t in rows)).argmax(-1).numpy())
        out=np.concatenate(res)
        n=len(targets)
        good=out[:n]==target
        bad=np.isin(out[n:],words)
        total,count=self.nll(nll,bs)
        return dict(hit=float(good.mean()),fp=float(bad.mean()),right=int(good.sum()),pos=n,
            false=int(bad.sum()),neg=len(bad),nll=total/count,tokens=count,top=sha(out.tobytes()))
    @torch.no_grad()
    def nll(self,z,bs=64):
        s=0.
        for j in range(0,len(z[0]),bs):
            if j%1024==0:check()
            row=tuple(t[j:j+bs] for t in z)
            y=self.logits(row)
            s+=float(torch.nn.functional.cross_entropy(y,row[-1],reduction='none').double().sum())
        return s,len(z[0])
def smoke():
    model=Net()
    t=['A word to test','The next token in an unrelated sentence is','An ordinary phrase.']
    a=model.extract(t)
    b=model.extract(t,True)
    v=model.sample(a,t[0])
    assert v['same_top']
    pr=model.proposed(np.ones((model.d,1))*.0002,np.ones((1,model.h)),1.)
    try:
        with model.apply(pr):
            assert digest(model.w)!=model.pin
            raise RuntimeError('test')
    except RuntimeError as e:assert str(e)=='test'
    assert v==model.sample(a,t[0])
    r=dict(meta=model.meta,sample=v,training_residual=[float((model.residual(z)-z[2]).abs().max()) for z in [a,b]],
       full={k:model.token(k) for k in [' ladder',' kettle',' silver',' paint',' violin',' trumpet',' anchor']},rollback=True)
    store('smoke.json',pack(r))
    print(pack(r).decode())
if __name__=='__main__':smoke()
