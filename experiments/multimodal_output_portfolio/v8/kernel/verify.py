"""Offline consistency checks for public aggregates. Uses only Python 3.10+ stdlib."""
import json
import hashlib
from math import exp, log, isclose, isfinite
from pathlib import Path
from statistics import mean

import frozen
import pair_check

BASE=Path(__file__).resolve().parent
GROUPS={'evaluation':(64,2),'external':(128,8),'replica':(256,8)}
SEEDS=['19931','22541','38371']
HASH={
    'media':'c112fb1c19c3bce8c9874479cd9d8c99f01a45aa6df470868067056b1f9f629f',
    'summary':'3d15dbf860cf31e0679062eacecf2855acb557c9c52093504881b1a343a217d7',
    'replay':'f6e09ad71614a9258154f6ad49d9509f57aac794456b84146b02207313976173',
    'bounded':'ed57ba2b50362af5f513bd2faec3b3759e9e1d200d1c6a2b5510e489fe0392ff',
    'gradients':'116544f77c8751a1d679a867eb26ebd95099857867d967a086d6cfbb01b1ab88',
}


def read(name):
    obj=json.loads((BASE/(name+'.json')).read_bytes())
    assert hashlib.sha256(json.dumps(obj).encode()).hexdigest()==HASH[name]
    def visit(x):
        if isinstance(x,float):
            assert isfinite(x)
        elif isinstance(x,dict):
            for y in x.values():
                visit(y)
        elif isinstance(x,list):
            for y in x:
                visit(y)
    visit(obj)
    return obj


def close(a,b,tol=1e-9):
    assert isclose(a,b,abs_tol=tol,rel_tol=0),(a,b)


def train_summary(d):
    assert list(map(str,d['seeds']))==SEEDS
    assert set(d['training'])==set(SEEDS)
    for seed in SEEDS:
        a=d['training'][seed]
        assert set(a)==set(d['arms']) and len({v['initial'] for v in a.values()})==1
        for mode,r in a.items():
            assert r['parameters']==326067
            assert [h[0] for h in r['history']]==[1,40,80,120]
            assert r['initial']!=r['trained']
            assert all(len(r[k])==64 for k in ('initial','trained','checkpoint'))
            assert (r['core_changed']>0)==(mode in ('mean','ordinary','sampled'))
    assert set(d['evaluation'])==set(GROUPS)
    for key in GROUPS:
        assert set(d['evaluation'][key])==set(SEEDS)
        for row in d['evaluation'][key].values():
            assert set(row)==set(d['arms'])


def speaker_report(data,prior='all_pre',next_='all_post'):
    counts=[0,0,0]
    before,after=[],[]
    for group,(n,m) in GROUPS.items():
        def moments(k):
            vals=[data[group][s]['sampled']['summaries'][k]['speaker_moments'] for s in SEEDS]
            return list(map(mean,zip(*vals,strict=True)))
        a,b=moments(prior),moments(next_)
        assert len(a)==len(b)==m
        before+=a
        after+=b
        for u,v in zip(a,b):
            counts[0 if v<u else 1 if u==v else 2]+=1
    return counts,log(mean(after)/mean(before))/1.5


def check_first():
    results=read('summary')
    replay=read('replay')
    train_summary(results)
    assert results['core']==frozen.CORE and results['ancestor']==frozen.ANCESTOR
    assert results['interval']==frozen.INTERVAL and results['dt']==[1,.25,.25]
    stats=dict(hits=0,coordinates=0,bridged=0,multiple=0)
    files,err,correct=0,0,dict(pre=0,post=0)
    for key,(n,m) in GROUPS.items():
        rows=results['evaluation'][key]
        for seed in SEEDS:
            for mode,d in rows[seed].items():
                assert d['n']==n and d['replicates']==(1 if mode=='mean' else 16)
                for r in d['summaries'].values():
                    assert len(r['speaker_moments'])==m and len(r['path_risk'])==d['replicates']
                    close(log(mean(r['speaker_moments']))/1.5,r['values'][0])
                    close(log(mean(exp(1.5*q) for q in r['path_risk']))/1.5,r['values'][0])
            item=replay[key][seed]
            assert len(item['steps'])==3
            for r in item['steps']:
                assert r['coordinates']==32*n==sum(r['transport'].values())
                assert 0<=r['bridged']<=r['hits']<=r['coordinates']
                assert r['max_train_error']==0 and r['max_reference_error']<1e-12
                for k in stats:
                    stats[k]+=r[k]
            for k in correct:
                v=item[k]
                assert v['files']==4*n and v['budget']==[n,n//2,n//4]
                close(v['values'][0],rows[seed]['sampled']['summaries']['all_'+k]['path_risk'][0])
                err=max(err,v['max_output_error'])
                correct[k]+=v['correct']
                files+=v['files']
        for mode in results['arms']:
            r=[rows[s][mode]['summaries'] for s in SEEDS]
            print('original',key,mode,*(round(mean(x[a]['values'][0] for x in r),8)
                        for a in ('all_pre','all_post','locked_post')))
    print('equal speaker weighting',speaker_report(results['evaluation']))
    print(stats,files,correct,err)
    assert files==10752 and correct=={'pre':706,'post':731} and err<1e-12
    assert stats==dict(hits=26976,coordinates=129024,bridged=7972,multiple=4031)
    return results


def check_bounded(results):
    d=read('bounded')
    train_summary(d)
    for group,(n,m) in GROUPS.items():
        rows=d['evaluation'][group]
        for mode in d['arms']:
            vals=[rows[seed][mode] for seed in SEEDS]
            for seed,r in zip(SEEDS,vals):
                assert len(r['speaker_moments'])==m
                close(log(mean(r['speaker_moments']))/1.5,r['results']['post'][0])
                assert d['training'][seed][mode]['initial']==results['training'][seed]['sampled']['initial']
            keys=['pre','post','hard','locked','ctc_temperature']
            if mode=='sampled':
                keys.append('renew')
            print('bounded',group,mode,*(round(mean(r['results'][k][0] for r in vals),8) for k in keys))
        print('silent + still',group,d['baseline'][group]['post'][0],d['baseline'][group]['post_hard'][0])


def check_gradients():
    checks=read('gradients')
    assert len(checks)==4
    for r in checks:
        assert len(r['parameters'])==len(r['analytic'])==6
        for name,err in (('corrected','gradient_error'),('omit_score','omitted_error'),('central','central_error')):
            close(max(abs(x-y) for x,y in zip(r[name],r['analytic'],strict=True)),r[err],1e-14)
        assert r['moment_error']<1e-10 and r['gradient_error']<1e-8
        assert r['central_error']<5e-8 and r['omitted_error']>.05
    print('max derivative error',max(r['gradient_error'] for r in checks))


def check_media():
    d=read('media')
    train_summary(d)
    assert d['coefficient']==1.5
    def check(r):
        close(r['es'],r['fit']-.5*r['spread'])
        close(r['combined'],exp(1.5*r['risk'][0])+1.5*r['es'],1e-7)
        assert r['es']>=0 and r['spread']>=0
        assert len(r['levels'])==len(r['errors'])==len(d['labels'])
    for group,rows in d['evaluation'].items():
        check(d['baseline'][group])
        assert d['baseline'][group]['levels']==[0]*7
        for mode in d['arms']:
            vals=[rows[seed][mode] for seed in SEEDS]
            for r in vals:
                for policy in ('pre','post','shuffle'):
                    check(r[policy])
            tab=[mean(r['post'][k] for r in vals) for k in ('es','fit','spread','combined')]
            tab.extend(mean(r['post'][k][j] for r in vals)
                       for k,j in (('risk',0),('levels',0),('levels',6),('errors',1),('errors',6)))
            tab.append(mean(r['shuffle']['es'] for r in vals))
            print('media',group,mode,*(round(v,7) for v in tab))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    check_gradients()
    pair_check.check()
    check_bounded(check_first())
    check_media()
