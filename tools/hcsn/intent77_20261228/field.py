"""Compile a typed, clock-conditioned semantic field in unused DCT modes."""
from hashlib import sha1
from pathlib import Path
import re
import numpy as np
from ..device_readout_20261228.emit import dig,basis,SIZES,emit,install
from ..standalone_20261228.hcsn import normalize,renewal

HERE=Path(__file__).resolve().parent
FIRST=773
PAIRS=np.array([(16*(i//4)+2*(i%4),16*(i//4)+2*(i%4)+1) for i in range(77)])
ROWS=PAIRS.ravel()
WIDTH=75


def require(ok,text):
    if not ok:
        raise ValueError(text)


def canonical(txt):
    return re.findall('[a-z0-9]+',txt.lower().replace("'","").replace('’',''))


def fetch(path,pin):
    b=path.read_bytes()
    require(sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==pin,'catalog digest')
    return b


def vocab():
    table={}
    terms={}
    for row in (HERE/'vocabulary.tsv').read_text().splitlines():
        key,forms=row.split('\t')
        require(key not in table,'duplicate concept')
        table[key]=len(table)
        for t in forms.split('|'):
            terms.setdefault(tuple(canonical(t)),set()).add(table[key])
    require(len(table)==73,'concept count')
    return table,terms


def features(queries):
    keys,terms=vocab()
    size=max(map(len,terms))
    x=np.zeros((len(queries),WIDTH))
    x[:,0]=1.
    for i,query in enumerate(queries):
        words=tuple(canonical(query))
        for start in range(len(words)):
            for stop in range(start+1,min(start+size,len(words))+1):
                for k in terms.get(words[start:stop],()):
                    x[i,k+1]=1.
        for a,b in [('atm','withdraw'),('cheque','cash')]:
            if x[i,1+keys[a]]:
                x[i,1+keys[b]]=1.
    x[:,-1]=np.sqrt(WIDTH-(x*x).sum(axis=1))
    return x


def rules():
    keys,_=vocab()
    score=np.zeros((77,WIDTH))
    rate=score.copy()
    for i,row in enumerate((HERE/'program.tsv').read_text().splitlines()):
        n,needed,extra=row.split('\t')
        core=needed.split()
        require(i==int(n) and len(core) in (1,2),'category')
        score[i,0]=-5*len(core)
        rate[i,0]=-2.5
        for k in core:
            score[i,1+keys[k]]=12 if len(core)==1 else 10
            rate[i,1+keys[k]]=4./len(core)
        for k in extra.split():
            name,value=k.split(':')
            pos=1+keys[name]
            require(score[i,pos]==0,'repeated modifier')
            score[i,pos]=int(value)
    require(i==76,'catalog size')
    score/=40.
    # Enumerating all binary choices is unnecessary for a linear program.
    low=score[:,0]+np.minimum(score[:,1:],0).sum(axis=1)
    high=score[:,0]+np.maximum(score[:,1:],0).sum(axis=1)
    require(low.min()>=-1 and high.max()<=1,'drive range')
    return np.stack([score,-score],axis=1),np.stack([rate,rate],axis=1)


def design(size,base,c):
    d=SIZES[size][0]
    U=c[:,FIRST:FIRST+WIDTH]
    scale=(d/WIDTH)**.5
    patch={}
    all_stats={}
    targets=rules()
    for name,tgt in zip(('drive','time'),targets,strict=True):
        w,b=base[name]
        before=w[ROWS].astype(float)
        target=tgt.reshape(154,-1).copy()
        target[:,0]-=b[ROWS]
        change=(target/scale-before@U)@U.T
        post=np.ascontiguousarray(before+change,dtype='<f4')
        effective=(post-before)
        residual=(post.astype(float)@U)*scale-target
        spill=effective@c[:,:FIRST]
        stats=dict(before=dig(before.astype('<f4')),after=dig(post),
                   changed=int((before!=post).sum()),size=post.size,
                   max_coefficient_error=float(abs(residual).max()),
                   max_protected_projection=float(abs(spill).max()))
        require(stats['max_coefficient_error']<=1.e-5 and
                stats['max_protected_projection']<=1.e-5,'field residual')
        patch[name]=post
        all_stats[name]=stats
    return patch,all_stats


def trunk(size,c,factors):
    stream=emit(size,c)
    project=next(stream)
    _,w,b=next(stream)
    install(w,factors)
    _,t,z=next(stream)
    return dict(drive=(w,b),time=(t,z),project=project[1:])


def apply(base,patch):
    for k in ('drive','time'):
        w,_=base[k]
        require(patch[k].shape==w[ROWS].shape and patch[k].dtype=='<f4','bad patch')
        w[ROWS]=patch[k]


def responses(frame,base):
    value=[]
    for key in ('drive','time'):
        w,b=base[key]
        drive=(normalize(frame)@w[ROWS].T+b[ROWS]).reshape(-1,77,2)
        value.append(np.ascontiguousarray(drive,dtype='<f4'))
    return value


def physical(x,c,base):
    key=((len(c)/WIDTH)**.5*x@c[:,FIRST:FIRST+WIDTH].T).astype('<f4')
    return responses(key,base)


def directly(x):
    return [np.ascontiguousarray((x@v.reshape(154,-1).T).reshape(-1,77,2),dtype='<f4')
            for v in rules()]


def paired(drive,time):
    n=len(drive)
    z=renewal(drive.reshape(n,1,154),time.reshape(n,1,154))[0].reshape(n,77,2)
    return z[:,:,0]-z[:,:,1]


def decide(scores):
    order=np.argsort(-scores,axis=1,kind='stable')
    idx=np.arange(len(scores))
    margin=scores[idx,order[:,0]]-scores[idx,order[:,1]]
    return order,margin
