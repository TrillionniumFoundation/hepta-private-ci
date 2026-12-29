"""Independent direct check of the seven likelihoods and both source folds.

No native code, physical matrices or use of candidate names in the predictor.
The release records include enough data to repeat this without raw HIA files.
"""
from collections import defaultdict
import numpy as np
from scipy.special import softmax
from cohort import ROOT, ONLINE, TRANSFER, load, check, save
from controller import PRIOR, Q
from controls import K, pair
from online import sha


def normalize(v):
    return v/v.sum(-1,keepdims=True)


def zero():
    return np.zeros(6)


class Counts:
    def __init__(self):
        self.address = np.zeros((32,6))
        self.suffix = defaultdict(zero)
        self.prev = ()

    def keys(self,j):
        return [(j,self.prev[i:]) for i in reversed(range(len(self.prev)))]

    def add(self,j,y):
        self.address[j,y]+=1
        for key in self.keys(j):
            self.suffix[key][y]+=1
        self.prev = (self.prev+((j,y),))[-4:]


def sources(files):
    c=Counts()
    for rows in files:
        c.prev=()
        for _,j,y in rows:
            c.add(j,y)
    c.p = normalize(c.address+12*PRIOR)
    return c


def bank(c,source,j):
    p = normalize(c.address[j][None,:]+K[:,None]*source.p[j])
    for key in c.keys(j):
        donor = source.suffix.get(key,zero())
        local = c.suffix.get(key,zero())
        d = len(key[1])
        parent = (1+.5*d+np.count_nonzero(local))/2
        p = normalize(local+4*donor/(8+donor.sum())+K[:,None]*parent*p)
    return p


def derive():
    old=[]
    logits=np.zeros((32,7))
    conditional=[[] for _ in range(32)]
    files=0
    for name in ('train','select','test'):
        rows=list(load(ONLINE/'data'/(name+'-events.json')).values())
        if old:
            source=sources(old)
            for stream in rows:
                c=Counts()
                for _,j,y in stream:
                    p=bank(c,source,j)
                    conditional[j].append(p[:,y])
                    logits[j]+=np.log(p[:,y])
                    c.add(j,y)
                files+=1
        old.extend(rows)
    return sources(old),(logits-logits.mean(1,keepdims=True))/files,conditional


def check_simplex(obs,fit):
    w=np.asarray(fit['weights'])
    check(len(obs)==fit['count'] and np.all(w>=0) and abs(w.sum()-1)<1e-12,'mixture')
    if not len(obs):
        return 0.
    p=np.asarray(obs)
    gap=(p/(p@w)[:,None]).mean(0).max()-1
    check(gap<1.1e-9,'mixture certificate')
    return float(gap)


def direct(rows,s,prior,fit):
    counts=Counts()
    slow=np.full((32,7),Q//2,dtype=np.int64)
    fast=slow.copy()
    single=np.zeros((32,7))
    losses=defaultdict(float)
    for _,j,y in rows:
        p=bank(counts,s,j)
        old=12.8*((slow[j]+3*fast[j])/(4*Q)-.5)
        peer=softmax(prior[j]) @ p
        local=softmax(old) @ p
        estimates=dict(reset=p.mean(0),peer=peer,local=local,combined=softmax(prior[j]+old) @ p,
                       fixed=(peer+local)/2,single=softmax(prior[j]+single[j]) @ p,
                       static_prior=s.p[j],full_borrow=p[1],
                       static_mix=fit['global_fit']['weights'] @ p,
                       static_key_mix=fit['key_fit'][j]['weights'] @ p)
        for k,v in estimates.items():
            losses[k]-=np.log(v[y])
        counts.add(j,y)
        e=np.log(p[:,y])
        z=np.tanh((e-e.mean())/4)
        single[j]=(43/96)*single[j]+3*z
        slow[j]=(24*slow[j]+7*fast[j]+16)//32+Q//64
        fast[j]=(3*fast[j]+4)//8+np.floor(5*Q/16*(1+z)).astype(np.int64)
    return {k:float(v/len(rows)) for k,v in losses.items()}


def verify():
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,f=line.split('  ',1)
        check(sha(ROOT/f)==h,'freeze '+f)
    fit=load(ROOT/'policy.json')
    source,prior,conditional=derive()
    error=float(abs(prior-np.array(fit['scores'])).max())
    check(error<1e-12,'source evidence')
    gap=max(check_simplex(rr,ff) for rr,ff in zip(conditional,fit['key_fit'],strict=True))
    gap=max(gap,check_simplex(sum(conditional,[]),fit['global_fit']))
    result=dict(prior_error=error,max_gap=gap)
    old=load(TRANSFER/'results/report.json')['groups']['runtime']
    for group,path,audit in [('posthoc',TRANSFER/'data/runtime-events.json',TRANSFER/'data/runtime-audit.json'),
                            ('new',ROOT/'data/events.json',ROOT/'data/audit.json')]:
        report=load(ROOT/(group+'.json'))
        check(report['seal']==sha(ROOT/'FREEZE.sha256') and report['policy']==sha(ROOT/'policy.json'),'receipt')
        panel=load(path)
        selection=load(audit)
        check(list(panel)==list(report['files'])==[k for k,v in selection.items() if v['status']=='kept'],'selection')
        worst=defaultdict(float)
        for name,rows in panel.items():
            receipt=report['files'][name]
            check(receipt['n']==len(rows)==receipt['physical']['writes'] and len(rows)>=8,'positions')
            check(selection[name]['score']<.80 and receipt['strict']==(selection[name]['score']<.60),'threshold')
            check(receipt['gate']['max_interval']<=np.log(2)+1e-9 and
                  receipt['gate']['max_excess']<=np.log(4/3)+1e-12,'risk')
            if group=='posthoc':
                check(receipt['physical']['old_online']==old['physical'][name]['sha256'],'legacy head')
                check(abs(receipt['nll']['online']-old['scores']['all']['inherited']['by_file'][name])<1e-12,'legacy score')
            for k,expected in direct(rows,source,prior,fit).items():
                diff=abs(receipt['nll'][k]-expected)
                worst[k]=max(worst[k],diff)
                check(diff<2e-5,'direct mismatch '+k)
        for key in ('all','strict'):
            rows=[r for r in report['files'].values() if key=='all' or r['strict']]
            r=report[key]
            check(r['files']==len(rows) and r['events']==sum(v['n'] for v in rows),'counts')
            if not rows:
                continue
            values={k:np.array([v['nll'][k] for v in rows]) for k in report['methods']}
            for k,series in values.items():
                check(abs(r['macro'][k]-series.mean())<1e-12,'macro')
            for a,others in r['pairs'].items():
                for b,saved in others.items():
                    check(pair(values[a],values[b])==saved,'paired statistics')
        result[group]=dict(files=len(panel),max_error=dict(worst),verified_physical_old=group=='posthoc')
    return result


if __name__=='__main__':
    print(verify())
