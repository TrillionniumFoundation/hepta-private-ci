"""Regression over aggregate outputs and finite synthetic edge cases."""
from summary import *
from test_solver import test_words,test_erosion
from fractions import Fraction as F
import math


def check():
    test_words()
    samples=test_erosion()
    n=r=c=0
    for k in ('E6','Q46','B17','sum'):
        stages=[load(s,k)for s in ('count','mix','choices','radii','verified')]
        counts,score,policy,robust,proof=stages
        assert proof['native']['restored']and proof['native']['worlds']==128*proof['native']['reloads']
        assert counts['native_threshold_sides']==2*proof['boundaries']['analytic']
        assert counts['global_segments']==proof['reverse']['all_segments']
        assert counts['global_segments']==score['mix_change']+score['same_joint_different_actions']+1
        assert counts['new']>0 and counts['raw_misses']>0 and counts['disjoint_visits']>0
        assert counts.get('multi_fees',0)==counts.get('path_merges',0)==0
        assert counts['local_changes']+128==proof['boundaries']['local_intervals']
        assert counts['simultaneous']==proof['reverse']['same_key_world_changes']
        assert score['mix_change']==score['J_change']
        n+=counts['global_segments']
        r+=counts['tested_pivots']
        c+=proof['native']['reloads']
        best=policy['best']
        free=best['free']
        guarded=best['anchored_components']
        assert best['entire']['index']==free['index']==best['first']['index']==best['local']['index']
        assert best['entire']['tied']==1 and free['flags']['J_worse']>0 and free['last']<=0
        assert best['plan_pmf']is None
        assert 0<guarded['J']<free['J']
        assert guarded['flags']['worse_any']==0 and guarded['flags']['lost_anchors']==0
        assert guarded['J']==best['per_J']['J']==best['components']['J']
        assert best['commits']['J']==0
        assert best['old_support']['J']==(guarded['J']if k=='B17'else 0)
        assert all(column['gain']<=free['J']for column in policy['grids'].values())
        for label in ('free','components','anchored_per_J'):
            threshold=robust[label]['optimal']
            assert F(threshold['exact'])>0 and float(F(threshold['exact']))==threshold['supremum']
            assert not threshold['included']
            for row in policy['robust'][label]:
                radius=F(0)if row['b']is None else F(1,2**row['b'])
                assert (row['feasible']and row['worst']==best[label]['J'])==(radius<F(threshold['exact']))
    assert (n,r,c)==(7253,34349,30)
    common=json.loads((BASE/'shared.json').read_bytes())
    a,b=common['cells']
    assert common['reloads']==32 and not common['all_positive']
    assert math.nextafter(a['hi'],math.inf)==b['lo']
    assert not any(a['gains'].values()) and b['on_grid']==2.**-26
    for k,v in b['gains'].items():
        assert v==(load('choices',k)['best']['components']['J']if k in ('Q46','sum')else 0.)
    edges=json.loads((BASE/'edges.json').read_bytes())
    assert all(len(row)==2 for row in edges.values())and len(edges)==4
    print('verified',n,'global segments',r,'thresholds',samples,'synthetic box cases')


if __name__=='__main__':check()
