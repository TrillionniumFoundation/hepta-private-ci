"""Decide which historical searches are mathematically unable to meet their objective.

This program never starts a training job. Each exclusion applies to the named replay,
objective, support, error budget and calculation graph. All input files are pinned.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'price'))
sys.path.insert(0, str(ROOT / 'family'))
from price import refined_bound
from calibrated import load as load_panels
import numpy as np
from ceiling import evaluate


def classify(graph, first, final, target, evidence):
    if first < 0 or final < 0:
        raise ValueError('negative radius')
    if graph=='Y_raw_price' and target=='beat_day_swap_log2':
        if first<=evidence['first_cap'] and final<=evidence['final_cap']:
            if min(evidence['known_margin'],evidence['completed_margin'])>0:
                return 'skip_proven_infeasible_on_archive'
    if graph=='Y_complete_hours_cached_H_fixed_V' and target=='positive_gain_after_any_two_days_removed':
        if first==0 and final<=Fraction(evidence['parent_f32_row_cap']):
            if evidence['zero_upper_scenarios']==12:
                return 'skip_proven_infeasible_on_archive'
    if graph=='Y_complete_hours_two_layers_fixed_V' and target=='positive_gain_after_any_two_days_removed':
        if any(first<=r1 and final<=r3 for r1,r3 in evidence['two_layer_rectangles']):
            return 'skip_proven_infeasible_on_archive'
    if graph=='A_raw_probability_hull' and target=='beat_early_prior_nll':
        if first==final==0 and evidence['raw_oracle_nll_gap']>0:
            return 'skip_proven_infeasible_on_archive'
    # The next two graphs freeze the CURRENT first layer. Only the last row may change.
    if first==0 and final<=evidence['final_cap']:
        if graph=='Y_fixed_v8_last_row' and target=='beat_early_prior_nll_226':
            if evidence['v8_known_gap']>0:
                return 'skip_proven_infeasible_on_archive'
        if graph=='Y_early177_reselect_two_calibrators' and target=='any_extra_nll_gain_by_last_row':
            if evidence['min_zero_slope']>0:
                return 'skip_proven_infeasible_on_archive'
    return 'not_excluded_requires_separate_test'


def compute(r14,r15,runtime):
    a,priors,panels=load_panels(r14)
    hist=priors['early177']
    test=panels['test']
    gap=test.extreme('nll',1)['bound']+np.log(hist[test.y]).mean()
    slopes=[min(x.mix_slope(hist),x.anchor_range(hist)[0]) for x in [panels['fit'],panels['val']]]
    bounds=[refined_bound(a,d) for d in a.days[3:]]
    route=evaluate(r15/'evidence',json.loads((ROOT/'family/geometry.json').read_text()))
    witness=json.loads(subprocess.check_output([sys.executable,'-B',str(runtime/'bound.py'),str(r14)]))
    if (witness!=json.loads((runtime/'bound.json').read_text()) or
        witness['source_sha256']!=json.loads((ROOT/'family/geometry.json').read_text())['source']):
        raise ValueError('inconsistent checkpoint or control evidence')
    outer=json.loads(subprocess.check_output([sys.executable,'-B',str(ROOT/'price/reachable.py'),str(r14),str(runtime)]))
    if outer!=json.loads((ROOT/'price/reachable.json').read_text()) or outer['source']!=witness['source_sha256']:
        raise ValueError('two-layer replay changed')
    rectangles=[[v['first_scale']*a.r1,v['last_scale']*a.r3] for v in outer['bounds']
                if v['zero_upper']==len(v['scenarios'])==24]
    evidence=dict(two_layer_rectangles=rectangles,v8_known_gap=float(gap),min_zero_slope=float(min(slopes)),
        known_margin=sum(x['lower'] for x in bounds)/len(bounds),
        completed_margin=sum(x['worst_completed'] for x in bounds)/len(bounds),
        first_cap=a.r1,final_cap=a.r3,parent_f32_row_cap=witness['radius'],
        zero_upper_scenarios=sum(s['robust_upper_cash_ndu']==[0,0] for s in witness['scenarios']),
        raw_oracle_nll_gap=route['raw']['oracle_minus_prior_all_rows_worst'])
    queries=[
        ('Y_raw_price',a.r1,a.r3,'beat_day_swap_log2'),
        ('Y_complete_hours_cached_H_fixed_V',0,Fraction(213,100000),'positive_gain_after_any_two_days_removed'),
        ('A_raw_probability_hull',0,0,'beat_early_prior_nll'),
        ('Y_fixed_v8_last_row',0,a.r3,'beat_early_prior_nll_226'),
        ('Y_early177_reselect_two_calibrators',0,a.r3,'any_extra_nll_gain_by_last_row'),
        ('Y_complete_hours_two_layers_fixed_V',4*a.r1,a.r3,'positive_gain_after_any_two_days_removed'),
        ('Y_complete_hours_two_layers_fixed_V',a.r1,2*a.r3,'positive_gain_after_any_two_days_removed'),
        ('Y_complete_hours_two_layers_fixed_V',4*a.r1,2*a.r3,'positive_gain_after_any_two_days_removed'),
        ('Y_fixed_v8_last_row',0,a.r3,'beat_early_prior_nll_232'),
        ('Y_raw_price',a.r1,2*a.r3,'beat_day_swap_log2'),
        ('Y_recalibrated_price',a.r1,a.r3,'beat_day_swap_log2'),
        ('Y_complete_hours_two_layers_fixed_V',a.r1,4*a.r3,'positive_gain_after_any_two_days_removed'),
        ('A_adaptive_state_encoder',0,0,'beat_early_prior_nll')]
    cases=[dict(graph=g,target=t,first=str(f),final=str(r),decision=classify(g,f,r,t,evidence))
           for g,f,r,t in queries]
    return dict(scope='pinned retrospective replay only',evidence=evidence,cases=cases,
                training_jobs_launched=0,live_permission=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser()
    for arg in ['R14','R15','wsp19']:
        p.add_argument(arg,type=Path)
    args=p.parse_args()
    print(json.dumps(compute(args.R14,args.R15,args.wsp19),indent=2,allow_nan=False))
