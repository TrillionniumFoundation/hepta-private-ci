"""Simulator, telemetry and evaluator-side injection truth."""
from design import *
from identify import *
from dense import add_draws,SEEDS
from copy import deepcopy

SCHEMA=('base','swap','joint','lag','broken')
OTHERS=('double','offgrid','tiny')
COORDS=(3,73,74,77,36,15,85)
BITS=(20,24,36)
LAYOUT_SEED=109128833
TELEMETRY=91204879
CONFIRM=734860919


def relabel(net,order,sign,pair=(0,0),faults=()):
    t=joined(net)
    for row,col,n in faults:t[row,col]+=n/32
    i,j=pair
    t[:,[i,j]]=t[:,[j,i]]
    t=t[order]*sign[:,None]
    _,_,v,d=arrays(net)
    return mapping(t[:,:85],t[:,85],v[:,order]*sign,d)


def variant(cfg,index,mode):
    rng=np.random.default_rng(LAYOUT_SEED+index)
    taps=rng.choice(48,3,replace=False)
    j,l=map(int,taps[:2])
    order=rng.permutation(48)
    signs=rng.choice([-1,1],48)
    pair=(0,0)if mode=='base'else PAIRS[index]
    dose=int(rng.integers(1,9)*rng.choice([-1,1]))
    events=dict(base=[],swap=[],joint=[(j,COORDS[index],dose)],
                lag=[(j,6,4)],broken=[(j,4,-4)],
                double=[(j,8,-4),(l,85,5)],offgrid=[(j,8,2.5)],
                tiny=[(j,8,2.**-40)])[mode]
    local=add_draws(cfg,index)
    clean=relabel(cfg['network'],order,signs)
    bad=relabel(local['network'],order,signs,pair,events)
    expected=None
    if mode in SCHEMA:
        if events:
            src,k,m=events[0]
            target=int(np.argsort(order)[src])
            if k==6 and m%2==0:k,m=5,m//2
            expected=Patch(pair,target,k,-int(signs[target])*m)
        else:expected=Patch(pair,0,0,0)
    return (reload_cfg(dict(cfg,network=bad)),taps,expected,reload_cfg(dict(cfg,network=clean)))


def emit(healthy,panel,X,taps):
    policy=actor(healthy)
    observations=[]
    for (p,s),x in zip(panel,X,strict=True):
        raw=np.r_[bus_values(p,s,policy),1.]
        assert np.array_equal(raw,x)
        w,b,_,_=arrays(healthy['network'])
        a=w@raw[:-1]+b
        observations.append([*abs(a[taps]),float(a@a)])
    return np.asarray(observations).T


def contaminate(values,seed,bits):
    rng=np.random.default_rng(seed)
    traces=[]
    for sequence in values:
        code=encode(sequence,bits)+rng.integers(-1,2,len(sequence))
        deleted,corrupt=rng.choice(len(sequence),2,replace=False)
        kept=np.ones(len(sequence),bool)
        kept[deleted]=False
        code[corrupt]+=int(rng.choice([-1,1]))*(1<<(bits-4))
        code[deleted]=0
        traces.append(Tap(code,kept,bits))
    return traces


def controls(healthy,bad,index,p7,p8,slots):
    out={}
    a,x,_=p7
    raw=emit(healthy,a,x,slots)
    w=abs(joined(healthy['network'])[slots[0],:85])
    cols=np.tile(np.arange(85),2)
    b,y,_=p8
    raw8=emit(healthy,b,y,slots)
    for bits in BITS:
        tap=contaminate(raw,TELEMETRY+index,bits)[0]
        answers=cross_only(bad['network'],x,tap)
        words=contaminate([w[cols]],TELEMETRY+index+41,bits)[0]
        static=partial_row(bad['network'],words.code,bits,cols,words.kept)
        aa=contaminate(raw8,TELEMETRY+index+17,bits)
        out[bits]=(aa,dict(seven=len(answers),correct=answers==[PAIRS[index]],
           static=len(static),static_ok=static==[PAIRS[index]]))
    return out


def diagnostics(bad,X,streams,expected):
    found,bridges,hits=search(bad['network'],X,streams[:3],streams[-1])
    answer=found[0]if len(found)==1 else None
    meta=dict(bridges=bridges,energy=hits,solutions=len(found),match=answer is not None and answer==expected)
    return answer,meta


def inspect_input(net,other):
    t=joined(net)-joined(other)
    peak=float(np.max(abs(t)))
    t[:,5]+=t[:,6]*.5
    t[:,6]=0.
    return dict(max_word=peak,quotient=float(np.max(abs(t))))
