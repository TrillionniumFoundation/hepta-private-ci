"""Offline invariants and report consistency. No model or Rust required."""
from support import *
from inverse import Y,H,DT,MU,K,D,RESET,L,deposit,coordinates,rows,Refuse
from catalog import grid,orbit,apply,MASKS,required,closest,solve_initial
from interval import det,I
from discrete import damage


def law():
    rng=np.random.default_rng(29271)
    gap=0.
    for _ in range(30):
        b=rng.uniform(-.45,-.05,8)
        p=rng.uniform(size=(8,40))
        p[:3]=np.eye(40)[[0,17,39]]
        p/=p.sum(1)[:,None]
        mass=rng.uniform(.2,.98,8)
        p*=mass[:,None]
        a=1-mass
        v=1.5*(rng.uniform(-.45,-.05,8)-b)
        r=D/H**2+(MU-v)/(2*H)
        l=D/H**2-(MU-v)/(2*H)
        q=np.zeros_like(p)
        for j in range(40):
            q[:,j]+=p[:,j]*(1-DT*((l if j else K)+(r if j<39 else K)))
            if j:q[:,j-1]+=DT*p[:,j]*l
            if j<39:q[:,j+1]+=DT*p[:,j]*r
        add=deposit(b+DT*v)
        assert np.max(abs(add@Y-(RESET-b-DT*v)))<1e-15
        q+=a[:,None]*add
        event=DT*K*p[:,0]
        escape=DT*K*p[:,-1]
        assert q.min()>=0 and np.max(abs(q.sum(1)+event+escape-1))<1e-15
        diff=q@Y-p@Y+L*escape
        w=p.sum(1)-.5*(p[:,0]+p[:,-1])
        back=(DT*MU*w+a*(RESET-b)-diff)/(w+a)
        gap=max(gap,float(np.max(abs(back-DT*v))))
        assert np.max(abs(diff-(DT*MU-DT*v)*w))>1e-5
    assert gap<2e-15
    print('centroid and edge transport',gap)


def discrete():
    ids=[coordinates(c)for c in range(8)]
    assert sorted(sum(ids,[]))==list(range(68))
    sample=np.linspace(-3.1,3.1,76)
    src=replace(bytes(1526),sample)
    masks=np.arange(76)%4
    bad=damage(src,masks)
    assert bad!=src and damage(bad,masks)==src
    u=front(bad).view(np.uint64)
    assert np.array_equal(orbit(sample),orbit(front(bad)))
    for group in ids+[list(range(68,76))]:
        word=sum(list(MASKS).index(sample[k:k+1].view(np.uint64)[0]&MASKS[3])<<(2*j)
                 for j,k in enumerate(group))
        apply(u,group,word)
    assert np.array_equal(sample,u.view(np.float64))
    assert required(np.array([.125,.375]),.125)==4
    assert len(closest([.125,.375],2,3))==2
    assert solve_initial(np.ones((8,4)),bad,np.ones(8,dtype=int),0)is None
    assert not det([[I(1),I(2)],[I(2),I(4)]]).absmin()
    assert det([[I(3),I(4)],[I(0),I(-3)]]).absmin()==9
    try:rows(short()[0],np.full((10,8),float('nan')))
    except Refuse:pass
    else:raise AssertionError('invalid moments must be refused')
    print('orbit, rank checks, ambiguous and invalid observations')


def reports():
    read=lambda file:json.loads((HERE/(file+'.json')).read_text())
    rank,cont,disc,trade=map(read,('rank','continuous','discrete','trade'))
    assert rank['precision']==100
    for name,sequence in zip(PROFILES,([32,24,22,22,22,22,21,21,21],[31,24,24,24,23,23,23,23,22]),strict=True):
        r=rank['arms'][name]
        assert len(r)==8
        for i,q in enumerate(r):
            assert q['dimension']==(9 if i<4 else 8)
            assert q['checked']==q['nonzero']==(1 if i<4 else 9)
            assert q['lower_power']>=(-11 if i<4 else -19)
        c=cont[name];fit=c['fit']
        assert c['delay']['first_difference']==9 and c['delay']['logit_gap_t1']>.08
        assert fit['damaged']['changed']>=8
        assert fit['short']['bits']['None']['error']<1e-7
        assert fit['short']['bits']['32']['error']>.05
        assert not fit['short']['bits']['24']['ok']
        for key in ('short','one80','many80'):
            assert max(fit[key]['check'])<1e-9
            assert fit[key]['bits']['None']['held']['changed']==0
        u=disc[name];q=u['certificate']
        assert q['bits']==sequence[0]==max(q['row']) and max(q['initial'])<15
        assert (q['initial_count'],q['row_count'])==(32,1310720)
        assert q['lower']['coarse_gap']<=2<q['lower']['fine_gap']
        assert q['lower']['refused'] and q['lower']['alternative']['changed']>0
        assert q['outside']['false_accept'] and q['outside']['same_codes']
        assert q['impossible_refused'] and q['stale_refused']
        assert len(u['cases'])==13 and all(p['exact']and p['held_exact']for p in u['cases'].values())
        t=trade[name]
        assert np.max(t['rows'],axis=0).tolist()==sequence
        assert [p['bits']for p in t['prefixes']]==sequence
        for p in t['prefixes']:
            assert p['lower']['code_gap']<=2 and p['lower']['refused']
            assert p['exact']and p['held_exact']
        assert all(m['paired_detected']>1 and m['ulp_silent']for m in t['outside'])
        blocked=read('blackout')[name]
        assert len(blocked)==4
        for z in blocked:
            assert z['match32'] and z['max_first9']<1.e-18
            assert z['moment_t9']>1e-9 and z['logit_t10']>1e-9
        print(name,'reports OK')


if __name__=='__main__':
    law()
    discrete()
    reports()
