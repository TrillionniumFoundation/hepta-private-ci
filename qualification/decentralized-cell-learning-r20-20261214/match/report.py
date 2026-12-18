"""Compute timing ledger from raw paired observations. Offline recomputation uses the Python standard library."""
from pathlib import Path
from statistics import median
import json,sys
ROOT=Path(__file__).resolve().parent
def load(k):
    return json.loads((ROOT/(k+'.json')).read_text())
def plus(*a):
    return [round(sum(pair),8) for pair in zip(*a,strict=True)]
def med(obs):
    return [round(median(row),8) for row in zip(*obs,strict=True)]
def from_candidate(keys,values,method,role):
    choice=keys[method][role]
    r=values[choice]
    return dict(new=r['groups']['testnew']['correct'],old=r['groups']['testold']['correct'],
             allold_changed=r['allold']['changed'],allold_correct=r['allold']['correct'],
             new_slots=r['groups']['testnew']['slots'])
def charge(prep,origin):
    f=prep['timing']['forward']
    def key(k):
        suffix='raw' if origin=='raw' or k.endswith('old') else 'edited'
        return f[k+'_'+suffix]
    phase=lambda k:plus(key(k+'new'),key(k+'old'))
    return {k:phase(k) for k in ('train','dev','test')}|dict(otherold=key('otherold'))
def summarize_paired(prep):
    plate=load('threshold')
    billing=plate['timing']
    repeats=billing['repeated']
    f=charge(prep,'embed')
    out={}
    for method,series in repeats.items():
        choices=plate['results']['embed']['mean'][method]
        preferred=choices['selected']['guard']
        assert preferred>=0
        q=choices['candidates'][preferred]
        assert q['model']==plate['keys'][method]['guard']
        extra=billing['models'][q['model']]
        def part(r,fields):return plus(*(c[k] for c in r['cases'] for k in fields))
        def solve(r):return plus(r['setup'],part(r,['fit']))
        fixed=plus(extra['testold'],extra['testnew'])
        all_extra=plus(extra['trainold'],extra['otherold'])
        train=plus(f['train'],f['dev'],billing['common'])
        core=[solve(r) for r in series]
        costs=[r['elapsed'] for r in series]
        fixed_total=[plus(train,r,f['test'],fixed) for r in costs]
        full=[plus(r,f['otherold'],all_extra) for r in fixed_total]
        out[method]=dict(optimized=med(core),cached=med(costs),
                   through_fixed=med(fixed_total),through_all_old=med(full),
                   selection=choices['selected'],dev_new=q['dev']['new']['correct'],
                   dev_old_changed=q['dev']['old']['slots'],bias=q['bias'],
                   guard=from_candidate(plate['keys'],plate['models'],method,'guard'),
                   deploy=from_candidate(plate['keys'],plate['models'],method,'deploy'))
    stats={}
    for method,series in repeats.items():
        if method=='fast':continue
        ratios={}
        def full_charge(m,case):
            key=plate['keys'][m]['guard']
            extra=billing['models'][key]
            return plus(*f.values(),billing['common'],case['elapsed'],
                extra['testold'],extra['testnew'],extra['trainold'],extra['otherold'])
        for stage in ['optimized','cached','all']:
            def metric(m,r):
                return solve(r) if stage=='optimized' else r['elapsed'] if stage=='cached' else full_charge(m,r)
            a=[metric(method,r) for r in series]
            b=[metric('fast',r) for r in repeats['fast']]
            pairs=[[u/v for u,v in zip(d,e)] for d,e in zip(a,b)]
            ratios[stage]=dict(median=med(pairs),
                 wins_of_fast=[sum(e[col]>1 for e in pairs) for col in (0,1)],
                 minimum=[round(min(c),8) for c in zip(*pairs)],
                 maximum=[round(max(c),8) for c in zip(*pairs)])
        stats[method]=ratios
    return dict(forward=f,common=billing['common'],standalone=out,ratio_over_fast=stats,
            rounds=len(plate['orders']))
def summarize_main(prep,use_fit=True):
    out=[]
    for name,judge in ([('fit','judge')] if use_fit else [])+[('adam','adam_judge'),('scalar','scalar_judge')]:
        fit=load(name)
        check=load(judge)
        for origin,groups in fit['results'].items():
            fw=charge(prep,origin)
            for scope,details in groups.items():
                if scope=='baseline':continue
                chosen=check['keys'][origin][scope]
                timings=fit['timing'][origin]
                for method,types in chosen.items():
                    scalar=name=='scalar'
                    times=timings[scope]
                    if scalar:
                        common=plus(timings['shared'],times['shared'])
                        setup=times[method]['prepare']
                        stages=times[method]['candidates']
                        options=details[method]['candidates']
                        selected=details[method]['selected']
                    else:
                        common=plus(timings['baseline'],timings['common'])
                        key='preconditioning' if method=='margin' else 'statistics'
                        setup=times.get(key,[0.,0.])
                        stages=times['candidates'][method]
                        options=details['candidates'][method]
                        selected=details['selected'][method]
                    fit_time=plus(setup,*(u['fit'] for u in stages))
                    select=plus(common,fit_time,*(plus(u['write'],u['dev']) for u in stages))
                    for role in ('guard','open','deploy'):
                        j=selected[role]
                        q=None if j<0 else options[j]
                        h=types[role]
                        assert (q['model'] if q else check['keys'][origin]['baseline'])==h
                        labels=q['dev'] if q else groups['baseline']
                        eval_bill=check['timing']['model'][h]
                        through=plus(select,fw['train'],fw['dev'],fw['test'],eval_bill['testnew'],eval_bill['testold'])
                        final=plus(through,fw['otherold'],eval_bill['otherold'],eval_bill['trainold'])
                        out.append(dict(name=name,origin=origin,scope=scope,method=method,role=role,
                              id=j,total_weights_changed=q['total'] if q else {'raw':0,'embed':80,'edited':209}[origin],
                              dev_new=labels['new']['correct'],dev_old_change=labels['old']['slots'],
                              optimized=fit_time,cached=select,through_fixed=through,through_all_old=final,
                              **from_candidate(chosen,check['models'],method,role)))
    return out

def summary():
    prep=load('preparation')
    return dict(paired=summarize_paired(prep),all=summarize_main(prep))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    result=summary()
    if '--verify' in sys.argv:
        assert result==load('report')
        print('verified paired and complete timing ledger')
    else:print(json.dumps(result,sort_keys=True,separators=(',',':')))
