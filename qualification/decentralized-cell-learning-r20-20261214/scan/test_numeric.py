"""Finite boundary and max-depth controls that do not require model files."""
from finite import *

def run():
    rng=np.random.default_rng(92186)
    shape=(43,48)
    jump=rng.normal(size=shape)
    competitor=rng.normal(size=shape).astype('f4')
    other=rng.choice([0,1,2,4,5,6],size=shape)
    jump[0]=competitor[0]
    cut=cutpoints(jump,competitor,other)
    for q in list(map(order32,[-256.,-1.,-0.,0.,1.,256.]))+[cut-1,cut]:
        value=value32(q)
        assert np.array_equal(order32(value),q)
        j=(jump+value.astype('f8')).astype('f4')
        z=np.full(shape+(7,),-1000.,dtype='f4')
        np.put_along_axis(z,other[...,None],competitor[...,None],axis=-1)
        z[:,:,3]=j
        assert np.array_equal(q>=cut,z.argmax(2)==3)
    other[1,:]=1
    target=other.copy()
    target[1,4]=2
    target[2,1]=3
    lo,hi,impossible=intervals(cut,other,target)
    assert impossible.sum()==1 and impossible[1] and lo[1]>=hi[1]
    for _ in range(256):
        a,b=rng.integers(0,48,size=(2,107))
        brute=max(int(((a<=i)&(i<b)).sum()) for i in range(48))
        assert depth(a,b)==brute
    print('verified ordered float32 comparisons, tie policy and 256 interval sweeps')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
