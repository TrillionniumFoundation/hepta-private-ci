"""Standalone public-domain byte prediction reference. Never write text or model weights."""
import base64, hashlib, io, json, math, platform, re, time, urllib.request, zlib
from pathlib import Path

SOURCE = 'https://www.gutenberg.org/cache/epub/11/pg11.txt'
PIN = '01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
SIZES = [12001,11546,9876,14643,12885,14754,13865,14499,13728,12423,11170,12470]
import struct
SCHEDULE=[(2963,29,'A')]+[(seed,32,mode) for seed,order in zip([2963,2965,2967],['ABC','BCA','CAB'])for mode in order]
def sha(x):return hashlib.sha256(x).hexdigest()
def require(value,name):
    if not value:raise ValueError(name)
def book(record):
    record['phase']='source'
    if Path('pg11.txt').is_file():
        b=Path('pg11.txt').read_bytes()
        record['retrieval']='provided'
    else:
        with urllib.request.urlopen(SOURCE,timeout=28) as f:
            b=f.read(1000001)
        record['retrieval']='official'
    record['source_bytes'],record['source']=len(b),sha(b)
    require(sha(b)==PIN and len(b)==174311,'edition')
    indices=[m.start() for m in re.finditer(rb"^CHAPTER [IVXLCDM]+\.[ \t]*\r?$",b,re.M)]
    indices.append(re.search(rb"^\*\*\* END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK",b,re.M).start())
    chunks=[b[l:r] for l,r in zip(indices,indices[1:])]
    require(list(map(len,chunks))==SIZES,'chapters')
    record['chapters']=[sha(x) for x in chunks]
    return chunks

def trial(data,seed,width,mode):
    import numpy as np, torch
    from torch import nn
    torch.manual_seed(seed)
    model=nn.ModuleList([nn.Embedding(256,width),nn.GRU(width,width,2,batch_first=True),nn.Linear(width,256)])
    opt=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.001)
    def identity():
        return sha(b''.join(w.detach().numpy().astype('<f4').tobytes() for w in model.parameters()))
    def loss(x,y):
        logits=model[2](model[1](model[0](x))[0])
        return nn.functional.cross_entropy(logits.flatten(0,1),y.flatten(),reduction='none').view(y.shape)
    @torch.no_grad()
    def score(ch):
        model.eval()
        full,short=[],[]
        for i in ch:
            a=data[i]
            for k in range(0,len(a)-1,256):
                w=a[k:k+257]
                (full if len(w)==257 else short).append(w)
        batches=[np.stack(full[q:q+8])for q in range(0,len(full),8)]+[v.reshape(1,-1)for v in short]
        count=0
        cost=0.
        for b in batches:
            x=torch.from_numpy(b[:,:-1].astype(np.int64))
            y=torch.from_numpy(b[:,1:].astype(np.int64))
            z=loss(x,y)
            cost+=float(z.sum())
            count+=z.numel()
        require(count==sum(len(data[i])-1 for i in ch) and math.isfinite(cost),'scoring')
        return cost/count
    rng=np.random.default_rng(seed+100000)
    end=np.cumsum([len(c)-256 for c in data[:8]])
    require(int(end[-1])==102021,'positions')
    starts=hashlib.sha256()
    locations=hashlib.sha256(b'PG11-position-v1\0'+bytes.fromhex(PIN))
    canonical=hashlib.sha256()
    raw=hashlib.sha256()
    row=dict(seed=seed,mode=mode,name='gru'+str(width),parameters=sum(p.numel() for p in model.parameters()),
        initial=identity(),starts_prefixes=[],validation=[],train_log=[])
    calls=0
    count=0
    best=None
    wall=time.perf_counter_ns()
    cpu=time.process_time_ns()
    for step in range(101):
        if step:
            model.train()
            batch=[]
            for lane,p in enumerate(rng.integers(int(end[-1]),size=8).tolist()):
                starts.update(struct.pack('>I',p))
                j=int(np.searchsorted(end,p,side='right'))
                off=p-(int(end[j-1]) if j else 0)
                locations.update(struct.pack('>IBBII',step,lane,j+1,off,256))
                batch.append(data[j][off:off+257])
            a=np.stack(batch).astype(np.int64)
            length=256 if mode=='A' else 64
            group=8 if mode!='B' else 32
            xx=a[:,:-1].reshape(-1,length)
            yy=a[:,1:].reshape(-1,length)
            xs,ys=[],[]
            for j in range(0,len(xx),group):
                x=torch.from_numpy(xx[j:j+group].copy())
                y=torch.from_numpy(yy[j:j+group].copy())
                for col,b in ((xs,x),(ys,y)):
                    v=b.numpy().astype('<i8').tobytes()
                    raw.update(v)
                    col.append(v)
                z=loss(x,y).mean()
                require(bool(torch.isfinite(z)),'loss')
                opt.zero_grad(set_to_none=True)
                z.backward()
                norm=nn.utils.clip_grad_norm_(model.parameters(),5.,error_if_nonfinite=True)
                opt.step()
                calls+=1
                count+=y.numel()
            for col,ref in ((xs,a[:,:-1]),(ys,a[:,1:])):
                buf=b''.join(col)
                require(buf==ref.astype('<i8').tobytes(),'reassemble')
                canonical.update(buf)
        if step%25==0:
            validation=score([8,9])
            row['validation'].append([step,validation])
            if step:
                row['starts_prefixes'].append(starts.hexdigest())
                row['train_log'].append([step,float(z.detach()),float(norm)])
            if best is None or validation<best[0]:
                best=(validation,step,identity(),{k:v.detach().clone()for k,v in model.state_dict().items()})
    model.load_state_dict(best[3])
    require(identity()==best[2] and count==204800,'reload')
    row.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu,selected=best[1],
        final=best[2],calls=calls,updates=calls,targets=count,canonical_xy=canonical.hexdigest(),
        raw_xy=raw.hexdigest(),starts=starts.hexdigest(),locations=locations.hexdigest())
    row['test']=score([10,11])
    return row
def run(r):
    chunks=book(r)
    r['phase']='runtime'
    import torch, numpy as np
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    r.update(numpy=np.__version__,torch=torch.__version__,threads=torch.get_num_threads())
    data=[np.frombuffer(c,dtype=np.uint8) for c in chunks]
    counts=np.full((256,256),.1)
    for a in data[:8]:np.add.at(counts,(a[:-1],a[1:]),1)
    loss=-np.log(counts/counts.sum(1,keepdims=True))
    r['bigram']=sum(float(loss[a[:-1],a[1:]].sum())for a in data[10:])/23638
    r['runs']=[]
    for cfg in SCHEDULE:
        r['phase']='fit-'+str(len(r['runs']))
        r['runs'].append(trial(data,*cfg))
    r['phase']='complete'
if __name__=='__main__':
    result={'python':platform.python_version(),'schema':'P467-cloud-v1'}
    try:run(result)
    except Exception as exc:
        result.update(error=type(exc).__name__,reason=str(exc) if isinstance(exc,ValueError) and exc.args[0] in ('edition','chapters','reload','evaluation') else None)
    with open('control467.b64','xb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(result,allow_nan=False,separators=(',',':')).encode(),9)))
