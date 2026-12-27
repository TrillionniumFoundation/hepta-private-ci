"""Exact synthetic inclusion and negative controls for mixed-PMF enclosures."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
import pooled_enclosure as enclosure


def exact(distributions,eta):
    count=len(distributions);pmf={};calls=F(0)
    for row in distributions:
        calls+=row['calls']/count
        for reward,p in row['payoff'].items():pmf[reward]=pmf.get(reward,F(0))+p/count
    mean=sum((r*p for r,p in pmf.items()),F(0));left=F(1,20);loss=F(0)
    for reward,p in sorted(pmf.items()):
        take=min(left,p);loss-=take*reward;left-=take
        if not left:break
    assert not left
    risk=20*loss;j=mean-risk/4-calls/100
    h=eta+20*sum((p*max(-r-eta,F(0)) for r,p in pmf.items()),F(0))
    return {'mean':mean,'cvar':risk,'calls':calls,'J':j,'J_eta_gap':(h-risk)/4}


def main():
    start=time.process_time();cases=[
        [{'payoff':{F(-3):F(1,3),F(1):F(2,3)},'calls':F(7,3)}],
        [{'payoff':{F(-1):F(1,20),F(1):F(19,20)},'calls':F(1)}],
        [{'payoff':{F(-1):F(1,21),F(0):F(1,42),F(1):F(13,14)},'calls':F(3,2)}],
        [{'payoff':{F(-2):F(1,10),F(1):F(9,10)},'calls':F(2)},
         {'payoff':{F(-1,2):F(1,7),F(1):F(6,7)},'calls':F(5,3)}],
        [{'payoff':{F(1):F(1)},'calls':F(1)}],
        [{'payoff':{F(-3):F(1)},'calls':F(7)}]]
    results=[]
    for bits in (8,128):
        for case,rows in enumerate(cases):
            bounded=enclosure.aggregate(rows,bits);truth=exact(rows,bounded['eta'])
            for key in ('mean','cvar','calls','J'):
                assert bounded[key]['lo']<=truth[key]<=bounded[key]['hi']
            assert F(0)<=truth['J_eta_gap']<=bounded['baseline_J_eta_gap_upper']
            results.append({'case':case,'bits':bits,'exact':truth,'enclosure':bounded})
    # Using lower probabilities with negative payoffs reverses the required
    # inequality. This fixture has a strict, independently visible failure.
    p=F(1,3);lower,_=enclosure.dyadic(p,8)
    assert -3*lower>-3*p
    # Worst 5% can split a probability atom; conditioning on the whole atom
    # would give the wrong value in the three-atom example.
    atom_case=cases[2];bounded=enclosure.aggregate(atom_case,128)
    assert exact(atom_case,bounded['eta'])['cvar']==F(20,21)
    # Summing outward masses is not a normalized probability distribution.
    mass=sum(enclosure.dyadic(p,8)[1] for p in cases[0][0]['payoff'].values())
    assert mass>1
    result={'schema':'hepta-pooled-enclosure-synthetic-qualification-v1','status':'PASS','cases':results,
        'negative_reward_endpoint_control':True,'CVaR_atom_split_control':True,
        'outward_mass_not_renormalized_control':True,'real_worlds':0,'Actor_calls':0,
        'fits':0,'holdout_reads':0,'CPU_seconds':time.process_time()-start,
        'source_sha256':hashlib.sha256(Path(enclosure.__file__).read_bytes()).hexdigest(),
        'qualification_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    path=Path(__file__).resolve().parent/'POOLED_ENCLOSURE_FUNCTIONAL_QUALIFICATION_v2.json'
    with path.open('x') as stream:json.dump(result,stream,indent=2,default=str);stream.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},default=str))


if __name__=='__main__':main()
