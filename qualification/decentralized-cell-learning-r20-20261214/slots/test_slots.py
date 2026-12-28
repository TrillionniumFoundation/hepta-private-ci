"""Small constructed positive and negative cases without the archive."""
from integer import *
from schedule import resolve,wire,mask_from
from budgets import optimal

def test():
    # All 19 switches start as exact ties between 0 and 1. Remaining slots always prefer 0.
    h=np.zeros((1,48,128))
    h[0,np.arange(19),np.arange(19)]=1.
    h[0,19:,19]=1.
    y=np.zeros((1,48),dtype='u1')
    f=y.copy()
    f[0,:19]=1
    W=np.zeros((7,129))
    W[0,19]=1.
    W[2:,128]=-1.
    R=np.zeros((19,7,129))
    R[np.arange(19),0,np.arange(19)]=1.
    q=audit(h,y,f,W,R)
    assert q['common_certified']>0 and q['switch_certified']>0
    for mask in [0,1,(1<<19)-1,0x55555,0x2AAAA]:
        decoded=emit(W,R,5,mask)
        out=score(h[0],decoded).astype('f4').argmax(1)
        assert out.tolist()==[int(mask&(1<<k)==0) for k in range(19)]+[0]*29
    bad=R.copy()
    bad[0]*=-1
    assert audit(h,y,f,W,bad,False)['switch_certified']<0
    bad=R.copy()
    bad[0,0,19]=40
    assert audit(h,y,f,W,bad,False)['common_certified']<0
    assert resolve([('a',wire(17)),('b',wire(18)),('a',None),('a',wire(17))])==18
    assert resolve([('b',None),('b',wire(17))]) is None
    assert mask_from(wire(524287))==524287
    for key in [-1,524288,True]:
        try:wire(key)
        except ValueError:continue
        raise AssertionError()
    ix=np.repeat(np.arange(10),[2,3,1,2,2,1,3,2,1,2])
    for row in optimal(ix):
        m=row['mask']
        assert m.bit_count()==row['cost']<=row['budget']
        assert row['upper']==20900+sum(all((m>>int(j))&1 for j in np.nonzero(ix==k)[0]) for k in range(10))
    print('verified independent switches, two invalid heads, codec, withdrawals and command budgets')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    test()
