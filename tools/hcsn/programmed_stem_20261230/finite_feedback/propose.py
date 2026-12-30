"""Freeze all label-free decisions. Only the downstream auditor reads feedback."""
from weights import *
from bounds import demand
from hashlib import sha1
import secrets,os
import numpy as np
from bilingual.cell import choose,ExactStream
from bilingual.lex import encode,LABELS
from action_field.field import predict_batch
APIN={'field.py':'9a5cb00699a04b0e60088ed62870aeaeb0214f4be787f3804ac8fc9a75dbc8aa',
      'parameters.py':'8d159ebb8f7cef4d7ec073f723cf5a5f06ee3cae2de88d9c5e86f935bbaf17b8',
      'WEIGHTS.json':'201cb698152ddf2dac230cb9e20d44cd02d177f20c9cf095a77ae69dca971989'}

def source(path,split):
    name='data_full.json'
    b=(Path(path)/name).read_bytes()
    obj=json.loads((HERE.parent/'cross_intent/SOURCES.json').read_bytes())['files'][0]
    demand(sha1(b'blob %d\0'%len(b)+b).hexdigest()==obj['sha'])
    data=json.loads(b)
    return data[split]+data['oos_'+split]

def classifier(texts,arms):
    """The representation of a union equals the entrywise maximum of its fragments."""
    parent=arms[0]
    parts=fields()
    addr={}
    for i,k in enumerate(GROUPS):
        for a,v in parts[k].items():
            addr.setdefault(a,[]).append((i,np.array(v)))
    out=np.full((65,len(texts)),-1,dtype='i1')
    used={}
    calls=0
    for line,s in enumerate(texts):
        x=encode(s,parent)
        w=tokens(s)
        dif={}
        for j in range(len(w)):
            for b in range(max(0,j-9),j+1):
                for k,val in addr.get(' '.join(w[b:j+1]),()):
                    if np.any(val>x[j]):
                        dif.setdefault(k,[]).append((j,val))
        relevant=sum(1<<k for k in dif)
        local={}
        for m in range(64):
            q=m&relevant
            if q not in local:
                mat=x.copy()
                for k,items in dif.items():
                    if q&(1<<k):
                        for pos,v in items:
                            mat[pos]=np.maximum(mat[pos],v)
                if q:
                    demand(np.array_equal(mat,encode(s,arms[q])))
                key=mat.astype('u1').tobytes()
                if key not in used:
                    demand(np.array_equal(mat,np.frombuffer(key,dtype='u1').reshape(-1,7)))
                    h=ExactStream().feed_scores(mat)
                    calls+=h.calls
                    used[key]=choose(mat,h.scores(),parent)
                local[q]=used[key]
            out[m,line]=local[q]
    out[64]=predict_batch(texts)
    return out,dict(matrices=len(used),lexical_clock_calls=calls)

def produce(path,split,dest,order=None):
    demand(split in ('train','val'))
    for k,p in APIN.items():
        demand(sha256((HERE.parent/'action_field'/k).read_bytes()).hexdigest()==p)
    arms,meta=programs()
    demand(meta==json.loads((HERE/'WEIGHTS.json').read_bytes()))
    texts=[x for x,_ in source(path,split)]
    y,stats=classifier(texts,arms)
    demand(y.min()>=-1 and y.max()<=6)
    b=y.tobytes()
    z=y//3
    diff=np.flatnonzero((z[1:]!=z[0]).any(0)).tolist()
    if order is None:
        order=diff[:]
        if split=='train':
            secrets.SystemRandom().shuffle(order)
    demand(sorted(order)==diff)
    with Path(dest).open('xb') as f:
        f.write(b)
    return dict(split=split,n=len(texts),stride=65,decisions=sha256(b).hexdigest(),
                projection='signed int8 [65,n] row major; floor division by three',
                candidates=meta['generations']+[digest(APIN)],order=order,
                stats=stats,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    replay=json.loads(Path(sys.argv[4]).read_bytes()) if len(sys.argv)>4 else None
    lock=produce(*sys.argv[1:4],order=None if replay is None else replay['order'])
    demand(replay is None or replay==lock)
    print(json.dumps(lock,sort_keys=True,indent=1))
