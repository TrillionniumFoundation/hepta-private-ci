"""Block support identity at one global eta; no block CVaR or J gate."""
from fractions import Fraction as F
import baseline_certificate as cert


def support(distribution,eta):
    return sum((p*cert.utility(r,eta) for r,p in distribution['payoff'].items()),F(0))-cert.COST*distribution['calls']-cert.RISK*eta


def check(worlds,actions,baselines,eta):
    assert worlds and len(worlds)==len(actions)==len(baselines)
    assert all(b['eta']==eta for b in baselines)
    gains=[];unsafe_all=[];unsafe_reachable=[];rows=[]
    for wi,(world,chosen,baseline) in enumerate(zip(worlds,actions,baselines)):
        before=cert.distribution(world,world['baseline']);after=cert.distribution(world,chosen)
        assert support(before,eta)+cert.RISK*eta==baseline['values'][0]
        gain=F(0)
        for n,(action,mass) in enumerate(zip(chosen,after['occupancy'])):
            advantage=baseline['advantage'][n][action]
            assert advantage is not None
            gain+=mass*advantage
            if advantage<0:
                unsafe_all.append((wi,n,action,str(advantage)))
                if mass:unsafe_reachable.append((wi,n,action,str(advantage),str(mass)))
        assert gain==support(after,eta)-support(before,eta)
        gains.append(gain)
        rows.append({'support_gain':gain,'before_support':support(before,eta),'after_support':support(after,eta)})
    return {'eta':eta,'support_gain':sum(gains,F(0))/len(gains),'per_world':rows,
        'unsafe_all':unsafe_all,'unsafe_reachable':unsafe_reachable,
        'safe_all_states':not unsafe_all,'safe_reachable_states':not unsafe_reachable,
        'PMF_recomputations':2*len(worlds),
        'scope':'fixed externally supplied global eta; pooled J/eta gap only at final aggregation'}
