"""Direct self-edit of the emission field using visible TRAIN feedback. No backpropagation."""
from pathlib import Path
import json,sys,time
from collections import Counter
from fractions import Fraction
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_param import read,analytic,verify,bits,FIELDS,tablehash
from openpi_dev import train,core,one
from openpi_model import Model
TOP=('food','home','hobbies')
def collect(root,banks):
    seen=[];total=Counter()
    for topic,p in train(root):
        m=Model(banks)
        names=p['participants']
        for s,labels in zip(p['sentence_texts'],p['locations']):
            _,e=m.advance(s)
            total[topic]+=len(labels)
            frame=[]
            for v,i,y,k,_ in sorted(m.trace[-1],key=lambda x:(-x[0],x[1])):
                targets=set(z for a,z in labels.get(names[i],[]))
                frame.append((k,i,y,int(bool(targets)),int(core(y)in set(map(core,targets))),int(y in targets)))
            if e!=[[i,y]for k,i,y,*_ in frame if banks['emit'][k]>0][:3]:raise ArithmeticError('trace')
            seen.append((topic,frame))
    return seen,total
class Evaluation:
    def __init__(self,batch,topics):
        rows,total=batch
        active=[(topic,frame)for topic,frame in rows if topic in topics]
        self.topics=topics
        self.goals=np.array([total[t]for t in topics])
        self.which=np.array([topics.index(t)for t,f in active])
        width=max(len(f)for t,f in active)
        addr=np.zeros((len(active),width),dtype=np.int64)
        hit=np.zeros((*addr.shape,3),dtype=bool)
        for i,(t,f)in enumerate(active):
            for j,(k,idx,y,*flags)in enumerate(f):
                addr[i,j]=k;hit[i,j]=flags
        self.addr=addr;self.hit=hit
        self.masks,self.pos=np.unique(addr,return_inverse=True)
        self.pos=self.pos.reshape(addr.shape)
        self.x=np.array([bits(int(k))for k in self.masks],dtype=np.int32)
    def run(self,w):
        ok=(self.x@w>0)[self.pos]
        pick=ok&(np.cumsum(ok,axis=1)<=3)
        return pick
    def result(self,pick):
        q={}
        for i,t in enumerate(self.topics):
            a=pick&(self.which==i)[:,None]
            sent=int(a.sum())
            ids,hit,strict=map(int,self.hit[a].sum(0))
            n=int(self.goals[i])
            q[t]=[sent,ids,hit,strict,n]
        q['total']=list(map(int,np.array(list(q.values())).sum(0)))
        return q
    def diff(self,prev,now):
        lost=self.hit[prev&~now].sum(0).tolist()
        gained=self.hit[now&~prev].sum(0).tolist()
        return dict(lost=lost,gained=gained,deactivated=int((prev&~now).sum()),activated=int((now&~prev).sum()))
def f1(x):
    return Fraction(2*x[2],x[0]+x[4])
def choose(ev,initial,rounds=8):
    w=initial
    orig=ev.run(w);prev=orig;log=[]
    for generation in range(rounds):
        before=ev.result(prev)
        rejected=Counter();best=None
        # One even change in one active coefficient. The first edit can expose a second improvement.
        for j in range(12):
            for d in (-12,-8,-6,-4,-2,2,4,6,8,12):
                u=tuple(x if i!=j else x+d for i,x in enumerate(w))
                if max(map(abs,u))>31:rejected['radius']+=1;continue
                cur=ev.run(u)
                if np.array_equal(cur,prev):rejected['same']+=1;continue
                change=ev.diff(prev,cur)
                if any(change['lost']):rejected['retention']+=1;continue
                after=ev.result(cur)
                gain=[f1(after[t])-f1(before[t])for t in ev.topics]
                if min(gain)<0 or f1(after['total'])<=f1(before['total']):
                    rejected['topic_or_global']+=1;continue
                rejected['eligible']+=1
                merit=(min(gain),sum(gain),f1(after['total']),-abs(d),-j,-d)
                if best is None or merit>best[0]:best=merit,j,d,u,cur,change,after
        if sum(rejected.values())!=120:raise ValueError('search')
        rec=dict(before=before,evaluated=dict(rejected),generation=generation+1,accepted=False)
        log.append(rec)
        if best is None:break
        _,j,d,w,prev,change,after=best
        rec.update(accepted=True,index=j,delta=d,weights=w,after=after,change=change)
    return w,dict(origin=ev.result(orig),final=ev.result(prev),change=ev.diff(orig,prev),trials=log)
def direction(ev,initial,w):
    old=ev.run(initial);new=ev.run(w)
    return dict(old=ev.result(old),new=ev.result(new),change=ev.diff(old,new))
def optimize(root):
    bank=json.loads((HERE/'second_weights.json').read_bytes())
    banks=read(bank)
    initial=FIELDS['emit'][1]
    if tuple(bank['emit']['assignment']['coefficients'])!=initial:raise ValueError('parent')
    examples=collect(root,banks)
    held={}
    for skip in TOP:
        u,l=choose(Evaluation(examples,tuple(x for x in TOP if x!=skip)),initial)
        held[skip]=dict(development=l,excluded=direction(Evaluation(examples,(skip,)),initial,u),candidate=u)
    ev=Evaluation(examples,TOP)
    w,l=choose(ev,initial)
    changed={}
    for trial in l['trials']:
        if not trial['accepted']:continue
        u=trial['weights']
        tab=verify(dict(emit=(FIELDS['emit'][0],u)))['emit']
        changed[str(trial['generation'])]=tab
        bank['emit']=tab
    child=read(bank)
    # Full final replay on the development side. It is separate from each selective forward.
    fits=Counter()
    for topic,p in train(root):
        fits.update(one(p,child,'field'))
    totals=l['final']['total']
    if totals!=[fits[k]for k in ('emitted','subjects','hit','exact','targets')]:raise ArithmeticError('full replay')
    restore=list(w)
    for trial in l['trials'][::-1]:
        if trial['accepted']:restore[trial['index']]-=trial['delta']
    if tuple(restore)!=initial or tablehash(analytic(restore))!=tablehash(banks['emit']):raise ArithmeticError('undo')
    return dict(columns=['events','subjects','core','text','targets'],held=held,
        direct=l,final=w,full_replay=fits,changed=changed,bank=bank)
if __name__=='__main__':
    obj=optimize(Path(sys.argv[1]))
    print(json.dumps(obj,sort_keys=True,indent=1))
