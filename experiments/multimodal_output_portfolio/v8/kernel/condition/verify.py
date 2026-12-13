"""Recompute exploratory metrics from aggregate reports with the Python standard library."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

HERE=Path(__file__).resolve().parent
SHA={
    'summary':'f2f4a250d95c7e82a18de283078e0a9745c6d7d035dd59e985f63079e6c08e81',
    'clocks':'1e8298cf3af0e140adc63298501da38c9368e7fb48e52277daaf220f67babada',
    'fresh':'cf7ea168ea640459e0042e939afc56d71af817df46dbf040e62a73273ddc2b5e',
    'specific':'1f23697ae0c8e939b2edc1e19f1051448165d7d5d530138d6b299aee1fa5ef9f',
    'absolute':'56e3f547ebdacd38d97537a4b67ca4dd2dfd9ba65b54a04bbe5a754005bdd2b7',
}
KEYS={'evaluation':(64,2),'external':(128,8),'replica':(256,8)}
MODES=['sampled','ordinary']
SEEDS=[19931,22541,38371]


def digest(obj):
    return hashlib.sha256(json.dumps(obj).encode()).hexdigest()


def read(name):
    obj=json.loads((HERE/(name+'.json')).read_bytes())
    assert digest(obj)==SHA[name]
    return obj


def close(a,b):
    assert abs(a-b)<1e-10,(a,b)


def check_fresh(training):
    d=read('fresh')
    assert d['training']==digest(training)
    assert d['pairs']==496 and d['paths']==16 and d['seeds']==SEEDS
    assert d['speakers']==[f's{k}' for k in range(22,35)]
    contract=(HERE/'FRESH.zh-CN.md').read_text()
    counts={}
    for mode in MODES:
        acc=[0]*13
        for seed in SEEDS:
            row=training['training'][str(seed)][mode]
            assert row['checkpoint'] in contract and row['trained'] in contract
            pairs=d['counts_wins_ties'][mode][str(seed)]
            assert len(pairs)==13
            for j,(wins,ties) in enumerate(pairs):
                assert isinstance(wins,int) and isinstance(ties,int)
                assert wins>=0 and ties>=0 and wins+ties<=496
                acc[j]+=2*wins+ties
        counts[mode]=acc
        for a,v in zip(acc,d['scores'][mode],strict=True):
            close(a/2976,v)
    diffs=[a-b for a,b in zip(*counts.values(),strict=True)]
    for j,diff in enumerate(diffs):
        close(diff/2976,d['differences'][j])
        print(d['speakers'][j],*(round(100*a[j]/2976,4) for a in counts.values()),
              round(100*diff/2976,4))
    close(sum(diffs)/(13*2976),d['mean_difference'])
    print('new speakers',*(mean(a)/2976 for a in counts.values()),d['mean_difference'])
    assert sum(diffs)==176 and sum(d>0 for d in diffs)==5 and diffs.count(0)==1


def check_old(training):
    clocks=read('clocks')
    assert clocks['fit']['n']==96 and sum(r['n'] for r in clocks.values())==544
    assert all(r['max_error']==[0,0]==r['unequal'] for r in clocks.values())
    a,b,r=map(read,('summary','specific','absolute'))
    assert a['source']==b['source']==digest(training)
    assert a['modes']==b['modes']==MODES and a['seeds']==b['seeds']==SEEDS
    assert a['edges']==[round((j/25-1.5)*2048) for j in a['frames']]==[41,287,532,778]
    for key,(n,m) in KEYS.items():
        assert clocks[key]['n']==n
        for mode in MODES:
            for seed in SEEDS:
                i=str(seed)
                start=training['evaluation'][key][i][mode]['post']
                for bank in (a,b):
                    row=bank['evaluation'][key][i][mode]
                    assert set(row)==set(bank['arms'])
                    close(start['es'],row['raw']['energy'])
                    close(start['risk'][0],row['raw']['risk'])
                for q in a['evaluation'][key][i][mode].values():
                    assert len(q['pair'])==m==len(q['pair_mse'])
                    close(mean(q['pair_mse']),q['level_loss'])
                    assert abs(q['moment']-math.exp(1.5*q['risk'])-1.5*q['energy'])<1e-7
                for arm,row in b['evaluation'][key][i][mode].items():
                    assert len(row['lag_mse'])==3 and all(len(v)==m for v in row['lag_mse'])
                    close(mean(row['lag_mse'][0]),row['descriptors']['interaction']['error']**2)
                    for item in row['descriptors'].values():
                        assert all(0<=v<=1 for v in item['rates']) and len(item['rates'])==m
                for name in ('raw','specific','mispaired'):
                    row=r[key]['models'][i][mode][name]
                    n_pairs=math.comb(n//m,2)
                    for metric,v in row.items():
                        assert len(v['rate'])==m
                        for value in v['rate']:
                            assert 0<=value<=1
                            close(value*2*n_pairs,round(value*2*n_pairs))
                    ref=b['evaluation'][key][i][mode][name]['descriptors']['pose']['rates']
                    assert row['residual']['rate']==ref
            for name in ('joint','rotate'):
                rows=[t[mode][name] for t in a['evaluation'][key].values()]
                print(key,mode,name,*(round(mean(v),6) for v in (
                    [row['energy'] for row in rows],[row['timing'][2] for row in rows],
                    [mean(row['shift']) for row in rows],[mean(row['pair']) for row in rows])))
        assert r[key]['early']['movement']['rate']==[.5]*m
        assert r[key]['constant']['frames']['rate']==[.5]*m
    for name in ('raw','specific','mispaired'):
        for metric in ('movement','motion_uint8','residual','frames'):
            def values(mode):
                return [mean(row) for k in KEYS for row in zip(*(x[mode][name][metric]['rate']
                        for x in r[k]['models'].values()),strict=True)]
            x,y=map(values,MODES)
            assert len(x)==len(y)==18
            print('old speakers',name,metric,mean(x),mean(y),
                  sum(a>b for a,b in zip(x,y,strict=True)))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    meta=json.loads((HERE.parent/'media.json').read_bytes())
    check_old(meta)
    check_fresh(meta)
