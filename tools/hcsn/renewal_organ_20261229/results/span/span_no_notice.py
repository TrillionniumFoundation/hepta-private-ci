"""Terminal queries can start after an arbitrary number of control pulses.
No prior knowledge of the terminal time. All sixteen input sign histories for
each block component, with a rational bound for 41-term dense reductions.
"""
from pathlib import Path
import sys,json,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_clock import *
COMMON={1024:3.534128189086914,2048:2.4990057945251465,2560:2.2351787090301514}
ACTUAL=np.float32(.64678955078125)

def constants():
    # Root is unique because (5/8+y/2)*exp(-2y) is strictly decreasing.
    lo,hi=0.,1.
    for _ in range(56):
        y=(lo+hi)*.5
        if (.625+y/2)*math.exp(-2*y)>.5:lo=y
        else:hi=y
    return .825-(lo+hi)/2

def paths(core):
    b=r=np.full(1024,.5,dtype='f4')
    old={}
    for n in range(128):
        assert (b==b[0]).all()and (r==r[0]).all()
        s=(float(b[0]),float(r[0]))
        if s in old:
            assert old[s]==n-1
            return list(old)
        old[s]=n
        b,r=advance(core,b,r,ACTUAL)
    raise ArithmeticError('not stationary')

def controls(width):
    f=normfactor(width)
    assert np.float32(COMMON[width])*f-32==ACTUAL
    m=COMMON[width]
    aux=np.float32(np.array([64,31])/f)
    assert np.array_equal(aux*f-32,[32,-1])
    return m,aux

def drive_matrix(mq,width,layers):
    x=mq.rows(width,layers)
    d=np.zeros((42,32),dtype='f4')
    d[:41]=x['drive.weight'][:,:32]
    assert not d[:,14:31].any()
    m,a=controls(width)
    d[:41,14]=m;d[-1,19:21]=a
    assert (d[:41,31]==0).all()
    return d,x['output']

def histories(mq,d,width):
    # Four varying content bits on one column cover all possible histories
    # for that column. Every column receives the same history in each probe.
    z=np.array([[1023*((i>>j)&1)for j in range(4)]for i in range(16)],dtype='i8')
    seq=mq.seq(z)
    x=normalize(seq,width)
    a=x@d.T-np.float32(32)
    assert (a[:,:,-1]==-32).all()and (a[:,:,-2]==-32).all()
    for j in range(4):
        for k in range(10):
            col=a[:,:,10*j+k]
            ideal=(seq[:,:,k]+seq[:,:,10+j]-1)*32
            assert np.max(abs(col-ideal))<.0001
    return z,a[:,:,:41]

def read_all(core,states,pre):
    # Each element is pointwise, no other column enters its recurrence.
    n=len(states)
    b,r=[np.broadcast_to(np.asarray(q,dtype='f4')[:,None,None],(n,16,41)).copy()for q in zip(*states)]
    for j in range(5):
        drives=np.broadcast_to(pre[None,:,j,:],b.shape).copy()
        b,r=core.step(b,r,drives)
    return 6*(b-.375)

def interval(v,weight,layers,cost):
    # For fixed history time i the real error in a dense linear readout
    # is confined to the Minkowski sum of the 41 single-column error ranges.
    s=F(float(np.float32(layers**-.5)))
    ws=tuple(F(float(k))*s for k in weight)
    unit=F(1,1<<24)
    gamma=42*unit/(1-42*unit)
    worst=F(0);raw=F(0);rounds=F(0)
    for m in v:
        lo=hi=total=F(0)
        for j in range(41):
            phase=j//10
            charge=int(cost[j%10])if j<40 else 0
            # group the 16 columns only after observing the actual pointwise values
            ext=set((float(value),charge*((k>>phase)&1))for k,value in enumerate(m[:,j]))
            terms=[(F(h)*ws[j],a)for h,a in ext]
            delta=[p-a for p,a in terms]
            lo+=min(delta);hi+=max(delta);total+=max(abs(p)for p,a in terms)
        error=max(abs(lo),abs(hi))
        dot_bound=total*gamma
        raw=max(raw,error);rounds=max(rounds,dot_bound)
        worst=max(worst,error+dot_bound)
    assert worst<F(1,2)
    return dict(exact_component_upper=float(raw),dense_rounding=float(rounds),combined=float(worst),
                bound_numerator=str(worst.numerator),bound_denominator=str(worst.denominator))

def continuous(core,mq,width,layers,d,w,states,cut):
    # Timing is not supplied to the 41 or 42 response weights. A single terminal
    # read is allowed after any control prefix, including the initialization clear.
    rng=np.random.default_rng(6173415)
    extra=1024
    masks=np.vstack([np.tile([25,26,28,16],(36,1)),rng.integers(0,1024,(extra,4))])
    objectives=[(gap,k)for gap in range(12)for k in (1,2,3)]
    objectives+=list(zip(rng.integers(0,21,extra),rng.integers(1,4,extra)))
    n=len(objectives)
    # Every case starts with .5/.5, consumes at least one 24-pulse clear
    # then a write and a gap. Only the final read has non-control inputs.
    lengths=rng.integers(0,65,n)
    ages=np.array([g for g,k in objectives])
    tags=np.array([k for g,k in objectives])
    durations=np.asarray(PULSES)[tags]
    starts=DELAY+lengths
    ends=starts+durations
    total=ends+ages
    b=r=np.full((n,42),.5,dtype='f4')
    for j in range(int(total.max())):
        active=j<total
        writes=(j>=starts)&(j<ends)&(tags<3)
        z=encode_control(np.zeros(n,dtype=int),np.where(writes,tags,0))
        a=normalize(z,width)@d.T-np.float32(32)
        assert (a[:,:41]==ACTUAL).all()
        nb,nr=core.step(b,r,a)
        b,r=np.where(active[:,None],nb,b),np.where(active[:,None],nr,r)
    expected=np.array([states[min(t,len(states)-1)]for t in total])
    assert (b[:,:41]==expected[:,0:1]).all()and (r[:,:41]==expected[:,1:2]).all()
    q=normalize(mq.seq(masks),width)@d.T-np.float32(32)
    for j in range(5):b,r=core.step(b,r,q[:,j])
    y=6*(b[:,:41]-.375)@w*np.float32(layers**-.5)
    assert np.array_equal(np.rint(y).astype(int),mq.ideal(masks))
    memory=response(b[:,41],cut)
    target=np.where((ages+5<=H)&(tags<3),tags,0)
    assert np.array_equal(memory,target)
    return dict(rows=n,common_suffix=36,unannounced=extra,old_correct=n,new_correct=n,
        peak=float(abs(y-mq.ideal(masks)).max()),range=[int(total.min()),int(total.max())])

def run(root):
    assert __debug__
    core,mq=attach(root)
    states=paths(core)
    hold,_,_,ops=init(core)
    cut=cutoffs(hold,ops)
    results={}
    for width,layers in ((1024,24),(2048,30),(2560,38)):
        d,w=drive_matrix(mq,width,layers)
        z,pre=histories(mq,d,width)
        v=read_all(core,states,pre)
        cert=interval(v,w,layers,mq.COST)
        actual=continuous(core,mq,width,layers,d,w,states,cut)
        results[width]=dict(common=COMMON[width],actual=float(ACTUAL),f=float(normfactor(width)),
                           envelope=cert,measured=actual)
    return dict(drive_root=constants(),orbit=len(states),fixed_at=len(states)-1,fixed=states[-1],
       ready_peak=max(abs(r-.5)for b,r in states),masks=1<<40,results=results,
       sources={n:sha((ROOT/n).read_bytes())for n in ('span_no_notice.py','span_cell.py','span_test.py','span_clock.py')})
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
