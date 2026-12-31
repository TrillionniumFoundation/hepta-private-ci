"""Exhaustive reachable cursor refinement and independent rounding budget check."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_live as live
import r4_exact as r
def closure():
    if not __debug__:raise ValueError('assertions required')
    # Unsaturated reference summaries, reachable sets only. p=+1 maps to one.
    rows={(0,0,-1)}
    n_edges=0
    def encode(t,c,d,p):
        return t+256*c+16384*min(25,d)+524288*max(0,p)
    for t in range(48):
        nxt=set()
        for c,d,p in rows:
            state=encode(t,c,d,p)
            for a in (0,1):
                k=c+a; changes=d+int(t>0 and a!=p)
                if t+1==48:
                    order=int(24*changes>k*(48-k))
                    want=48+256*k+16384*order
                    nxt.add((k,order,0,0))
                else:
                    want=encode(t+1,k,changes,a)
                    nxt.add((k,changes,a))
                assert live.feed(state,2*a-1)==want
                n_edges+=1
        rows=nxt
    before=n_edges
    table=live.load()
    cursor=lambda t,c,b,q,z: t+256*c+16384*b+32768*q+1048576*z
    contexts={}
    for t in range(48,128):
        nxt=set()
        for c,b,q,z in rows:
            state=cursor(t,c,b,q,z)
            for a in (0,1):
                m=a if (t-48)%16==0 else q+a
                w=(2*z+a)%8
                want=cursor(t+1,c,b,m,w)
                assert want<1<<23 and live.feed(state,2*a-1)==want
                nxt.add((c,b,m,w))
                n_edges+=1
        rows=nxt
        if t+1 in (64,96,128):
            contexts[t+1]=len(rows)
            for c,b,q,z in rows:
                state=cursor(t+1,c,b,q,z)
                mirror=cursor(t+1,48-c,b,16-q,7-z)
                assert live.act(state,1,table)==-live.act(mirror,-1,table)
    return {'transition_instances':n_edges,'before48':before,
            'terminal_physical_contexts':contexts}
def round_check():
    # All reference rows and the neutral step are nonnegative with contraction rho.
    rho=F(971,1000)
    rows=json.loads((HERE/'r4_affine.json').read_text())[0]
    for row in rows:
        for i in (0,1):
            d,g,b,a,c=[F(item[i])for item in row]
            assert max(d+g,a)<=rho and min(d,g,b,a,c)>0
            assert max(d+g+b,a+c)<F(999,1000)
    # Five operations per lane suffice. Allow a much larger local bound.
    unit=F(1,2**53)
    local=F(1,10**14)
    assert 8*unit/(1-8*unit)<local
    float_error=2*local/(1-rho)+local
    assert float_error < F(7,10**13)
    # Each exact affine matrix row sums to <=1. Reverse propagation from
    # [1,0,-1,0,0] costs at most three coefficient roundings per row.
    trunc_error=23*(F(5,r.D)+F(6,r.Q))
    band=F(r.D>>16,r.D*256)
    assert float_error+trunc_error<band
    return dict(reserved=str(band),reverse_bound=str(trunc_error),forward_bound=str(float_error))
if __name__=='__main__':
    print(json.dumps({'reachability':closure(),'precision':round_check()},indent=1,sort_keys=True))
