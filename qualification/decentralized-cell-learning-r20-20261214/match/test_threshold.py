"""Adjacent representables and cancellation deliberately exercise both fast and fallback logic."""
from threshold import fast_cuts,cutpoints,np

def run():
    rng=np.random.default_rng(318)
    totals=0
    count=0
    for scale in [1.e-8,1.,10.,80.]:
        target=(rng.random(1200)*2.-1.)*scale
        fixed=target.astype('f4')
        other=np.array([0,1,2,4,5,6])[np.arange(len(fixed))%6]
        for center in (target,fixed.astype('f8'),target[::-1],np.zeros_like(target)):
            exact=cutpoints(center,fixed,other)
            got,n=fast_cuts(center,fixed,other)
            totals+=n
            count+=len(fixed)
            assert np.array_equal(exact,got)
    assert totals>0
    print('verified',count,'fast thresholds including',totals,'fallback comparisons')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    run()
