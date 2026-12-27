"""Two-film transfer and equal-cost 4/2/1 routing. Never prints text or raw features."""
from pathlib import Path
import json
import re
import sys
from itertools import combinations
import hashlib
import numpy as np

FILMS=('sintel','tos')
HEADS=(slice(0,16),slice(16,64),slice(64,68))
GAMMA=1.5
PAIRS=list(combinations(range(4),2))
ACTIONS=[tuple(2 if x==j else 1 if x in pair else 0 for x in range(4))
         for pair in PAIRS for j in pair]


def ingest(folder,key):
    meta=json.loads((folder/'summary.json').read_text())[key]
    file=folder/(key+'.npz')
    assert hashlib.sha256(file.read_bytes()).hexdigest()==meta['hash']
    with np.load(file,allow_pickle=False) as z:
        return dict(z)


def edit(a,b):
    q=list(range(len(b)+1))
    for i,x in enumerate(a):
        h=[i+1]
        for j,y in enumerate(b):
            h.append(min(q[j]+(x!=y),h[-1]+1,q[j+1]+1))
        q=h
    return q[-1]


def words(s):
    return re.findall("[a-z]+(?:'[a-z]+)?",s.lower())


def word_metrics(data):
    total=[]
    for ref,row in zip(data['ref'],data['text'],strict=True):
        w=words(ref)
        assert w
        values=[]
        for line in row:
            y=words(line)
            d=edit(w,y)
            values.append([d/max(len(w),len(y)),d,len(w),len(y),int(d==0),int(not y)])
        total.append(values)
    return np.array(total)


def fit_media(train):
    o=train['media']
    y=train['target']
    assert o.shape==(len(y),3,68)
    mu=y.mean(0)
    coeff=np.zeros_like(o[0])
    for h in HEADS:
        a=(o[:,:,h]-mu[h])
        b=(y[:,None,h]-mu[h])
        coeff[:,h]=np.clip((a*b).sum((0,2))/(a*a).sum((0,2)).clip(1e-12),0,1)[:,None]
    return mu,coeff


def forecast(data,fit):
    mu,co=fit
    return mu+co*(data['media']-mu)


def media_errors(media,target):
    delta=media-target
    a,i,v=[np.abs(delta[...,h]).mean(-1) for h in HEADS]
    align=np.abs(delta[...,:16].mean(-1)-delta[...,64:].mean(-1))
    return a,i,v,align


def events(outcomes,target,text):
    a,i,v,align=media_errors(outcomes,target)
    loss=text[...,0]+.5*(a+i)+v+.5*align
    return np.concatenate((np.exp(GAMMA*loss)[...,None],text,np.stack([a,i,v,align],-1)),axis=-1)


def feature(feat,media):
    return np.column_stack([feat]+[f(media[:,h],axis=1) for h in HEADS for f in (np.mean,np.std)])


def augment(a,b):
    return np.column_stack((a,b,b[:,[1,2,9]]-a[:,[1,2,9]]))


def ridge(x,y):
    center=x.mean(0)
    scale=x.std(0).clip(1e-4)
    b=y.mean(0)
    h=(x-center)/scale
    return center,scale,b,np.linalg.solve(h.T@h+32*np.eye(h.shape[1]),h.T@(y-b))


def predict(w,x):
    c,s,b,m=w
    return (x-c)/s@m+b


def policy_fit(train,fit):
    z=events(forecast(train,fit),train['target'][:,None],word_metrics(train))[:,:,0]
    a,b=[feature(train['feat'][:,j],train['media'][:,j]) for j in range(2)]
    delta=z[:,:-1]-z[:,1:]
    upper=ridge(a,delta)
    lower=ridge(augment(a,b),delta[:,1])
    residual=predict(lower,augment(a,b))-predict(upper,a)[:,1]
    residual-=residual.mean()
    cost=np.stack([z[np.arange(len(z)),np.tile(x,len(z)//4)] for x in ACTIONS])
    constant=ACTIONS[np.argmin(cost.mean(1))]
    return upper,lower,residual,constant


def choose(g,h,resid):
    # Exact enumeration of six possible first purchases in a common additive model.
    best=-np.inf
    for i,j in PAIRS:
        continuation=np.maximum.outer(h[i]+resid,h[j]+resid).mean()
        objective=g[i]+g[j]+continuation
        if objective>best:
            best=objective
            choice=(i,j)
    return np.array(choice)


def schedule(data,params,rule,read=None):
    up,down,resid,const=params
    n=len(data['feat'])
    if rule=='fixed':
        plan=np.tile(const,n//4)
        if read is not None:
            read(np.flatnonzero(plan>0),1)
            read(np.flatnonzero(plan==2),2)
        return plan
    level=np.zeros(n,dtype=int)
    for start in range(0,n,4):
        rows=np.arange(start,start+4)
        base=feature(data['feat'][rows,0],data['media'][rows,0])
        if rule.startswith('ridge') or rule.startswith('option'):
            g,h=predict(up,base).T
            pair=choose(g,h,resid if rule.startswith('option') else np.zeros(1))
            first=h[pair]
            def next_score(x):
                return predict(down,augment(base[pair],x))
        else:
            column={'tail':3,'entropy':0,'last_entropy':1,'words':8}[rule.split('_pre')[0].split('_post')[0]]
            pair=np.sort(np.argsort(-base[:,column],kind='stable')[:2])
            first=base[pair,column]
            def next_score(x):
                return x[:,column]
        # Only two authorized middle observations in each group.
        picked=rows[pair]
        level[picked]=1
        if read is not None:
            read(picked,1)
        if rule.endswith('_pre'):
            last=first
        else:
            mid=feature(data['feat'][picked,1],data['media'][picked,1])
            last=next_score(mid)
        final=picked[[np.argmax(last)]]
        level[final]=2
        if read is not None:
            read(final,2)
    assert np.all(np.sort(level.reshape(-1,4),1)==[0,0,1,2])
    return level


def reduce_scores(entries):
    m=entries.mean(0)
    return [round(float(x),8) for x in [np.log(m[0])/GAMMA,m[1],m[2]/m[3],m[5],m[6],
                                    *m[7:11],m[4]]]


def oracle(scores):
    batches=scores.reshape(-1,4,3,11)
    best=[]
    for b in batches:
        candidate=[b[np.arange(4),a] for a in ACTIONS]
        best.append(min(candidate,key=lambda y:y[:,0].mean()))
    return np.vstack(best)


def summarize(fitdata,testdata):
    fit=fit_media(fitdata)
    params=policy_fit(fitdata,fit)
    rules=['fixed']+[f'{key}_{when}' for key in ('entropy','last_entropy','tail','words','ridge','option')
                     for when in ('pre','post')]
    plans={name:schedule(testdata,params,name) for name in rules}
    text=word_metrics(testdata)
    y=testdata['target'][:,None]
    outs=forecast(testdata,fit)
    v=events(outs,y,text)
    same=events(testdata['media'],y,text)
    rows=np.arange(len(v))
    selected={k:v[rows,a] for k,a in plans.items()}
    pre_post={}
    for k in ('entropy','last_entropy','tail','words','ridge','option'):
        a,b=selected[k+'_pre'],selected[k+'_post']
        delta=(b[:,0]-a[:,0]).reshape(-1,4).mean(1)
        pre_post[k]=dict(win=int((delta<0).sum()),loss=int((delta>0).sum()),tie=int((delta==0).sum()),
                         changed=int(np.sum(plans[k+'_pre']!=plans[k+'_post']))//2)
    # Uniform schedule among the 12 admissible orders has marginals 1/2,1/4,1/4.
    selected.update(uniform=(2*v[:,0]+v[:,1]+v[:,2])/4,oracle=oracle(v),
                    only_one=v[:,0],only_three=v[:,2],
                    persistence_option=same[rows,plans['option_post']],
                    persistence_entropy=same[rows,plans['entropy_post']])
    distribution=sorted(set(map(int,text[:,:,3].flatten())))
    vocab={word for y in testdata['ref'] for word in words(y)}
    predicted={word for y in testdata['text'].flatten() for word in words(y)}
    return dict(n=len(v),reference_words=int(text[:,0,2].sum()),reference_vocabulary=len(vocab),
        decoded_vocabulary=len(predicted),minmax_hypothesis_words=[min(distribution),max(distribution)],
        fixed_offsets=list(map(int,params[3])),
        media_shrinkage=fit[1][:,[0,16,64]].round(8).tolist(),
        scores={k:reduce_scores(z) for k,z in selected.items()},paired_blocks=pre_post)


def main(folder):
    data={k:ingest(folder,k) for k in FILMS}
    results={a:summarize(data[b],data[a]) for a,b in (FILMS,FILMS[::-1])}
    results['fields']=['risk','normalized_word_edit','wer','sentence_exact','empty',
                       'spectral_mae','image_mae','motion_mae','coupling_mae','mean_output_words']
    print(json.dumps(results,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main(Path(sys.argv[1]))
