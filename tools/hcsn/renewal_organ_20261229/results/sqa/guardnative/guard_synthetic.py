"""Signed guard boundary tests on invented numeric input only."""
from pathlib import Path
from itertools import product
from collections import Counter
import json,sys,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard_cert import Gate,need,brute,E
def test(deps):
    count=Counter()
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        gate=Gate(deps,tmp)
        # All 12 bits simultaneously. Differences outside [-4,4] saturate.
        for d,m,n in product(range(-6,7),(0,E),(0,E)):
            a=gate.ranking([[0,d],[m,n],[E^m,E^n]])
            count['ranking']+=1
        for score,x,e in product(range(-6,7),(0,E),(0,1)):
            gate.signs([[score,x,e]]*12)
            count['sign']+=1
        for g,first,c,j in product(range(-6,7),range(2),(0,E),(0,E)):
            both=gate.invoke('edgegate',c,j,g,first)
            for d,mask in zip((-4,4),both):
                gap=g+d*((j&1)-(c&1))
                expected=E if gap>0 or gap==0 and first else 0
                need(expected==mask,'tie priority')
                count['priority']+=1
        # Three competing intervals, arbitrary on/off thresholds and score ties.
        for u,v,w in product((-4,-3,0,1,4,5),repeat=3):
            for m in range(8):
                entries=[[s,E if m>>i&1 else 0,s+offset,i,0,span,0]
                    for i,(s,offset,span)in enumerate(zip((u,v,w),(8,16,8),([0],[0,1],[1])))]
                for i in brute(entries,0,0):entries[i][-1]=1
                gate.greedy(entries);count['greedy']+=1
        # Sign-only testing cannot protect first-wins order, and simultaneous
        # two-coordinate changes can cross a margin that both single edits respect.
        ranking=gate.ranking([[20,16],[0,1]])[1]
        inverse=gate.ranking([[16,20],[1,0]])[1]
        joint=gate.ranking([[20,15],[0,3]])[1]
        need(ranking==0 and inverse==1 and joint==0 and 15+4+4>20,'counterexamples')
        # A late vacant location has no authority to resurrect a rejected token.
        blocked=[[5,0,13,0,0,[0],1],[4,1,12,1,0,[0],0]]
        need(brute(blocked,0,4)=={1} and gate.greedy(blocked)==(0,1),'anchor reversal')
        for fn in gate.api:
            n=gate.metadata[fn]['inputs']
            for bad in (-(1<<63),(1<<63)-1):
                a=gate.api[fn](bad,*([0]*(n-1)))
                need(a[-1]==1 and not any(a[:-1]),'rejection')
                count['bad_wire']+=1
        return dict(counts=count,second_plus_four_tie=ranking,first_plus_four_tie=inverse,
           coordinated_two_bit_miss=[20,15,23],greedy_flip=[0,1],edits_checked=gate.checks)
if __name__=='__main__':print(json.dumps(test(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
