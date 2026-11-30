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
ARMS=('full','transformer','off','lif')
ROOT=Path.cwd()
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

class LIFBlock(nn.Module):
    """Hard 0/1 forward spikes with sigmoid surrogate gradient and detached threshold reset."""
    def __init__(self):
        super().__init__()
        self.pre=nn.LayerNorm(D)
        self.after=nn.LayerNorm(D)
        self.ff=nn.Sequential(nn.Linear(D,4*D),nn.GELU(),nn.Linear(4*D,D))
        self.send=nn.Linear(D,896)
        self.receive=nn.Linear(896,D)

    def spikes(self,x):
        drive=self.send(self.after(x+self.ff(self.pre(x)))).float()
        voltage=torch.zeros_like(drive[:,0]);items=[]
        for current in drive.unbind(1):
            voltage=.8*voltage+current
            hard=(voltage>=1.).to(voltage.dtype)
            soft=torch.sigmoid(4*(voltage-1.))
            event=hard+(soft-soft.detach())
            voltage=voltage-hard.detach()
            items.append(event)
        return torch.stack(items,dim=1)

    def forward(self,x):
        return self.receive(self.spikes(x))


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
        if arm=='lif':
            self.blocks=nn.Sequential(*[LIFBlock() for _ in range(LAYERS)])
        elif arm=='transformer':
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

def run_arm(arm,tables,train,panels):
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
        torch.cuda.synchronize();elapsed+=time.perf_counter()-start;steps+=1;losses.append(float(loss.detach()))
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
    file=Path(arm+'.pt');limit=32*1024*1024
    if len(raw)>=limit:raise RuntimeError('model exceeds provider per-file ceiling')
    file.write_bytes(raw);compressed_sha=digest(file.read_bytes())
    assert compressed_sha==digest(raw)
    del compact,stream,raw
    # Independent module instance and real file load, rather than copying the training module.
    fresh=Model(arm,tables).cuda()
    fresh.load_state_dict(torch.load(file,map_location='cpu',weights_only=True))
    half_result=panel(fresh,panels)
    selected_gate=None
    if arm=='lif':
        with torch.no_grad():
            x=panels['validation'][:2,:-1].long()
            z=fresh.embed(x)+fresh.pos[:x.shape[1]];rates=[]
            for layer in fresh.blocks:
                b=layer.spikes(z);assert torch.all((b==0)|(b==1))
                rates.append(float(b.mean()));z=layer.receive(b)
            selected_gate=rates
    return dict(seed=SEED,weights=params,trunk=core,optimizer='all parameters fused AdamW, fp32 masters, fp16 autocast and fixed checked scaling',initial_sha256=initial,final_sha256=final,
        half_checkpoint_sha256=compressed_sha,half_checkpoint_bytes=file.stat().st_size,hard_spike_fractions=selected_gate,half_reload_bpb={k:v['bpb'] for k,v in half_result.items()},cuda_moment_tensors=len(moments),cuda_peak_bytes=torch.cuda.max_memory_allocated(),prefix_error=forward_bound,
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
    import resource
    report['rlimit_fsize']=list(resource.getrlimit(resource.RLIMIT_FSIZE))
    report['checkpoint_format']='one separate fp16 state_dict per arm; SHA verifies serialized disk bytes'
    report['arms_order']=list(ARMS)
    for arm in ARMS:
        report['arms'][arm]=run_arm(arm,tables,data['train'],panels)
        print(arm,report['arms'][arm]['points']['final']['step'],flush=True)
        # Incremental atomic scores survive a later arm failure while explicitly remaining incomplete.
        tmp=Path('result.partial.json');tmp.write_text(json.dumps(dict(report,completed_arms=list(report['arms'])),allow_nan=False)+'\n');tmp.replace('result.json')
    report['completed_arms']=list(report['arms'])
    report['total_seconds']=time.perf_counter()-tic
    Path('result.json').write_text(json.dumps(report,allow_nan=False)+'\n')
study({'quote_sha256': 'c7f89ee465ddb2fb87fd1ccb0bacf51d5d85e5f0cd831338c004451826247659', 'full': [-0.2801747141310364, 0.1786042209640084, -0.19157156295367608, 0.22645583912319628, -0.27239141688001905, 0.1867181415776859, -0.21445112077602183, 0.21970890472911658, -0.27952076737828796, 0.17934687480898917, -0.18428787672632588, 0.22823302537191972, -0.2744643116361782, 0.18470266470588081, -0.2169627252471223, 0.21883597120501683, -0.2801046735413597, 0.1786843490075855, -0.18953106839033437, 0.22696911378562676, -0.2718275143343734, 0.1872498951042871, -0.21852606243593808, 0.2182768738102929, -0.2796785879210614, 0.17916876302283843, -0.19539130613328246, 0.2254605948954711, -0.27470500234987016, 0.18446224000730418, -0.2072909875974288, 0.2220389811952293, -0.2801570146170382, 0.17862448300772266, -0.19074376214518884, 0.22666556828221712, -0.272214791914895, 0.18688543762666066, -0.21590977100071687, 0.2192056626023414, -0.27947479946737275, 0.1793986204313668, -0.18280205866533855, 0.22857751346901675, -0.27482110775263613, 0.18434577304710376, -0.21648767994405926, 0.21900343482029216, -0.2801262132017372, 0.1786597222385245, -0.19148321550464847, 0.22647832136297041, -0.2727555399146779, 0.18637109549482814, -0.2111022087472122, 0.22082677790894692, -0.27971126079535763, 0.17913180107709967, -0.19606664292323633, 0.22527978087158984, -0.27382587370589573, 0.18533383707707662, -0.20989736825006663, 0.22121668448028378], 'off': [-0.28017563163573794, 0.17860317037611914, -0.19394075404464645, 0.22584396372246576, -0.2726101072426062, 0.18651005725055042, -0.21301611081792265, 0.22019418755034886, -0.2795420254880968, 0.17932292459266744, -0.1872565617617618, 0.22752687887691603, -0.27433557213222576, 0.1848307027196323, -0.21885463912514325, 0.21815778026405158, -0.2801160461618095, 0.1786713481093577, -0.19239286462885546, 0.22624569723306326, -0.2721280052934558, 0.18696739196117268, -0.21658296250577316, 0.21896993514779117, -0.2796679258630731, 0.1791808181582098, -0.19747679497183465, 0.22489735502637956, -0.274854679943132, 0.18431203661383458, -0.21136559760557125, 0.22074069394673146, -0.28016532141372064, 0.17861497468464171, -0.1933812666199017, 0.22599003742962467, -0.2724810426419735, 0.1866329892703588, -0.2140546243546616, 0.21984394915649047, -0.27950697472063935, 0.17936240732867587, -0.18613046757904675, 0.2277975926577296, -0.27461710307382997, 0.18455020057135382, -0.218653300524008, 0.21823082208632003, -0.2801284784922165, 0.17865713150309231, -0.1937604898186858, 0.22589113597349636, -0.27294574617916095, 0.18618864584786754, -0.210410900798138, 0.22105126923871302, -0.27972317995039936, 0.17911830970012993, -0.19937827260116472, 0.22437098996071514, -0.2742043136493992, 0.18496084708908905, -0.21108527637236815, 0.22083230147619326], 'center': -0.018242781872967247, 'scale': 0.22322982228414212, 'raw_cut_difference_linf': 0.0040746100081424375}, {'partitions': {'test': {'exact_train_match_blocks': 19, 'full_blocks': 20142, 'rows': 4358, 'source_bytes': 732610, 'source_sha256': '5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91', 'stream_sha256': '7952b062817620ac99b47296dc945942b55068d0e85baf1f95f300c7ad1480ef', 'targets': 1289088, 'unique_bytes': 178, 'utf8_bytes': 1289123}, 'train': {'full_blocks': 170746, 'rows': 36718, 'source_bytes': 6357543, 'source_sha256': 'e83889baabc497075506f91975be5fac0d45c5290b6b20582c8cd1e853d0c9f7', 'stream_sha256': '57f3eb280cfe78d8cebe3aa76d7416607845416e22464dd9709ccb487f8d7b92', 'targets': 10927744, 'unique_bytes': 193, 'utf8_bytes': 10927796}, 'validation': {'exact_train_match_blocks': 40, 'full_blocks': 17899, 'rows': 3760, 'source_bytes': 657209, 'source_sha256': '204929b7ff9d6184953f867dedb860e40aa69c078fc1e54b3baaa8fb28511c4c', 'stream_sha256': 'fbf387067edf87fc0f11e8cc1708be8ff6c944f6eeb98c1e34140c8a95629a00', 'targets': 1145536, 'unique_bytes': 169, 'utf8_bytes': 1145547}}, 'release': 'Salesforce/wikitext wikitext-2-raw-v1', 'revision': 'b08601e04326c79dfdd32d625aee71d232d685c3'})
