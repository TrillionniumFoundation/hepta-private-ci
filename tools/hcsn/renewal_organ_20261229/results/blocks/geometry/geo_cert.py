"""Local certificates for a five-event HCSN coordinate path; synthetic words only."""
from pathlib import Path
from fractions import Fraction as Q
from hashlib import sha256
import sys,os,itertools,math,json
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np
F=np.float32
def q(x):return Q.from_float(float(x))
def sha(b):return sha256(b).hexdigest()
def open_base(src):
    global w,c,syn
    src=Path(src).resolve()
    sys.path[:0]=[str(src/'results'/'blocks'),str(src)]
    import world_coords as w,core_small as c,mq_synapse as syn
    assert all((src/f).resolve()==Path(mod.__file__).resolve()for mod,f in
        [(w,'results/blocks/world_coords.py'),(c,'core_small.py'),(syn,'mq_synapse.py')])
    return {Path(mod.__file__).name:sha(Path(mod.__file__).read_bytes())for mod in (w,c,syn)}
def controls(width,d):
    params=syn.rows(width,d)
    inv=math.sqrt(15/64+1e-6)*8/math.sqrt(width)
    # Prove exact support of each detector before discarding other input bits.
    expected=np.zeros((41,width),dtype='f4')
    for i in range(40):expected[i,[i%10,10+i//10]]=32*inv
    assert np.array_equal(params['drive.weight'],expected)
    assert np.all(params['drive.bias']==-32)
    gate=np.zeros_like(expected)
    gate[:,31]=256*inv
    assert np.array_equal(params['gate.weight'],gate) and np.all(params['gate.bias']==-128)
    assert not params['time.weight'].any() and not params['time.bias'].any()
    v=np.arange(16,dtype='i8')
    seq=(((v[:,None]>>np.arange(4))&1)*1023)
    z=syn.seq(seq)
    assert np.all((z*z).sum(-1)==15)
    x=z*F(math.sqrt(width)/8)
    x/=np.sqrt((x*x).sum(-1,keepdims=True)/width+F(1e-6))
    a=x@expected[:,:32].T+params['drive.bias']
    g=x@gate[:,:32].T+params['gate.bias']
    active=((v[:,None]>>np.arange(4))&1)>0
    ideal=np.full(a.shape,-32,dtype='i8')
    for i in range(40):
        j=i//10
        ideal[:,:,i]+=32*(z[:,:,i%10]+z[:,:,10+j]).astype('i8')
    assert abs(a-ideal).max()<1/512 and g.min()>110
    h=w.state(seq,width,d)
    pulses=syn.pulses()
    y=np.column_stack([np.where(active[:,j//10],pulses[j//10],pulses[4]) for j in range(40)]+[np.full(16,pulses[-1])])
    assert np.array_equal(y,h)
    return dict(per_lane_histories=16,lanes=40,pre_error=float(abs(a-ideal).max()),gate_min=float(g.min()),
                signature=sha(h.tobytes()))
def centers(pre=None):
    dt=F(.525)
    p=np.array([-32,32],dtype='f4')if pre is None else pre
    x=F(.825)-p
    y=x.clip(min=0)
    z=np.exp(-y);zz=z*z
    gap=-np.expm1(-y)
    call=(gap*gap*(c.CALL_A*(2+z)+c.CALL_U*(3+2*z+zz))+c.CALL_W*(y*zz*zz-gap)).clip(0,1)
    put=((1+3*y)*np.exp(-3*y)).clip(0,1)
    hit=np.where(x>=0,(.625+.5*y)*zz,1-.375*np.exp(2*x.clip(max=0))).clip(0,1)
    lam=.5+hit;eq=.5/lam
    steady=(3*call+9*put+4*eq*hit)/16
    db=np.exp(-.75*dt);da=np.exp(-lam*dt)
    gap=(lam-.75)*dt
    assert (abs(gap)>1e-4).all()
    tail=np.where(gap>=0,db,da)*(-np.expm1(-abs(gap))/abs(gap))
    g=.75*.25*hit*(dt*tail)
    rb=-np.expm1(-.75*dt)*steady-g*eq
    ra=-np.expm1(-lam*dt)*eq
    return np.column_stack([np.full_like(g,db),g,rb,da,ra])
def slab(parts):
    a,b=F(parts-1/512),F(parts+1/512)
    start,end=sorted([int(x.view('u4'))for x in (a,b)])
    return np.arange(start,end+1,dtype='u4').view('f4')
def local_enum():
    # All representable FP32 preacts in all three sign slabs.
    lo=np.r_[slab(-96),slab(-32)]
    hi=slab(32)
    classes=[]
    C=centers()
    crange=max(float(abs(centers(v)-C[j]).max()) for j,v in enumerate([lo,hi]))
    assert crange<=2**-23
    for base in range(5):
        b=r=F(.5)
        for t in range(5):
            act=t==base and t<4
            d,g,c0,a,f=C[int(act)]
            v=hi if act else lo
            b1,r1=c.step(b,r,v)
            b,r=(d*b+g*r+c0),(a*r+f)
            assert np.all(b1==b) and np.all(r1==r)
        classes.append(float(F(6)*(b-F(.375))))
    assert np.array_equal(classes,syn.pulses())
    return dict(max_coefficient_delta=crange,negative=len(lo),positive=len(hi),classes=classes,centers=C.tolist())
def propagation(bits=23):
    # Exact rational enclosure of arbitrary coefficient perturbations and sequential rounding.
    C=centers()
    eps=Q(1,1<<bits);u=Q(1,1<<24)
    bands=[]
    for base in range(5):
        pair=[]
        for sign in (-1,1):
            b=r=Q(1,2)
            for t in range(5):
                act=t==base and t<4
                d,g,c0,a,f=[max(0,q(x)+sign*eps)for x in C[int(act)]]
                b,r=(d*b+g*r+c0+sign*3*u),(a*r+f+sign*2*u)
                assert 0<b<.95 and 0<r<.95
            h=6*(b-Q(3,8))+sign*7*u
            assert abs(h)<1
            pair.append(h)
        bands.append(pair)
    return bands
def formula(C,bands,A,offset,depth):
    # Bound error of original floating weights on an ID-independent union of state boxes.
    D=q(F(depth**-.5));u=Q(1,1<<24);gamma=42*u/(1-42*u)
    reports=[]
    for coeffs,line,bias in zip(C,A,offset):
        low=high=Q(-int(bias))
        size=Q(0)
        for i,wgt in enumerate(coeffs):
            d=q(wgt)*D
            possibilities=[]
            for which in ((0,1)if i<40 else (0,)):
                lag=i//10 if which else 4
                exact=int(line[lag])*int(w.BIT[i%10]) if which else 0
                possibilities.extend([d*x-exact for x in bands[lag]])
            low+=min(possibilities);high+=max(possibilities)
            choices=bands[4]+(bands[i//10]if i<40 else [])
            size+=abs(d)*max(map(abs,choices))
        exact=max(abs(low),abs(high))
        final=exact+gamma*size+Q(1,1<<120)
        assert final<Q(1,2),(line,bias,float(final))
        reports.append(dict(envelope=float(exact),dot=float(gamma*size),total=float(final)))
    return reports
def plans():
    # Prices on a displacement lattice. For the second interpretation use three blocks of signed distances.
    A=[];B=[]
    for gap in (1,128):
        for u,v in itertools.product((-1,0,1),repeat=2):
            A.append((2*u,2*v,-2*u,-2*v))
            B.append(gap*(u*u+v*v))
    for j in range(1,4):
        for k in (-1,1):
            row=[k,0,0,0];row[j]=-k
            A.append(tuple(row));B.append(0)
    A+=list(np.eye(4,dtype='i8')[1:])
    B+=[0]*3
    return np.asarray(A,dtype='i8'),np.asarray(B,dtype='i8')
def emit(d):
    A,B=plans()
    h=syn.pulses().astype('f8')
    s=math.sqrt(d)/(h[:4]-h[4])
    R=(A[:,:,None]*s[None,:,None]*w.BIT).reshape(-1,40)
    return np.column_stack([R,math.sqrt(d)*B/h[4]-R.sum(1)]).astype('<f4')
def certificate(scale):
    width,d=c.SPECS[scale]
    controls_report=controls(width,d)
    bands=propagation()
    A,B=plans()
    r=emit(d)
    world=formula(w.matrix(d),bands,np.array(w.OPS),[0]*9,d)
    own=formula(r,bands,A,B,d)
    return dict(detectors=controls_report,world=world,geometry=own,weight_sha=sha(r.tobytes()))
def tenbit(a):
    # FP32 exponent, 10 fraction bits, independent nearest-even operand rounding.
    assert a.dtype==F and np.isfinite(a).all()
    t=a.view('<u4')
    return ((t+4095+((t>>13)&1))&np.uint32(0xffffe000)).view('<f4')
def recode(h):
    taps=syn.pulses()
    den=np.repeat(taps[:4]-taps[-1],10)
    z=np.ones_like(h)
    z[:,:40]=1+(h[:,:40]-h[:,40:])/den
    return tenbit(z)
def integer_weights(A,B):
    matrix=(A[:,:,None]*w.BIT).reshape(-1,40)
    return np.column_stack([matrix,B+A.sum(1)]).astype('<f4')
def compact():
    A,B=plans()
    return integer_weights(np.vstack([np.array(w.OPS),A]),np.r_[np.zeros(9,dtype='i8'),B])
def low_proof(bits=23):
    bands=propagation(bits)
    p=syn.pulses()
    errors=[]
    u=Q(1,1<<24)
    for j in range(4):
        den=q(p[j]-p[4])
        for i in (0,1):
            # Precomputed denominator stored in FP32; subtraction, division, addition.
            delta=max(abs((z-ref)/den-i) for z in bands[j if i else 4] for ref in bands[4])
            total=delta+u/den+6*u
            assert total<Q(1,4096)
            errors.append(float(total))
    M=compact()
    assert np.array_equal(tenbit(M),M) and np.array_equal(M,np.rint(M))
    maxsum=int((2*abs(M)).sum(1).max())
    assert maxsum<2**24
    return dict(radius=float(max(errors)),required=2**-12,integer_peak=int(abs(M).max()),
                worst_abs_sum=maxsum,weights=sha(M.tobytes()))
def drive_proof():
    # Conservative factor for the 15 nonzero input coordinates, sum, sqrt, normalization and products.
    u=Q(1,1<<24)
    z=((1+u)/(1-u))**64-1
    drive=64*z+96*u
    gate=256*z+384*u
    assert drive<Q(1,512) and gate<1
    return dict(pre_radius=float(drive),gate_radius=float(gate))
def examples():
    v=np.zeros((4096,4),dtype='i8')
    for j in range(4):v[j*1024:(j+1)*1024,j]=np.arange(1024)
    return v,np.array(list(itertools.product([0,511,512],repeat=4)),dtype='i8')
def reduced(scale):
    width,d=c.SPECS[scale]
    reports={}
    for tag,U in zip(['isolated','corners'],examples()):
        X=w.state(U,width,d)
        W=w.matrix(d)
        T=w.truth(U)
        val=tenbit(X)@tenbit(W).T*F(d**-.5)
        err=np.abs(val-T)
        idx=np.unravel_index(err.argmax(),val.shape)
        count=int(np.count_nonzero(np.rint(val)!=T))
        assert np.array_equal(recode(X)@compact()[:9].T,T)
        reports[tag]=dict(failures=count,rows=len(U),peak=float(err[idx]),
                witness=U[idx[0]].tolist(),operation=w.NAMES[idx[1]],integer=int(T[idx]),
                reduced=float(val[idx]))
    if width==1024:
        assert reports['isolated']['failures']==0 and reports['corners']['failures']>0
    return reports
def input_check():
    u=examples()[0]
    z=syn.seq(u)
    assert z.dtype==F and z.shape==(4096,5,32)
    for j in range(4):
        assert np.all(z[:,j,10+j]==1)
        for i in range(4):
            if i!=j:assert np.all(z[:,j,10+i]==-1)
        assert np.all(z[:,j,:10]@np.exp2(np.arange(10))==2*u[:,j]-1023)
    assert np.isin(z[:,:4,:10],[-1,1]).all()
    assert (z[:,4,:14]==-1).all() and (z[:,:,31]==1).all()and not z[:,:,14:31].any()
    return sha(z.tobytes())
def freeze():
    import base64
    def pack(x):
        b=x.astype('<f4').tobytes()
        return dict(shape=list(x.shape),dtype='<f4',sha=sha(b),data=base64.b64encode(b).decode())
    h=syn.pulses()
    return dict(prefix=pack((h[:4]-h[4]).reshape(1,4)),calibrated=pack(compact()),
            fp={k:pack(np.vstack([w.matrix(d),emit(d)]))for k,(width,d)in c.SPECS.items()})
def bank():
    return (json.dumps(freeze(),sort_keys=True,indent=1)+'\n').encode()
def unpack_bank(scale):
    import base64
    p=Path(__file__).with_name('geo_weights.json').read_bytes()
    assert p==bank()
    page=json.loads(p)
    def read(z):
        b=base64.b64decode(z['data'],validate=True)
        assert sha(b)==z['sha']
        return np.frombuffer(b,'<f4').reshape(z['shape'])
    assert np.array_equal(read(page['prefix'])[0],syn.pulses()[:4]-syn.pulses()[4])
    return read(page['calibrated']),read(page['fp'][scale])
def certificate_all():
    return dict(checked='all signed 10-bit words in four frames',number=1<<40,
                 input_sha=input_check(),parameters=sha(bank()),detector_slab=drive_proof(),saturation=local_enum(),
                 repaired=low_proof(),coeff_abs_tolerance=2**-23,
                 scales={k:dict(certificate=certificate(k),reduced=reduced(k))for k in c.SPECS})
if __name__=='__main__':
    pins=open_base(sys.argv[1])
    print(json.dumps(dict(sources=pins,results=certificate_all()),sort_keys=True,indent=1))

