"""One rank-one readout edit, with or without compensating its future tails."""
import sys
sys.dont_write_bytecode=True
import construct as c
from construct import np,arc,HERE
import json


def modify(spec,t,off,compensate=True):
    dirs,targets,slopes,offsets,alpha=spec
    T,N=alpha.shape[:2]
    a=np.zeros_like(alpha)
    v=np.zeros(T)
    v[0]=v[t]=.5
    j=int(np.flatnonzero(np.all(dirs[:,:,0]==v,axis=1))[0])
    grid=np.cos(np.pi*(np.arange(257)+.5)/257)
    A=c.table(T,grid,slopes,offsets,off)
    for i in range(t,T if compensate else t+1):
        target=.4*np.cos(np.pi*grid) if i==t else np.zeros_like(grid)
        residual=target-np.einsum("zjn,jn->z",A[i,:,:i],a[:i,:,j,0])
        a[i,:,j,0]=np.linalg.lstsq(A[i,:,i],residual,rcond=1.e-8)[0]
    return dirs,targets,slopes,offsets,alpha+a


def run(T,off):
    spec=c.solve(T,32,3.,off=off)
    p=c.compile_network(spec,K=-32.*off)
    rng=np.random.default_rng(2411)
    x=rng.uniform(-1.,1.,(97,T,1))
    base=c.stream(p,x)
    wanted=np.zeros_like(base)
    wanted[:,1,0]=.4*np.cos(np.pi*(x[:,0,0]+x[:,1,0])/2)
    summary=[]
    for compensate in (False,True):
        new=c.compile_network(modify(spec,1,off,compensate),K=-32.*off)
        for k in p:
            if k!="out":
                np.testing.assert_array_equal(p[k],new[k])
        change=new["out"]-p["out"]
        assert np.linalg.matrix_rank(change)==1
        actual=c.stream(new,x)-base
        np.testing.assert_allclose(arc.network(new,"series",x[:7],"arc")[0],
                                   (base+actual)[:7,-1],atol=1e-9)
        assert np.max(abs(actual[:,:,1:]))<1e-10
        e=abs(actual-wanted)
        if compensate:
            assert e.max()<1.e-4
        summary.append(dict(T=T,compensate=compensate,weights_touched=int(np.count_nonzero(change)),
                            rank=1, max_change=float(abs(change).max()),errors=e.max((0,2)).tolist()))
    return summary


if __name__=="__main__":
    out=run(3,-1.)+run(5,1.)
    print(out)
    (HERE/"edit.json").write_text(json.dumps(out,indent=2)+"\n")
