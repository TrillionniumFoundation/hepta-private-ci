"""Identical answer addresses, measured with six distance laws and three denominators."""
from pathlib import Path
import sys,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'span_cell'))
import reader as old
import run as source
from reader import Passage,root,intent,TOK,useful,np,PULSE
from run import require
KERNELS=('unit','flow','fast','theta','inverse','exp')
MODES=('raw','mean','boost')
SCALE=(1.85,4.6)
ARMS=tuple(f'{k}_{m}_{c}' for k in KERNELS for m in MODES for c in SCALE)
MAIN='flow_boost_4.6'
RIVALS=('flow_raw_4.6','flow_mean_4.6','inverse_boost_4.6','exp_boost_4.6')
G=math.exp(2.)
require(old.B['order']==list(KERNELS[1:4]) and np.min(PULSE)>=0 and np.all(PULSE[:,0]>0))

class Matched(Passage):
    def __init__(self,doc):
        super().__init__(doc)
        if not self.parts:return
        d=np.arange(len(self.w))
        values=np.zeros((6,len(d)))
        values[0]=1.
        lim=min(PULSE.shape[1],len(d))
        values[1:4,:lim]=PULSE[:,:lim]/PULSE[:,0:1]
        values[4]=1/(1+.2*d)
        values[5]=np.exp(-.2*d)
        self.values=values
        s=np.asarray(self.s)
        before=self.i-np.searchsorted(s,self.sent,side='left')
        after=np.searchsorted(s,self.sent,side='right')-self.j
        steps=np.column_stack([np.zeros(6),values.cumsum(1)])
        self.denom=1.+steps[:,before]+steps[:,after]
        require(np.all(self.denom>=1.))
    def scores(self,q):
        kind=intent(q)
        qw=[z.group() for z in TOK.finditer(q)]
        terms=set(root(s) for s in qw if useful(s))
        hits=[i for i,u in enumerate(self.r) if u in terms]
        if not hits or not self.parts:return kind,None
        hit=np.array(hits)
        weights=np.array([(1.18 if self.w[i][0].isupper() else 1.)/math.sqrt(self.df[self.r[i]]) for i in hits])
        overlap=np.isin(np.asarray(self.r),sorted(terms))
        counts=np.r_[0,np.cumsum(overlap)]
        prior=self.prior(kind)-2.5*(counts[self.j]-counts[self.i])
        if kind=='other':prior=prior+.35*np.r_[overlap,False][self.j]
        gap=np.maximum(self.i[:,None]-hit,hit-self.j[:,None]+1)
        keep=(gap>0)&(np.asarray(self.s)[hit]==self.sent[:,None])
        d=np.maximum(0,gap-1)
        k=self.values[:,d]*keep
        raw=(k*weights).sum(2)
        mass=k.sum(2)
        require(np.all(mass<=self.denom-1.+1e-9))
        term=prior+.85*raw[0]
        support=np.stack([raw,raw/self.denom,G*raw/(self.denom+(G-1)*mass)],axis=1)
        scores=(term[None,None,None,:]+np.array(SCALE)[None,None,:,None]*support[:,:,None,:])
        require(np.isfinite(scores).all())
        return kind,scores.reshape(len(ARMS),len(self.parts))
    def predict(self,q):
        kind,scores=self.scores(q)
        if scores is None:return kind,[(-1,-1)]*len(ARMS)
        return kind,[self.span[i] for i in scores.argmax(1)]

def direct_check():
    # Independent literal summation over all visible tokens on generated examples only.
    tests=[('The flag moved near Rennes in 1893. Eli brought the flag home!','When was the flag near Rennes?'),
           ('Alka chose Beta, and Beta chose Alka, too. Ota chose Mia.','Which person chose Alka?'),
           ('Straw. Rice!','Why rotate?'),('','When?'),
           ('Blue '+'the '*129+'Amber Blue.','Blue?'),('Blue '+'the '*128+'Amber Blue.','Blue?')]
    seen=0
    for doc,q in tests:
        p=Matched(doc)
        kind,s=p.scores(q)
        oldkind,oldpos=Passage(doc).predict(q)
        require(kind==oldkind)
        pred=p.predict(q)[1]
        for a,b in [('inverse_raw_1.85','distance'),('exp_boost_4.6','attention')]:
            require(pred[ARMS.index(a)]==oldpos[old.ARMS.index(b)])
        if s is None:
            require(set(pred)=={(-1,-1)})
            continue
        qs={root(z.group()) for z in TOK.finditer(q) if useful(z.group())}
        for t,((i,j),_) in enumerate(p.parts):
            base=p.prior(kind)[t]-2.5*sum(tok in qs for tok in p.r[i:j])
            if kind=='other' and j<len(p.r) and p.r[j] in qs:base+=.35
            for l,ker in enumerate(KERNELS):
                num=total=0.
                den=boost=1.
                for h,word in enumerate(p.r):
                    if p.s[i]!=p.s[h] or i<=h<j:continue
                    d=i-h-1 if h<i else h-j
                    if ker=='unit':k=1.
                    elif ker=='inverse':k=1./(1+.2*d)
                    elif ker=='exp':k=math.exp(-.2*d)
                    else:k=PULSE[l-1,d]/PULSE[l-1,0] if d<=128 else 0.
                    hit=word in qs
                    weight=(1.18 if p.w[h][0].isupper() else 1.)/math.sqrt(p.df[word]) if hit else 0.
                    total+=weight
                    num+=k*weight
                    den+=k
                    boost+=k*math.exp(2.*hit)
                for mode,v in zip(MODES,(num,num/den,G*num/boost)):
                    for c in SCALE:
                        ix=ARMS.index(f'{ker}_{mode}_{c}')
                        require(abs(s[ix,t]-base-.85*total-c*v)<1e-10)
                        seen+=1
    return seen
if __name__=='__main__':print(direct_check())
