"""Independent arithmetic audit of saved moments; no sampling or model calls.

Decimal proposes square roots, accepted only by exact rational inequalities.
This checks moment-to-bound arithmetic, not a replay of world accumulation.
"""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal, localcontext, ROUND_CEILING
import hashlib
import json
import time

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'actual_execution_v1'
DESIGN = HERE.parent / 'reference/statistics_assets/design_source'
PINS = {
 'RESULT.json': (1034299, 'f8ae3a336f844dba0eafc28a37d5df2cb735d9ec4daf6ab9e54c6c24b9fbbd6a'),
 'MOMENTS.private.json': (166689, 'e6b76820d3a1b1f5ab97bf7a4f2974b2a4d06f02cc821df96a3f86c90df62b3a'),
 'PAIRED_STATISTICS.json': (5531, '66b1da2e7f9a3f6934d18edc5cc1412f8c22dcdc34619401bdd107c189500f66'),
 'EMPIRICAL_POOLED_ENCLOSURES.json': (20377, 'bffd30c348d213610867e7fdd2019ba5f5bf4b2c2ae85d3cbf6855bd260c8420'),
}
DPINS = {
 'SOURCE_GRIDS.public.json': (61524, '58be43f94a2d06d8b99e9672bc39e4a46d513c58c74dd2f0381a68f244c27e25'),
 'SUPPORT_RESULT.public.json': (2996, '610c8c0d5359310df587c8ee092dff82b692003f3dca38bfc349ae6fafe4ac97'),
}


def pin(b):
    return len(b), hashlib.sha256(b).hexdigest()


def read(path, expected):
    b = path.read_bytes()
    assert pin(b) == expected
    return json.loads(b)


def sqrt_upper(q):
    assert q >= 0
    with localcontext() as ctx:
        ctx.prec = 110
        d = (Decimal(q.numerator)/Decimal(q.denominator)).sqrt()
        k = int((d*Decimal(1 << 80)).to_integral_value(rounding=ROUND_CEILING))
    r = F(k, 1 << 80)
    assert r*r >= q and (k == 0 or (r-F(1, 1 << 80))**2 < q)
    return r


def main():
    cpu = time.process_time()
    d = {n: read(DATA/n, p) for n, p in PINS.items()}
    g = {n: read(DESIGN/n, p) for n, p in DPINS.items()}
    original, report = d['RESULT.json'], d['PAIRED_STATISTICS.json']
    assert original['completed'] and original['failure'] is None and original['after_errors'] == []
    assert original['source_and_inputs_before'] == original['source_and_inputs_after']
    assert original['original_checkpoint_unchanged'] is True
    assert report['interval_coordinates'] == 3030 and report['pairs'] == 1024
    U = {c: F(v['loss_upper']) for c,v in g['SUPPORT_RESULT.public.json']['domains'].items()}
    U['pooled'] = max(U.values())
    summaries = {(r['cohort'], r['law']): r for r in report['summaries']}
    count, checked = 0, []
    for cohort in ('iid', 'ood', 'pooled'):
        m = d['MOMENTS.private.json'][cohort]
        n, scale = m['count'], m['scale']
        assert n == 1024 and scale == 1 << 32
        grid = list(map(F, g['SOURCE_GRIDS.public.json'][cohort]['thresholds']))
        block = len(grid)+2
        assert all(len(m[k]) == 2*block for k in ('lower_sum','upper_sum','square_low','square_high'))
        widths = [20*(max(U[cohort]-1,0)+max(U[cohort]-t,0)) for t in grid]
        widths += [2*(U[cohort]+1), F(12)]
        for group, law in enumerate(('learned', 'independent')):
            bounds = []
            for j, width in enumerate(widths):
                i = group*block+j
                low, high = m['lower_sum'][i], m['upper_sum'][i]
                assert low <= high
                square = m['square_high'][i]*(1 << 64)+m['square_low'][i]
                floor_square = 0 if low <= 0 <= high else min(low*low, high*high)
                v = F(n*square-floor_square, n*(n-1)*scale*scale)
                bound = F(low,n*scale)-sqrt_upper(24*v/n)-28*width/(n-1)
                bounds.append(bound); count += 1
            i = min(range(len(grid)), key=bounds.__getitem__)
            risk, mean, calls = bounds[i]-F(1,1 << 38), bounds[-2], bounds[-1]
            values = {'mean':mean,'risk':risk,'calls':calls,'J':mean+risk/4+calls/100}
            row = summaries[cohort,law]
            assert values == {k:F(v) for k,v in row['lower_bounds'].items()}
            assert grid[i] == F(row['risk_bottleneck_grid_eta'])
            assert row['finite_sample_inequalities_pass'] == (mean>=0 and risk>=0 and calls>=0 and values['J']>0)
            checked.append({'cohort':cohort,'law':law,'improvement_lower_bounds':{k:float(v) for k,v in values.items()},
                            'all_components_pass':row['finite_sample_inequalities_pass']})
    assert count == 3030
    empirical = d['EMPIRICAL_POOLED_ENCLOSURES.json']
    rows = {(r['cohort'],r['law'],r['label']):r for r in empirical['rows']}
    display = []
    for diff in empirical['differences']:
        c,law = diff['cohort'],diff['law']
        parent,child = rows[c,law,'e6'],rows[c,law,'candidate']
        for k in ('mean','risk','calls','J'):
            p,a = list(map(F,parent[k])),list(map(F,child[k]))
            want = [a[0]-p[1],a[1]-p[0]] if k in ('mean','J') else [p[0]-a[1],p[1]-a[0]]
            assert list(map(F,diff['intervals'][k])) == want
        display.append({'cohort':c,'law':law,'candidate_minus_parent':{
            k:float((F(v[0])+F(v[1]))/2)*(1 if k in ('mean','J') else -1)
            for k,v in diff['intervals'].items()},'empirical_Pareto_and_J':diff['empirical_relative_Pareto_and_strict_J_proved']})
    for row in empirical['rows']:
        a = {k:list(map(F,row[k])) for k in ('mean','risk','calls','J')}
        assert a['J'] == [a['mean'][0]-a['risk'][1]/4-a['calls'][1]/100,
                          a['mean'][1]-a['risk'][0]/4-a['calls'][0]/100]
    for folder,pins in ((DATA,PINS),(DESIGN,DPINS)):
        for name,expected in pins.items(): assert pin((folder/name).read_bytes()) == expected
    result = {
      'schema':'hepta.e6.fresh-holdout.independent-moment-audit.v1','passed':True,
      'original_result':{'bytes':PINS['RESULT.json'][0],'sha256':PINS['RESULT.json'][1]},
      'original_job_id':'1a2b19bac6a-d253-2e11a','exact_bound_coordinates':3030,
      'exact_summary_bounds':24,'exact_risk_bottlenecks':6,
      'empirical_difference_checks':24,'empirical_J_identity_checks':12,
      'method':'Decimal-proposed roots proved by exact unique-grid inequalities; no original numerical module imports.',
      'scope':'Saved moment-to-bound arithmetic and empirical report consistency; no independent replay of world PMFs or accumulation, no proof of entropy randomness.',
      'new_models_worlds_PMFs_gradient_or_entropy':0,'all_inputs_unchanged':True,
      'original_scientific_execution':{'CPU_seconds':original['CPU_seconds'],'wall_seconds':original['wall_seconds'],'counters':original['counters']},
      'confirmation_status':original['confirmation_status'],'display_differences':display,
      'simultaneous_improvement_bounds':checked,'candidate_identity':original['scientific_result']['candidate'],
      'pairs':1024,'worlds':2048,'PMFs':8192,'confidence_failure_alpha':'1/20',
      'candidate_changed_after_TEST':False,'production_adoption':False,
      'postprocessing_CPU_seconds':time.process_time()-cpu}
    out = HERE/'PUBLIC_RESULT.json'
    with out.open('x') as f: json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'passed':True,'coordinates':count,'output':out.name,'identity':pin(out.read_bytes())}))


if __name__ == '__main__':
    main()
