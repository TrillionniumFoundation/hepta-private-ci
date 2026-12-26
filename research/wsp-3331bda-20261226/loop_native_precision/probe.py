"""Standalone LoopedWSP maze CPU probe. No data download, no parameter writes."""
import argparse
import os
import sys
import csv
import json
import math
import hashlib
import time
from itertools import islice
from collections import deque
from pathlib import Path

WEIGHTS = '0655b9a5209c52ade6b287ce3051fa0e8de076741c5f4e7cfdd53961319c77ae'
TRAIN = '25f9e39b5aee16967da41ba63b2d1d75cf608c2360d8a1419d827f9859dbafa0'
TRAIN_THREE = 'ea0b770ec8aad16233e27963c9e3955bba94e43327b12bb8184c18733ef2c1e5'
HEADS = ((1,0),(0,-1),(0,1),(-1,0))
SYMBOLS = '# SGo'
N = 900
BATCH = 3
LIMIT = 1800


def hashfile(path):
    with path.open('rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def read(root):
    path = root/'weights'/'networks'/'maze.npz'
    data = root/'train.csv'
    received=hashfile(data)
    if hashfile(path)!=WEIGHTS or received not in (TRAIN,TRAIN_THREE):
        raise ValueError('unexpected public input hash')
    with np.load(path,allow_pickle=False) as z:
        weights={}
        for key in sorted({k.rsplit('.',1)[0] for k in z.files}):
            array=np.zeros(tuple(z[key+'.shape'].astype(int)),dtype=np.float32)
            array.flat[z[key+'.idx'].astype(np.int64)] = z[key+'.val']
            weights[key]=array
    with data.open(newline='') as f:
        rows=[(r['question'],r['answer']) for r in islice(csv.DictReader(f),BATCH)]
    assert len(rows)==BATCH and all(len(q)==len(label)==N for q,label in rows)
    assert not weights['L0.Wq'][4:].any() and not weights['L0.Wk'][4:].any()
    assert not weights['L0.Wo'][:,:4].any() and not weights['L0.W2'][:,:4].any()
    assert not weights['L0.b2'][:4].any()
    assert np.all(weights['emb.char'][:4,:4]==weights['emb.char'][0,:4])
    return weights,rows,received


def edit(w,variant):
    changed={k:v.copy() for k,v in w.items()}
    if variant!='original':
        t=np.arange(30)-14
        for key,j in [('emb.row',1),('emb.col',2)]:
            changed[key][:30,j]=t
            changed[key][:30,3]=t*t-(112 if variant=='common36' else 0)
    if variant=='common36':
        for i,(dr,dc) in enumerate(HEADS):
            b=8*i
            m=changed['L0.Wq']
            m[1,b]=m[2,b+1]=72
            m[0,b],m[0,b+1],m[0,b+2]=72*dr,72*dc,-36
            m[:4,b+3]=(-448*36,-72*dr,-72*dc,-36)
            changed['L0.Wk'][0,b+3]=1
    return changed


class Ops:
    """The NumPy option is a separate storage emulator, never a PyTorch fallback."""
    def __init__(self,dtype,native):
        self.dtype=dtype
        self.native=native
        if native:
            self.low=torch.bfloat16 if dtype=='bf16' else torch.float16

    def tensor(self,x):
        return torch.from_numpy(np.ascontiguousarray(x)).to(dtype=self.low,device='cpu') if self.native else self.cast(x)

    def cast(self,x):
        if self.native:
            assert x.device.type=='cpu' and x.dtype==self.low
            return x
        x=np.asarray(x,dtype=np.float32)
        if self.dtype=='fp16':
            with np.errstate(over='ignore'):
                return x.astype(np.float16).astype(np.float32)
        u=x.view(np.uint32)
        return ((u+np.uint32(0x7fff)+((u>>16)&1))&np.uint32(0xffff0000)).view(np.float32)

    def host(self,x):
        return x.float().numpy() if self.native else x

    def permute(self,x,*axes):
        return x.permute(*axes).contiguous() if self.native else np.ascontiguousarray(x.transpose(axes))

    def mm(self,x,y):
        if self.native:
            v=torch.mm(x,y) if x.ndim==2 else torch.bmm(x,y)
        else:
            v=x@y
        return self.cast(v)

    def relu(self,x):
        return torch.relu(x) if self.native else np.maximum(x,0.)

    def score(self,q,k,method):
        if method=='addmm':
            if self.native:
                zero=torch.zeros((1,N),dtype=self.low,device='cpu')
                return self.cast(torch.addmm(zero,q,k.T,beta=0.,alpha=1/math.sqrt(8.)))
            return self.cast((q@k.T)/np.float32(math.sqrt(8.)))
        return self.cast(self.mm(q,k.T)/math.sqrt(8.))

    def softmax(self,score):
        if self.native:
            return self.cast(torch.softmax(score,dim=1))
        with np.errstate(under='ignore',invalid='ignore'):
            p=np.exp(score-score.max(1,keepdims=True))
            return self.cast(p/p.sum(1,keepdims=True))


def attention(op,w,h,method):
    q,k=(op.mm(h,w['L0.W'+name]) for name in ('q','k'))
    r,c=np.divmod(np.arange(N),30)
    all_scores=[]
    probs=[]
    goals=[]
    for j,(dr,dc) in enumerate(HEADS):
        b=slice(8*j,8*j+8)
        s=op.score(q[:,b],k[:,b],method)
        probs.append(op.softmax(s))
        all_scores.append(op.host(s))
        goals.append((r+dr).clip(0,29)*30+(c+dc).clip(0,29))
    a=torch.stack(probs) if op.native else np.stack(probs)
    matrix=np.vstack(all_scores)
    p=op.host(a).reshape(4*N,N)
    goal=np.concatenate(goals)
    i=np.arange(4*N)
    target=matrix[i,goal].copy()
    peak=matrix.max(1)
    valid=np.isfinite(peak)&np.isfinite(p).all(1)
    tied=(matrix==peak[:,None]).sum(1)>1
    on_target=target==peak
    matrix[i,goal]=-np.inf
    best_other=matrix.max(1)
    margin=target[valid]-best_other[valid]
    finite=margin[np.isfinite(margin)]
    matrix[i,goal]=target
    mass=p[i,goal]
    residual=p.copy()
    residual[i,goal]=0.
    good=valid&on_target&~tied
    report=dict(unique=int(good.sum()),tie=int((valid&on_target&tied).sum()),
                wrong=int((valid&~on_target).sum()),invalid=int((~valid).sum()),
                pos_inf=int(np.isposinf(matrix).sum()),neg_inf=int(np.isneginf(matrix).sum()),
                nan_prob_rows=int(np.isnan(p).any(1).sum()),
                margin=float(finite.min()) if len(finite) else None,
                unit_peak=int(((mass==1)&valid).sum()),
                max_tail=float(residual[valid].sum(1,dtype=np.float64).max()) if valid.any() else None,
                prob_sha=hashlib.sha256(p.tobytes()).hexdigest())
    assert sum(report[k] for k in ('unique','tie','wrong','invalid'))==4*N
    return a,report


def block(op,w,a,h):
    v=op.mm(h,w['L0.Wv']).reshape(BATCH,N,4,8)
    # All keys and all values. Batch the three puzzles along independent columns.
    packed=op.permute(v,2,1,0,3).reshape(4,N,BATCH*8)
    mix=op.mm(a,packed).reshape(4,N,BATCH,8)
    gathered=op.permute(mix,2,1,0,3).reshape(BATCH*N,32)
    u=op.cast(h+op.mm(gathered,w['L0.Wo']))
    r=op.relu(op.cast(op.mm(u,w['L0.W1'])+w['L0.b1']))
    return op.cast(op.cast(u+op.mm(r,w['L0.W2']))+w['L0.b2'])


def check(q,answer):
    def adj(i):
        r,c=divmod(i,30)
        for dr,dc in HEADS:
            if 0<=r+dr<30 and 0<=c+dc<30:
                yield i+30*dr+dc
    pos=q.index('S')
    goal=q.index('G')
    queue=deque([goal])
    reached={goal:0}
    while queue:
        j=queue.popleft()
        for t in adj(j):
            if q[t]!='#' and t not in reached:
                reached[t]=reached[j]+1
                queue.append(t)
    ref=list(q)
    x=pos
    while x!=goal:
        x=next(t for t in adj(x) if reached.get(t)==reached[x]-1)
        if x!=goal:
            ref[x]='o'
    ok=all(x==y or x==' ' and y=='o' for x,y in zip(q,answer))
    marks={j for j,t in enumerate(answer) if t in 'SGo'}
    visited={pos}
    start=pos
    while ok and pos!=goal:
        nearby=set(adj(pos))&marks
        new=nearby-visited
        if len(new)!=1 or len(nearby)!=(1 if pos==start else 2):
            ok=False
            break
        pos=new.pop()
        visited.add(pos)
    ok=ok and visited==marks and len(set(adj(goal))&marks)==1
    return int(ok),int(ok and len(visited)==reached[start]+1),int(''.join(ref)==answer)


def run_case(weights,rows,dtype,variant,method,native):
    t0=time.perf_counter()
    op=Ops(dtype,native)
    w={k:op.tensor(v) for k,v in edit(weights,variant).items()}
    rr,cc=np.divmod(np.tile(np.arange(N),BATCH),30)
    ch=np.array([SYMBOLS.index(t) for q,_ in rows for t in q])
    if native:
        rr,cc,ch=(torch.from_numpy(x.astype(np.int64)) for x in (rr,cc,ch))
    h=op.cast(op.cast(w['emb.row'][rr]+w['emb.col'][cc])+w['emb.char'][ch])
    a,geo=attention(op,w,h[:N],method)
    out=dict(geo=geo)
    if geo['invalid']:
        return dict(out,status='nonfinite_softmax',seconds=round(time.perf_counter()-t0,4))
    fixed=[0]*BATCH
    initial=op.host(h)[:,:4].copy()
    state_hash=hashlib.sha256()
    for t in range(1,LIMIT+1):
        following=block(op,w,a,h)
        host=op.host(following)
        if not np.isfinite(host).all():
            return dict(out,status='nonfinite_state',step=t,seconds=round(time.perf_counter()-t0,4))
        assert np.array_equal(host[:,:4],initial)
        if variant=='common36':
            state_hash.update(host[:,4:].astype('<f4',copy=False).tobytes())
        stable=(host==op.host(h)).reshape(BATCH,-1).all(1)
        for i,same in enumerate(stable):
            if fixed[i]:
                assert same
            elif same:
                fixed[i]=t
        h=following
        if all(fixed):
            break
    # Rebuild Q/K + softmax at the fixed point and execute one additional block.
    again,rechecked=attention(op,w,h[:N],method)
    assert geo==rechecked and np.array_equal(op.host(again),op.host(a))
    replay=np.array_equal(op.host(block(op,w,again,h)),op.host(h))
    assert not all(fixed) or replay
    logits=op.host(op.cast(op.mm(h,w['out.W'])+w['out.b']))
    if not np.isfinite(logits).all():
        return dict(out,status='nonfinite_logits',step=t)
    ids=logits.argmax(axis=1).reshape(BATCH,N)
    answers=[''.join(SYMBOLS[i] for i in row) for row in ids]
    checks=[check(q,ans) for (q,_),ans in zip(rows,answers)]
    valid,shortest,tie=(sum(v) for v in zip(*checks))
    out.update(status='fixed' if all(fixed) else 'cap',loops=fixed,fixed_replay=bool(replay),
               valid=valid,shortest=shortest,tie_rule=tie,
               exact=sum(int(a==label) for a,(_,label) in zip(answers,rows)),
               answer_sha=hashlib.sha256(''.join(answers).encode()).hexdigest(),
               seconds=round(time.perf_counter()-t0,4))
    if variant=='common36':
        out['trajectory_sha']=state_hash.hexdigest()
    return out


def probe(root,threads,native,extra):
    global np,torch
    for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
        os.environ[var]=str(threads)
    import numpy as np
    result=dict(script=hashfile(Path(__file__)),backend='torch_cpu' if native else 'numpy_storage_emulator',
                numpy=np.__version__,threads=threads,split='train',n=BATCH,weight_sha=WEIGHTS,
                train_prefix_sha=TRAIN_THREE,queries=4*N,cap=LIMIT,runs={})
    if native:
        try:
            import torch
        except ModuleNotFoundError:
            return dict(result,status='torch_unavailable')
        torch.set_num_threads(threads)
        torch.set_num_interop_threads(1)
        result.update(torch=str(torch.__version__),threads=torch.get_num_threads(),
                      interop=torch.get_num_interop_threads(),mkldnn=bool(torch.backends.mkldnn.enabled))
    weights,rows,input_hash=read(root)
    result.update(train_sha=input_hash,compact_input=input_hash==TRAIN_THREE)
    from contextlib import nullcontext
    jobs=[(d,m,'raw') for d in ('bf16','fp16') for m in ('original','shift','common36')]
    if extra:
        jobs.extend((d,m,'addmm') for d in ('bf16','fp16') for m in ('shift','common36'))
    with torch.inference_mode() if native else nullcontext():
        for d,m,s in jobs:
            try:
                value=run_case(weights,rows,d,m,s,native)
            except (RuntimeError,NotImplementedError,TypeError) as err:
                value=dict(status='operator_error',kind=type(err).__name__,
                           message=str(err).splitlines()[0][:140])
            result['runs'][d+'_'+m+'_'+s]=value
    result['status']='finished'
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',nargs='?',type=Path,default=Path('/tmp/loop-wsp-faa5fa4f'))
    parser.add_argument('--threads',type=int,choices=range(1,5),default=2)
    parser.add_argument('--numpy',action='store_true',help='explicit emulator, not a native run')
    parser.add_argument('--addmm',action='store_true',help='also test addmm with alpha=1/sqrt(8)')
    args=parser.parse_args()
    try:
        if not __debug__:
            raise RuntimeError('assertions required')
        result=probe(args.root.resolve(),args.threads,not args.numpy,args.addmm)
        raw=json.dumps(result,allow_nan=False,separators=(',',':'),sort_keys=True)
        if len(raw.encode('utf-8'))>=14000:
            raise RuntimeError('summary over limit')
    except Exception as err:
        raw=json.dumps(dict(status='probe_error',kind=type(err).__name__,message=str(err)[:180]))
    print(raw)
