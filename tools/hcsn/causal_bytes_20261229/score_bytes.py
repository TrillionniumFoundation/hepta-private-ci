"""A two-stage blind evaluation. Raw sequence is never serialized in metrics."""
import argparse
import hashlib
import json
import tempfile
import time
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from byte_model import HERE,SIZES,Native,check,digest,load,events,save,sha


def windows(path,split):
    raw=path.read_bytes()
    man=json.loads((HERE/'manifest.json').read_bytes())
    check(hashlib.sha256(raw).hexdigest()==man['original_sha256'],'book')
    full=[]
    tails=[]
    for ch in man['chapters']:
        data=raw[ch['offset']:ch['end']]
        check(hashlib.sha256(data).hexdigest()==ch['sha256'],'chapter')
        if ch['chapter'] not in man['splits'][split]: continue
        for j in range(0,len(data)-1,64):
            s=data[j:j+65]
            (full if len(s)==65 else tails).append((ch['chapter'],j,s))
    check(sum(len(r[2])-1 for r in full+tails)=={'test':23638,'validation':26149}[split],'targets')
    return full,tails


def metric(z,y):
    z=z.astype('d')
    nll=logsumexp(z,axis=-1)-np.take_along_axis(z,y[...,None],axis=-1)[...,0]
    return nll.sum(axis=1), (np.argmax(z,axis=-1)==y).sum(axis=1)


def summarize(rows):
    result={}
    for arm in rows[0]['nll']:
        n=sum(r['n'] for r in rows)
        hits=sum(r['hit'][arm] for r in rows)
        total=sum(r['nll'][arm] for r in rows)
        entropic=(logsumexp([2*r['nll'][arm]/r['n'] for r in rows])-np.log(len(rows)))/2
        result[arm]=dict(nll=total/n,bits_per_byte=total/n/np.log(2),hits=hits,
                         top1=hits/n,n=n,chunks=len(rows),entropic=entropic)
    return result


def score(size,path,split,op,dense=False,limit=None):
    start=time.monotonic()
    m,f,w=load(size,dense=dense)
    full,tails=windows(path,split)
    batches=[full[i:i+16] for i in range(0,len(full),16)]+[[r] for r in tails]
    if limit: batches=batches[:limit]
    rows=[]
    observed=set()
    for batch in batches:
        inp=np.stack([f.encode(r[2][:-1]) for r in batch])
        target=np.stack([np.frombuffer(r[2][1:],dtype='u1') for r in batch])
        observed.update(np.unique(inp).tolist())
        h,_=m.run(events(inp),native=op)
        # No language rules, next-token counts or residual interpolation after the HCSN.
        y=h@w.T
        z={'continuous':y,'rule_only':f.y[inp],
           'byte_only':f.y[np.stack([np.frombuffer(r[2][:-1],dtype="u1") for r in batch])]}
        per={tag:metric(v,target) for tag,v in z.items()}
        for j,(chapter,offset,chunk) in enumerate(batch):
            rows.append(dict(ch=chapter,offset=offset,n=len(chunk)-1,
               logit_sha=digest(y[j]),nll={k:float(x[j]) for k,(x,_) in per.items()},
               hit={k:int(x[j]) for k,(_,x) in per.items()}))
        print(len(rows),round(time.monotonic()-start,2),flush=True)
    check(op is None or op.report['pairs']==m.d*m.layers*sum(r['n'] for r in rows),'step count')
    return dict(size=size,split=split,dense=dense,limit=limit,manifest=sha(HERE/'manifest.json'),
       weights=digest(w),n_states=len(observed),summary=summarize(rows),windows=rows,
       seconds=time.monotonic()-start,hia=dict(op.report) if op else None)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('book',type=Path)
    p.add_argument('split',choices=('validation','test'))
    p.add_argument('--dense',action='store_true')
    p.add_argument('--batches',type=int)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    check(not args.out.exists(),'existing receipt')
    with tempfile.TemporaryDirectory() as tmp:
        r=score(args.size,args.book,args.split,Native(tmp),args.dense,args.batches)
        print(r['summary'])
        save(args.out,r)
