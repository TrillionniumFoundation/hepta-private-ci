"""Replay of the unchanged 24-bit candidate, followed by a new world panel."""
from dense import *
from directional import certify,supports

EXTRA=443920175
PINS=('DIRECTION.md','check_direction.py','directional.py','dense_seal.json','dense.json')


def lock():return dict(inputs={p:digest(p)for p in PINS},extra=EXTRA)


def main_direction():
    if sys.argv[1:]==['seal']:
        save('direction_seal.json',lock());return
    assert sys.argv[1:]==['run']
    assert canonical(lock())+b'\n'==(HERE/'direction_seal.json').read_bytes()
    assert canonical(manifest())+b'\n'==(HERE/'dense_seal.json').read_bytes()
    plans=probes(SEEDS[0],52)
    panels=dict(previous=worlds.sample(SEEDS[3],96,'dense-holdout'),
                fresh=worlds.sample(EXTRA,96,'dense-direction'))
    old=json.loads((HERE/'dense.json').read_bytes())
    out={}
    for index,key in enumerate(NAMES):
        base,_=make_parent(index)
        damaged=add_draws(base,index)
        x=inputs(damaged,plans)
        obs=noisy(x,measure(base,plans,x),SEEDS[1]+index,24)
        H=design(damaged['network'],obs.x)
        fitted,least,bound,survive,omit=fit(H,obs)
        assert bound.tolist()==old['cases'][key]['levels']['24']['radius']
        candidate=reload_cfg(dict(damaged,network=project(damaged['network'],fitted)))
        sources=supports(H,obs)
        entry={}
        for name,panel in panels.items():
            margin=certify(actor(candidate),CTX,panel,bound,sources)
            if name=='previous':
                assert margin['coarse_worlds']==old['cases'][key]['levels']['24']['certificate']['worlds']
            scores=evaluate(dict(healthy=base,trim=candidate,damaged=damaged),panel)
            if not margin['unknown']:assert scores['trim']['plans']==0
            entry[name]=dict(scores=scores,margin=margin)
        out[key]=entry
        print(key,[(v['margin']['coarse_worlds'],v['margin']['worlds'])for v in entry.values()],flush=True)
    save('direction.json',out)


if __name__=='__main__':main_direction()
