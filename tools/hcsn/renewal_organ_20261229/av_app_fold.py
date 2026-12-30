"""Sufficient and necessary extra bits after all lag words admit one common continuation.
No application trial import, no current target or unpublished costs in the compressor.
"""
from pathlib import Path
from math import gcd
from hashlib import sha256
import sys,os,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
os.environ['AV_PERIOD_DEPS']=str(Path(sys.argv[1]).resolve())
from av_posterior_gate import PosteriorSelector,g
from av_period_gate import D,read_mask,pair_rows,pack
from av_app_row import invoke,ID,CYCLE
need=g.need


def predict(word,period,offset):
    return int((word>>(period-1-offset%period))&1)


def compress(s):
    """Return a four-bit code only when dropping all other lags preserves future decisions."""
    if s._running is not None or s.age<D:return None
    mask=read_mask(s.hia_rows())
    d=mask.bit_length()
    if d<=16:return None
    for j in range(1,d):
        if not (mask>>(j-1))&1:continue
        for u in range(j+d-gcd(d,j)):
            if predict(s.past,j,u)!=predict(s.past,d,u):return None
    return d-17


def deployed_copy(s,engine):
    code=compress(s)
    need(code is not None,'no exact fold')
    clone=PosteriorSelector.restore(s.snapshot(),engine)
    clone._rows=pair_rows(1<<(code+16))
    return code,clone


def advance(p,exponent=1):
    for _ in range(exponent):p=tuple(p[j] for j in CYCLE)
    return p


def one_step(s,y,reverse=False):
    a=s.begin()
    p=s.parent if y else advance(s.parent,1+int(reverse))
    obs,bits=invoke(s,p,a)
    return a,obs['reset'],bits


def witnesses(engine):
    count=0
    suffix=None
    behavior=[]
    receipts=[]
    for d in range(17,33):
        labels=[int((t-79)%d==0) for t in range(96)]
        need(labels[-32:]==[0]*15+[1]+[0]*16,'suffix')
        adjustment=(-labels.count(0))%3
        sel=PosteriorSelector(ID,'truth',engine=engine)
        stream=[]
        for i,y in enumerate(labels):
            fix=not y and adjustment>0
            a,r,obs=one_step(sel,y,fix)
            if fix:adjustment-=1
            need(not r and (i<62 or a==y),'maturity')
            stream.append([a,obs])
        prior=sel.snapshot()['state'].copy()
        prior.pop('rows')
        signature=sha256(pack([prior,stream[-32:]])).hexdigest()
        if suffix is None:suffix=signature
        need(signature==suffix and sel.parent==ID,'common recent observations')
        code=compress(sel)
        need(code==d-17,'code')
        # Repeat the same all-far environment as long as needed for a distinguishing test.
        # Delay codes differ at the first selected arm before the exogenous divergence.
        acts=[]
        for t in range(16):
            arm=sel.begin()
            acts.append(arm)
            expected=int(t==d-17)
            need(arm==expected,'decision word')
            invoke(sel,sel.parent if expected else advance(sel.parent),arm)
        behavior.append(acts)
        count+=1
        receipts.append([d,code,acts.index(1),sha256(pack(stream)).hexdigest()])
    need(len(set(tuple(x) for x in behavior))==16,'necessary bits')
    return dict(prefix_length=96,distinct_delays=count,bits=4,shared_state_and_history=suffix,
                common_query_suffix=32,delay_to_next_transfer=receipts)


def equivalence():
    # Finite controls include small primitive periods with many active multiples.
    engine=g.IntegerCheck()
    steps=0
    resets=0
    inactive=0
    for d in range(1,33):
        for phase in range(d):
            x=PosteriorSelector(ID,'bandit',engine=engine)
            for t in range(62):one_step(x,int((t+phase)%d==0))
            code,y=deployed_copy(x,engine)
            need(0<=code<16,'size')
            for t in range(62,74):
                # Same causally selected actions up to and beyond one first mismatch.
                label=int((t+phase)%d==0)^int(t==67)
                u=one_step(x,label)
                v=one_step(y,label)
                need(u==v and x.parent==y.parent and x.misses==y.misses,'continuation')
                if t==67:
                    need(u[1]==1 and x.snapshot()==y.snapshot(),'canonical reset')
                    resets+=1
                steps+=1
                inactive+=int(compress(x) is None)
    # Refuse when two possible periods still imply incompatible futures.
    x=PosteriorSelector(ID,'truth',engine=engine)
    for bit in [0]*15+[1]+[0]*16:one_step(x,bit)
    need(compress(x) is None,'premature fold')
    return dict(period_phase_pairs=resets,paired_rounds=steps,unavailable_after_reset=inactive,
                premature_fold_rejected=True,integer_calls=engine.calls)


if __name__=='__main__':
    h=g.h.CarryAssembly()
    out=witnesses(h)
    out.update(hia_interpreter_calls=h.calls,comparison=equivalence(),application=False)
    print(json.dumps(out,indent=1,sort_keys=True))
