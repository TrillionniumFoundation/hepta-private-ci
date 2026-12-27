"""Exact synthetic theorem/atom/mixing checks; no Hepta data or models."""
from fractions import Fraction as F
from itertools import product
from collections import Counter
from pathlib import Path
import argparse, hashlib, json, time
import tail_preserving_math as core


def wire(x):return json.dumps(x,sort_keys=True,indent=2)+'\n'
def pmf(rows):return core.distribution(rows)
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    begin=time.process_time();wall=time.monotonic();checks=Counter()
    # All quantized PMFs on five atoms; both objective representations and
    # the atom-safe optimizer condition are checked with exact fractions.
    atoms=tuple(map(F,(-1,0,1,2,3)))
    laws=[]
    for counts in product(range(5),repeat=5):
        if sum(counts)!=4:continue
        law=pmf(zip(atoms,(F(k,4) for k in counts)))
        laws.append(law)
        for tau in (F(1,20),F(1,4),F(1,2),F(3,4)):
            target=core.cvar(law,tau)
            assert min(core.hinge(law,t,tau) for t in law)==target
            assert core.minimizers_at_atoms(law,tau)
            assert all(core.hinge(law,t,tau)==target for t in core.minimizers_at_atoms(law,tau))
            checks['atom_safe_CVaR_and_subgradient']+=1
    for parent in laws:
        for candidate in laws:
            for eta in (F(0),F(1),F(2)):
                if not core.unchanged_above(parent,candidate,eta):continue
                for tau in (F(1,20),F(1,4),F(1,2)):
                    audit=core.audit_tail_guard(parent,candidate,eta,tau)
                    for t in sorted(set(parent)|set(candidate)|{eta}):
                        if t>=eta:assert core.hinge(parent,t,tau)==core.hinge(candidate,t,tau)
                    checks['common_upper_hinge']+=1
                    if audit['risk_nonincrease_implied']:
                        assert audit['observed_nonincrease'];checks['weak_tail_nonincrease']+=1
                    if audit['risk_equality_implied']:
                        assert audit['observed_equality'];checks['strict_tail_equality']+=1
    # An atom exactly at eta permits strict improvement under the weak premise.
    parent=pmf([(1,F(1,20)),(-1,F(19,20))]);child=pmf([(-1,1)])
    audit=core.audit_tail_guard(parent,child,1)
    assert audit['weak_tail_premise'] and not audit['strong_tail_premise']
    assert core.cvar(parent)==1 and core.cvar(child)==-1
    checks['weak_atom_not_equality']+=1
    # Per-world statements cannot replace the single population condition.
    A=pmf([(2,1)]);B=pmf([(-1,1)]);changedB=pmf([(1,1)])
    p1=core.mixture([(F(1,100),A),(F(99,100),B)])
    c1=core.mixture([(F(1,100),A),(F(99,100),changedB)])
    assert core.cvar(p1)==F(-2,5) and core.cvar(c1)==F(6,5)
    checks['single_world_tail_counterexample']+=1
    A2=pmf([(2,F(1,20)),(-1,F(19,20))])
    A2c=pmf([(2,F(1,20)),(1,F(19,20))])
    p2=core.mixture([(F(1,10),A2),(F(9,10),B)])
    c2=core.mixture([(F(1,10),A2c),(F(9,10),B)])
    assert core.cvar(A2)==core.cvar(A2c)==2
    assert core.cvar(p2)==F(-7,10) and core.cvar(c2)==F(11,10)
    checks['per_world_CVaR_equality_not_mixture_equality']+=1
    assert core.cvar(B)==-1 and core.cvar(changedB)==1
    checks['small_tail_mass_is_not_sufficient']+=1
    # Deployment-rule mechanics, including strict preservation of STOP/continue.
    for action,side,fee,cap in product(range(6),(4,5),(F(),F(1,10),F(1,5)),(F(),F(1,10))):
        result=core.guarded_side(action,side,fee,cap)
        assert result==(side if action in (4,5) and fee<=cap else action)
        checks['side_only_and_fee_cap_rule']+=1
    fee_sequences=[(0.,.1,.3,.6),(0.,.07,.145,.2),(0.,.25,.5,1.),(0.,1.,1.0000000000000002,2.)]
    for seq in fee_sequences:
        actual=sum((F(float(y-x)) for x,y in zip(seq,seq[1:])),F())
        assert actual<=core.conservative_history_fee_upper(seq[-1],len(seq)-1)
        checks['history_fee_upper_sample_mechanics']+=1
    family=core.planned_family();assert family['coordinates']==20
    checks['new_family_exact_log_bound']+=1
    result={'schema':'hepta.tail-guard.exact-synthetic-qualification.v1','completed':True,
      'checks':dict(checks),'total_checks':sum(checks.values()),'finite_toy_laws':len(laws),
      'counterexamples':{'single_world_tail':{'parent_CVaR':'-2/5','candidate_CVaR':'6/5'},
        'per_world_equal_CVaR':{'parent_mixture_CVaR':'-7/10','candidate_mixture_CVaR':'11/10'}},
      'planned_family':family,'new_worlds':0,'Hepta_model_calls':0,'Hepta_PMFs':0,
      'training_or_candidate_changes':0,'population_qualification':False,
      'CPU_seconds':time.process_time()-begin,'wall_seconds':time.monotonic()-wall,
      'sources':{n:{'bytes':len((Path(__file__).parent/n).read_bytes()),'sha256':hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest()}
                 for n in ('tail_preserving_math.py',Path(__file__).name)}}
    path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:f.write(wire(result))
    print(wire(result),end='')

if __name__=='__main__':main()
