"""A separate fit-only revision and the minimum-movement analytic alternative."""
from assess import Circuit, Path, HERE, json, Engine, law, decode, inspect, SCALE, np, norm
import sys

def study(path,objects):
    c=Circuit(path)
    engine=Engine(objects)
    db=law.load(path/'R13/control/sample.npz')
    frozen=json.loads((HERE/'replies.json').read_text())
    fixes=json.loads((HERE/'revision.json').read_text())
    out={}
    for name in ('protected','rotated'):
        i,x=decode(c,name,frozen[name])
        s,y=decode(c,name,fixes[name])
        assert name=='rotated' or np.array_equal(i,s)
        first=inspect(c,db,engine,i,x)
        assert abs(first['protected_margin']+.0016813652)<1e-9
        info=dict(start=first['sha'],shared=int(len(np.intersect1d(i,s))))
        info['revised']=inspect(c,db,engine,s,y)
        # Solve the exact Euclidean projection of the seven edited coordinates
        # into the effective row ball and one protection halfspace.
        b=float(np.float32(SCALE))
        _,r,h,k=c.region(i,b=b)
        k-=1.5e-5+1e-8
        start=b*x.astype(float)-c.p[i]
        proj=c.project(start,r,h,k,False)
        assert h@proj+k>=-1e-12 and norm(proj)<=r+1e-12
        # In this trial only the halfspace binds.
        assert norm(proj)<r
        ref=start-max(0.,-h@start-k)*(-h)/(h@h)
        np.testing.assert_allclose(proj,ref,rtol=0,atol=1e-15)
        info['projection']=inspect(c,db,engine,i,((proj+c.p[i])/b).astype('<f4'))
        assert info['projection']['protected_margin']>2.5e-5
        out[name]=info
    assert engine.forwards==engine.inverses
    return dict(rows=out,writes=engine.forwards,inverses=engine.inverses)

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(study(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
