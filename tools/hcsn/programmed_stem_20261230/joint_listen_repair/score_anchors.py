"""Same scoring, pairing the fixed-score padding check with its unpadded score baseline."""
from pathlib import Path
import sys,json
import numpy as np
import new_material as src
import offer
from waveform import need,pin


def load(folder):
    src.verify()
    packet=(folder/'PREDICT.json').read_bytes()
    meta=json.loads(packet)
    with np.load(folder/'transient.npz',allow_pickle=False)as reader:
        a={k:reader[k]for k in reader.files}
    need({k:pin(x.tobytes()) for k,x in a.items()}==meta['predictions'])
    idx=np.array([i for i in range(576)if i not in meta['missing']])
    need(len(idx)==meta['n'])
    return idx,a,pin(packet)


def counts(y,prior,z):
    t,c,move=z.T
    original,before=prior.T[:2]
    active=c>=0
    def confusion(pred):
        return [int(((pred==d)&(y==r)).sum())for d,r in ((6,8),(8,6))]
    other=(y!=6)&(y!=8)
    need(np.array_equal((original==y)[other],(t==y)[other]))
    need(np.array_equal((before==y)[other],(c==y)[other]))
    return dict(forced=int((t==y).sum()),
        correct=int((c==y).sum()),wrong=int(((c!=y)&active).sum()),
        refused=int((~active).sum()),forced_pair=confusion(t),issued_pair=confusion(c),
        fired=int(move.sum()),forced_changed=int((t!=original).sum()),issued_changed=int((c!=before).sum()),
        other_changed=int(((c!=before)&other).sum()),other_top_changed=int(((t!=original)&other).sum()),
        wrong_to_refused=int(((before>=0)&(before!=y)&(~active)).sum()),
        correct_to_refused=int(((before==y)&(~active)).sum()))


def resample(y,group,base,test):
    a=base==y
    b=test==y
    wins=b&~a
    losses=a&~b
    counts=np.bincount(group,minlength=48)
    delta=np.bincount(group[wins],minlength=48)-np.bincount(group[losses],minlength=48)
    ids=np.flatnonzero(counts)
    sample=np.random.default_rng(680413).choice(ids,(20000,len(ids)),replace=True)
    gap=100*delta[sample].sum(1)/counts[sample].sum(1)
    return dict(wins=int(wins.sum()),losses=int(losses.sum()),delta_pp=float(100*delta.sum()/len(group)),
                low_high_pp=np.percentile(gap,[2.5,97.5]).tolist(),
                source_wtl=[int(x.sum())for x in (delta>0,(delta==0)&(counts>0),delta<0)])


def subset(data,mask,group,y):
    z={k:a[mask] for k,a in data.items()}
    need(len(y)==len(group) and len(y)>0)
    out=dict(n=len(y),by_digit=np.bincount(y,minlength=10).tolist(),sources=len(set(group)),runs={})
    for task in ('clean','noise','padding','faster','slower'):
        batch={}
        for head in ('native','small'):
            kind=task+'_'+head+'_'
            tests={k[len(kind):]:a for k,a in z.items()if k.startswith(kind)}
            prior=tests['prior']
            main=tests['main']
            need(np.array_equal(prior[:,1]<0,main[:,1]<0))
            def anchor(name):
                return z['clean_'+head+'_prior'] if task=='padding' and name=='fixed' else prior
            rows={name:counts(y,anchor(name),t)for name,t in tests.items()}
            need(rows['main']['forced_changed']==rows['main']['fired'])
            for name,t in tests.items():
                if name!='abstain':need(np.array_equal(anchor(name)[:,1]<0,t[:,1]<0))
            rows['contrast']={name:resample(y,group,prior[:,j],main[:,j])for j,name in enumerate(['top','candidate'])}
            if task=='padding':
                original=z['clean_'+head+'_main']
                rows['replay']={a:[int(np.sum(original[:,j]!=tests[a][:,j]))for j in range(3)] for a in ('fixed','main')}
            batch[head]=rows
        out['runs'][task]=batch
    return out


def grade(folder):
    idx,a,digest=load(folder)
    p=idx<480
    main=idx[p]
    aux=idx[~p]-480
    return dict(prediction_digest=digest,main=subset(a,p,main//10,main%10),
                extra=subset(a,~p,aux//2,np.where(aux%2==0,6,8)))


if __name__=='__main__':
    print(json.dumps(grade(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
