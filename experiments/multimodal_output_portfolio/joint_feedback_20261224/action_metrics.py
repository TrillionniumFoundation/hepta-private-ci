"""Equal-person aggregation with a separate, deduplicated, shuffled gallery per head."""
import json
from pathlib import Path
import numpy as np

from retrieval_controls import norm,SOURCES,CORNERS,TEMPERATURES
from test_hits import hits,exact

COL=np.arange(4)


def require(ok,m):
    if not ok:
        raise ValueError(m)


def weights(g,valid=None):
    mask=np.ones(len(g),bool) if valid is None else valid
    ids,count=np.unique(g[mask],return_counts=True)
    w=np.zeros(len(g))
    for key,n in zip(ids,count,strict=True):
        w[(g==key)&mask]=1/(n*len(ids))
    require(len(ids)>0 and abs(w.sum()-1)<5e-14,"person weights")
    return w


class Panel:
    def __init__(self,group,text,seed):
        self.group=g=np.asarray(group)
        self.w=weights(g)
        self.n=n=len(g)
        self.indices=np.arange(n)[:,None]
        self.targets=np.zeros((n,4),int)
        self.valid=np.zeros((n,4,n),bool)
        self.within=np.zeros_like(self.valid)
        self.lookup=np.zeros((4,n),int)
        rng=np.random.default_rng(seed)
        for m in range(4):
            # Class tags are used only for deduplication, eligibility, and scoring.
            tags=text if not m else list(range(n))
            first={}
            for i,t in enumerate(tags):
                first.setdefault(t,i)
            order=rng.permutation(list(first.values()))
            pos={tags[i]:int(j) for j,i in enumerate(order)}
            self.lookup[m,:len(order)]=order
            self.valid[:,m,:len(order)]=True
            for i,t in enumerate(tags):
                self.targets[i,m]=pos[t]
                self.within[g==g[i],m,pos[t]]=True
        require(self.within[self.indices,COL,self.targets].all() and
                not (self.within&~self.valid).any(),"eligibility")
        self.counts=self.valid[0].sum(1)

    def gather(self,p):
        return p[self.indices,COL,self.targets]

    def normalize(self,p,local=False):
        require(p.shape==self.valid.shape and np.isfinite(p).all() and p.min()>=0,"probability")
        x=np.where(self.within if local else self.valid,p,0.)
        require((x.sum(-1)>0).all(),"support")
        return x/x.sum(-1,keepdims=True)

    def ce(self,p):
        return float(-np.log(self.w@hits(self.gather(p))))

    def metrics(self,raw,local=False):
        p=self.normalize(raw,local)
        t=self.gather(p)
        rank=np.argsort(-p,axis=-1,kind='stable').argsort(-1)
        r=self.gather(rank)
        good=(r==0)
        valid=self.within if local else self.valid
        available=valid.sum(-1)
        eligible=available>1
        mask=eligible.all(1)
        w=weights(self.group,mask)
        one=np.stack([weights(self.group,e) for e in eligible.T],-1)
        require(np.max(abs(hits(t)-exact(t)))<2e-14,"binary integral")
        m5=available[:,0]>5
        five=weights(self.group,m5) if m5.any() else np.zeros(self.n)
        return dict(ce=float(-np.log(w@hits(t))),hard_ce=float(-np.log(w@hits(good))),
            heads_eligible=eligible.sum(0).tolist(),joint_records=int(mask.sum()),
            joint_people=len(set(self.group[mask])),correct_prob=(one*t).sum(0).tolist(),
            top1=(one*good).sum(0).tolist(),all_four=float(w@good.all(1)),
            text_top5=float(five@(r[:,0]<5)) if m5.any() else None,
            text_top5_eligible=int(m5.sum()),text_top5_people=len(set(self.group[m5])),
            nll=-(one*np.log(t)).sum(0),random_top1=(one/available).sum(0),
            random_text_top5=float(five@(5/available[:,0])) if m5.any() else None,
            uniform_ce=float(-np.log(w@hits(1/available))))

    def evaluate(self,p):
        return {'all':self.metrics(p),'within':self.metrics(p,True)}


def cosine(x,panel,mu):
    x=norm(x-mu)
    return np.stack([np.stack([x[:,j]@x[panel.lookup[m],m].T for j in ids],1)
                  for m,ids in enumerate(SOURCES)],1)


def probabilities(logit,valid):
    a=np.where(valid,logit,-np.inf)
    p=np.exp(a-a.max(-1,keepdims=True))
    return p/p.sum(-1,keepdims=True)


def choose_source(x,index):
    return x[:,COL,index]


def expert(train,pan):
    mu=train.mean(0)
    a=cosine(train,pan,mu)
    best=-np.inf
    losses=np.full((4,),np.inf)
    strongest=np.full((4,),-1)
    scales=np.zeros(4)
    for beta in TEMPERATURES:
        p=probabilities(a*beta,pan.valid[:,:,None,:])
        for combo in CORNERS:
            pp=choose_source(p,combo)
            val=pan.ce(pp)
            if val>best:
                best,temperature,index=val,beta,combo.copy()
        # Minimize each target's own training negative log score over all 15 options.
        for j in range(3):
            score=pan.w@(-np.log(pan.gather(p[:,:,j])))
            x=score<losses
            strongest[x]=j
            scales[x]=beta
            losses[x]=score[x]
    tuned=max(TEMPERATURES,key=lambda b:pan.ce(probabilities(a.mean(2)*b,pan.valid)))
    return dict(corner=index.tolist(),temperature=temperature,likelihood=strongest.tolist(),
                likelihood_scale=scales.tolist(),signal=tuned,train_ce=best)


def controls(x,mu,panel,settings):
    a=cosine(x,panel,mu)
    raw=cosine(x,panel,np.zeros_like(mu))
    def p(z,b):
        return probabilities(z*np.asarray(b)[...,None],panel.valid)
    return {'raw':p(raw.mean(2),10.),'centered':p(a.mean(2),10.),
            'signal':p(a.mean(2),settings['signal']),
            'corner':p(choose_source(a,settings['corner']),settings['temperature']),
            'source_nll':p(choose_source(a,settings['likelihood']),settings['likelihood_scale'])}


def test():
    n=17
    g=np.array([0]*6+[1]*7+[2]*3+[3])
    text=list("aabcdemnopqrsttuv")
    p=Panel(g,text,81)
    x=np.random.default_rng(47).normal(size=(n,4,768))
    for i,k in enumerate(text):
        x[i,0]=x[text.index(k),0]
    require(p.counts.tolist()==[15,17,17,17],"distinct")
    r=expert(x,p)
    u=controls(x,x.mean(0),p,r)
    require(len(u)==5 and p.ce(u['corner'])==r['train_ce'],"corner")
    for name,v in u.items():
        result=p.evaluate(v)
        require(result['within']['joint_people']==3 and result['within']['joint_records']==16
            and result['within']['text_top5_people']==1 and result['within']['text_top5_eligible']==7,
            "eligibility")
        require(np.max(abs(v.sum(-1)-1))<1e-14 and not v[~p.valid].any(),"normal")
    q=Panel(g,text,123)
    other=controls(x,x.mean(0),q,r)
    for name,v in u.items():
        for local in [False,True]:
            base=p.gather(p.normalize(v,local))
            perm=q.gather(q.normalize(other[name],local))
            require(abs(base-perm).max()<1e-12,"gallery ordering")
    print('duplicate keys, permutation, participant weights, singletons, top-5 coverage checked')


if __name__=='__main__':
    test()
