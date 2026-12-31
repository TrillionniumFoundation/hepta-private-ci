"""Additional synthetic audit. Fixed one-sided tests, no holdout or collected data."""
from pathlib import Path
import json,sys,hashlib
ROOT=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(Path(__file__).resolve().parent),str(ROOT),str(ROOT.parent)]
import cc_audit
import cc_eval as ev
from cc_field import Gate, rules, check
from clock_bayes import _controls
from clock_draw import draw,rows,scenarios
from cc_freeze import frame
import numpy as np
SEED=423698513701
BATCHES=128
SIZE=2048
FAMILY=120
FIX=1<<80

def validate():
    laws=scenarios()
    for n in (32,96):
        sub=[s for s in laws if s['n']==n]
        check(len(sub)==12)
        for t in range(n):
            lst=[]
            for a in sub:
                h=a['hazard']
                p=a['p']
                if a['kind']=='forced_switch':h=float(t==3*n//4)
                if a['kind']=='hazard_shift' and t>=n//2:h=.25
                if a['kind']=='reliability_shift' and t>=n//2:p=.6
                check(abs(p*20-round(p*20))<1e-14 and h*32==int(h*32))
                lst.append((round(p*20),int(h*32)))
            check(sorted(lst)==sorted(_controls(n,t)))
        whole=[]
        for a in sub:
            def pair(t):
                h=a['hazard'];p=a['p']
                if a['kind']=='forced_switch':h=float(t==3*n//4)
                if a['kind']=='hazard_shift' and t>=n//2:h=.25
                if a['kind']=='reliability_shift' and t>=n//2:p=.6
                return round(20*p),int(h*32)
            whole.append(tuple(pair(i) for i in range(n)))
        check(sorted(whole)==sorted(tuple(_controls(n,t)[j] for t in range(n)) for j in range(12)))

def advance(E,scaled,shift):
    # scaled has common denominator 131072. One extra tick protects comparator discretization.
    return min(1<<160,(E*((1<<(17+shift))+scaled-257))>>(17+shift))

class Book:
    def __init__(self):
        self.e=[FIX,FIX];self.cross=[0,0]
        self.maximum=[FIX,FIX];self.count=0
        self.net=0;self.posterior=0
    def add(self,expect,outcome):
        self.count+=1;self.posterior+=expect;self.net+=outcome
        for j,q in enumerate((expect,65536*outcome)):
            self.e[j]=advance(self.e[j],q,2+j)
            self.maximum[j]=max(self.maximum[j],self.e[j])
            if not self.cross[j] and self.e[j]>=FIX*FAMILY:self.cross[j]=self.count
    def read(self):
        return dict(pairs=self.count,net=self.net,lift=self.net/(2*self.count),
            conservative_posterior_mean=self.posterior/((1<<17)*self.count),
            e_final_q80=self.e,peaks_q80=self.maximum,first_crossing=self.cross)

def experiment(out):
    validate()
    check(rules()[0]==ev.LOCK)
    rng=np.random.default_rng(SEED)
    books={0:Book(),32:Book(),96:Book()}
    for t in range(BATCHES):
        d=draw(rng,SIZE)
        evs=np.zeros((SIZE,2),np.int64)
        for n in (32,96):
            ix,x=rows(d,n)
            old,base,fee,can,u,v=frame(x)
            same=np.where(base>0,u.sum(1),v.sum(1))
            opp=np.where(base>0,v.sum(1),u.sum(1))
            possible=(base*x.sum(1)>0)&(64*(opp-same)>=fee*same-1e-10*(opp+same))
            budget=np.zeros(len(x),dtype='i8');changed=np.zeros(len(x),bool)
            for i in np.flatnonzero(possible):
                a=Gate(n)
                for bit in x[i]:a.feed(int(bit))
                if a.finish(int(base[i]),int(fee[i]))==base[i]:continue
                changed[i]=True
                p,q=a.circuit.ratio()
                alt=p if base[i]<0 else q-p
                check(2*alt>q)
                budget[i]=((2*alt-q)<<16)//q
            # Only scoring is permitted to consult the simulated truth.
            target=np.column_stack([d[3][ix],-d[3][ix]]).ravel()
            realized=changed*(1-2*(base==target).astype('i8'))
            evs[ix,0]=budget.reshape(-1,2).sum(1)
            evs[ix,1]=realized.reshape(-1,2).sum(1)
        for n,(u,v)in zip(d[2],evs):
            books[int(n)].add(int(u),int(v))
            books[0].add(int(u),int(v))
        if t%32==31:print(t+1,flush=True)
    receipt=dict(sha=ev.LOCK,seed=SEED,total=BATCHES*SIZE,
                family_threshold=FAMILY,books={n:b.read() for n,b in books.items()})
    print(receipt,flush=True)
    raw=(json.dumps(receipt,sort_keys=True,indent=1)+'\n').encode()
    (out/'cc_extra.json').write_bytes(raw)
    print(hashlib.sha256(raw).hexdigest())

if __name__=='__main__':experiment(Path(sys.argv[2]))
