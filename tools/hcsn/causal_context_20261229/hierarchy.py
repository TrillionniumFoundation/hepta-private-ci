"""Two time axes: event-time updates within a file, and a source-level prior."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'causal_language_20261229'
sys.path.insert(0,str(OLD))
from controller import Observer,normalized,check,step,Native,COEFF,Q,PRIOR
from field import Field,SIZES,softmax
from extract import events
from trial import scoring,save

PROGRAMS=('prior_count','hcsn92','shared','editor','suffix','temporal_suffix','local_shared')
UNIFORM=np.ones(len(PROGRAMS))/len(PROGRAMS)


class Suffixes:
    def __init__(self,op):
        self.table={}
        self.op=op
        self.prefix=[]
        self.pending=None
        self.t=0

    def predict(self,j,base):
        check(self.pending is None,'feedback missing')
        self.pending=[(j,tuple(self.prefix[-d:])) for d in range(1,1+len(self.prefix))]
        slow=base['hcsn92'].copy()
        exact=base['prior_count'].copy()
        for k,key in enumerate(self.pending,1):
            if key not in self.table:
                continue
            counts,b,a=self.table[key]
            escape=1.+.5*k+np.count_nonzero(counts)
            exact=normalized(counts+escape*exact)
            # r = .92. Decode unnormalized effective counts without dividing by
            # the elapsed length; a no-history visit falls back to its parent.
            decayed=np.maximum(0.,(64*(a/Q)-22)/6)/.08
            slow=normalized(decayed+escape*slow)
        return exact,slow

    def reveal(self,j,y):
        check(self.pending is not None and all(k[0]==j for k in self.pending),'address')
        q=tuple(c[y,6:] for c in COEFF)
        for order,key in enumerate(self.pending,1):
            if key not in self.table:
                self.table[key]=(np.zeros(6),np.full(6,3*Q//8,np.int64),np.full(6,22*Q//64,np.int64))
            c,b,a=self.table[key]
            c[y]+=1
            b,a=step(q,b,a) if self.op is None else self.op(q,b,a,order,self.t)
            self.table[key]=c,b,a
        self.t+=1
        self.prefix=(self.prefix+[(j,y)])[-4:]
        self.pending=None


def programs(rows,op=None):
    base=Observer(op)
    context=Suffixes(op)
    bank=[]
    for _,j,y in rows:
        b=base.predict(j)
        suffix,slow=context.predict(j,b)
        bank.append(np.stack([b['prior_count'],b['hcsn92'],b['shared'],b['editor'],
                              suffix,slow,(b['shared']+b['editor'])/2]))
        context.reveal(j,y)
        base.reveal(y)
    return np.array(bank),len(context.table)


def causes(names,panel):
    return {n:np.array([y for _,j,y in panel[n]],int) for n in names}


def source_prior(names,out,y):
    u=np.zeros(len(PROGRAMS))
    for n in names:
        ll=np.log(out[n][np.arange(len(y[n])),:,y[n]]).mean(axis=0)
        u+=ll-ll.mean()
    return .25*UNIFORM+.75*softmax(2*u)


def mix(policies,y,initial,share):
    check(0<=share<=1 and min(initial)>=0 and abs(initial.sum()-1)<1e-12,'initial')
    active=initial.copy()
    predictions=[]
    for bank,answer in zip(policies,y,strict=True):
        p=active@bank
        predictions.append(p)
        after=normalized(active*bank[:,answer])
        active=(1-share)*after+share*initial
    return np.stack(predictions)


def split(panel):
    order=sorted([k for k,r in panel.items() if r],key=lambda s:hashlib.sha256(
           ('cycle2/'+s).encode()).digest())
    return order[::2],order[1::2]


def stream(rows):
    return tuple((j,y) for _,j,y in rows)


def variants(bank,y,prior,unique):
    filtered=np.array([0. if n in ('hcsn92','temporal_suffix') else w
                       for n,w in zip(PROGRAMS,prior)])
    # Shared and local still contain HCSN. Keep an additional no-HCSN pair.
    simple=normalized(np.array([w if k in ('suffix','prior_count') else 0.
                                 for k,w in zip(PROGRAMS,prior)]))
    out={k:bank[:,i,:] for i,k in enumerate(PROGRAMS)}
    out.update(inherited=mix(bank,y,prior,.05),reset=mix(bank,y,UNIFORM,.05),
       inherited_static=mix(bank,y,prior,0.),uniform=mix(bank,y,UNIFORM,1.),
       no_specialized=mix(bank,y,normalized(filtered),.05),count_only=mix(bank,y,simple,.05),
       unique_A=mix(bank,y,unique,.05),fresh_static=mix(bank,y,UNIFORM,0.))
    return out


def extract(folder):
    src=json.loads((HERE/'sources.json').read_bytes())
    panel={}
    for k in src['holdout']:
        raw=(folder/(k.replace('/','_')+'.hepta')).read_bytes()
        h=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        check([h,len(raw)]==src['blobs'][k],'Git identity')
        panel[k]=events(raw.decode())
    return panel
