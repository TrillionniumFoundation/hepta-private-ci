"""Exact proof for a minimum spacing of twelve control microsteps.
The finite proof concerns the frozen integer rank-cover readout, not arbitrary heads.
"""
from pathlib import Path
import sys,json,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_stability import *
SPACE=12
LATTICE=10**10
def down(x):return F(math.floor(x*LATTICE),LATTICE)
def up(x):return F(math.ceil(x*LATTICE),LATTICE)
def interval_image(x,t,errb,errr):
    l,h,p,q=x
    d,g,c,a,r=t
    return d*l+g*p-errb,d*h+g*q+errb,a*p-errr,a*q+errr
def pulse_image(x,act,off,rad):
    # Entering state minus the reference row. Common incoming b cancels.
    d,g,c,a,r=act
    D,G,C,A,R=off
    assert d==D
    lo,hi,l,h=interval_image(x,act,2*EPS,2*EPS)
    b0=(g-G)/2+c-C
    r0=(a-A)/2+r-R
    eb=abs(g-G)*rad
    er=abs(a-A)*rad
    return lo+b0-eb,hi+b0+eb,l+r0-er,h+r0+er
def enclosed(c,x):
    l,h,p,q=c
    return l<=x[0]<=x[1]<=h and p<=x[2]<=x[3]<=q
def phase_box(pulse,off,control,block,rad):
    def images(x):
        out=[pulse_image(x,a,off,rad)for a in (off,pulse)]
        return out,[interval_image(y,block,2*EPS,2*EPS)for y in out]+[interval_image(x,control,6*U,4*U)]
    x=(F(0),)*4
    for it in range(1000):
        leaves,vals=images(x)
        if all(enclosed(x,y)for y in vals):
            assert enclosed(x,(F(0),)*4)
            return x,it,leaves
        x=tuple((up if k%2 else down)((max if k%2 else min)([x[k]]+[z[k]for z in vals]))for k in range(4))
    raise ArithmeticError('no stable box')
def certificate(core,mq):
    hold,pos,_,ops=init(core)
    ma=[matrix(hold,pos,j)for j in range(5)]
    off=ma[4]
    control=coeffs(core,ACTUAL)
    block=power(control,SPACE)
    d,g,c,a,f=control
    assert d+g<=F(73,100)and a<=F(77,100)
    assert max(d+g,a)*EPS+3*U<EPS
    jitter=abs(a/2+f-F(1,2))
    assert jitter/(1-a)<EPS
    # Inductive reference ready bound, before every query.
    rad=F(2,5)*block[3]+2*EPS
    assert rad<F(1,1000)
    assert a*rad+jitter+2*U<=rad
    assert abs(off[3]/2+off[4]-F(1,2))+off[3]*rad+EPS<=F(2,5)
    proof=[phase_box(p,off,control,block,rad)for p in ma[:4]]
    score={}
    for width,layers in ((1024,24),(2048,30),(2560,38)):
        weights=mq.rows(width,layers)['output']
        s=F(float(np.float32(layers**-.5)))
        w=tuple(F(float(z))*s for z in weights)
        mass=sum(map(abs,w))
        l=h=F(0)
        for i in range(40):
            ends=proof[i//10][2]
            vals=[6*w[i]*z-int(mq.COST[i%10])*k for k,row in enumerate(ends)for z in row[:2]]
            l+=min(vals);h+=max(vals)
        residual=abs(sum(w))*4
        dense=mass*4*42*U/(1-42*U)
        fp=mass*8*U
        total=max(abs(l),abs(h))+residual+dense+fp
        assert total<F(1,2),(float(l),float(h),float(total))
        score[width]=dict(low=float(l),high=float(h),residual=float(residual),dense=float(dense),
                         activation=float(fp),total=float(total),rational=str(total))
    return dict(reference_radius=float(rad),entry_boxes=[[str(y)for y in x]for x,n,b in proof],
           iterations=[n for x,n,b in proof],upper=score)

def repeated(core,mq,width,layers):
    d,w=drive_matrix(mq,width,layers)
    hold,pos,neg,ops=init(core)
    cut=cutoffs(hold,ops)
    n=256
    rng=np.random.default_rng(21471)
    def tick(b,r,j):
        z=encode_control(np.zeros(n,dtype=int),j)
        v=normalize(z,width)@d.T-np.float32(32)
        assert (v[:,:41]==ACTUAL).all()
        return core.step(b,r,v)
    def query(b,r,masks):
        query_drive=normalize(mq.seq(masks),width)@d.T-np.float32(32)
        for j in range(5):b,r=core.step(b,r,query_drive[:,j])
        y=6*(b[:,:41]-.375)@w*np.float32(layers**-.5)
        return b,r,y
    b=r=np.full((n,42),.5,dtype='f4')
    idle=np.zeros(n,dtype=int)
    for _ in range(24):b,r=tick(b,r,idle)
    b0,r0=b,r
    # Two identical adverse queries, all negative-cost bits (5,6,9) active.
    adverse=np.full((n,4),608,dtype='i8')
    target=mq.ideal(adverse)
    assert (target==-564).all()
    first_b,first_r,first_y=query(b,r,adverse)
    assert (np.rint(first_y)==target).all()
    for _ in range(SPACE-1):first_b,first_r=tick(first_b,first_r,idle)
    _,_,bad=query(first_b,first_r,adverse)
    assert (np.rint(bad)!=target).all()
    first_b,first_r=tick(first_b,first_r,idle)
    _,_,good=query(first_b,first_r,adverse)
    assert (np.rint(good)==target).all()
    # Variable controls, including active writes. Ages include the five idle clocks of each query.
    b,r=b0,r0
    skip=(12,13,14,15,16,17,18,19,20,21,22,23,24,29,32,38)
    peak=0.
    nonzero=0
    for i in range(64):
        gap=skip[i%len(skip)]
        # Always use a fresh A or B when its pulse fits, otherwise let the old age advance.
        if gap<16:tags=np.full(n,1,dtype=int)
        else:tags=rng.integers(1,3,size=n)
        starts=gap-np.asarray(PULSES)[tags]
        for j in range(gap):
            b,r=tick(b,r,np.where(j>=starts,tags,0))
        masks=rng.integers(0,1024,size=(n,4))
        masks[:8]=adverse[:8]
        b,r,y=query(b,r,masks)
        expected=mq.ideal(masks)
        mem=response(b[:,-1],cut)
        assert (mem==tags).all() and (np.rint(y)==expected).all()
        nonzero+=int((mem>0).sum())
        peak=max(peak,float(abs(y-expected).max()))
    return dict(queries=n*64,position_hits=nonzero,peak=peak,expected=-564,
        first=float(first_y[0]),at11=float(bad[0]),at12=float(good[0]))
def run(root):
    assert __debug__
    core,mq=attach(root)
    # Recheck the fixed implementation's preconditions before invoking the certificate.
    import span_stability
    check=span_stability.run(root)
    assert json.loads(json.dumps(check))==json.loads((ROOT/'span_stability.json').read_bytes())
    return dict(control_spacing=SPACE,certificate=certificate(core,mq),
                tests={w:repeated(core,mq,w,d)for w,d in ((1024,24),(2048,30),(2560,38))},
                source={k:sha((ROOT/k).read_bytes())for k in ('span_repeat.py','span_stability.py','span_stability.json')})
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
