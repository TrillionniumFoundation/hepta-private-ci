"""Pin the existing E6 pooled VaR and public fee bound; no new model or policy."""
import os
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import math
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
import io_tools as c


def main():
    started = time.process_time()
    data = PARENT/'development_inputs_v1'
    dataset_pin = dict(bytes=485319, sha256='04fbbf7c6ba67347cbb26172c8b682877c4c49993a5f7e74ee5f4fdea1e4fc43')
    dataset = c.load(data/'DATASET.json', dataset_pin)
    old = PARENT/'matched_development_evaluation_v1'
    evaluations = c.load(old/'ALL_EVALUATIONS.json')
    assert len(evaluations) == len(dataset['cases']) == 177
    pooled = defaultdict(F)
    mean = calls = F(0)
    upper_q = 0.0
    for case, entry in zip(dataset['cases'], evaluations):
        previous = c.load(old/entry['file'], entry)
        assert previous['name'] == case['name']
        e6 = previous['laws']['learned']['e6']
        atoms = [(F(x['payoff']), F(x['mass'])) for x in e6['pmf']]
        assert sum((m for _, m in atoms), F(0)) == 1
        assert all(-3 <= r <= 1 and 0 <= m <= 1 for r, m in atoms)
        assert sum((r*m for r, m in atoms), F(0)) == F(e6['value'])
        for reward, mass in atoms:
            pooled[-reward] += mass/177
        mean += F(e6['value'])/177
        calls += F(e6['calls'])/177
        public = case['public']
        assert public['deadline'] == 6 and public['initial_budget'] == 3
        q = 0.0
        for tick in range(6):
            charge = max(float(public['read_price'][tick]), float(public['repair_price']))
            latency = float(public['latency_price'])*float(public['duration'][tick])
            assert all(math.isfinite(x) and x >= 0 for x in (charge, latency, q))
            q += charge
            q += latency
            assert math.isfinite(q)
        upper_q = max(upper_q, q)
    assert sum(pooled.values(), F(0)) == 1
    cumulative = F(0)
    for eta, mass in sorted(pooled.items()):
        cumulative += mass
        if cumulative >= F(19, 20):
            break
    assert -1 <= eta <= 3
    hinge = sum((mass*max(loss-eta, 0) for loss, mass in pooled.items()), F(0))
    cvar = eta+20*hinge
    remain, tail = F(1, 20), F(0)
    for loss, mass in sorted(pooled.items(), reverse=True):
        take = min(remain, mass)
        tail += take*loss
        remain -= take
        if not remain:
            break
    assert 20*tail == cvar
    fee_upper = (1+F(1, 2**53))*F(upper_q)+6*F(1, 2**1075)
    assert fee_upper < 2
    model_pin = dict(bytes=172222, sha256='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d')
    model = c.load(PARENT/'inputs/e6.json.gz', model_pin)
    charge_column = [row[3] for row in model['network']['w1']]
    assert len(charge_column) == 48
    result = dict(schema='hepta-risk159-development-anchor-v1', completed=True,
        source=c.pin(Path(__file__).read_bytes()), dataset=dataset_pin,
        prior_evaluation_manifest=c.pin(c.read(old/'ALL_EVALUATIONS.json')),
        prior_evaluation_files=evaluations, parent=model_pin,
        eta=str(eta), alpha='19/20', gamma='1/4', lambda_hinge='5', cost_per_decision='1/100',
        pooled_PMF_identity=c.pin(c.encoded([[str(x), str(p)] for x,p in sorted(pooled.items())])),
        parent_mean=str(mean), parent_calls=str(calls), parent_pooled_CVaR95=str(cvar),
        parent_fixed_eta_J=str(mean-5*hinge-calls/100-eta/4),
        parent_true_J=str(mean-cvar/4-calls/100),
        fee_bound=dict(owner_upper_word=upper_q, exact_canonical_upper=str(fee_upper),
            maximum_continuations=6, maximum_decisions=7, bound_below_2=True,
            formula='F <= (1+2^-53)*Q_upper + 6*2^-1075',
            assumptions='binary64 RNE, gradual underflow, no overflow, original sequential successor and raw fee difference'),
        W1_charge_column_all_zero=all(x == 0.0 for x in charge_column),
        consumed_law='learned_only', new_worlds=0, new_Actor_calls=0, new_policy_DPs=0,
        weight_updates=0, pooled_aggregate_evaluations=1, actual_old_PMF_files_read=177,
        CPU_seconds=time.process_time()-started)
    assert result['parent_fixed_eta_J'] == result['parent_true_J']
    c.save(HERE, 'ANCHOR.json', result)
    print(c.encoded({k:result[k] for k in ('completed','eta','CPU_seconds','W1_charge_column_all_zero')}).decode())


if __name__ == '__main__':
    main()
