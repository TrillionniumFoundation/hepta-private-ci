"""Independent bounds and numerical oracle. No reference coefficients are used as native edit inputs."""
from runtime import Bank,WORDS16
from encode import BASE,DIAG,OTHER,LUT,GAIN,magnitude
from fractions import Fraction as F
import struct,sys
import numpy as np
sys.path.insert(0,str(BASE.parent/'stem_capacity'))
from bank import G,compiler,factors,physical_score,request,restrict,events
from bound import certificate
def exact():
    A,V=compiler(2048,30,16,'local')
    assert restrict(A)==(DIAG,OTHER) and G[0]==GAIN
    assert np.array_equal(V,np.eye(128)*float(1/GAIN))
    def raw(i):return F(struct.unpack('<f',struct.pack('<I',i))[0])
    distance=[]
    for h,code in enumerate(LUT,1):
        assert 0<raw(code)<32
        ideal=magnitude(h)
        lower=(raw(code-1)+raw(code))/2
        upper=(raw(code+1)+raw(code))/2
        distance.append(min(ideal-lower,upper-ideal))
    # More than 2*16+2*128 operations plus both reciprocal and division roundings.
    gamma=F(384,2**53-384)
    radius=gamma*(abs(F(DIAG))+15*abs(F(OTHER)))/GAIN
    assert min(distance)>radius
    axes=factors(2048,30,16)
    bound=certificate(axes,A,V,'local')
    assert bound['worst_margin']>0
    return dict(positive_u32=LUT,rounding_guard=float(min(distance)),
                conservative_error=float(radius),ratio=float(min(distance)/radius),margin=bound)
def reference(words):
    t=2*((np.array(words,np.uint32)[None,:]>>np.arange(16)[:,None])&1).astype(float)-1
    a,v=compiler(2048,30,16,'local')
    return ((a@t)@v.T).astype('<f4').tobytes()
def physical(bank,words,full=False,axes=None):
    w=np.frombuffer(bank.raw,'<f4').reshape(16,128)
    if axes is None:axes=factors(2048,30,16)
    y=physical_score(axes,w)
    assert np.isfinite(y).all()
    expected=((np.array(words)[None,:]>>np.arange(16)[:,None])&1)>0
    assert np.array_equal(y>0,expected)
    x,q=events(16)
    if full:
        for i in range(16):
            for j in (i,127-i):
                got=request(2048,30,16,w,x[i],q[j])
                assert (got>0)==expected[i,j]
    return float(abs(y).min())
def exhaustive(k,start):
    # Every column is decoded as a parent on inverse and is freshly generated once. Check every byte independently.
    b=start
    words=k.read(b)
    a,v=compiler(2048,30,16,'local')
    axes=factors(2048,30,16)
    minabs=1e9
    checks=0
    for j in range(512):
        new=tuple(range(128*j,128*j+128))
        delta=tuple(x^y for x,y in zip(words,new))
        out=k.apply(b,b,WORDS16,delta,2048)
        assert k.read(out.current)==new==out.words
        assert out.price==sum(x.bit_count() for x in delta)
        t=2*((np.array(new)[None,:]>>np.arange(16)[:,None])&1).astype(np.float64)-1
        want=((a@t)@v.T).astype('<f4')
        assert out.current.raw==want.tobytes()
        check=np.column_stack([(a@col)/float(G[0]) for col in t.T]).astype('<f4')
        assert out.current.raw==check.tobytes()
        minabs=min(minabs,physical(out.current,new,axes=axes))
        back=k.apply(out.current,out.current,WORDS16,delta,out.price)
        assert back.current.raw==b.raw and back.current.serial==b.serial+2
        b,words=out.current,new
        checks+=len(new)
    return dict(unique_output_columns=checks,physical_columns_tested=checks,raw_f32_matches=16*checks,
                independent_inverse_oracles=2,lowest_abs=minabs)
