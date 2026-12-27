"""Independent aggregate, budget and cross-study checks with no PyTorch requirement."""
import math
import numpy as np
import verify_extension as evidence
from verify_extension import sha,read,check,close
from noise_control import maximum,probabilities
from risk_curve import bound,SCHEDULES


def native():
    a=read('draw-build')
    d=read('draw-results')
    z=read('quantized-results')
    f=read('successor-results')
    check(a['shared']==d['shared'] and a['source']==sha('draw.hia'),'native')
    check(d['fixture']==z['fixture'] and d['rows']==z['rows']==1135 and not d['mismatch'],'replay')
    check(d['calls']==2873 and d['edge']==59049 and d['expected_rejections']==57789,'cases')
    check(z['frozen']==f['frozen'] and len(z['results'])==8,'receipt')
    for name,v in z['results'].items():
        close(v['ce'],f['results'][name]['scores']['policy']['ce'],'exact')
        close(v['quantized']-v['ce'],v['error'],'quantized')
        close(math.expm1(1+31/256)*v['tv_bound'],v['ce_bound'],'Lipschitz')
        check(abs(v['error'])<=v['ce_bound']<1.5e-7 and v['paths']==v['same']==28,'precision')
    r=read('diagnostics')
    check(r['frozen']==z['frozen'] and r['evaluation']==sha('successor-results.json')
          and r['coupling']==sha('coupling-fit.json'),'sensitivity')
    for name,v in r['results']['evaluation']['price'].items():
        x=f['results'][name]['scores']
        close(v['stop'],x['immediate']['ce'],'stop')
        close(v['grid'][-1]['upper'],x['upper']['ce'],'upper')
        close(v['grid'][-1]['policy'],x['policy']['ce'],'policy')
        check(v['last_crossing'][1]<.25 and v['grid'][2]['favorable']==0,'threshold')
    close(r['results']['evaluation']['video']['all']['full_prob'],
          read('coupling-results')['results']['known']['scores']['common']['joint'],'link')


def clarify():
    r=read('clarify-results')
    f=read('clarify-fit')
    check(r['frozen']==sha('clarify-fit.json') and len(f['fit'])==12,'clarify')
    for part in ('train','evaluation'):
        all_cases={**r[part]['results'],**r[part]['controls']['results']}
        check(len(all_cases)==17 and r[part]['controls']['scale']==f['scale'],'prior')
        for name,m in all_cases.items():
            q=m['expected']
            check(q['stop']<=q['preset']+1e-12 and q['preset']<=q['feedback']+1e-12,'plan inclusion')
            for plan,items in m['scores'].items():
                for key,x in items.items():
                    close(sum(x['purchases']),1.,'question mass')
                    check(0<=x['joint']<=x['caption']+1e-12<=1.+2e-12,'head relation')
                    gain=x['joint']*.875+x['caption']*.125
                    check(x['ce']<=gain-x['price']/256+1e-11,'Jensen')
                    check(33-1e-11<=x['price']<=64+1e-11,'budget')
                    if plan=='stop':
                        close(x['price'],33,'stop pricing')
                        close(x['purchases'][0],1,'paid reads')
                    if plan=='preset':
                        close(x['route_contingent'],0,'no adaptation')
        if part=='evaluation':
            close(all_cases['image_fixed']['scores']['stop']['all']['ce'],
                  read('coupling-results')['results']['known']['scores']['shared']['ce'],'shared')
    a=read('recursive-fit')
    b=read('recursive-results')
    check(b['frozen']==sha('recursive-fit.json') and len(a['fit'])==10,'transfer')
    check(max(a['checks']['errors'].values())<1e-9 and a['checks']['checks']==80,'risk gradients')
    for k,v in SCHEDULES.items():
        close(a['checks']['compensation'][k],bound(v,36),'curvature')
    for key,data in b['evaluation'].items():
        check(data['unit_error']<1e-10,'unit execution')
        for scores in data['scores'].values():
            check(scores['stop']['model_ce']<=scores['preset']['model_ce']+1e-10 and
               scores['preset']['model_ce']<=scores['feedback']['model_ce']+1e-10,'model order')
        if key.endswith(('-likelihood','-static')):
            old=r['evaluation']['results'][key.replace('-static','-proper')]
            close(data['scores']['static']['feedback']['ce'],old['scores']['feedback']['all']['ce'],
                  'constant recovered')
    s=read('noise-results')
    check(s['prior']==r['frozen'] and s['recursive']==b['frozen'],'robust receipt')
    for k,v in s['results'].items():
        check(v['unresolved']==0 and abs(v['max_gap'])<1e-10,'minimax')
        early=v['grid'][0]['results']['clean']['all']['ce']
        if k in b['evaluation']:
            close(early,b['evaluation'][k]['scores']['static']['feedback']['ce'],'recursive replay')
        else:
            close(early,all_cases[k]['scores']['feedback']['all']['ce'],'clean replay')
        for subset,rows in v['interval'].items():
            for method in ('clean','guard'):
                types=np.array(rows[method]['coefficients'])
                close(-math.log(maximum(types)),rows[method]['worst'],'minimax evaluation')
                for record in v['grid']:
                    e=record['error']
                    y=record['results'][method][subset]
                    close(-math.log(types@probabilities(e)),y['ce'],'quadratic')
            final=v['grid'][-1]['results']
            close(final['feedback'][subset]['price'],33,'uninformative')
            close(final['feedback'][subset]['ce'],final['stop'][subset]['ce'],'uninformative')


def sequence():
    r=read('sequence-results')
    f=read('sequence-freeze')
    previous=read('semantic-fit')
    check(f['start']==sha('semantic-fit.json') and r['frozen']==sha('sequence-freeze.json'),
          'continuation')
    check(f['training']==read('semantic-inputs')['groups']['train']['sha'] and
          len(f['models'])==37 and f['steps']==360 and f['n']==29846,'training')
    comp=bound(SCHEDULES['falling'],16)+.02
    close(f['checks']['compensated'],comp,'weight')
    check(max(v for k,v in f['checks'].items() if k!='compensated')<1e-10,'transform')
    for name,row in f['models'].items():
        check(set(row['decisions'])==set(SCHEDULES),'decision tables')
        if name=='hierarchy':
            continue
        kind,seed,method=name.split('_',2)
        p=previous['results'][kind+'_'+seed]
        if method=='likelihood':
            check(row['weight']==p['likelihood']['sha256'],'likelihood')
        else:
            check(row['initial']==p['start']['sha256'] and len(row['logs'])==2,'start')
            close(row['alpha'],comp if method in ('falling','heavy') else .02,'weight')
    for key,people in {'additional':16,'separate_people':17,'original':16}.items():
        group=r['groups'][key]
        rows=group['records']
        check(group['people']==people and set(rows)==set(f['models']),'cohort')
        for row in rows.values():
            for curve in SCHEDULES:
                v=row[curve]
                check(0<=v['joint']<=1 and 0<=v['purchase']<=1 and
                      33+12*v['purchase']<=v['price']+1e-10 and
                      v['price']<=33+31*v['purchase']+1e-10,'price')
        for kind,methods in group['means'].items():
            for method,s in methods.items():
                seed=[rows[f'{kind}_{i}_{method}'] for i in [7001,7002,7003]]
                close(s['nll'],np.mean([v['nll'] for v in seed]),'mean log')
                for curve in SCHEDULES:
                    for k,value in s[curve].items():
                        close(value,np.mean([v[curve][k] for v in seed]),'matched seed')
            for pair,q in group['comparisons'][kind].items():
                if pair.endswith('_switch'):
                    method=pair[:-7]
                    gap=methods[method][method]['ce']-methods[method]['static']['ce']
                else:
                    a,b=pair.split('_minus_')
                    gap=methods[a]['static']['ce']-(rows if b=='hierarchy' else methods)[b]['static']['ce']
                close(q['ce'],gap,'contrast')
                check(q['win']+q['loss']+q['tie']==people and
                      q['delete_one'][0]<=q['delete_one'][1],'sensitivity')


if __name__=='__main__':
    native()
    clarify()
    sequence()
    print(evidence.count,'study checks passed')
