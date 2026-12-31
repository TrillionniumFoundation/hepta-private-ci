"""Synthetic exact tests of price scope and conservative mixture arithmetic."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from collections import Counter
from decimal import Underflow
import argparse, hashlib, json, time
from root_scope_core import (ConservativeMixture,MEAN_BET_FRACTIONS,TAIL_BET_FRACTIONS,public_price_scope,
                             source_support_check,root_difference)

GENERATOR_SHA='55002d8c8bac1482503c46ecff74e231872c7fd889081d7adf0696a49691de36'


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--generator',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
    start=time.process_time();raw=Path(a.generator).read_bytes();assert hashlib.sha256(raw).hexdigest()==GENERATOR_SHA
    source=source_support_check(json.loads(raw));checks=Counter();crossings=[]
    for price in (.01,.03,.12,.18):
        expected=price<.03 or price>.12
        for tag in ('iid','ood','arbitrary'):
            assert public_price_scope({'read_price':[price]*6,'id':'changed/'+tag,'cohort':tag})==expected
            checks['public_scope_ignores_id_and_cohort']+=1
    for value in (None,{}, {'read_price':[]},{'read_price':[float('nan')]*6},{'read_price':[float('inf')]*6}):
        assert public_price_scope(value) is False;checks['invalid_scope_keeps_parent']+=1
    for action,side,p,scope in product(range(6),(4,5),(F(),F(1,4),F(1,2),F(3,4),F(1)),(False,True)):
        gain,tail=root_difference(action,side,p if action in (4,5) else None,scope)
        if action not in (4,5):assert gain==tail==0
        else:
            assert tail==(1-p if action==5 else p)
            old=(2*p-1)*(1 if action==5 else -1)
            new=(2*p-1)*(1 if side==5 else -1) if scope else old
            assert gain==new-old
        checks['root_delta_and_tail_identity']+=1
    for action,bad_scope in product(range(6),(0,1,None,'false',[],{})):
        try:root_difference(action,4,F(1,2) if action in (4,5) else None,bad_scope)
        except ValueError:checks['non_bool_scope_rejected']+=1
        else:raise AssertionError('truthy scope accepted')
    # Enumerate every length-eight binary path under the least-favourable
    # two-point null; no Hepta worlds, parameters or Actor calls are involved.
    for lo,hi,target,bets in ((F(-2),F(2),F(),MEAN_BET_FRACTIONS),
                            (F(-2),F(2),F(1,10000),MEAN_BET_FRACTIONS),
                            (F(),F(1),F(1,10),TAIL_BET_FRACTIONS)):
        p=(target-lo)/(hi-lo);event_probability=F();expected_terminal_wealth=F()
        for path in product((lo,hi),repeat=8):
            model=ConservativeMixture(lo,hi,target,alpha=F(1,20),precision=40,bet_fractions=bets)
            exact=[F(1)]*len(bets);probability=F(1);crossed=False
            for x in path:
                probability*=p if x==hi else 1-p
                for j,c in enumerate(bets):exact[j]*=1-c+c*(x-lo)/(target-lo)
                lower=model.update(x);truth=sum(exact,F())/len(exact)
                assert F(lower)<=truth
                assert all(F(a)<=b for a,b in zip(model.values,exact))
                crossed |= model.passed();checks['directed_decimal_below_exact_products']+=1
            expected_terminal_wealth+=probability*sum(exact,F())/len(exact)
            if crossed:event_probability+=probability
        assert expected_terminal_wealth==1
        assert event_probability<=F(1,20)
        crossings.append({'range':[str(lo),str(hi)],'target':str(target),
                          'exact_null_expected_terminal_wealth':'1',
                          'exact_crossing_probability':str(event_probability),'alpha':'1/20'})
        checks['finite_tree_Ville_and_null_expectation']+=1
    # A later Decimal failure must not leave earlier components committed.
    class FailingContext:
        def __init__(self,ctx):self.ctx=ctx;self.multiplies=0
        def __getattr__(self,name):return getattr(self.ctx,name)
        def multiply(self,a,b):
            self.multiplies+=1
            if self.multiplies==2:raise ArithmeticError('injected second product failure')
            return self.ctx.multiply(a,b)
    model=ConservativeMixture(-2,2,F(1,10000));model.update(F(1,3))
    before=(tuple(model.values),model.count);original_context=model.context
    model.context=FailingContext(original_context)
    try:model.update(F(1,5))
    except ArithmeticError:pass
    else:raise AssertionError('failure injection did not execute')
    assert (tuple(model.values),model.count)==before
    checks['failed_update_has_atomic_state']+=1
    model.context=original_context
    # Exercise the production underflow trap using an intentionally tiny
    # qualification-only exponent range. No real observations are involved.
    tiny=ConservativeMixture(-2,2,F(1,10000),precision=40)
    tiny.context.Emin=-2
    for attempt in range(100):
        before=(tuple(tiny.values),tiny.count)
        try:tiny.update(F(-2))
        except Underflow:
            assert (tuple(tiny.values),tiny.count)==before
            checks['actual_decimal_underflow_keeps_atomic_state']+=1
            break
    else:raise AssertionError('underflow injection did not execute')
    for bad in ((),[F(1,2)],(F(),),(F(1),),(F(1,2),F(1,2)),(.5,)):
        try:ConservativeMixture(-2,2,F(1,10000),bet_fractions=bad)
        except ValueError:checks['invalid_fixed_menu_rejected']+=1
        else:raise AssertionError('bad bet menu accepted')
    for lo,hi,target in ((-2,2,F(1,10000)),(0,1,F(1,10))):
        model=ConservativeMixture(lo,hi,target)
        for bad in (.2,float('nan')):
            try:model.update(bad)
            except ValueError:checks['rounded_float_observation_rejected']+=1
            else:raise AssertionError('float accepted as exact')
    result={'schema':'hepta.root-scope.synthetic-qualification.v3','completed':True,
       'source_price_support':source,'checks':dict(checks),'total_checks':sum(checks.values()),
       'finite_null_path_results':crossings,'precision40_used_to_stress_rounding':True,
       'planned_production_precision':80,'planned_family_coordinates':10,
       'mean_bet_menu':[str(c) for c in MEAN_BET_FRACTIONS],
       'tail_bet_menu':[str(c) for c in TAIL_BET_FRACTIONS],
       'planned_family_alpha':'1/1000','planned_coordinate_alpha':'1/10000',
       'new_worlds':0,'new_Actor_calls':0,'new_PMFs':0,'new_parameters_or_training':0,
       'population_qualification':False,'CPU_seconds':time.process_time()-start,
       'sources':{n:{'bytes':len((Path(__file__).parent/n).read_bytes()),
                  'sha256':hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest()}
                 for n in ('root_scope_core.py',Path(__file__).name)},
       'generator':{'bytes':len(raw),'sha256':GENERATOR_SHA}}
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'completed':True,'checks':sum(checks.values()),'CPU_seconds':result['CPU_seconds']},sort_keys=True))

if __name__=='__main__':main()
