"""Equal-parameter causal attention and adaptive recurrent SNN controls on real SHD events."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from time import perf_counter
import zipfile
import numpy as np
from scipy.linalg import solve
import torch
from torch import nn
from torch.nn import functional as F
from supervised import Hard,Model,predict,scores,SEEDS


class Classifier(nn.Module):
    def __init__(self,dim):
        super().__init__()
        self.head=nn.Linear(dim,20)
        self.register_buffer('mu',torch.zeros(dim))
        self.register_buffer('sd',torch.ones(dim))
    def forward(self,x):
        return 5*self.head((self.encode(x)-self.mu)/self.sd)


class Attention(Classifier):
    def __init__(self):
        super().__init__(16)
        self.input=nn.Linear(20,16)
        self.position=nn.Parameter(.02*torch.randn(48,16))
        self.blocks=nn.ModuleList([nn.TransformerEncoderLayer(16,4,58,activation='gelu',dropout=0.,batch_first=True,norm_first=True) for _ in range(2)])
        self.norm=nn.LayerNorm(16)
        self.register_buffer('causal',torch.ones((48,48),dtype=torch.bool).triu(1))
    def states(self,x):
        a=self.input(x)+self.position
        for layer in self.blocks:
            a=layer(a,src_mask=self.causal,is_causal=True)
        return self.norm(a)
    def encode(self,x):
        return self.states(x).mean(1)


class Recurrent(Classifier):
    def __init__(self):
        super().__init__(68)
        self.input=nn.Linear(20,68);self.recurrent=nn.Linear(68,68,bias=False)
        nn.init.orthogonal_(self.recurrent.weight,gain=.35)
        nn.init.constant_(self.input.bias,.4)
        self.leak=nn.Parameter(torch.full((68,),float(np.log(4))))
        self.theta=nn.Parameter(torch.full((68,),float(np.log(np.expm1(1.0)))))
        self.adaptation=nn.Parameter(torch.zeros(68));self.pool=nn.Parameter(torch.zeros(4))
    def states(self,x):
        v=x.new_zeros(len(x),68);s=torch.zeros_like(v);a=torch.zeros_like(v)
        leak=self.leak.sigmoid();th=F.softplus(self.theta);gain=.2*torch.sigmoid(self.adaptation);out=[]
        for c in self.input(x).unbind(1):
            v=leak*v+c+self.recurrent(s)-th*s-gain*a
            s=Hard.apply(v/th-1.);a=.9*a+s;out.append(s)
        return torch.stack(out,1)
    def encode(self,x):
        records=self.states(x).reshape(len(x),4,12,68).mean(2)
        return (records*self.pool.softmax(0)[None,:,None]).sum(1)


def warm(model,x,y):
    t=perf_counter();model.eval()
    with torch.no_grad():
        feats=torch.cat([model.encode(chunk) for chunk in x.split(48)]).cpu().numpy().astype(float)
    mu=feats.mean(0);std=np.maximum(feats.std(0),1e-5);new_std=np.maximum(std,.05)
    z=(feats-mu)/std;one=np.eye(20)[y]
    w=solve(z.T@z+np.eye(z.shape[1]),z.T@(one-one.mean(0)),assume_a='pos')
    with torch.no_grad():
        model.mu.copy_(torch.from_numpy(mu));model.sd.copy_(torch.from_numpy(new_std))
        model.head.weight.copy_(torch.from_numpy((w*(new_std/std)[:,None]).T))
        model.head.bias.copy_(torch.from_numpy(one.mean(0)))
    return perf_counter()-t


def shuffled(a,ids,part):
    result=np.empty_like(a)
    for i,n in enumerate(ids):
        seed=np.random.SeedSequence([81306,part,int(n)])
        result[i]=a[i,np.random.default_rng(seed).permutation(48)]
    return result


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('bank',type=Path)
    ap.add_argument('arm',choices=('adaptive','attention','prices','moments','hard_lif','residual_lif'))
    ap.add_argument('order',choices=('time','shuffle'));a=ap.parse_args();root=a.root
    torch.set_num_threads(1)
    d=np.load(root/'panels.npz');train=d['train_counts'];xe=d['test_counts']
    if a.order=='shuffle':
        train=shuffled(train,d['train_ids'],0);xe=shuffled(xe,d['test_ids'],1)
    train=np.log1p(train.astype(float));xe=np.log1p(xe.astype(float))
    mu=train.mean((0,1));sd=np.maximum(train.std((0,1)),.05)
    X=torch.tensor((train-mu)/sd,dtype=torch.float32);T=torch.tensor((xe-mu)/sd,dtype=torch.float32)
    label=d['train_label'].astype(int);y=torch.tensor(label,dtype=torch.int64)
    yt,sp=d['test_label'],d['test_speaker']
    results={};preds={};weights={};bank=json.loads(a.bank.read_text());known=np.load(root/'official_weights.npz')
    linear_ref=np.load(root/'pred_official.npz')
    for seed in SEEDS:
        torch.manual_seed(seed)
        adaptive=a.arm in ('attention','adaptive')
        def build():
            if a.arm=='attention':return Attention()
            if a.arm=='adaptive':return Recurrent()
            capsule={a.arm+'_'+k:known[a.order+'_'+a.arm+'_ridge_'+k] for k in ('mu','sd','w','b')}
            return Model(a.arm,bank,capsule)
        model=build();pcount=sum(v.numel() for v in model.parameters());assert pcount==7640
        timing=warm(model,X,label) if adaptive else 0.
        init=predict(model,T)
        err=abs(0) if adaptive else int(np.sum(init!=linear_ref[a.order+'_'+a.arm+'_ridge']))
        causality=None;spike_rate=None;hard_values=None
        if adaptive:
            with torch.no_grad():
                orig=T[:4].clone();modified=orig.clone();modified[:,24:]+=2
                states=model.states(orig);change=model.states(modified)
                causality=float((states[:,:24]-change[:,:24]).abs().max().item())
                assert causality<1e-6
                if a.arm=='adaptive':
                    hard_values=sorted(map(float,torch.unique(states).tolist()))
                    assert hard_values==[0.,1.]
                    spike_rate=float(states.mean().item())
        optimizer=torch.optim.Adam(model.parameters(),lr=.0025)
        stream=np.random.default_rng(seed).integers(0,len(X),(192,32),dtype=np.int64)
        checkpoints=[];start=perf_counter();model.train()
        for i,ix in enumerate(stream,1):
            optimizer.zero_grad(set_to_none=True)
            loss=F.cross_entropy(model(X[ix]),y[ix]);loss.backward()
            params=model.input.weight if adaptive else model.mixer.weight
            if i in (1,64,128,192):checkpoints.append([i,float(loss.item()),float(params.grad.norm())])
            nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step()
        elapsed=perf_counter()-start;pred=predict(model,T)
        raw=io.BytesIO();torch.save(model.state_dict(),raw);state=raw.getvalue();clone=build()
        clone.load_state_dict(torch.load(io.BytesIO(state),map_location='cpu',weights_only=True))
        assert np.array_equal(pred,predict(clone,T))
        final_hard=None
        if a.arm=='adaptive':
            with torch.no_grad():
                st=model.states(T[:48]);final_hard={'values':torch.unique(st).tolist(),'rate':float(st.mean())}
        key=str(seed);results[key]=dict(initial=scores(init,yt,sp),final=scores(pred,yt,sp),initial_hard_forward=hard_values,
            initial_probe_spike_rate=spike_rate,final_hard_probe=final_hard,causal_prefix_error=causality,
            warm_ridge_seconds=timing,fit_seconds=elapsed,initial_existing_ridge_disagreements=err if not adaptive else None,
            gradient_checkpoints=checkpoints,reload_disagreements=0,parameters=pcount,torch=str(torch.__version__),
            stream_sha256=hashlib.sha256(stream.astype('<i8').tobytes()).hexdigest(),weights_sha256=hashlib.sha256(state).hexdigest())
        preds[key]=pred;weights[key+'.pt']=state
        print(a.arm,a.order,seed,elapsed,results[key]['final'],flush=True)
    stem=f"extended_{a.arm}_{a.order}"
    np.savez_compressed(root/(stem+'_pred.npz'),**preds)
    with zipfile.ZipFile(root/(stem+'_weights.zip'),'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)
    (root/(stem+'.json')).write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
