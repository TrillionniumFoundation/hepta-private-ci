"""Offline consistency checks for the joined models. No model, runtime or labels required."""
import math
from prepare import AFTER
import verify_extension as ev
from verify_extension import read,check,close,sha


def trained():
    f=read('join-freeze')
    base=read('reload-results')
    check(f['hepta']==AFTER and f['encoder']==base['baseline'] and len(f['fit'])==8,'source')
    for name,v in f['fit'].items():
        active=name.endswith('_update')
        check((v['encoder']!=f['encoder'])==active and v['hepta']!=AFTER,'eligibility')
        check(len(v['steps'])==6 and all(0.<s['norm']<1. for s in v['steps']),'adam')
        check(len(v['changed'])==18+5*active and set(v['max_norm'])==set(v['changed']),'size')
        for key,n in v['changed'].items():
            skipped=name.startswith('stop') and key in ('base.policy_w','base.policy_b',
                                        'projection.weight','projection.bias','phase.U_0')
            check((n==0)==skipped and (v['max_norm'][key]==0.)==skipped,'path')
        if active:
            initial=f['fit'][name[:-7]]['steps'][0]
            close(v['steps'][0]['utility_before'],initial['utility_before'],'matched origin')
        if name.startswith('stop'):
            check(not v['gradient'],'stop')
            continue
        for k,q in v['gradient'].items():
            gap=q['total']**2-(q['content']**2+q['route']**2+2*q['dot'])
            check(abs(gap)<1e-8 and q['error']<1e-8,'split reconstruction')
            check(abs(q['dot'])<=q['content']*q['route']+1e-17,'dot')
        check(v['gradient']['policy']['content']==0 and v['gradient']['policy']['route']>0,'policy')
    u=read('join-replay')
    c=f['fit'][u['arm']]
    check(u['loaded']==c['encoder'] and u['hepta']==c['hepta'] and u['restored'] and
          u['revision']==base['revision'] and u['manifest']==sha('join-freeze.json'),'applied')
    check(u['parameters']==825228+918528 and u['counts']==base['counts'] and
          u['gradient_coordinates']==u['parameters']*8 and u['max_gradient_error']==0. and
          u['matched_inputs']==64 and u['trees']==16,'full replay')
    check(u['replayed_step']['hepta']!=u['hepta'] and u['replayed_step']['encoder']!=u['loaded'],'update')


def scores():
    r=read('join-results')
    h=read('join-hard')
    check(h['frozen']==r['frozen']==sha('join-freeze.json') and
          h['closed_trees']==288 and r['trees']==144 and r['solves']==7776,'evaluations')
    for split in ('evaluation','train'):
        u=read('join-replay')
        ar=r[split]['arms']
        close(u['utility'][split],ar[u['arm']]['soft']['fixed'],'joint')
        for name,row in ar.items():
            check(row['error']<1e-11 and row['max_probability_error']<1/16+1e-7,'residual')
            for law in ('soft','integer'):
                z=row[law]
                check(z['fixed']<=z['neutral']+1e-12 and z['budget']<=z['fixed']+1e-12,'risk')
                check(0<=z['root_stop']<=1-z['double']+1e-12,'paths')
            if not name.endswith('_update'):
                check(max(row['feature_change'])==0.,'frozen')
        for label,record in r[split]['comparisons'].items():
            a,b=label.split('_minus_')
            for policy,c in record.items():
                def value(k):
                    return ar[k]['immediate'] if k.startswith('stop') else ar[k][policy]['fixed']
                close(value(a)-value(b),c['delta'],'soft difference')
                check(c['wins']+c['losses']<=8 and c['delete_one'][0]<=c['delete_one'][1],'leave out')
        for label in ('quality','both'):
            data=h[split][label]
            scores=data['arms']
            for name,z in scores.items():
                check(z['oracle']+1e-11>=max(z['immediate'],z['policy']),'oracle')
                check(z['policy']<=z['gross']-z['fee']+1e-12,'pooled')
                for t in ('policy_components','initial_components'):
                    check(all(-1e-14<=x<=1+1e-14 for x in z[t]) and z[t][5]<=z[t][4],'validity')
                close(z['immediate'],h[split]['both']['arms'][name]['immediate'],'feedback')
                if label=='both' and name in ('initial','neutral','fixed','budget'):
                    other=read('dynamic-results')[split]['arms'][name]
                    for k in ('immediate','actual'):
                        close(z['immediate' if k=='immediate' else 'policy'],
                              other[k]['pooled'],'archived',1e-8)
            for k,c in data['comparisons'].items():
                a,b=k.split('_minus_')
                def value(j):
                    return scores[j]['immediate' if j.startswith('stop') else 'policy']
                close(c['delta'],value(a)-value(b),'hard gap')
                check(c['win']+c['loss']<=8 and c['delete_one'][0]<=c['delete_one'][1],'leave out')
        for key,q in h[split]['feedback'].items():
            check(q['changed']==0,'count parity')
            gap=abs(h[split]['both']['arms'][key]['policy']-h[split]['quality']['arms'][key]['policy'])
            check(gap<=q['max_feedback_gap']+1e-12,'nonexpansive')


def versions():
    a,b=[read('backend-'+k) for k in ('original','cache')]
    for k in ('actions','features','labels'):
        check(a['marks'][k]==b['marks'][k],'input')
    check(a['marks']['initial_linear']!=b['marks']['initial_linear'],'CPU divergence')
    for k in a['fit']:
        q=read('dynamic-results')['fit'][k]
        r=read('join-freeze')['fit'][k]
        check(a['fit'][k][-1]['checkpoint']==q['sha256'] and
              b['fit'][k][-1]['checkpoint']==r['hepta']!=q['sha256'],'separate replication')
        for x,y,u,v in zip(a['fit'][k],b['fit'][k],q['steps'],r['steps'],strict=True):
            close(x['value'],u['utility_before'],'original')
            close(y['value'],v['utility_before'],'cache')
            close(x['value'],y['value'],'cpu profile',2e-9)
    a,b=[read('canonical-'+k) for k in ('original','cache')]
    check(a['marks']==b['marks'] and a['heads']==b['heads']==608,'pairwise')
    for t in (a,b):
        check(t['readouts']==72 and t['max_initial_error']<2e-8 and
              t['root_count_changes']==t['text_flips']==0,'shift')


def optimizer():
    for mode,matched in [('stable',1),('fixedgrid',3),('scalar',6)]:
        a,b=(read(mode+'-'+k)['history'] for k in ('original','cache'))
        check(len(a)==len(b)==6,'steps')
        for j,(s,t) in enumerate(zip(a,b)):
            check(len(s['parameters'])==len(t['parameters'])==18,'blocks')
            check((s['checkpoint']==t['checkpoint'])==(j<matched),'step')
            close(s['norm'],t['norm'],'norm')
            close(s['value'],t['value'],'objective')
            if mode!='stable':
                check(s['rounding']['effective']==t['rounding']['effective'],'applied')
                for r in (s,t):
                    y=r['rounding']
                    close(y['bound'],math.sqrt(73)*2**-41,'bound',1e-20)
                    check(y['absolute']<=y['bound'] and y['total']<3e-9,'gradient rounding')
            if mode=='scalar':
                check(s['parameters']==t['parameters'],'all 18')


if __name__=='__main__':
    trained()
    scores()
    versions()
    optimizer()
    print(ev.count,'joined model checks passed')
