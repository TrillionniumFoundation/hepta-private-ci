"""Longer prefix and coarser telemetry. No full precision in recover_codes."""
from support import *
from catalog import grid,orbit,apply,closest,Catalogue,solve_initial
from discrete import damage
from inverse import coordinates
from continuous import compare

MIN_BITS=15
MAX_BITS=32


def series(driver,current,c,x,indices):
    payload=current+struct.pack('<II',c,len(x))+x.astype('<f8').tobytes()+indices.astype('<u4').tobytes()
    raw=subprocess.check_output([str(driver)],input=payload)
    return np.frombuffer(raw,'<f8').reshape(len(indices),len(x))


def amend(current,c,idx):
    u=front(current).view(np.uint64)
    apply(u,coordinates(c),int(idx))
    return replace(current,u.view(np.float64))


def recover_codes(obs,driver,table,damaged,x,measurements,b):
    if not np.array_equal(orbit(front(damaged)),table.canonical):return None
    current=solve_initial(table.initial,damaged,measurements[0],b)
    if current is None or current[742:806]!=table.known_start:return None
    for c in range(8):
        # Incoming lower messages are now known when testing an upper row.
        ids=closest(table.rows[c],measurements[1,c],b)
        if not len(ids):return None
        z=series(driver,current,c,x,ids)
        match=ids[(abs(grid(z,b)-measurements[1:,c])<=1).all(1)]
        if len(match)!=1:return None
        current=amend(current,c,int(match[0]))
    predicted=grid(run(obs,current,[x],'moments')[0],b)
    if np.max(abs(predicted-measurements))>1:return None
    return current


def thresholds(driver,t,center,x,m):
    assert max(len(closest(v,grid(m[0,c],MIN_BITS),MIN_BITS,2))
               for c,v in enumerate(t.initial))==1
    frontier=[];tests=[]
    for c in range(8):
        ids=closest(t.rows[c],grid(m[1,c],MIN_BITS),MIN_BITS,2)
        z=series(driver,center,c,x,ids)
        tests.append(len(ids))
        assert np.array_equal(z[:,0],t.rows[c][ids])
        keep=np.array([amend(center,c,int(i))!=center for i in ids])
        assert int(sum(~keep))==1
        assert np.array_equal(z[~keep][0],m[1:,c])
        z=z[keep];ids=ids[keep]
        limits=np.zeros(len(x),dtype=int)
        # All coarser-grid noncolliders are already excluded for every finer grid.
        for b in range(MIN_BITS,MAX_BITS+1):
            gaps=abs(grid(z,b)-grid(m[1:,c],b))
            ambiguous=np.logical_and.accumulate(gaps<=2,axis=1)
            limits[(limits==0)&~ambiguous.any(0)]=b
        assert (limits>0).all()
        frontier.append(limits.tolist())
    return np.array(frontier),tests


def witness(obs,driver,t,source,damaged,x,m,b,ref):
    # Try changing a single row at a time. The complete native trajectory must agree.
    q=grid(m,b)
    for c in [4,5,6,7,0,1,2,3]:
        ids=closest(t.rows[c],q[1,c],b,2)
        z=series(driver,source,c,x,ids)
        for idx in ids[(abs(grid(z,b)-q[1:,c])<=2).all(1)]:
            alt=amend(source,c,int(idx))
            if alt==source:continue
            a=grid(run(obs,alt,[x],'moments')[0],b)
            gap=int(np.max(abs(a-q)))
            if gap>2:continue
            midpoint=(q+a)//2
            assert np.max(abs(midpoint-q))<=1 and np.max(abs(midpoint-a))<=1
            assert recover_codes(obs,driver,t,damaged,x,midpoint,b)is None
            return dict(cell=c,words=int(sum(front(alt)!=front(source))),code_gap=gap,
                   lost=compare(ref,run(obs,alt,check_panel(),'summary')),refused=True)
    return None


def outside(obs,source,x,m,b):
    # Signed offset preserving first-frame drive, then one ULP on the same coordinate.
    alt=front(source)
    alt[0]+=.5
    alt[20]-=.5*x[0,0]
    bad=replace(source,alt)
    q=grid(m,b)
    d=np.max(abs(grid(run(obs,bad,[x],'moments')[0],b)-q),axis=1)
    first=int(np.flatnonzero(d>2)[0])
    assert first>1
    a=front(source)
    a[0]=np.nextafter(a[0],np.inf)
    near=replace(source,a)
    assert not np.array_equal(orbit(a),orbit(front(source)))
    assert np.array_equal(grid(run(obs,near,[x],'moments')[0],b),q)
    return dict(bits=b,paired_detected=first,ulp_silent=True)


def assess(obs,scan,driver,source):
    x=short()[0]
    m=run(obs,source,[x],'moments')[0]
    rng=np.random.default_rng(67552461)
    damaged=damage(source,rng.integers(1,4,76))
    t=Catalogue(scan,damaged,x[0],grid(m,MAX_BITS),MAX_BITS)
    center=t.solve(damaged,grid(m,MAX_BITS),MAX_BITS)
    assert center==source
    frontier,work=thresholds(driver,t,center,x,m)
    print('frontier',frontier.tolist(),work,flush=True)
    ref=run(obs,source,check_panel(),'summary')
    # Rebuild T using only the coarsest initial word readings, then bind to
    # the same canonical orbit and decoded initial indices for each prefix.
    t=Catalogue(scan,damaged,x[0],grid(m[:1],MIN_BITS)+rng.integers(-1,2,(1,8)),MIN_BITS)
    prefixes=[]
    for n,k in enumerate(frontier.max(0),1):
        b=int(k)
        segment=x[:n]
        a=m[:n+1]
        bad=damage(source,rng.integers(1,4,76))
        code=grid(a,b)+rng.integers(-1,2,a.shape)
        candidate=recover_codes(obs,driver,t,bad,segment,code,b)
        assert candidate==source
        assert ref.tobytes()==run(obs,candidate,check_panel(),'summary').tobytes()
        lower=witness(obs,driver,t,source,bad,segment,a,b-1,ref)
        print(n,b,None if lower is None else(lower['cell'],lower['code_gap']),flush=True)
        prefixes.append(dict(steps=n,bits=b,lower=lower,exact=True,held_exact=True))
    return dict(rows=frontier.tolist(),prefixes=prefixes,continued=work,
                outside=[outside(obs,source,x,m,b)for b in sorted({int(frontier.max()),int(frontier.max(0)[-1])})])


if __name__=='__main__':
    with build('observe.rs')as obs,build('candidates.rs')as scan,build('continuations.rs')as driver:
        report={}
        for name in PROFILES:
            print(name,flush=True)
            source=model(name)
            report[name]=assess(obs,scan,driver,source)
            assert model(name)==source
        save('trade.json',report)
