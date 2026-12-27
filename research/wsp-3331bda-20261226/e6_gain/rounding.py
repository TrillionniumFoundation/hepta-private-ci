"""Conservative FP64 bridge for final stored Q values, given exact frozen hidden words."""
from frozen import *
def rounding(f):
    # Compare the real model on frozen h to one FP64 scoring pass. 48 stored h and bias.
    U=F(1,2**53)
    depth=100
    gamma=depth*U/(1-depth*U)
    # Any stored readout in the L2 ball adds <= sqrt(49) to a row's L1 sum.
    norm=max(sum(map(abs,w)) for w in f.W)+7
    assert all(len(h)==49 and max(map(abs,h))<=1 for h in f.h)
    # readout dot errors, allowing a gradual-underflow residue at each operation
    dot=gamma*norm+F(1,2**1000)
    # sigmoid(-x) scaled by 2 is 1/2-Lipschitz. Use absolute relative-error
    # bound for the exponential; p is in [0,1]. Positive denominator, no cancellation.
    # Only the final B17 row throughout the extra-coordinate proof.
    maximum=max(abs(x[3]+d[3]) for x,d in f.terms)
    assert maximum+dot<3
    exp_rel=F(1,2**44)
    # p' / p = (1+exp(-x)) / (1+exp(-x)(1+delta)) * (1+u_div)/(1+u_add)
    rat=max((1+U)/((1-U)*(1-exp_rel))-1,1-(1-U)/((1+U)*(1+exp_rel)))
    assert rat<2*exp_rel
    # Exact scaling by 2, conservative absolute error for the subtraction.
    terminal=dot/2+2*rat+4*U
    assert 2*max(dot,terminal)<F(1,2**36)
    def bound(x):return (int(x*2**60)+1)
    return dict(conditions='stored L2 ball, identical hidden words, gradual binary64 RN, exp relative error <= 2^-44',
        l1_ceiling=int(norm)+1,depth=depth,units='2^-60',affine=bound(dot),terminal=bound(terminal),
        pair=bound(2*max(dot,terminal)),permitted=2**24,
        source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    r=rounding(Frozen(Path(sys.argv[1])))
    print(r,dump(Path('rounding.json'),r))
