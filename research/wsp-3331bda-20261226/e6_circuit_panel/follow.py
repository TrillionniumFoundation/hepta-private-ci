"""One conditional new legal aggregate. Public fixed panel only."""
from judge import *


def direction():
    i=NAMES.index('anchor_occ')
    cfg=make_parent(i)[0]
    q=all_designs(cfg)['early128'];x=columns(cfg,q)[1]
    front,info=old_front(cfg,i,q,x)
    obs=output(cfg,i,probes(SEEDS[0],52))
    panel=worlds.sample(SECOND,96,'new-real-front')
    t=trace(panel,head(front,obs))
    sensor=Projection(*info)
    p=Slice(info)
    g=sensor.image(t.x[310:311])
    b=plausible(output_frames(sensor,obs),obs)
    assert [len(r)for r in b]==[1,1,1,1]
    # Sole WAIT versus READ conflict in the already published panel.
    assert list(np.flatnonzero(t.legal[310]))==[0,1,2,4,5]and t.act[310]==1
    h=design(cfg['network'],[[t.x[310,:85]]])[0,0]
    value=float(h@effective(cfg['network'])[2])
    items=[]
    for offset in (-1,0,1):
        code=int(np.rint(value*2**24))+offset
        lower=pair_gap(p,g,b,1,extra=code)
        items.append([code,lower])
    write('follow.json',dict(observed=items,world=int(t.world[310]),group=2))


if __name__=='__main__':direction()
