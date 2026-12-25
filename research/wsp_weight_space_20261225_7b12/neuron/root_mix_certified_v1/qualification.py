"""Exhaust the small integer fixtures before any actual-PMF calculation."""
from fractions import Fraction as F
import certified_core as cc
import quantized_evidence as qe


def qualify():
    zero=({F(0):F(1)},F(1));pz=({F(0):F(1)},F(7))
    pb=({F(-1):F(1,2),F(1):F(1,2)},F(7))
    brave=({F(-2):F(1,10),F(3):F(9,10)},F(7))
    other=({F(-3):F(1,5),F(4):F(4,5)},F(7))
    rare=({F(-1):F(1,100),F(100):F(99,100)},F(7))
    a=(pb,zero,brave);b=(pz,zero,rare)
    cases=[(a,a),(b,b),(a,(pb,zero,other)),((pz,zero,zero),(pz,zero,zero))]
    rows=[];enclosures=0
    for case,family in enumerate(cases):
        models=[qe.model(*law,scale=32)[0] for law in family]
        segments=cc.feasible_sets(models,16)
        covered=set()
        for segment in segments:
            if segment['bounds'] is not None:
                low,high=segment['bounds'];covered.update(range(low,high+1))
        observed=set()
        for k in range(17):
            passed=True
            for m,(parent,left,right) in zip(models,family):
                value=qe.tail_fill(*qe.exact_mixture(left,right,F(k,16)))
                interval=cc.box(m,k,16)
                for name in ('mean','CVaR','calls'):
                    assert F(interval[name][0],32)<=value[name]<=F(interval[name][1],32)
                    enclosures+=1
                baseline=qe.tail_fill(*parent)
                hard=cc.hard_pass(m,k,16)
                if hard:
                    assert value['mean']>=baseline['mean'] and value['CVaR']<=baseline['CVaR'] and value['calls']<=baseline['calls']
                passed &= hard
            if passed:observed.add(k)
        assert observed==covered
        if case==1:assert 0 in covered and 16 in covered and 8 not in covered
        rows.append({'case':case,'all_grid_points':17,'certifiable_points':len(covered),
                     'threshold_pairs':len(segments)})
    # These are structural edge cases, not additional actual candidate menus.
    assert cc.integer_intersection([(0,-1)],16) is None
    assert cc.integer_intersection([(0,0)],16)==[0,16]
    assert cc.integer_intersection([(-3,-10),(2,12)],16)==[4,6]
    assert cc.integer_intersection([(2,-1)],16) is None
    return {'passed':True,'fixtures':rows,'grid_points_exhausted':68,
            'law_evaluations':136,'scalar_enclosures':enclosures,
            'integer_boundary_cases':4,'new_real_PMF_models_or_optimizations':0}
