"""Offline checks for the old-group masking and adaptation reports."""
import hashlib
import json
from math import log
from pathlib import Path
from statistics import mean

BASE=Path(__file__).resolve().parent
SHA={
    'ablation':'468d1dae6946c6e1e0c34fb2cc91a472d51f44923cbef8b25385b5a4dd47ff20',
    'selector':'eeccf2f94e7a70bf090d66b80372b4fbf3edd006424a7b9d9318b8e227640817',
    'robust':'55136036dd40edda970ebc591231297301ffdad870dd8d19ecbde20ac795d30d',
    'persistent':'4e670e42c13f1a6c70da2a8e25a0f693f05d1741106fc82d1494bbf7f41fe973',
}
SEEDS=['19931','22541','38371']
MODES=['sampled','ordinary']
KEYS={'evaluation':(64,2),'external':(128,8),'replica':(256,8)}


def digest(a):
    return hashlib.sha256(json.dumps(a).encode()).hexdigest()


def read(k):
    obj=json.loads((BASE/(k+'.json')).read_bytes())
    assert digest(obj)==SHA[k] and set(obj['panels'])==set(KEYS)
    return obj


def check_scores(rows,m):
    assert set(rows)==set(SEEDS)
    for row in rows.values():
        assert set(row)==set(MODES)
        for scores in row.values():
            for name,v in scores.items():
                assert len(v['speakers'])==m and len(v['values'])==6
                assert abs(log(mean(v['speakers']))/1.5-v['values'][0])<1e-9
                assert scores[name.split('_')[0]]['values'][1:3]==v['values'][1:3]


def average(r,mode,key,index=0):
    return mean(v[mode][key]['values'][index] for v in r['values'].values())


def check():
    d=read('ablation')
    assert digest(json.loads((BASE.parent/'kernel'/'media.json').read_bytes()))==d['source']
    assert d['repetitions']==8 and d['arms']==MODES
    for key,(n,m) in KEYS.items():
        panel=d['panels'][key]
        assert set(panel)=={'full','no_vision','no_audio','delayed','noise'}
        for cond,row in panel.items():
            assert row['spent']==[n,n//2,n//4] and row['speakers']==m
            assert row['checks']=='masked_inputs_nan_equal'
            check_scores(row['values'],m)
            if cond=='no_audio':
                assert row['swaps']==0
                for seed in SEEDS:
                    for mode in MODES:
                        z=row['values'][seed][mode]
                        assert z['random']==z['pre']==z['post']
            else:
                assert row['swaps']==panel['full']['swaps']
            print(key,cond,*(round(average(row,'sampled',name),6)
                  for name in ('random','pre','post','post_filter')),
                  round(average(row,'ordinary','post'),6))
    runs=[read(k) for k in ('selector','robust','persistent')]
    for r in runs:
        assert d['filter_hash']==r['filter_hash']
        fit=r['calibration']
        assert fit['n']==576 and 0<fit['candidates']<=577
        assert 0<fit['best']<=min(fit['all_carry'],fit['all_filter'])
    for cond in ('full','low','medium','high','noise','no_audio','no_vision','delayed'):
        rates=[]
        for r in runs:
            panel=r['panels']
            rates.append(sum(panel[k][cond]['use'] for k in KEYS))
            for key,(n,m) in KEYS.items():
                row=panel[key][cond]
                assert row['n']==n and 0<=row['use']<=n
                assert row['absent']==(n if cond=='no_vision' else 0)
                check_scores(row['values'],m)
                for seed,item in row['values'].items():
                    for mode,metrics in item.items():
                        source=runs[0]['panels'][key][cond]['values'][seed][mode]['post']
                        assert metrics['post']==source
                        if row['use']==row['absent']==0:
                            assert metrics['post']==metrics['post_filter']
                        if cond in d['panels'][key]:
                            ref=d['panels'][key][cond]['values'][seed][mode]
                            assert ref['post']==metrics['post']
                            if (cond=='noise' and row['use']==n) or cond=='no_vision':
                                assert ref['post_filter']==metrics['post_filter']
        print(cond,'filter counts',rates)
        for mode in MODES:
            print(mode,*[[round(average(runs[0]['panels'][key][cond],mode,'post'),6)]+[
               round(average(run['panels'][key][cond],mode,'post_filter'),6)
               for run in runs] for key in KEYS])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    check()
