"""Arithmetic cross-check of costs, probe assignment, integer columns and the shift example."""
from decimal import Decimal,localcontext
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
PINS={
    'evidence.json':'80c3b0d9611e873c4a67480bd275af53d532e52dac1f7e009bb4224d15ec7070',
    'cold.json':'45678a76e7b6ce9081d245913639c4e2f25235769eaa04cf285370203ee69bbd',
}
PRICES={'A':1,'B':2,'C':3,'D':6}
Q=1<<24


def load(name):
    data=(HERE/name).read_bytes()
    assert sha256(data).hexdigest()==PINS[name]
    return json.loads(data)


def totals(r):
    n,price,ticks,calls,wins,seen = r['tasks'],0,0,0,0,0
    moment=Decimal(0)
    for k,p in PRICES.items():
        v=r['steps'][k]
        s,f=v['success'],v['failed']
        assert v['entered']==s+f<=n-wins
        assert k!='A' or v['entered']==n
        if k!='A':
            assert s+f<=prior_fail
            moment+=(prior_fail-s-f)*(Decimal(price)/16).exp()
        ticks+=p*(s+f)
        price+=p
        calls+=s+f
        wins+=s
        prior_fail=f
        moment+=s*(Decimal(price)/16-1).exp()
    moment+=prior_fail*(Decimal(price)/16).exp()
    assert (ticks,calls,wins)==(r['ticks'],r['calls'],r['completed'])
    assert abs(Decimal(str(r['certainty_equivalent']))+(moment/n).ln())<Decimal('1e-10')
    assert abs(Decimal(str(r['mean_net']))-(wins-Decimal(ticks)/16)/n)<Decimal('1e-10')
    if 'cells' in r:
        paid=sum(PRICES[k[0]]*v.get('probe',0) for k,v in r['cells'].items())
        assert paid==r['probe_ticks']<=r['probe_cap'] and paid<=ticks
        for k in 'BCD':
            rows=[v for name,v in r['cells'].items() if name[0]==k]
            assert sum(x.get('probe',0)+x.get('ordinary',0) for x in rows)==r['steps'][k]['entered']
            assert sum(x.get('probe_success',0)+x.get('ordinary_success',0) for x in rows)==r['steps'][k]['success']


def columns(mat):
    result=[]
    for key,(d,s,f,u,lo,hi) in mat.items():
        a=int(Q*(1-(-Decimal(PRICES[key[0]])/16).exp())/(1-Decimal(-1).exp()))
        assert d==s+f+u and lo==s*Q-(a+1)*d and hi==(s+u)*Q-a*d
        if lo>0:
            result.append(key)
    return sorted(result)


def check():
    primary=load('evidence.json')
    cold=load('cold.json')
    assert primary['source']['split']==cold['source']['split']
    checked=0
    for group in (primary['adaptive'],primary['held'],primary['total_including_history'],
                  cold['adapt'],cold['held'],cold['combined']):
        for row in group.values():
            totals(row)
            checked+=1
    for phase in ['adapt','held']:
        assert primary['fixed'][phase]==cold['controls'][phase]['fixed']
        for row in primary['fixed'][phase].values():
            totals(row)
            checked+=1
    for k in primary['adaptive']:
        for whole,parts in (
            (primary['total_including_history'][k],[primary['history'],primary['adaptive'][k],primary['held'][k]]),
            (cold['combined'][k],[cold['adapt'][k],cold['held'][k]])):
            for name in ('ticks','tasks','completed','calls'):
                assert whole[name]==sum(v[name] for v in parts)
    for record in (primary['held'],cold['held']):
        assert all(v['probe_ticks']==0 and v['initial']==v['end'] for v in record.values())
    normal=columns(primary['initial'])
    post=columns(primary['final_states']['update_probe']['executed'])
    transferred=columns(cold['end_matrices']['update_probe'])
    assert normal==post
    for key,v in cold['held']['update_probe']['cells'].items():
        if v.get('ordinary',0):
            assert key in transferred
    ab=cold['combined']['AB']
    actual=cold['combined']['update_probe']
    extra=actual['completed']-ab['completed']
    debit=actual['ticks']-ab['ticks']
    assert extra==24 and debit==393 and extra*16-debit==-9
    pos,neg=primary['shift_case']['unseen_payoff_ticks']
    p=Fraction(pos,pos-neg)
    regret=max((1-p)*pos,-p*neg)/16
    assert str(regret)==primary['shift_case']['minimax_randomized_regret_in_reward_units']
    return dict(aggregate_rows=checked,primary_initial_open=normal,primary_terminal_open=post,
                cold_terminal_open=transferred,additional_successes_cold_vs_AB=extra,
                additional_debit_cold_vs_AB=debit,net_difference_ticks=16*extra-debit,
                shift_minimax_probability=str(p),shift_minimax_regret=str(regret))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    with localcontext() as ctx:
        ctx.prec=65
        print(json.dumps(check(),indent=2,sort_keys=True))
