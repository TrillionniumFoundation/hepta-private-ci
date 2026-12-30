"""Exhaustive finite graph checks, sensitivity examples and archived panel replay."""
from panel import *
from itertools import product
from math import factorial
from optimal import boundary

def examples():
    # Pairwise independent signs, from five independent fair underlying bits.
    alpha=F(1,40)
    k,q=boundary(31,alpha)
    board=[[int((r&j).bit_count()%2==0) for j in range(1,32)] for r in range(32)]
    for i,j in combinations(range(31),2):
        assert sorted(Counter((v[i],v[j]) for v in board).values())==[8]*4
    def prob(bits):return F(sum(bits)>k)+q*int(sum(bits)==k)
    parity=sum(map(prob,board))/32
    assert parity==F(1,32)>alpha
    # One fair sign copied 31 times.
    copies=(prob([1]*31)+prob([0]*31))/2
    assert copies==F(1,2)
    # A fixed selection may change the estimand even without random dependence.
    grid=list(product(range(3),repeat=2))
    g=incidence(list(zip(*grid)))
    s,c=pack(g)
    y=[1 if i in s else -1 for i in range(9)]
    assert sum(y)==-3 and len(s)==len(c)==3
    # Two independent pre-defined valid tests, then choose either positive result.
    any_one=1-(1-alpha)**2
    assert any_one==F(79,1600)
    # Nonbipartite triangle. A hitting set need not have the matching size.
    vertices=[(0,i) for i in range(3)]
    triangle=list(combinations(vertices,2))
    assert tuple(map(len,blocks(triangle)))==(1,2)
    return dict(pairwise_false=str(parity),copied_false=str(copies),selection_false=str(any_one),
                matching_mean=1,panel_mean='-1/3',triangle=[1,2])

def graphs():
    count=0
    cells=list(product(range(3),repeat=2))
    for mask in range(1,512):
        raw=[row for i,row in enumerate(cells) if mask>>i&1]
        if mask%2:raw=raw+[raw[0]]
        a=incidence(list(zip(*raw)))
        s,c=pack(a)
        u,v=blocks(a)
        assert len(s)==len(u)==len(v)==len(c)
        count+=1
    return count

def main():
    assert sum((F(3689,1000)**i/factorial(i) for i in range(24)),F(0))>40
    assert json.loads((D/'results.json').read_bytes())==json.loads(wire(run()))
    if len(sys.argv)>1:
        assert extract(sys.argv[1])==json.loads((D/'fixture.json').read_bytes())
    print('Checked',graphs(),'small bipartite panels, archived witnesses and',wire(examples()))
if __name__=='__main__':main()
