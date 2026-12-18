"""Brute-force all structures on small problems by a separate direct evaluation."""
from trees import learn,route,leaves,solutions,np,product,json,D
def brute(o,s,u):
    # Enumerate root, both children (or no test), and all partitions. Directly
    # maximizing each leaf is equivalent to enumerating all choices in that leaf.
    n,m=o.shape
    options=[]
    for bit in range(m):
        for a,b in product(range(-1,m),repeat=2):
            parts=[]
            for r,i in enumerate((a,b)):
                group=o[:,bit]==r
                if i<0:parts.append(group)
                else:parts.extend(group&(o[:,i]==v) for v in (0,1))
            options.append(parts)
    options.append([np.ones(n,bool)])
    result={}
    for h in range(1,64):
        mask=((1<<s)&h)>0
        values=[]
        for parts in options:
            values.append((sum(int(u[row&mask].sum(0).max()) for row in parts),-len(parts)))
        result[h]=max(values)
    best={}
    for p in solutions():
        k=int(p.max())+1
        vals=[result[sum(2**int(b) for b in np.flatnonzero(p==a))] for a in range(k)]
        v=tuple(map(sum,zip(*vals)))
        best[k]=max(best.get(k,v),v)
    return best
def test():
    rng=np.random.default_rng(718)
    for j in range(18):
        n=4+j
        s=rng.integers(0,max(1,j%7),size=n)
        o=rng.integers(0,2,size=(n,2))
        score=rng.integers(-5,6,size=(n,6))
        if j==0:score[:]=0
        if j==1:o[:]=1
        m=learn(s,o,score,ks=tuple(range(1,7)))
        for k,expected in brute(o,s,score).items():
            row=m[str(k)+'x2']
            assert expected==(row['value'],-row['leaves'])
    archive=json.loads((D/'results.json').read_bytes())
    assert archive['train']==[10,0,76,45,37,32]
    assert len(archive['models'])==3
    for rows in archive['models'].values():
        assert len(rows)==15
        for v in rows.values():
            assert sum(map(leaves,v['forest']))==v['leaves']
            for name in ('crossed','test'):
                for state in v[name].values():
                    assert state['clean']==sum(state['per_task'])<=400
                    assert state['bit_tests']<=640*v['depth']
    print('PASS 108 exact partition and tree optima including empty sender cells')
if __name__=='__main__':test()
