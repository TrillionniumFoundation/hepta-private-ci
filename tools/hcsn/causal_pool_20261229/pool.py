"""Transfer only evidence about edit strengths. Primary arms do not see live labels."""
from pathlib import Path
import sys
import hashlib
import argparse
import tempfile
import json
import time
import numpy as np
from scipy.special import log_softmax,logsumexp

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT.parent/'causal_independent_20261229')]
from independent import checked_reserve,FROZEN,bounds
from adapt import Local,Family,check,digest,save,Native,write,paired

M='M1'


def span(raw,point):
    return [raw[k:k+65] for k in range(point,point+2048,64)]


def episodes(raw,old):
    if old:
        positions=[len(raw)*j//100 for j in (25,45,65)]
    else:
        region=bounds(raw)
        a,b=region['body_start'],region['body_end']
        positions=[a+(b-a)*j//100 for j in (16,35,55,75)]
        for j in positions:
            check(a<=j and j+4610<=b and all(abs(j-k)>=4610 for k in region['starts']),'previous')
        check(np.min(np.diff(positions))>=4610,'overlap')
    for j in positions: yield span(raw,j),span(raw,j+2561)


def document(folder,doc):
    data=(folder/doc['file']).read_bytes()
    check(hashlib.sha256(data).hexdigest()==doc['sha256'],'book')
    return data


def aggregate(f,path):
    prior=np.zeros((f.h.shape[0]-1,7))
    source=FROZEN()
    seen=set()
    for r in source:
        for support,queries in episodes(document(path,r),True):
            seen.update(row[:-1] for row in support+queries)
            laws=f.laws(M,f.support(support))
            x=f.view(queries)
            y=f.observe(queries)
            by_key=np.zeros_like(prior)
            np.add.at(by_key,x,np.log(laws[x,:,y]))
            prior+=by_key-by_key.mean(1,keepdims=True)
    return prior/len(source),seen


def teacher_weight(f,score):
    # All d impulse keys plus the protected silent key determine this matrix.
    row=np.ascontiguousarray((f.ih[:,1:]@score).T,dtype='<f4')
    actual=f.h@row.T
    check(max(np.abs(score-actual[1:]).max(),np.abs(actual[0]).max())<.0002,'policy write')
    return row,actual[1:].astype('d')


def combine(log_a,log_b,y):
    # All 256 probabilities are formed before observing each target.
    odds=np.full(2,-np.log(2))
    loss=0.
    alt=np.zeros(2)
    worst=np.zeros(2)
    for a,b,truth in zip(log_a,log_b,y,strict=True):
        mix=np.logaddexp(a+odds[0],b+odds[1])
        check(abs(np.exp(mix).sum()-1)<1e-10,'mixture')
        outcome=np.array([a[truth],b[truth]])
        loss-=mix[truth]
        alt-=outcome
        odds=log_softmax(odds+outcome)
        worst=np.maximum(worst,loss-alt)
    check(np.max(worst)<=np.log(2)+1e-8,'prefix protection')
    check(abs(loss+np.logaddexp(-alt[0],-alt[1])-np.log(2))<1e-8,'joint marginal')
    return dict(nll=float(loss/len(y)),max_excess=worst.tolist(),posterior=np.exp(odds).tolist())


def evaluate(f,op,raw,prior,seen,previous):
    t=Local(f,op)
    items=[]
    for j,(support,query) in enumerate(episodes(raw,False)):
        c=f.support(support)
        laws=f.laws(M,c)
        readout=t.read()
        target={'peer':prior,'local':readout['local'],'combined':prior+readout['local'],
                'reset':readout['reset']}
        outputs={}
        for name,s in target.items():
            if name=='local':
                row=t.w
                actual=s
            else:
                row,actual=teacher_weight(f,s)
            log_probs,record=write(f,M,c,laws,actual)
            outputs[name]=(log_probs,dict(policy=digest(row),**record))
        x=f.view(query)
        y=f.observe(query)
        scores={}
        for name,(p,receipt) in outputs.items():
            scores[name]=dict(nll=float(-p[x,y].mean()),**receipt)
        if not j:
            for a,b in [('reset','local'),('peer','combined')]:
                check(scores[a]==scores[b],'initial conditions')
        s0,s1=outputs['peer'][0][x],outputs['local'][0][x]
        scores['fixed']=dict(nll=float(np.log(2)-np.logaddexp(s0[np.arange(len(y)),y],
                                                               s1[np.arange(len(y)),y]).mean()))
        scores['sequential']=combine(s0,s1,y)
        if j<3: update=t.update(x,np.log(laws[x,:,y]))
        else: update=None
        checks=[b[:-1] for b in query]
        items.append(dict(episode=j+1,scores=scores,update=update,
            duplicate_source=sum(s in seen for s in checks),duplicate_target=sum(s in previous for s in checks)))
        previous.update(checks)
    return items


def summary(data):
    final=[v[-1]['scores'] for v in data.values()]
    values={k:np.array([v[k]['nll'] for v in final]) for k in final[0]}
    out=dict(means={k:float(v.mean()) for k,v in values.items()},
             author_count=len(final),test_bytes=len(final)*2048,
             max_excess=max(max(e['scores']['sequential']['max_excess']) for d in data.values() for e in d),
             duplicate_source=sum(r['duplicate_source'] for d in data.values() for r in d),
             duplicate_target=sum(r['duplicate_target'] for d in data.values() for r in d))
    for name,refs in [('peer',('reset','local')),('combined',('peer','local','fixed')),
                      ('sequential',('peer','local','fixed','reset'))]:
        diffs={k:paired(values[name]-values[k]) for k in refs}
        out[name]=dict(diffs=diffs,passed=all(v['passing'] for v in diffs.values()))
    return out


def run(old,new,out):
    start=time.monotonic()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        f=Family(op)
        prior,seen=aggregate(f,old)
        shared,_=teacher_weight(f,prior)
        with (out/'policy.npy').open('xb') as dst: np.save(dst,shared,allow_pickle=False)
        data={}
        previous=set()
        for doc in checked_reserve():
            name=doc['id']
            data[name]=evaluate(f,op,document(new,doc),prior,seen,previous)
            print(name,time.monotonic()-start,flush=True)
        save(out/'authors.json',data)
        result=dict(teacher=digest(shared),source=digest(prior),backbone=digest(f.h),
                    hia=op.report,report=summary(data),seconds=time.monotonic()-start)
        save(out/'report.json',result)
        print(json.dumps(result['report'],indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    for line in (ROOT/'LOCK.sha256').read_text().splitlines():
        h,name=line.split()
        check(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,'seal')
    run(args.old,args.new,args.out)
