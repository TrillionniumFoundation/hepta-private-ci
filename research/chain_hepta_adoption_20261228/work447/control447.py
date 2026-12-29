"""Standalone public-domain byte prediction reference. Never write text or model weights."""
import base64, hashlib, io, json, math, platform, re, time, urllib.request, zlib
from pathlib import Path

SOURCE = 'https://www.gutenberg.org/cache/epub/11/pg11.txt'
PIN = '01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
SIZES = [12001,11546,9876,14643,12885,14754,13865,14499,13728,12423,11170,12470]
SCHEDULE = [(seed,32,400,100,milli) for seed in (2931,2932,2933) for milli in (3,10)]
SCHEDULE += [(2931,32,1200,100,3)]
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

def trial(data,descriptor,config):
    import numpy as np, torch
    from torch import nn
    seed,width,steps,period,milli=config
    torch.manual_seed(seed)
    # A two-layer recurrent byte predictor with no dropout.
    model=nn.ModuleList([nn.Embedding(256,width),nn.GRU(width,width,2,batch_first=True),nn.Linear(width,256)])
    def identity():
        return sha(b''.join(w.detach().numpy().astype('<f4').tobytes() for w in model.parameters()))
    def losses(x):
        z=torch.from_numpy(x.astype('int64'))
        y=model[2](model[1](model[0](z[:,:-1]))[0])
        return nn.functional.cross_entropy(y.flatten(0,1),z[:,1:].flatten(),reduction='none').view(z.shape[0],-1)
    @torch.no_grad()
    def scoring(which):
        model.eval()
        full,tails=[],[]
        for key in which:
            a=data[key]
            for j in range(0,len(a)-1,64):
                row=a[j:j+65]
                (full if len(row)==65 else tails).append(row)
        batches=[np.stack(full[j:j+8])for j in range(0,len(full),8)]+[x.reshape(1,-1) for x in tails]
        sums=[]
        chunks=[]
        for x in batches:
            v=losses(x)
            sums.append(float(v.sum()))
            chunks.extend(v.mean(1).tolist())
        n=sum(len(data[i])-1 for i in which)
        ref=sum(sums)/n
        require(math.isfinite(ref),'evaluation')
        return dict(nll=ref,n=n,groups=sums,means=chunks)
    rng=np.random.default_rng(seed+100000)
    cum=np.cumsum([len(c)-64 for c in data[:8]])
    hot=[np.zeros(len(c)-1,dtype=np.int64)for c in data[:8]]
    tape=hashlib.sha256()
    opt=torch.optim.AdamW(model.parameters(),lr=milli/1000,weight_decay=0.001)
    v=[]
    best=None
    through400=None
    initial=identity()
    start=time.monotonic_ns()
    for step in range(steps+1):
        if step:
            model.train()
            examples=[]
            for pos in rng.integers(int(cum[-1]),size=8).tolist():
                tape.update(pos.to_bytes(4,'big'))
                idx=int(np.searchsorted(cum,pos,side='right'))
                off=pos-(int(cum[idx-1]) if idx else 0)
                examples.append(data[idx][off:off+65])
                hot[idx][off:off+64]+=1
            loss=losses(np.stack(examples)).mean(1).mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),5.0,error_if_nonfinite=True)
            opt.step()
        if step%period==0:
            validation=scoring([8,9])
            v.append([step,validation['nll']])
            if step==400:through400=(identity(),tape.hexdigest(),validation['nll'])
            if best is None or validation['nll']<best[0]:
                best=(validation['nll'],step,identity(),{k:w.detach().clone()for k,w in model.state_dict().items()})
    model.load_state_dict(best[-1])
    require(identity()==best[2] and initial!=best[2],'reload')
    test=scoring([10,11])
    hist=np.bincount(np.concatenate(hot)).tolist()
    return dict(spec=config,through400=through400,parameters=sum(w.numel()for w in model.parameters()),prefix=initial,
            selected=best[1],fingerprint=best[2],visits=hist,starts=tape.hexdigest(),
            seconds=(time.monotonic_ns()-start)*1e-9,validation=v,test=test)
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
        r['runs'].append(trial(data,r,cfg))
    r['phase']='complete'
if __name__=='__main__':
    result={'python':platform.python_version()}
    try:run(result)
    except Exception as exc:
        result.update(error=type(exc).__name__,reason=str(exc) if isinstance(exc,ValueError) and exc.args[0] in ('edition','chapters','reload','evaluation') else None)
    with open('control447.b64','xb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(result,allow_nan=False,separators=(',',':')).encode(),9)))
