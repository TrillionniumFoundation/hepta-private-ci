"""Small constructive and infeasible controls isolated from the published data."""
from separate import *

def test():
    # One mistake, only one of two output rows is required to change.
    H=np.zeros((2,48,128),dtype='f8')
    H[0,:,0]=1
    H[1,:,1]=1
    Y=np.zeros((2,48),dtype='i8')
    Y[1]=1
    W=np.zeros((7,129),dtype='f8')
    W[2:,128]=-2
    W[0,:2]=1
    ids=np.arange(2)
    q,v,e=quantify(H,ids,Y,W,MARGIN,True)
    g=covers(e)
    assert q['bad_rows']==1 and g['n']==1 and g['masks']==[[0],[1]]
    m,s,t=optimize(H,Y,ids,W,[1],v)
    assert t=='feasible' and s[-1]['bad_slots']==0
    # Same hidden vector cannot be assigned two different deterministic labels.
    H[1]=H[0]
    _,v,_=quantify(H,ids,Y,W,MARGIN)
    m,s,t=optimize(H,Y,ids,W,ALL,v)
    assert m is None
    # Omitted classes must not leak into either partial-training output.
    data={'truth':np.tile(Y,(3,1)),'forced':np.tile(Y,(3,1)),'split':np.array([0,0,1,2,3,4])}
    for mode,last in [('check',2),('select',3)]:
        before,ids=labels(data,mode)
        mutated={k:v.copy() for k,v in data.items()}
        for k in ('truth','forced'):mutated[k][data['split']>last]=42
        after,ids2=labels(mutated,mode)
        assert np.array_equal(before,after) and np.array_equal(ids,ids2)
    print('verified one-row correction, contradictory duplicate and omitted-label controls')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    test()
