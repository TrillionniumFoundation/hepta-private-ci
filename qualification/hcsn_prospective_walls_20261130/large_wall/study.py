"""Run the preregistered final-wall-only network and attention comparator on one T4."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time
import urllib.request
import zipfile
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

D=448
C=256
LAYERS=4
T=21
BATCH=32
SEED=38071
CLOCK=85.0
ARMS=('full','transformer','off')
ROOT=Path(__file__).resolve().parent
REV='b08601e04326c79dfdd32d625aee71d232d685c3'
SOURCE={'train':'e83889baabc497075506f91975be5fac0d45c5290b6b20582c8cd1e853d0c9f7','validation':'204929b7ff9d6184953f867dedb860e40aa69c078fc1e54b3baaa8fb28511c4c','test':'5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91'}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def released_bytes(part):
    import pyarrow.parquet as pq
    url=f'https://huggingface.co/datasets/Salesforce/wikitext/resolve/{REV}/wikitext-2-raw-v1/{part}-00000-of-00001.parquet?download=true'
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=35) as r:raw=r.read()
            break
        except OSError:
            if attempt==2:raise
    if digest(raw)!=SOURCE[part]:raise ValueError('provider parquet mismatch')
    rows=pq.read_table(io.BytesIO(raw),columns=['text']).column(0).to_pylist()
    return b''.join((x if x.endswith('\n') else x+'\n').encode('utf-8') for x in rows)

def probabilities_three(p):
    p0,p1,p2=p.unbind(-1)
    a0,a1,a2=1-p0,1-p1,1-p2
    q0,q1,q2,q3=a0*a1,a0*p1,p0*a1,p0*p1
    return torch.stack([q0*a2,q0*p2,q1*a2,q1*p2,q2*a2,q2*p2,q3*a2,q3*p2],-1)

class Wall(nn.Module):
    def __init__(self,table):
        super().__init__()
        self.pre=nn.LayerNorm(D);self.after=nn.LayerNorm(D)
        self.ff=nn.Sequential(nn.Linear(D,4*D),nn.GELU(),nn.Linear(4*D,D))
        self.send=nn.Linear(D,6*C);self.receive=nn.Linear(C,D)
        self.register_buffer('table',table.clone().float().reshape(8,8))
    def boundary(self,x):
        b,t,_=x.shape
        h=self.after(x+self.ff(self.pre(x)))
        p=self.send(h).reshape(b,t,C,6).sigmoid()
        # At position t, bit j is drawn from the position t-(5-j). Missing bytes use p=1/2.
        padded=F.pad(p,(0,0,0,0,5,0),value=.5)
        called=torch.stack([padded[:,j:j+t,:,j] for j in range(6)],dim=-1)
        with torch.autocast(device_type=x.device.type,enabled=False):
            left=probabilities_three(called[...,:3].float());right=probabilities_three(called[...,3:].float())
            return ((left@self.table.float())*right).sum(-1)
    def forward(self,x):
        return self.receive(self.boundary(x))

class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.pre=nn.LayerNorm(D);self.after=nn.LayerNorm(D)
        self.qkv=nn.Linear(D,3*D);self.read=nn.Linear(D,D)
        self.ff=nn.Sequential(nn.Linear(D,4*D),nn.GELU(),nn.Linear(4*D,D))
    def forward(self,x):
        b,t,_=x.shape
        q,k,v=self.qkv(self.pre(x)).reshape(b,t,3,7,64).permute(2,0,3,1,4).unbind(0)
        h=F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).contiguous().reshape(b,t,D)
        y=x+self.read(h)
        return y+self.ff(self.after(y))

class Model(nn.Module):
    def __init__(self,arm,tables):
        super().__init__();self.embed=nn.Embedding(256,D);self.pos=nn.Parameter(torch.zeros(T,D))
        if arm=='transformer':
            self.blocks=nn.Sequential(*[Attention() for _ in range(LAYERS)])
        else:
            tb=(torch.tensor(tables[arm])-tables['center'])/tables['scale']
            self.blocks=nn.Sequential(*[Wall(tb) for _ in range(LAYERS)])
        self.norm=nn.LayerNorm(D);self.head=nn.Linear(D,256)
    def forward(self,x):
        return self.head(self.norm(self.blocks(self.embed(x)+self.pos[:x.shape[1]])))

def fingerprint(model):
    h=hashlib.sha256()
    for n,p in model.named_parameters():
        h.update(n.encode());h.update(p.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

@torch.no_grad()
def panel(model,partitions):
    model.eval();reports={}
    for name,rows in partitions.items():
        block=[]
        for enc in rows.split(32):
            xx=enc.long()
            with torch.autocast('cuda',dtype=torch.float16):out=model(xx[:,:-1])
            loss=F.cross_entropy(out.float().flatten(0,1),xx[:,1:].reshape(-1),reduction='none').reshape(-1,T)
            block.extend((loss.mean(1)/math.log(2)).cpu().tolist())
        reports[name]=dict(bpb=float(np.mean(block)),targets=len(block)*T,per_block_bpb=block)
    model.train();return reports

@torch.no_grad()
def causality(model,rows):
    x=rows[:2,:-1].long();errors=[]
    z=model(x)
    for i in [1,7,14,20]:
        altered=x.clone();altered[:,i:]=(altered[:,i:]+37)%256
        errors.append(float((model(altered)[:,:i]-z[:,:i]).abs().max().cpu()))
    if max(errors)>3e-5:raise ValueError('future token changed prefix')
    return errors

def run_arm(arm,tables,train,panels,archive):
    torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats();torch.manual_seed(SEED)
    rng=np.random.default_rng(SEED);torch.cuda.synchronize();origin=time.perf_counter()
    model=Model(arm,tables).cuda();initial=fingerprint(model)
    opt=torch.optim.AdamW(model.parameters(),lr=.0006,weight_decay=.01,fused=True)
    params=sum(v.numel() for v in model.parameters());core=sum(v.numel() for v in model.blocks.parameters())
    if not 9e6<core<11e6:raise ValueError('changed trunk size')
    elapsed=0.;steps=0;records={};inclock=False;losses=[];ids_h=hashlib.sha256()
    while elapsed<CLOCK:
        ids=rng.integers(0,len(train),size=BATCH);ids_h.update(np.asarray(ids,dtype='<i8').tobytes())
        batch=train[torch.from_numpy(ids).cuda()].long()
        torch.cuda.synchronize();start=time.perf_counter()
        opt.zero_grad(set_to_none=True)
        with torch.autocast('cuda',dtype=torch.float16):logits=model(batch[:,:-1])
        loss=F.cross_entropy(logits.float().flatten(0,1),batch[:,1:].reshape(-1));(loss*64).backward()
        grads=[p.grad for p in model.parameters() if p.grad is not None]
        if len(grads)!=len(list(model.parameters())):raise ValueError('unused trainable tensors')
        torch._foreach_mul_(grads,1/64)
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);opt.step()
        torch.cuda.synchronize();elapsed+=time.perf_counter()-start;steps+=1;losses.append(float(loss))
        labels=[]
        if steps in (16,64,256,1024):labels.append(str(steps))
        if elapsed>=75 and not inclock:labels.append('75s');inclock=True
        if elapsed>=CLOCK:labels.append('final')
        if labels:
            result=dict(step=steps,targets=steps*BATCH*T,optimizer_seconds=elapsed,training_index_sha256=ids_h.hexdigest(),mean_recent_training_loss=float(np.mean(losses)),evaluation=panel(model,panels))
            losses=[]
            for label in labels:records[label]=result
    moments=[v for state in opt.state.values() for k,v in state.items() if k in ('exp_avg','exp_avg_sq')]
    assert moments and all(m.is_cuda for m in moments) and all(p.is_cuda for p in model.parameters())
    assert len(moments)==2*len(list(model.parameters()))
    final=fingerprint(model);assert final!=initial
    forward_bound=causality(model,panels['validation'])
    compact={n:p.detach().cpu().half() if p.is_floating_point() else p.detach().cpu() for n,p in model.state_dict().items()}
    stream=io.BytesIO();torch.save(compact,stream);raw=stream.getvalue()
    archive.writestr(arm+'.pt',raw);compressed_sha=digest(raw)
    model.load_state_dict(compact);half_result=panel(model,panels)
    return dict(seed=SEED,weights=params,trunk=core,optimizer='all parameters fused AdamW, fp32 masters, fp16 autocast and fixed checked scaling',initial_sha256=initial,final_sha256=final,
        half_checkpoint_sha256=compressed_sha,half_checkpoint_bytes=len(raw),half_reload_bpb={k:v['bpb'] for k,v in half_result.items()},cuda_moment_tensors=len(moments),cuda_peak_bytes=torch.cuda.max_memory_allocated(),prefix_error=forward_bound,
        cold_setup_fit_and_all_evaluations_seconds=time.perf_counter()-origin,points=records)

def study(tables,manifest):
    if not torch.cuda.is_available() or 'T4' not in torch.cuda.get_device_name():raise RuntimeError('real requested NVIDIA T4 unavailable')
    torch.set_num_threads(1);tic=time.perf_counter();data={};panels={};part_shas={}
    for part in ('train','validation','test'):
        raw=released_bytes(part);sha=digest(raw)
        if manifest['partitions'][part]['stream_sha256']!=sha:raise ValueError('canonical bytes changed')
        part_shas[part]=sha;blocks=torch.from_numpy(np.frombuffer(raw,dtype='uint8').copy()).unfold(0,T+1,T)
        if part=='train':data[part]=blocks.cuda()
        else:panels[part]=blocks[torch.linspace(0,len(blocks)-1,512).round().long()].cuda()
    report=dict(device=torch.cuda.get_device_name(),capability=torch.cuda.get_device_capability(),cuda=torch.version.cuda,torch=str(torch.__version__),amp='float16',dtype_master='float32',partitions=part_shas,source_setup_seconds=time.perf_counter()-tic,arms={})
    with zipfile.ZipFile('checkpoints.zip','w',compression=zipfile.ZIP_STORED) as archive:
        for arm in ARMS:
            report['arms'][arm]=run_arm(arm,tables,data['train'],panels,archive)
            print(arm,report['arms'][arm]['points']['final']['step'],flush=True)
    report['checkpoints_sha256']=digest(Path('checkpoints.zip').read_bytes());report['checkpoints_bytes']=Path('checkpoints.zip').stat().st_size
    report['total_seconds']=time.perf_counter()-tic
    Path('result.json').write_text(json.dumps(report,allow_nan=False)+'\n')
if __name__=='__main__':
    study(json.loads((ROOT/'tables.json').read_text()),json.loads((ROOT/'manifest.json').read_text()))
