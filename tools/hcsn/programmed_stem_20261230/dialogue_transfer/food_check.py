"""Offline restaurant supplement. Preserve the original calendar trigger and all counts."""
from hashlib import sha256
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import probe_check as P,audit as A
from dialogue_transfer.audit import check

PINS={
    "FOOD_LOCK": "2817277d1a623cf4da486f97f6b4ae7bd1fdd0be59692ef98f1fa687ad0d59fd",
    "FOOD_SPLIT": "41521465b7c1080da5763fb06ab1a0fb7c1d437ce7f61aac338ded3a7a236108",
    "FOOD_DECISIONS": "a956e0f50621da77131415bd371c5966607379a9ab064aea243e12bb15597cd3",
    "FOOD_RESULTS": "bbee6e206cfd7434a3305437293ceb5a89c028e643dc2e9fa81f3aebebfe934c"
}


def read(k):
    b=(ROOT/(k+'.json')).read_bytes()
    check(sha256(b).hexdigest()==PINS[k])
    v=json.loads(b)
    check(v['authority']=='DENY_ALL' and v['executed'] is False)
    return v


def run():
    P.run()
    check(sha256((ROOT/'public.py').read_bytes()).hexdigest()=='8dd6b9a623ae396c8388e991655a4cd8d540b817ddc204ecf1d0b2fc535ffb65')
    prior=A.read('SPLIT')
    lock=read('FOOD_LOCK')
    check(lock['prior']==A.PINS and lock['probe']==P.PINS['PROBE_LOCK'])
    check(prior['domains']==['calendar'] and prior['support']['strict.calendar.complete']==1)
    for path,digest in lock['sha256'].items():
        check(sha256((ROOT/path).read_bytes()).hexdigest()==digest)
    split=read('FOOD_SPLIT')
    d=read('FOOD_DECISIONS')
    result=read('FOOD_RESULTS')
    check(split['lock']==d['lock']==result['lock']==PINS['FOOD_LOCK'])
    check(d['roster']==PINS['FOOD_SPLIT'] and split['old']==A.PINS['SPLIT'])
    check(result['decisions']==PINS['FOOD_DECISIONS'])
    check(set(d['panels'])==set(split['support'])==set(result['panels']))
    for group,table in split['counts'].items():
        grid=[v for k,v in prior['grid'].items() if k.endswith('.'+group+'.restaurant')]
        total=lambda k:sum(q.get(k,0) for q in grid)
        size=lambda view:split['support'].get(group+'.'+view,0)
        check(total('dialogs')==table['unique']==prior['inventory'][group])
        check(total('target_any')==table['events']['with_target'])
        check(total('target_single')==size('entry') and total('target_complete')==size('complete'))
        check(total('target_turns')==size('all_single')+size('multi'))
        check(total('complete_turns')==table['events']['all_single_full'])
        check(size('entry')+size('other')+sum(table['omitted'].get(k,0) for k in
              ('only_multiframe','no_active'))==table['unique'])
    for name,q in result['panels'].items():
        group,view=name.split('.')
        a=q['support']
        check(a['n']==d['panels'][name]['n']==split['support'][name])
        check(a['n']==sum(a.get(k,0) for k in ('full','partial','outside')))
        check(a['n']==sum(p['n'] for p in q['partitions'].values()))
        if view=='complete':
            check(a['n']==a['full'])
        if view=='all_single':
            check(a.get('full',0)==split['counts'][group]['events']['all_single_full'])
        if view in ('away','other'):
            check(a.get('outside',0)==a['n'])
        b=q['by']['alias']
        check(q['by']['unmodified']['task_exact']==0)
        for mode,row in q['by'].items():
            check(row['raw_exact']<=row['task_exact'])
            check(row['task_exact']+row['task_wrong']==row.get('full_ready',0)<=a.get('full',0))
            check(0<=a.get('full',0)-row.get('full_ready',0)-row['full_missing']<=a.get('too_long',0))
            check(row.get('outside_ready',0)<=row.get('outside_routed',0)<=a.get('outside',0))
            check(row.get('old_rows',0)==row.get('old_right',0)+row.get('old_wrong',0))
            check(row.get('cross_rows',0)==row.get('cross_right',0)+row.get('cross_wrong',0))
            for h,k in [('exact','task_exact'),('bad','task_wrong'),('outside','outside_routed')]:
                check(row.get(k,0)+row[h+'_added_by_primary']-row[h+'_removed_by_primary']==b.get(k,0))
            for tag in ('right','wrong'):
                check(sum(z.get(tag,0) for z in q['fields'].get(mode,{}).values())==row.get('slot_'+tag,0))
        if view in ('entry','complete'):
            paired=result['paired'][name]
            check(paired['counts']['n']==a['n'])
            report=paired['report']
            all_fields=report.get('all',{})
            cross=report.get('cross',{})
            check(all_fields.get('n',0)==cross.get('n',0)+report.get('same_or_no_tag',{}).get('n',0))
            check(cross.get('n',0)==sum(report.get('cross_'+k,{}).get('n',0)
                                       for k in ('correct','incorrect','missing_reference')))
            check(not paired['control'].get('literal',{}).get('changed',0))
            if view=='complete':
                check(all_fields.get('n',0)==b.get('old_rows',0))
                check(cross.get('n',0)==b.get('cross_rows',0))
        print(name,a['n'],b['task_exact'],b['task_wrong'],b.get('outside_routed',0))


if __name__=='__main__':
    run()
