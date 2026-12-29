"""Standalone public-domain byte prediction reference. Never write text or model weights."""
import base64, hashlib, io, json, math, platform, re, time, urllib.request, zlib
from pathlib import Path

SOURCE = 'https://www.gutenberg.org/cache/epub/11/pg11.txt'
PIN = '01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e'
SIZES = [12001,11546,9876,14643,12885,14754,13865,14499,13728,12423,11170,12470]
import struct
SCHEDULE=[(seed,32,'C')for seed in (2963,2965,2967)]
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
                if calls==399:
                    short[seed]=b''.join(w.detach().numpy().astype('<f4').tobytes()for w in model.parameters())
                opt.step()
                calls+=1
                count+=y.numel()
            for col,ref in ((xs,a[:,:-1]),(ys,a[:,1:])):
                buf=b''.join(col)
                require(buf==ref.astype('<i8').tobytes(),'reassemble')
                canonical.update(buf)
        if step%25==0:
            bank.setdefault(seed,[]).append(b''.join(w.detach().numpy().astype('<f4').tobytes() for w in model.parameters()))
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

"""Per-piece reversible transport for a pinned pair of little-endian FP32 states."""
import struct,zlib,hashlib
def valid(ok):
    if not ok:raise ValueError('codec consistency')
def plane(b):
    valid(len(b)%4==0)
    return b''.join(b[i::4] for i in range(4))
def undo(b):
    n=len(b)//4
    valid(n*4==len(b))
    out=bytearray(len(b))
    for i in range(4):out[i::4]=b[i*n:(i+1)*n]
    return bytes(out)
def combine(a,b,k,reverse=False):
    valid(len(a)==len(b) and len(a)%4==0 and k in (3,4))
    if k==3:
        return (int.from_bytes(a,'little')^int.from_bytes(b,'little')).to_bytes(len(a),'little')
    fmt='<%dI'%(len(a)//4)
    return struct.pack(fmt,*[(x+y if reverse else y-x)&0xffffffff for x,y in zip(struct.unpack(fmt,a),struct.unpack(fmt,b))])
def variants(a,b):
    valid(0<len(b)<=4096 and len(a)==len(b))
    return [b,zlib.compress(b,6),zlib.compress(plane(b),6)]+[zlib.compress(plane(combine(a,b,k)),6)for k in (3,4)]
def decode(a,k,data):
    valid(k in range(5))
    b=zlib.decompress(data)if k else data
    if k>=2:b=undo(b)
    if k>=3:b=combine(a,b,k,True)
    valid(len(b)==len(a))
    return b

"""Byte-plane reconstruction with unsigned modular arithmetic."""
import zlib
def vector(np,old,rows):
    result=bytearray()
    for a,(k,body) in zip(old,rows,strict=True):
        b=zlib.decompress(body) if k else body
        if k>=2:
            w=np.frombuffer(b,dtype=np.uint8).reshape(4,-1).T.copy().view('<u4').reshape(-1)
            if k>=3:
                base=np.frombuffer(a,dtype='<u4')
                op=np.bitwise_xor if k==3 else np.add
                op(w,base,out=w)
            b=w.tobytes()
        result.extend(b)
    return bytes(result)

def split(b):return [b[i:i+4096]for i in range(0,len(b),4096)]
def choose(groups,n):
    return [(i,g[i])for g in groups for i in [min(range(n),key=lambda k:len(g[k]))]]
def restore(parts,items):return b''.join(decode(a,k,x)for a,(k,x)in zip(parts,items,strict=True))
def sparse_pair(group,a,b,np,methods):
    import zlib,struct
    def ok(x):
        if not x:raise ValueError('pair')
    def p4(b):return b''.join(b[i::4]for i in range(4))
    def join4(b):
        r=bytearray(len(b));n=len(b)//4
        for j in range(4):r[j::4]=b[j*n:(j+1)*n]
        return bytes(r)
    n=len(a)//4
    ok(len(a)==len(b)==n*4)
    cases=[]
    for start in range(0,len(b),4096):
        old=a[start:start+4096];new=b[start:start+4096];words=len(old)//4
        ids=[i for i in range(words)if old[4*i:4*i+4]!=new[4*i:4*i+4]]
        head=bytearray((words+7)//8)
        for i in ids:head[i//8]|=1<<(i%8)
        mask=bytes(head)
        pos=struct.pack('<%dH'%len(ids),*ids)
        vals=b''.join(new[4*i:4*i+4]for i in ids)
        wire=[mask+vals,pos+vals,zlib.compress(mask+p4(vals),6),zlib.compress(pos+p4(vals),6)]
        for i,p in enumerate(wire):
            x=zlib.decompress(p)if i>=2 else p
            if i%2:
                ok(len(x)%6==0)
                skip=(len(x)//6)*2
                at=[j for (j,)in struct.iter_unpack('<H',x[:skip])]
            else:
                skip=(words+7)//8
                at=[i for i in range(words)if x[i//8]>>(i%8)&1]
            body=join4(x[skip:])if i>=2 else x[skip:]
            out=bytearray(old)
            ok(at==ids and len(body)==len(at)*4)
            for j,k in enumerate(at):out[k*4:k*4+4]=body[j*4:j*4+4]
            ok(bytes(out)==new)
        existing=methods['variants'](old,new)
        for k,p in enumerate(existing):ok(methods['decode'](old,k,p)==new)
        lens=[len(x)for x in existing+wire]
        cases.append((len(ids),lens))
    ns=[c for c,t in cases]
    lens=[t for c,t in cases]
    prior=[min(t[:5])for t in lens];best=[min(t)for t in lens]
    return dict(key=group,changed=sum(ns),min_changed=min(ns),changed_pieces=sum(i>0 for i in ns),
        size=list(map(sum,zip(*lens))),first3=sum(min(t[:3])for t in lens),prior=sum(prior),
        sparse=sum(min(t[5:])for t in lens),best=sum(best),
        choices=''.join(str(t.index(min(t)))for t in lens),base=sha(a),target=sha(b))
bank={};short={}
def evaluate(r,np):
    methods=dict(c=dict(variants=variants),split=split,choose=choose,restore=restore)
    seeds=[2963,2965,2967]
    r['states']={str(k):list(map(sha,v))for k,v in bank.items()}
    r.update(cases=[],zlib=zlib.ZLIB_RUNTIME_VERSION)
    for i,seed in enumerate(seeds):
        for j in range(5):
            origin=seed if j<4 else seeds[(i+1)%3]
            r['cases'].append(sparse_pair([seed,origin,j*100],bank[origin][j],bank[seed][4],np,dict(variants=variants,decode=decode)))
        r['cases'].append(sparse_pair([seed,seed,399],short[seed],bank[seed][4],np,dict(variants=variants,decode=decode)))
    bank.clear()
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
    r['phase']='coding'
    evaluate(r,np)
    r['phase']='complete'
if __name__=='__main__':
    result={'python':platform.python_version(),'schema':'P519-control-v1'}
    try:run(result)
    except Exception as exc:
        result.update(error=type(exc).__name__,reason=str(exc) if isinstance(exc,ValueError) and exc.args[0] in ('edition','chapters','reload','evaluation') else None)
    with open('control519.b64','xb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(result,allow_nan=False,separators=(',',':')).encode(),9)))
