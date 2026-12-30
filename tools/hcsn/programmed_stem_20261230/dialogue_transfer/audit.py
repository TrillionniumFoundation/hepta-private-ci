"""Offline consistency checks of data splits and all scored branches, with no network access."""
from hashlib import sha256
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent
PINS={
    "LOCK": "d87b0d4bc33bc329ad431cdff78c279ebb28522e07037cfe6ed5394eb1dc5fbc",
    "TEST": "34a2b10ee5b37e42b5b54f1e222622d9e5f73c2709e15467fc31334fa1fdd27f",
    "DECISIONS": "9d96e9fef030df006945ee1bca0069e58663ef2310ae65a3c2fa20f6ae1f9de1",
    "RESULTS": "0722bee6e8176977fc4ab7870782e8b1780d60dc27a1549e9e6b294a91c597a4",
    "SPLIT": "1ab14abef8b536f2e1d7d10f04ba23f6c642bcfb04fc1a8dfb9cdcc5a9be67e6"
}


def check(ok):
    if not ok:
        raise ValueError('inconsistent transfer receipt')


def read(k):
    b=(ROOT/(k+'.json')).read_bytes()
    check(sha256(b).hexdigest()==PINS[k])
    d=json.loads(b)
    check(d['authority']=='DENY_ALL' and d['executed'] is False)
    return d


def run():
    lock=read('LOCK')
    for name,h in lock['sha256'].items():
        check(sha256((ROOT/name).read_bytes()).hexdigest()==h)
    t=read('TEST')
    s=read('SPLIT')
    stamps=read('DECISIONS')
    result=read('RESULTS')
    check(t['lock']==s['lock']==stamps['lock']==result['lock']==PINS['LOCK'])
    check(stamps['split']==PINS['SPLIT'] and result['decisions']==PINS['DECISIONS'])
    check(t['strict_synthetic']==t['calendar']==t['restaurant']==t['negative']==1)
    inv=s['inventory']
    check(inv['all']==inv['namespace_fresh']+inv['any_previous'])
    check(inv['any_previous']==inv['previous_opening']+inv['previous_follow']-inv['previous_both'])
    check(inv['all']==sum(inv.get(k,0) for k in ('used_follow','follow_collision','opening_only',
                                             'opening_collision','duplicate_fresh','strict')))
    check(inv.get('strict',0)<=inv['different_id_strings']<=inv['all'])
    for key,p in s['grid'].items():
        check(p['dialogs']>=p['target_any']>=p['target_single']>=p['target_complete'])
        check(p['target_turns']>=p['complete_turns']>=p['target_complete'])
    def total(group,domain,field):
        return sum(row[field] for k,row in s['grid'].items() if k.endswith('.'+group+'.'+domain))
    check(('restaurant' in s['domains'])==(total('strict','calendar','target_complete')==0))
    for g in ['strict','opening_only']:
        for d in s['domains']:
            tag=g+'.'+d
            check(total(g,d,'dialogs')==inv.get(g,0))
            check(total(g,d,'target_single')==s['support'].get(tag+'.entry',0))
            check(total(g,d,'target_complete')==s['support'].get(tag+'.complete',0))
            omitted=s['omitted'][tag]
            check(sum(omitted.get(z,0) for z in ('only_multiframe','no_active','negative_diagnostic_omitted'))
                  +s['support'].get(tag+'.other',0)+s['support'].get(tag+'.entry',0)==inv.get(g,0))
            check(omitted.get('positive_without_complete',0)==total(g,d,'target_single')-total(g,d,'target_complete'))
    check(set(s['support'])==set(stamps['panels'])==set(result['panels']))
    for name,q in result['panels'].items():
        g,d,v=name.split('.')
        a=q['support']
        n=a['n']
        check(n==s['support'][name]==stamps['panels'][name]['n'])
        check(n==sum(a.get(k,0) for k in ('full','partial','outside')))
        check(n==sum(z['n'] for z in q['partitions'].values()))
        full=a.get('full',0)
        if v=='complete':
            check(full==n)
            if d=='calendar' and g=='strict':
                check(stamps['panels'][name]['checks']==n-a.get('too_long',0))
        if v in ('other','away'):
            check(a.get('outside')==n)
        if not q['by']:
            check(a.get('too_long')==n)
            continue
        primary='precise' if d=='calendar' else 'alias'
        if d=='calendar':
            check(q['by']['precise']==q['by']['equivalent'])
        else:
            check(q['by']['unmodified']['task_exact']==0)
        b=q['by'][primary]
        for k,z in q['by'].items():
            check(z['task_exact']+z['task_wrong']==z.get('full_ready',0)<=full)
            check(z.get('full_ready',0)+z['full_missing']<=full)
            check(full-z.get('full_ready',0)-z['full_missing']<=a.get('too_long',0))
            check(z['task_exact']>=z['raw_exact'])
            check(z.get('outside_ready',0)<=z.get('outside_routed',0)<=a.get('outside',0))
            check(z.get('cross_rows',0)==z.get('cross_right',0)+z.get('cross_wrong',0))
            check(z.get('old_rows',0)==z.get('old_right',0)+z.get('old_wrong',0))
            check(z.get('cross_rows',0)<=z.get('old_rows',0))
            for tag,metric in [('exact','task_exact'),('bad','task_wrong'),('outside','outside_routed')]:
                check(z.get(metric,0)+z[tag+'_added_by_primary']-z[tag+'_removed_by_primary']==b.get(metric,0))
            for side in ('right','wrong'):
                check(z.get('slot_'+side,0)==sum(u.get(side,0) for u in q['fields'].get(k,{}).values()))
            for field in q['fields'].get(k,{}).values():
                check(field.get('available',0)==sum(field.get(t,0) for t in ('right','wrong','missing')))
            if k in q['intervention']:
                r=q['intervention'][k]
                check(0<=r['linked']<=r['n']<=n and 0<=r['changed']<=r['n'])
        print(name,n,b['task_exact'],b['task_wrong'],b.get('outside_routed',0))


if __name__=='__main__':
    run()
