"""A posteriori finite-word witness for the 51-versus-52 distinction."""
from dense import *


def example(index,panel):
    cfg,pin=make_parent(index)
    plans=probes(SEEDS[0],52)
    x=inputs(cfg,plans)
    H=design(cfg['network'],x)[2]
    direction=np.linalg.svd(H[:48],full_matrices=True)[2][-1]
    direction*=.5/direction[np.argmax(abs(direction))]
    w,b,v,d=arrays(cfg['network'])
    v[1]+=direction[:48];d[1]+=direction[48]
    rival=reload_cfg(dict(cfg,network=mapping(w,b,v,d)))
    assert np.max(abs(effective(rival['network'])))<4
    a=measure(cfg,plans)
    c=measure(rival,plans)
    assert np.array_equal(a[[0,1,3]],c[[0,1,3]])
    assert np.max(abs(a[2,:48]-c[2,:48]))<1.e-12
    qa,qb=[np.rint(z[2]*(1<<16)).astype(np.int64)for z in (a,c)]
    assert np.array_equal(qa[:48],qb[:48])
    assert np.all(abs(qa[48:]-qb[48:])>2)
    common=np.delete(qa[:51],48)
    common[48]=qb[49]
    disagreements=[int(np.count_nonzero(abs(np.delete(y[:51],48)-common)>1))
        for y in (qa,qb)]
    assert disagreements==[1,1]
    score=evaluate(dict(healthy=cfg,twin=rival),panel)
    return dict(pin=pin,twin=sha256(canonical(rival['network'])).hexdigest(),
          residual=float(np.max(abs(a[2,:48]-c[2,:48]))),first=qa[48:].tolist(),
          other=qb[48:].tolist(),conflicts=disagreements,score=score)


def main():
    panel=worlds.sample(19788311,96,'minimum-witness')
    cases={k:example(i,panel)for i,k in enumerate(NAMES)}
    save('minimum.json',dict(cases=cases,files={f:digest(f)for f in ('minimum.py','dense_seal.json')}))

if __name__=='__main__':main()
