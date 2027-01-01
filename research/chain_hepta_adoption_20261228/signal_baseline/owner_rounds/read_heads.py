"""Replay two recovered snapshots using only their frozen heads and held-out windows."""
import hashlib
import json
import struct
from pathlib import Path
import sys
import numpy as np


def need(x,k):
    if not x:
        raise ValueError(k)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def frame_bytes(v,manifest):
    need(len(v)==manifest['bytes'] and sha(v)==manifest['sha256'],'release')
    pieces=[sha(v[i:i+16384])for i in range(0,len(v),16384)]
    need(pieces==manifest['pieces'],'payload pieces')
    cursor=0
    for row in manifest['frames']:
        off=row['offset']
        need(off==cursor,'frame order')
        blob=v[off:off+row['bytes']]
        need(sha(blob)==row['sha256'],'frame')
        code,t,b,k,c,d,n=struct.unpack_from('<4sBBBBII',blob)
        need(code==b'SHR1' and (t,b)==(row['task'],row['fold']),'header')
        need((k,c)=={1:(4,19),2:(5,12)}[t] and d==144 and n==len(blob)-16,'layout')
        values=np.frombuffer(blob,dtype='<f8',offset=16)
        need(np.isfinite(values).all(),'finite')
        boundaries=np.cumsum([9,9,d,d,d*c,c])
        need(boundaries[-1]==len(values),'scalars')
        u,sd,m,s,w,a=np.split(values,boundaries[:-1])
        need((sd>0).all() and (s>0).all(),'scales')
        yield (t,b), (u,sd,m,s,w.reshape(d,c),a), row
        cursor+=len(blob)
    need(cursor==len(v),'frame coverage')


def score(data,fold,par,expected,compute):
    x,y,g=[data[key]for key in ('x','y','g')]
    mask=(g==1+2*fold)|(g==2+2*fold)
    u,sd,m,s,w,a=par
    z=(np.clip((x[mask]-u)/sd,-5,5)/5).astype('<f4')
    utest=sha(z.tobytes())
    need(utest==expected['input'],'held-out bytes')
    f=compute(z)
    scores=((f-m)/s)@w+a
    need(np.isfinite(scores).all(),'finite scores')
    p=scores.argmax(1)
    out=sha(p.astype('<i8').tobytes())
    need(out==expected['spectrum']['out'],'ordered predictions')
    label=y[mask]
    correct=p==label
    need(correct.sum()==expected['spectrum']['hits'],'hits')
    return dict(windows=len(label),hits=int(correct.sum()),input=utest,output=out,
        by_person=[[int(j),int(correct[g[mask]==j].sum()),int((g==j).sum())]for j in np.unique(g[mask])],
        by_class=[[int(correct[label==j].sum()),int((label==j).sum())]for j in range(w.shape[1])])


def verify(inputs,pins,sports,motion,reference,code):
    sys.path.insert(0,str(code.resolve()))
    from least import descriptors
    cases={i:(dict(np.load(directory/'windows.npz',allow_pickle=False)),read(reference/(name+'_least.json')))
           for i,(name,directory)in enumerate([('sports',sports),('motion',motion)],1)}
    previous=b''
    history=[]
    for v in (1,2,1):
        name='v%d.bin'%v
        body=(inputs/name).read_bytes()
        catalog=read(pins/(name+'.json'))
        if previous:
            need(previous.startswith(body)if v==1 else body.startswith(previous),'retained prefix')
        previous=body
        scores=[]
        keys=[]
        for (task,fold),par,meta in frame_bytes(body,catalog):
            keys.append((task,fold))
            data,ref=cases[task]
            expected=ref['measurements'][fold]
            result=score(data,fold,par,expected,descriptors)
            need(result['output']==meta['output'] and result['hits']==meta['hits'],'stage agreement')
            need(result['by_person']==expected['spectrum']['by_subject'] and
                 result['by_class']==expected['spectrum']['by_class'],'group agreement')
            result.update(task=task,fold=fold)
            scores.append(result)
        need(keys==[(t,j)for t in range(1,v+1)for j in range({1:4,2:5}[t])],'complete')
        history.append(dict(version=v,sha256=sha(body),scores=scores))
    need(history[0]==history[2] and history[0]['scores']==history[1]['scores'][:4],'old results')
    return history


if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
