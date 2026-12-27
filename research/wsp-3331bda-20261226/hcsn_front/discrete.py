"""Stress a synthetic finite fault alphabet. No real corruptions assumed."""
from support import *
from catalog import MASKS,LIMIT,grid,orbit,apply,Catalogue,diagnose,closest
from inverse import coordinates
from continuous import compare


def damage(source,idx):
    u=front(source).view(np.uint64)
    u^=MASKS[idx]
    return replace(source,u.view(np.float64))


def challenges(rng):
    yield 'no_fault',np.zeros(76,dtype=int)
    for name,j in zip(('u','bias','call','risk','self','lower','start'),(4,24,34,41,51,59,75),strict=True):
        idx=np.zeros(76,dtype=int)
        idx[j]=2
        yield name,idx
    for name,n in zip(('all_frac','all_sign','both'),(1,2,3),strict=True):
        yield name,np.full(76,n,dtype=int)
    yield 'dense',rng.integers(1,4,76)
    yield 'mixed',rng.integers(0,4,76)


def lower(obs,source,damaged,t,panel,m,row,b,held,ref):
    c=int(np.argmax(row))
    coarse=grid(m,b-1)
    indices=closest(t.rows[c],coarse[1,c],b-1,2)
    assert len(indices)>=2
    for idx in indices:
        u=front(source).view(np.uint64)
        apply(u,coordinates(c),int(idx))
        alt=replace(source,u.view(np.float64))
        if alt!=source:break
    assert alt!=source and np.array_equal(orbit(front(alt)),orbit(front(damaged)))
    am=run(obs,alt,panel,'moments')[0]
    diff=np.argwhere(m!=am)
    assert all(i==1 and j==c for i,j in diff)
    fine_gap=int(np.max(abs(grid(m,b)-grid(am,b))))
    coarse_gap=int(np.max(abs(coarse-grid(am,b-1))))
    assert fine_gap>2>=coarse_gap
    middle=(grid(am,b-1)+coarse)//2
    assert np.max(abs(middle-coarse))<=1 and np.max(abs(middle-grid(am,b-1)))<=1
    assert t.solve(damaged,middle,b-1)is None
    return dict(cell=c,collisions=len(indices)-1,fine_gap=fine_gap,coarse_gap=coarse_gap,
                words=int(sum(front(alt)!=front(source))),refused=True,
                alternative=compare(ref,run(obs,alt,held,'summary')))


def mismatch(obs,source,damaged,t,panel,m,b,held,ref):
    # Two continuous changes in a lower cell cancel on this single probe.
    a=front(source)
    a[0]+=.5
    a[20]-=.5*panel[0][0,0]
    alt=replace(source,a)
    assert not np.array_equal(orbit(front(alt)),orbit(front(damaged)))
    am=run(obs,alt,panel,'moments')[0]
    assert np.array_equal(grid(m,b),grid(am,b))
    wrong=t.solve(damaged,grid(am,b),b)
    assert wrong==source!=alt
    diff=compare(ref,run(obs,alt,held,'summary'))
    assert diff['max_logits']>0
    return dict(same_codes=True,false_accept=True,held=diff)


def assess(obs,scan,source):
    rng=np.random.default_rng(59217612)
    held=check_panel()
    panel=[short()[0][:1]]
    x=panel[0][0]
    m=run(obs,source,panel,'moments')[0]
    ref=run(obs,source,held,'summary')
    def broken():return damage(source,rng.integers(1,4,76))
    full=Catalogue(scan,broken(),x,grid(m,LIMIT),LIMIT)
    init,row=diagnose(full,m)
    b=max(row)
    print('bits',init,row,flush=True)
    damaged=broken()
    noise=lambda:rng.integers(-1,2,(2,8))
    t=Catalogue(scan,damaged,x,grid(m,b)+noise(),b)
    assert np.array_equal(full.initial,t.initial)
    assert all(np.array_equal(p,q)for p,q in zip(t.rows,full.rows,strict=True))
    inconsistent=grid(m,b)
    inconsistent[0,0]=-5
    assert t.solve(damaged,inconsistent,b)is None
    stale=front(damaged)
    stale[2]*=1.1
    assert t.solve(replace(damaged,stale),grid(m,b),b)is None
    cert=dict(initial=init,row=row,bits=b,initial_count=int(t.initial.size),
              row_count=sum(map(len,t.rows)),stale_refused=True,impossible_refused=True)
    cert['lower']=lower(obs,source,damaged,t,panel,m,row,b,held,ref)
    cert['outside']=mismatch(obs,source,damaged,t,panel,m,b,held,ref)
    print('witness',cert['lower'],cert['outside'],flush=True)
    cases={}
    for name,fault in challenges(rng):
        bad=damage(source,fault)
        assert damage(bad,fault)==source
        buffer=bytearray(bad)
        before=compare(ref,run(obs,bad,held,'summary'))
        try:
            candidate=t.solve(bad,grid(m,b)+noise(),b)
            assert candidate==source
            buffer[:]=candidate
            repaired=run(obs,bytes(buffer),held,'summary')
            assert repaired.tobytes()==ref.tobytes()
            cases[name]=dict(changed=int(np.count_nonzero(fault)),exact=True,held_exact=True,
                             before=before)
        finally:
            buffer[:]=bad
            assert bytes(buffer)==bad
    print(len(cases),'exact, held equal; both',cases['both'],flush=True)
    return dict(certificate=cert,cases=cases)


if __name__=='__main__':
    with build('observe.rs')as obs,build('candidates.rs')as scan:
        report={}
        for name in PROFILES:
            print(name,flush=True)
            source=model(name)
            report[name]=assess(obs,scan,source)
            assert model(name)==source
        save('discrete.json',report)
