"""Test acquisition policies with frozen PERC scores. Labels are used in the
environment to create redraw availability and to grade, never by the policy.
The simulated environment assumes it can supply a fresh same-symbol image.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from hia_q38 import CarryNative, S, Q
from unseen import check, BLOBS
import sequence
from signals import fixture_audio, samples
import organ

HERE=Path(__file__).resolve().parent
PAD=((0,0,0,0,0),)*10
ZERO=(0,)*20
HALF=tuple((k,k+10,S//2,S//2,0) for k in range(10))+PAD
LAST=tuple((k,k+10,S//2,S//4,0) for k in range(10))+PAD


def digest(a):
    return sha256(a.tobytes()).hexdigest()


def environment(source):
    files=[source/('optdigits.'+x) for x in ('tra','tes')]
    for f,h in zip(files,BLOBS,strict=True):
        check(f,h)
    other,y=(np.loadtxt(f,delimiter=',',usecols=64,dtype='u1') for f in files)
    idx=np.full((len(y),2),-1,dtype='<i4')
    rng=np.random.default_rng(122930)
    for k in range(10):
        slots=np.flatnonzero(y==k)
        idx[slots]=rng.permutation(np.flatnonzero(other==k))[:2*len(slots)].reshape(-1,2)
    if idx.min()<0 or len(np.unique(idx))!=idx.size or not np.all(other[idx]==y[:,None]):
        raise ValueError('redraw pairing')
    return idx,y


def pool(eng,x):
    if np.any((x<0)|(x>1)) or not np.isfinite(x).all():
        raise ValueError('invalid score')
    raw=np.rint(x.astype('f8')*Q).astype('i8')
    ab,abc=[],[]
    for a,b,c in raw.tolist():
        u,_=eng.step(a+b+[0]*12,HALF,ZERO)
        v,_=eng.step(list(u[:10])+c+[0]*12,LAST,ZERO)
        ab.append(u[:10])
        abc.append(v[:10])
    ab,abc=np.array(ab),np.array(abc)
    # floor(floor((a+b)/2)/2+c/4) can be one unit below
    # floor((a+b+c)/4). Compare the actual algorithm, not a reassociation.
    ref=raw[:,:2].sum(axis=1)//2
    if not np.array_equal(ref,ab) or not np.array_equal((2*ref+raw[:,2])//4,abc):
        raise ArithmeticError('native aggregation')
    exact=x.astype('f8').sum(axis=1)
    err=np.max(abs(exact-4*abc/Q))
    if err>6.5/Q:
        raise ArithmeticError('rounding')
    sorted_scores=np.sort(exact,axis=1)
    certified=(sorted_scores[:,-1]-sorted_scores[:,-2])>13/Q
    same=abc.argmax(1)==exact.argmax(1)
    if np.any(certified & ~same):
        raise ArithmeticError('certificate')
    return ab.argmax(1),abc.argmax(1),dict(input_sha256=digest(x),max_abs_err=float(err),
        certified=int(certified.sum()),different=int((~same).sum()))


def policies(eng,views,light,edges):
    a,b,c=views.argmax(2).T
    gap=np.diff(np.sort(views[:,0],axis=1)[:,-2:],axis=1).ravel()
    query=(a!=edges.argmax(1))|(gap<.08)
    randomized=np.random.default_rng(122931).permutation(query)
    two,three,audit=pool(eng,views)
    _,identical,rep=pool(eng,views[:,[0,0,0]])
    _,cheap,ctl=pool(eng,light)
    moved=views.copy()
    moved[:,1:]=np.roll(views[:,1:],-1,axis=0)
    _,stale,mis=pool(eng,moved)
    vote=np.where(b==c,b,a)
    n=len(a)
    arms=dict(single=(a,n),identical=(identical,3*n),two=(two,2*n),three=(three,3*n),
        mean=(views.astype('f8').sum(1).argmax(1),3*n),vote=(vote,3*n),
        spatial=(cheap,3*n),targeted=(np.where(query,three,a),n+2*int(query.sum())),
        random=(np.where(randomized,three,a),n+2*int(randomized.sum())),mispaired=(stale,3*n))
    return arms,dict(three=audit,identical=rep,spatial=ctl,mispaired=mis),query


def test(first,extra,source):
    idx,y=environment(source)
    with np.load(first,allow_pickle=False) as f, np.load(extra,allow_pickle=False) as r:
        blind=json.loads((HERE/'results/blind.json').read_text())
        for k in ('child_dense','spatial_control'):
            if r[k].argmax(1).tolist()!=blind['predictions'][k]:
                raise ValueError('second scores changed')
        views,light=[np.concatenate([f[k][:,None,:],r[v][idx]],axis=1) for k,v in
                     [('child','child_dense'),('bypass','spatial_control')]]
        eng=CarryNative()
        arms,proof,q=policies(eng,views,light,f['no_latent'])
    agg_calls=eng.calls
    rng=np.random.default_rng(122902)
    order=rng.permutation(len(y))
    symbols=rng.integers(0,10,len(order))
    tones=np.array([organ.acoustic(samples(fixture_audio(int(v),i+7))).argmax()
                    for i,v in enumerate(symbols)])
    if not np.array_equal(tones,symbols):
        raise ArithmeticError('tones changed')
    ref=json.loads((HERE/'sequence.json').read_text())
    base=arms['single'][0]
    if digest(base[order].astype('u1'))!=ref['frozen_prediction_sha256']['child']:
        raise ValueError('first scores changed')
    result={}
    for k,(a,reads) in arms.items():
        by_length={}
        for length in (1,2,4,8,16,32):
            n=len(y)//length
            words=order[:n*length].reshape(n,length)
            ok=np.all(a[words]==y[words],axis=1)
            if length==32:
                real=[]
                for j,word in enumerate(words):
                    sl=slice(j*length,(j+1)*length)
                    out=sequence.decimal(eng,a[word],tones[sl])
                    target=sequence.number(y[word])+sequence.number(symbols[sl])
                    real.append(out==target)
                if not np.array_equal(ok,real):
                    raise ArithmeticError('whole-task result')
            by_length[length]=int(ok.sum())
        result[k]=dict(reads=reads,correct=by_length,won=int(((a==y)&(base!=y)).sum()),
            lost=int(((a!=y)&(base==y)).sum()),changed=int((a!=base).sum()),
            prediction_sha256=digest(a.astype('u1')))
    if not all(result['single']['correct'][int(i)]==v['correct']['child']
               for i,v in ref['results'].items()):
        raise ValueError('wrong baseline')
    return dict(backend=eng.backend, calls=eng.calls, aggregation_calls=agg_calls,
                decimal_calls=eng.calls-agg_calls, pair_seed=122930, random_seed=122931,
                index_sha256=digest(idx),association='label-conditioned simulator only',
                unique_extra_rows=len(np.unique(idx)),queries=int(q.sum()),queried_base_errors=int((q&(base!=y)).sum()),
                totals={k:v['total'] for k,v in ref['results'].items()},proof=proof,arms=result,
                scope='Reused observations, paired synthetic redraw, no new generalization claim.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('first','extra','source'):
        p.add_argument(n,type=Path)
    print(json.dumps(test(**vars(p.parse_args())),indent=2,allow_nan=False))
