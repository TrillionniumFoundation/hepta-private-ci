"""Exhaust all nonnegative, sum-preserving affine calibrations at once."""
from gate import *
import subprocess,ctypes,tempfile
from fractions import Fraction as F
K=1<<30
DEN=1<<58
def prepare(d,z,k):
    p=softmax(z,axis=1)
    assert np.isfinite(p).all() and np.min(p)>0
    data=np.zeros((360,13),'i8')
    first=[]
    def exact_q(x):return F(float(x))
    def floor(x):return (x*K).__floor__()
    for i,row in enumerate(p):
        idx=int(d['Y_ix'][i])
        prob=list(map(exact_q,row))
        h=sum(y*v for y,v in zip(prob,(-4,-4,-2,0,2,4,4)))/sum(prob)
        l=sum(prob[2:5])/sum(prob)
        c=exact_q(d['Y_cost'][i])+F(1,10)
        v=[exact_q(w)*F(15,16)*(k==1) for w in d['V'][idx%4]]
        assert v[0]==0 and 0<=v[1]<=v[2] and 0<c<1
        assert all(x==0 or x>F(1,250) for x in v)
        data[idx,:7]=[1,floor(h),floor(l),floor(c),floor(v[1]),floor(c-v[1]),floor(v[2])]
        if idx<80:first.append(data[idx,1:4].copy())
    assert len(first)==79
    for i,row in enumerate(d['Y_pay'].reshape(-1,6)):
        if i<120:continue
        for j,y in enumerate(row):
            if np.isfinite(y):
                v=exact_q(y)*DEN
                assert v.denominator==1 and abs(v)<2**63
                data[i,j+7]=int(v)
            else:
                assert np.isnan(y)
                data[i,j+7]=-2**63
    return np.ascontiguousarray(data[120:]),np.array(first,'i8')
def solve_box(lib,d,fit,fr,rad):
    out=np.zeros(7,'i8')
    assert 0<=rad<=K//8
    lib.prove(d,out,fr,fit,rad)
    if not out[-1]:
        assert 2*out[1:6].sum()==1+out[0]
    return out.tolist()
def make_lib(tmp):
    f=Path(tmp)/'cover.so'
    subprocess.run(['g++','-fno-sanitize-recover=all','-fsanitize=undefined','-std=c++17','-fPIC','-shared','-O3',str(HERE/'cover.cpp'),'-o',str(f)],check=True)
    lib=ctypes.CDLL(str(f))
    vec=lambda shape:np.ctypeslib.ndpointer(dtype=np.int64,shape=shape,flags='C_CONTIGUOUS')
    lib.prove.argtypes=[vec((240,13)),vec((7,)),ctypes.c_int,vec((79,3)),ctypes.c_int64]
    lib.prove.restype=None
    return lib
POLICIES=('zero','frozen','refit')
DENOMS=dict(parent=96,source=128,quarter=512,eighth=1024,keep8=256,keep8_adam_pair=256)
def audit(root):
    d,c,z=setup(root)
    assert set(z)==set(DENOMS)
    evidence={}
    with tempfile.TemporaryDirectory() as tmp:
        lib=make_lib(tmp)
        for n in z:
            den=DENOMS[n]
            a=(K+den-1)//den
            row={}
            for fr,mode in enumerate(POLICIES):
                D,f=prepare(d,z[n],fr)
                box=solve_box(lib,D,f,fr,a)
                assert not box[-1]
                row[mode]=box
            evidence[n]=dict(denominator=den,units=a,excluded=row)
    return dict(K=K,DEN=DEN,fields=['visited','infeasible','missing','direction','cash','deletion','unresolved'],
                panels=evidence)

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(audit(Path(sys.argv[1])),indent=1,allow_nan=False))
