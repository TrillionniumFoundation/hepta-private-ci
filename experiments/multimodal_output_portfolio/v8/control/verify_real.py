"""Recompute aggregate results from panel summaries. No media, torch or NumPy required."""
import json
import math
import sys
from pathlib import Path
from statistics import mean

base=Path(__file__).resolve().parents[1]/'results'


def get(name):
    return json.loads((base/(name+'.json')).read_bytes())


def risk(v):
    return math.log(mean(v))/1.5


def metrics(rows):
    x=[mean(col) for col in zip(*rows,strict=True)]
    return [round(v,9) for v in [math.log(x[0])/1.5,x[1],*map(math.sqrt,x[2:])]]


def check_scores(rows,d):
    for k,stats in d.items():
        calculated=metrics([r[k]['mean'] for r in rows])
        assert all(abs(v-w)<1.1e-9 for v,w in zip(calculated,stats,strict=True))
        assert all(4<=r[k]['tiles']<=772 for r in rows)


def full():
    if not __debug__:
        raise SystemExit('assertions required')
    data=get('natural')
    fine=get('refine')
    rows=sum(data['cohorts'].values(),[])
    assert len(rows)==len(fine['rows'])==84
    check_scores([v['observed'] for v in rows],data['pooled'])
    for x,y in zip(rows,fine['rows'],strict=True):
        lower,exact,fixed=x['model']
        assert x['speaker']==y['speaker'] and lower<=exact+1.e-8<=fixed+2.e-8
        assert y['model_gain']>=-1.e-9
        for a,b in [('optimal','bit'),('hybrid','rank')]:
            assert abs(y['mean'][b][0]-x['observed'][a]['mean'][0])<1.e-10
    for k,stats in fine['pooled'].items():
        assert abs(risk([r['mean'][k][0] for r in fine['rows']])-stats[0])<=5.1e-10
    gradient=get('real_gradient')
    assert len(gradient['items'])==21
    assert max(abs(a['gradient']-a['difference']) for a in gradient['items'])==gradient['worst']<1.e-7
    summary={}
    for family in ['finetune','match','anneal']:
        study=[get(family+str(i)) for i in (1,2,3)]
        for s in study:
            assert s['steps']==48
            assert all(t['active_elements']==643236 for t in s['train'].values())
            if family=='match':
                assert s['training_constraints']==[16,8,4,772]
            tests=s['test'].values()
            results=[dict(zip(panel,v,strict=True)) for panel in tests for v in zip(*panel.values(),strict=True)]
            assert len(results)==28
            check_scores(results,s['pooled'])
        pooled={}
        for k in study[0]['pooled']:
            values=[v[k] for s in study for v in s['test'].values()]
            all_rows=[x for vs in values for x in vs]
            assert len(all_rows)==84
            pooled[k]=dict(all=metrics([r['mean'] for r in all_rows]),
                cohort=[risk([r['mean'][0] for vs in values[j::3] for r in vs]) for j in range(3)])
        assert pooled['old_old']['all']==fine['pooled']['rank_newmask']
        summary[family]=pooled
    delivery=[get('delivery'+str(i)) for i in (1,2,3)]
    obs=[r['results'] for d in delivery for r in d['rows']]
    assert len(obs)==84
    for a,b in zip(obs,rows,strict=True):
        for k,v in a.items():
            assert sum(v['delivered'])==16 and 4<=v['tiles']<=772
            assert a['joint']['model']<=v['model']+1.e-9
            assert abs(mean(v['required_means'])-v['mean'])<1.e-12
        assert abs(a['all']['mean']-b['observed']['optimal']['mean'][0])<1.e-12
    summary['delivery']={k:dict(risk=risk([u[k]['mean'] for u in obs]),
                         count=[sum(u[k]['delivered'][j] for u in obs) for j in range(8)],
                         required=[risk([u[k]['required_means'][j] for u in obs]) for j in range(4)])
                         for k in delivery[0]['pooled']}
    served=get('serve_first')
    residual=[]
    s=served['rows']
    assert len(s)==28
    for a,b in zip(s,delivery[0]['rows'],strict=True):
        assert a['asr']==[16,8,4] and a['speaker']==b['speaker'] and a['cohort']==b['cohort']
        v=b['results']['joint']
        assert a['delivered']==v['delivered'] and len(a['sha'])==64
        assert a['macs']==512*(4+v['tiles'])<=397312
        assert a['files']==sum(n*(2*j+1).bit_count() for j,n in enumerate(a['delivered']))
        residual.append(abs(a['mean']-v['mean']))
    assert len({a['sha'] for a in s})==28
    assert abs(served['pooled']-risk([r['mean'] for r in s]))<1.e-13
    summary['cache_comparison']=dict(
        max_panel_moment_delta=max(residual),
        pooled_risk_delta=served['pooled']-delivery[0]['pooled']['joint'],
        strict_parity=max(residual)<1.e-9)
    if (base/'serve.json').is_file():
        replay=get('serve')
        assert abs(replay['pooled']-risk([r['mean'] for r in replay['rows']]))<1.e-13
        diff=[]
        for live,prior,b in zip(replay['rows'],s,delivery[0]['rows'],strict=True):
            assert live['cohort']==prior['cohort'] and live['speaker']==prior['speaker']
            assert all(live[k]==prior[k] for k in ('macs','files','asr','delivered'))
            assert live['macs']==512*(4+b['results']['joint']['tiles'])<=397312
            assert all(x>=0 for x in live['asr_error'])
            assert abs(live['dense_cached']-b['results']['joint']['mean'])<1.e-9
            assert abs(live['mean']-live['dense_live'])<1.e-9
            diff.append(live['sha']!=prior['sha'])
        summary['audit']=dict(file_group_changes=sum(diff),
            decisions=[sum(v['changes'][i] for v in replay['rows']) for i in range(4)],
            recognition=[max(v['asr_error'][i] for v in replay['rows']) for i in range(3)])
    if (base/'serve_fast.json').is_file():
        fast=get('serve_fast')
        assert fast['fast'] and abs(fast['pooled']-risk([r['mean'] for r in fast['rows']]))<1.e-13
        for full,quick in zip(replay['rows'],fast['rows'],strict=True):
            assert all(full[k]==quick[k] for k in ('speaker','cohort','macs','files','delivered',
                       'sha','correct','asr','changes','dense_cached','dense_live','mean'))
        summary['fast']={k:sum(v[k] for v in fast['rows']) for k in ['files','correct','macs','seconds','planning']}
    if '--strict' in sys.argv:
        assert summary['cache_comparison']['strict_parity'], 'live and stored posterior paths differ'
    summary['serve']={k:sum(v[k] for v in s) for k in ['files','correct','macs','seconds','planning']}
    return summary


if __name__=='__main__':
    print(json.dumps(full(),indent=2))
