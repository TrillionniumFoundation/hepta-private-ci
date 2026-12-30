"""Finite profile tests of the pinned HIA gates and products, no invalid ABI calls."""
from pathlib import Path
from time import perf_counter
import json
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from hia_loop.native_loop import K,Decoder,eq,propose,select,strict,require

L = K-1
M = L*K
Q = 1<<24
S = Q*Q
B = 1+8*M
D = B-L


def reject(decoder):
    from loop_field.network import Interval
    class TooMany:
        def __len__(self):
            return M+1

    g,m = decoder.ops.gate,decoder.ops.mass
    invalid = [(g,(-1,0)),(g,(0,S+1)),(g,(S+1,0)),(g,(1,True)),(g,(1.0,1)),
               (m,(Q+1,1,1,0)),(m,(0,Q+1,1,0)),(m,(0,0,2,0)),(m,(0,0,1,S+1)),
               (m,(0,0,True,0)),(m,(-1,0,1,0)),
               (decoder.run,(L+1,[])),(decoder.run,(-1,[])),(decoder.run,(1,TooMany())),
               (decoder.run,(2,[Interval(0,2,17)])),(decoder.run,(2,[Interval(1,2,9)])),
               (decoder.run,(2,[Interval(1,1,12)])),(decoder.run,(2,[Interval(0,3,12)])),
               (decoder.run,(2,[Interval(0,1,11.0)]))]
    calls = dict(decoder.ops.calls)
    for fn,args in invalid:
        try:
            fn(*args)
        except ValueError:
            continue
        raise AssertionError('failed to reject')
    require(calls==decoder.ops.calls,'invalid input reached HIA')
    return len(invalid)


def test():
    decoder = Decoder()
    g,m = decoder.ops.gate,decoder.ops.mass
    rejected = reject(decoder)
    require(g(0,S)==0 and g(S,0)==S and g(S,S)==0 and g(S,S-1)==1,'difference edge')
    require(m(Q,Q,1,0)==S and m(0,Q,1,S)==S and m(1,1,1,S-1)==S,'product edge')
    cases = 0
    for q in (L,M,D,B,Q):
        for x in (0,1,q//2,q-1,q):
            for y in (0,1,q//2,q-1,q):
                for bit in (0,1):
                    require(select(m,bit,g(1,bit),x,y)==(x if bit else y),'write')
                    cases += 1
    for i in range(K):
        for j in range(K):
            require(eq(g,i,j)==int(i==j),'address')
    # All allowed start,end,weight combinations at the maximum reachable source score.
    proposals = 0
    for a in range(L):
        d = 1+(8*K-1)*a
        require(propose(g,m,d,a,a+1,0,0)==d,'skip')
        for b in range(a+1,K):
            for w in range(10,17):
                result = propose(g,m,d,a,b,w,1)
                require(result==d+K*(b-a+w-9)-1 and 1<=result<=D,'proposal')
                proposals += 1
    require(propose(g,m,1,0,0,0,0)==0,'reverse')
    # Cover every signed difference once. No claim of a sweep of all (offer,old) pairs.
    for delta in range(B+1):
        require(strict(g,delta,0)==int(delta>0),'positive difference')
        if delta:
            require(strict(g,0,delta)==0,'negative difference')
    return dict(capacity=L,tag_bound=M,product_input_bound=Q,difference_input_bound=S,
                score_bound=B,max_reachable=D,write_cases=cases,address_pairs=K*K,
                strict_difference_cases=2*B+1,skip_cases=L,reverse_offer=0,
                frontier_proposals=proposals,bad_inputs_rejected_before_call=rejected,
                totals=decoder.ops.calls)


if __name__=='__main__':
    t=perf_counter()
    print(json.dumps(test(),indent=1,sort_keys=True))
    print(json.dumps(dict(seconds=perf_counter()-t),indent=1),file=sys.stderr)
