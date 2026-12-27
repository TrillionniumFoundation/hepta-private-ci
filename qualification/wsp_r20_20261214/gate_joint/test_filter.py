"""Independent high-fee replay of point boxes. Guarded witnesses and controls."""
from dual import *
def forward(d,z,b,a,mode,window):
    p=b+a*softmax(z,axis=1)
    x=d['Y_cost']+.1
    val=(np.zeros((4,3)),d['V'],solve(p[:79],x[:79]))[mode]
    A,_=decisions(p,x,d['Y_ix'],val,360)
    for j in (120,240):
        y=d['Y_pay'][j:j+120]
        s=A[j:j+120]
        payments=np.where(s[:,None],s[:,None]*y[:,:,0]-y[:,:,1]-.5,0.)
        if not np.isfinite(payments).all():return 2
        if not (np.any(s>0) and np.any(s<0)):return 3
        if min(payments.sum(0))<=0:return 4
        q=payments.reshape(-1,window,3)
        u=0
        for t in reversed(range(window)):u=np.clip(q[:,t]+law.G*u,-4,4)
        if min(u.sum(0))<=0:return 5
    return 0

def test(root):
    d,c,z=setup(root)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'filter.so'
        subprocess.run(['g++','-std=c++17','-fsanitize=undefined','-fno-sanitize-recover=all','-O3','-fPIC','-shared',str(HERE2/'test_filter.cpp'),'-o',str(path)],check=True)
        lib=ctypes.CDLL(str(path))
        arr=lambda shape:np.ctypeslib.ndpointer(dtype=np.int64,shape=shape,flags='C_CONTIGUOUS')
        lib.test_box.argtypes=[arr((240,13)),arr((79,3)),ctypes.c_int,ctypes.c_int,ctypes.c_int,arr((3,))]
        lib.test_box.restype=ctypes.c_int
        rng=np.random.default_rng(46721)
        cases=[(rng.dirichlet(np.ones(7)),r) for r in np.geomspace(.01,.9,24)]
        for x,y,r in [(.692,2.65,190.),(0.,0.,190.),(.3,2.,190.),(-.2,3.,85.)]+[
                (.692+rng.uniform(-.02,.02),2.65+rng.uniform(-.1,.1),190+rng.uniform(-2,2))
                for _ in range(12)]:
            base=np.zeros(7)
            base[3]=y/(r-1)
            base[0]=(1-base[3]-x/(4*(r-1)))/2
            base[6]=1-base[0]-base[3]
            cases.append((base,1/r))
        results=np.zeros(6,int)
        for key in ('source','parent'):
            for m in range(3):
                data,fit=prepare(d,z[key],m)
                for base,a in cases:
                    b=(1-a)*base
                    x,y,r=b@VEC/a,b@MID/a,(0,1/a,a)[m]
                    if abs(x)>4 or y>64:continue
                    params=np.rint(K*np.array([x,y,r])).astype('i8')
                    for w in (4,40):
                        t=lib.test_box(data,fit,m,w,0,params)
                        g=forward(d,z[key],b,a,m,w)
                        assert t==g,(key,m,w,t,g)
                        results[g]+=1
                if m==1:
                    witness=np.rint(K*np.array([.692,2.65,190.])).astype('i8')
                    assert lib.test_box(data,fit,m,4,0,witness)==0
                    assert lib.test_box(data,fit,m,40,0,witness)==5
                    assert lib.test_box(data,fit,m,4,1,witness)==1
        # Verify all possible reasons except parametric rejection with fixed gains,
        # losing payments, missing outcomes, and both directional masks.
        count=0
        for mode in range(3):
            data=np.zeros((240,13),'i8')
            data[:,0]=1
            data[:,2]=K//2
            data[:,3]=data[:,5]=K//4
            data[:,1]=np.tile([2*K,-2*K],120)
            x=np.rint(K*np.array([0.,0.,(0.,1.,1.)[mode]])).astype('i8')
            for w in (4,40):
                for test in (0,2,3,4,5):
                    u=data.copy()
                    reward=np.tile([2*DEN,-2*DEN],120)[:,None]
                    if test==2:reward[0,0]=-2**63
                    if test==3:u[:,1]=2*K
                    if test==4:reward*=0
                    if test==5:
                        # First negative clipped utility cannot be offset by a late gain.
                        reward[0::4,0]=-4*DEN
                        reward[1::4,0]=-7*DEN
                    u[:,7::2]=reward
                    fit=u[:79,1:4].copy()
                    t=lib.test_box(u,fit,mode,w,0,x)
                    assert t==test,(mode,w,t,test)
                    count+=1
    return dict(synthetic=count,real_points=int(results.sum()),reasons=results.tolist(),witness_checks=6)
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(test(Path(sys.argv[1])),indent=1,allow_nan=False))
