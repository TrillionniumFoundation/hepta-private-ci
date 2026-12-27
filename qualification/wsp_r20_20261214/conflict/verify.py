"""Check the sweep against brute force and replay every published witness.
No network or reporting of individual actions. Use -B for read-only imports.
"""
from slots import *
FOLDER=Path(__file__).resolve().parent


def sweep_checks():
    # Include adjacent and nested intervals, repeated events and infinite ends.
    rng=np.random.default_rng(237)
    grid=np.array([-np.inf,-1.,0.,1.,np.inf])
    points=np.array([-2.,-1.,0.,1.,2.])
    for _ in range(256):
        entries={k:[] for k in CLOCKS}
        for k in entries:
            for _ in range(int(rng.integers(5))):
                a,b=sorted(rng.choice(grid,size=2,replace=False))
                c,d=sorted(rng.choice(grid,size=2,replace=False))
                entries[k].append((a,b,c,d))
        def expected(x,y):
            return sum((1<<j) for j,k in enumerate(CLOCKS)
                       if any(a<x<=b and c<y<=d for a,b,c,d in entries[k]))
        reach={expected(x,y) for x,y in product(points,repeat=2)}-{0}
        found=masks(entries,CLOCKS)
        check(set(found)==reach,'sweep regions')
        check(all(expected(*pt)==m for m,pt in found.items()),'sweep witnesses')
        for count in range(1,6):
            projected=tuple(CLOCKS[:count])
            target=(1<<count)-1
            seen=any(mask&target==target for mask in found)
            check(seen==bool(intersect(*(entries[k] for k in projected))),'intersection')


def verify(archive,ticks):
    sweep_checks()
    model,p,_=load(archive,ticks)
    records=json.loads((FOLDER/'switches.json').read_text())
    rows=[records['new_day']['witness'], *records['all_periods']['checked_settings']]
    slots=json.loads((FOLDER/'slots.json').read_text())
    rows.extend(r for obj in slots['maximum_exceptions'].values() for r in obj['verified'])
    axes=json.loads((FOLDER/'axes.json').read_text())
    rows.extend(axes['verification'])
    for partition in axes['partitions']:
        for axis,field in enumerate(('shared_b2','shared_b1')):
            if partition.get(field):
                pair=partition[field]
                check(pair[0]['offsets'][axis]==pair[1]['offsets'][axis])
                rows.extend(pair)
    checked=0
    for row in rows:
        for name,report in row['verification'].items():
            raw=row['rule_by_clock'][name[1]]
            rule=Rule(*raw) if len(raw)==3 else Slots(raw)
            test=rescore(model,p[name],rule,*row['offsets'])
            check(test['trades']==report['trades'])
            for m in ('worst_cash','worst_hour_utility'):
                check(abs(test[m]-report[m])<1.e-10 and test[m]>1.e-10)
            checked+=1
    return dict(synthetic_sweeps=256, scalar_replays=checked)


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),allow_nan=False))
