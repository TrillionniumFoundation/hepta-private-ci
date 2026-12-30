"""Continuous 42-row replay from .5/.5 without a state transplant."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_clock import *
def evaluate(core,mq,width,layers):
    f=normfactor(width)
    q=line(core,f)
    old=mq.rows(width,layers)
    # Retain every old coefficient outside the previously silent control columns.
    drive=np.zeros((42,32),dtype='f4')
    drive[:41]=old['drive.weight'][:,:32]
    assert not drive[:,14:31].any()
    drive[:41,15:18]=q['sync']
    drive[41,19:21]=q['extra']
    gate=np.zeros_like(drive)
    gate[:41]=old['gate.weight'][:,:32]
    assert not old['time.weight'].any()and not old['time.bias'].any()
    gb=np.concatenate([old['gate.bias'],np.array([128],dtype='f4')])
    Hold,_,_,ops=init(core)
    cut=cutoffs(Hold,ops)
    n=36
    t=80+24+11
    waves=np.zeros((n,t),dtype=int)
    answer=[]
    for i,(delay,tag) in enumerate(itertools.product(range(12),(1,2,3))):
        waves[i,t-delay-PULSES[tag]:t-delay]=tag if tag!=3 else 0
        answer.append(tag if tag!=3 else 0)
    phase=np.zeros_like(waves)
    phase[:,-3:]=[1,2,3]
    controls=encode_control(phase.ravel(),waves.ravel()).reshape(n,t,32)
    masks=np.tile(np.array([25,26,28,16]),(n,1))
    z=np.concatenate([controls,mq.seq(masks)],axis=1)
    x=normalize(z,width)
    a=x@drive.T-np.float32(32)
    g=x@gate.T+gb
    assert (g[:,:t,:41]<-100).all()and (g[:,t:,:41]>100).all()and (g[:,:,41]>100).all()
    assert ((a[:,:t-3,:41]==-32).all()and (a[:,t-3:t,:41]==np.array(q['pre'])[None,:,None]).all())
    assert np.array_equal(a[:,:t,41],np.asarray((-32,32,-1))[waves])
    assert (a[:,t:,41]==-32).all()
    b=r=np.full((n,42),.5,dtype='f4')
    for j in range(t-3):b,r=core.step(b,r,a[:,j])
    assert (b[:,:41]==3/16).all()and (r[:,:41]==1).all()
    for j in range(t-3,t):b,r=core.step(b,r,a[:,j])
    assert (b[:,:41]==.5).all()and (r[:,:41]==.5).all()
    for j in range(t,t+5):b,r=core.step(b,r,a[:,j])
    hit=response(b[:,-1],cut)
    assert np.array_equal(hit,answer)
    qc=6*(b[:,:41]-.375)@old['output']*np.float32(layers**-.5)
    target=mq.fast(masks,width,layers)
    assert np.array_equal(np.rint(qc).astype(int),mq.ideal(masks))
    # Verify peak errors if the preparation sequence is omitted.
    u=np.full((n,41),.1875,dtype='f4')
    v=np.ones_like(u)
    for j in range(t,t+5):u,v=core.step(u,v,a[:,j,:41])
    omit=6*(u-.375)@old['output']*np.float32(layers**-.5)
    # Independent disruptive masks to reveal any lost old functionality.
    basis=np.zeros((4096,4),dtype='i8')
    for j in range(4):basis[j*1024:(j+1)*1024,j]=np.arange(1024)
    full=np.concatenate((basis,np.random.default_rng(203159).integers(0,1024,size=(4096,4))))
    query=normalize(mq.seq(full),width)@drive.T-np.float32(32)
    u=np.full((len(full),42),.1875,dtype='f4');v=np.ones_like(u)
    x1,x2=u.copy(),v.copy()
    for prep in q['pre']:
        arr=np.full_like(u,prep);arr[:,-1]=-32
        x1,x2=core.step(x1,x2,arr)
    assert (x1[:,:41]==.5).all()and (x2[:,:41]==.5).all()
    for j in range(5):
        x1,x2=core.step(x1,x2,query[:,j])
        u,v=core.step(u,v,query[:,j])
    def score(z):return 6*(z[:,:41]-.375)@old['output']*np.float32(layers**-.5)
    targetall=mq.ideal(full)
    correct=score(x1); baseline=score(u)
    assert np.array_equal(np.rint(correct).astype(int),targetall)
    return dict(q,continuous=n,ticks=t+5,appended_hits=int((hit==answer).sum()),
               old_shift=float(np.max(abs(qc-target))),old_preserved=n,old_without_prep_error=float(np.max(abs(omit-target))),
               arbitrary=len(full),no_prep_wrong=int((np.rint(baseline)!=targetall).sum()),
               sync_wrong=int((np.rint(correct)!=targetall).sum()),sync_peak=float(abs(correct-targetall).max()),
               no_prep_peak=float(abs(baseline-targetall).max()))
def run(root):
    core,mq=attach(root)
    return dict(source=sha(Path(__file__).read_bytes()),clock=sha((ROOT/'span_clock.py').read_bytes()),
               results={w:evaluate(core,mq,w,d)for w,d in ((1024,24),(2048,30),(2560,38))})
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
