"""Offline consistency checks for old-group clock and adaptation experiments."""
from pathlib import Path
import hashlib
import json
from math import log,exp
from statistics import mean,stdev

BASE=Path(__file__).resolve().parent
HASH={
    'compare':'ea4c7b6104a9bdfd05b2304186cdc6b2d3edd5312b408b0c0e17efa0430d3776',
    'finetune':'930f087106d42bcadd9258281d829cff6a2041d08d4b68fcc4e8e6d94bf7fdcb',
    'transfer':'7c4ed0398161f7f484da89c5aa1d4b341027f1c5e1f38f6d7595fc192482429b',
}
KEYS={'evaluation':(64,2),'external':(128,8),'replica':(256,8)}
CLOCKS=['end','count','timed']
SEEDS=['19931','22541','38371']


def digest(obj):
    return hashlib.sha256(json.dumps(obj).encode()).hexdigest()


def read(k):
    obj=json.loads((BASE/(k+'.json')).read_bytes())
    assert digest(obj)==HASH[k]
    assert set(obj['panels'])==set(KEYS) and obj['reps']==8 and list(map(str,obj['seeds']))==SEEDS
    return obj


def check(v,key,clock):
    n,m=KEYS[key]
    assert len(v['speakers'])==m
    assert abs(log(mean(v['speakers']))/1.5-v['risk'][0])<1e-9
    assert abs(mean(v['speakers'])+1.5*v['es']-v['combined'])<1e-10
    assert v['total']==n*7//4*8*32 and v['total']>=v['hits']>=v['multiple']>=0
    assert v['events']>=v['hits']+v['multiple']
    if clock=='end':
        assert v['events']==v['hits'] and v['multiple']==0 and v['peak']==1


def avg(rows):
    return [round(mean(v),6) for v in zip(*rows,strict=True)]


def stats(rows):
    return avg([[r['risk'][0],r['es'],r['combined']] for r in rows])


def main():
    d=read('compare')
    f=read('finetune')
    c=read('transfer')
    third=json.loads((BASE.parent/'kernel'/'media.json').read_bytes())
    assert d['archive']==f['archive']==digest(third)
    assert d['clocks']==f['clocks']==CLOCKS and f['steps']==20
    assert c['streams'][0]==f['holdout_rng_offset'] and len(set(c['streams']))==4
    for seed in SEEDS:
        initial=third['training'][seed]['sampled']['trained']
        trials=f['training'][seed]
        assert len({v['frozen'] for v in trials.values()})==1
        for row in trials.values():
            assert row['parameters']==8608 and row['initial']==initial!=row['trained']
            assert [v[0] for v in row['trace']]==[1,5,10,15,20]
    for scale in ('1','2'):
        for clock in CLOCKS:
            grouped=[]
            for key in KEYS:
                rows=[d['panels'][key][scale][s][clock] for s in SEEDS]
                for v in rows:
                    check(v,key,clock)
                    if clock=='end':
                        assert v['difference']['tv']==0
                grouped.extend(rows)
                print('frozen',scale,key,clock,stats(rows))
            print('events',scale,clock,sum(r['multiple'] for r in grouped),
                  sum(r['total'] for r in grouped),max(r['peak'] for r in grouped))
    for key in KEYS:
        for clock in CLOCKS:
            rows=[f['panels'][key][s][clock] for s in SEEDS]
            for v in rows:
                check(v['before'],key,clock)
                check(v['after'],key,clock)
            print('continuation',key,clock,stats([v['before'] for v in rows]),
                  stats([v['after'] for v in rows]))
        for fit in c['fits']:
            for clock in c['clocks']:
                points=[]
                for s in SEEDS:
                    v=c['panels'][key][s][fit][clock]
                    assert len(v)==4
                    for risk,es,value in v:
                        assert abs(exp(1.5*risk)+1.5*es-value)<1e-8
                    if fit in ('initial',clock):
                        item=f['panels'][key][s][clock]['before' if fit=='initial' else 'after']
                        assert v[0]==[item['risk'][0],item['es'],item['combined']]
                    points.extend(v)
                print('cross',key,fit,clock,avg(points))
        delta=[]
        for stream in range(4):
            gs=c['panels'][key].values()
            delta.append(mean(v['timed']['timed'][stream][2]-v['end']['end'][stream][2] for v in gs))
        print('clock effect across streams',key,[round(v,6) for v in delta],mean(delta),stdev(delta))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main()
