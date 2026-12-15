"""Check all short policies and enumerate extremal pairings on finite marginals."""
from judge import *
def test():
    # Any within-teacher sequences of four binary values have exchangeable permutations.
    data=np.array(list(product(range(5),repeat=2)))
    counts=np.column_stack((data,data))
    lower=cost_panel(counts,False,'minimum_success')
    upper=cost_panel(counts,False,'maximum_success')
    expectation=cost_panel(counts)
    # For two uniform permutations, a matching of sorted first success times couples
    # the events comonotonically; reverse order gives the opposite extreme.
    prob={}
    for k in range(5):
        first=[]
        for a in permutations(range(4)):
            first.append(next((j+1 for j,v in enumerate(a) if v<k),5))
        prob[k]=np.array(sorted(first))
    trials=0
    for z,(a,b) in enumerate(data):
        for i,p in enumerate(ORDERS):
            if max(p)>1:continue
            m=np.array([p[:h+1].count(0) for h in range(len(p))])
            n=np.arange(1,len(p)+1)-m
            for table,r in ((lower,prob[b]),(upper,prob[b][::-1])):
                success=(m[:,None]>=prob[a])|(n[:,None]>=r)
                assert success[-1].sum()*SCALE==table[z,i,0]*24
                assert (24*len(p)-success[:-1].sum())*SCALE==table[z,i,1]*24
            h=observed(counts[z],p,0,0)
            assert np.array_equal(h[[0,3]],expectation[z,i]*20**4)
            trials+=1
    assert trials==750
    assert experiment()==json.loads((D/'results.json').read_bytes())
    assert run()==json.loads((D/'judge.json').read_bytes())
    print('PASS 750 two-teacher policies with sorted, reversed and independent permutations')
if __name__=='__main__':test()
