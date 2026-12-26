"""Independent saved-PMF aggregation and integer Sylvester verification; no fitting."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
import io
import hashlib
import json
import math
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def contains(saved,value):
    assert F(saved['lower']) <= value <= F(saved['upper'])
    if 'exact' in saved:
        assert F(saved['exact']) == value


def independently_aggregate(payoff,calls,eta):
    assert sum(payoff.values(),F(0)) == 1
    losses = sorted((-reward,mass) for reward,mass in payoff.items())
    mass = F(0)
    for quantile,probability in losses:
        mass += probability
        if mass >= F(19,20):
            break
    risk = quantile+20*sum((p*max(loss-quantile,F(0)) for loss,p in losses),F(0))
    mean = sum((reward*p for reward,p in payoff.items()),F(0))
    fixed = mean-5*sum((p*max(-reward-eta,F(0)) for reward,p in payoff.items()),F(0))-calls/100-eta/4
    objective = mean-risk/4-calls/100
    return dict(mean=mean,pooled_CVaR95=risk,calls=calls,J=objective,F_eta=fixed,eta_gap=objective-fixed)


def sylvester_integer(matrix,margin):
    """Fraction-free Bareiss leading minors, independently of the cloud LDL code."""
    fractions = [[F(float(x))-(margin if i == j else 0) for j,x in enumerate(row)]
                 for i,row in enumerate(matrix)]
    denominator = max(x.denominator for row in fractions for x in row)
    assert denominator & (denominator-1) == 0
    a = [[int(x*denominator) for x in row] for row in fractions]
    assert all(F(a[i][j],denominator) == fractions[i][j] for i in range(len(a)) for j in range(len(a)))
    previous = 1
    for k in range(len(a)-1):
        pivot = a[k][k]
        assert pivot > 0
        for i in range(k+1,len(a)):
            for j in range(k+1,len(a)):
                numerator = a[i][j]*pivot-a[i][k]*a[k][j]
                quotient,remainder = divmod(numerator,previous)
                assert remainder == 0
                a[i][j] = quotient
        previous = pivot
    assert a[-1][-1] > 0
    return dict(positive_leading_minors=len(a),final_determinant_bits=a[-1][-1].bit_length())


def main():
    start = time.process_time()
    p = c.load(HERE/'PROTOCOL.json')
    ep = c.load(HERE/'EVALUATION_PROTOCOL.json')
    result = c.load(HERE/'EVALUATION_RESULT.json')
    assert result['completed'] and result['counts']['completed_evaluation_worlds'] == 177
    for name,pin in p['source_files'].items():
        c.read(HERE/name,pin)
    for name,pin in ep['evaluation_sources'].items():
        c.read(HERE/name,pin)
    work = Path(ep['output'])
    assert c.read(work/'RESULT.json') == c.read(HERE/'EVALUATION_RESULT.json')
    barrier = c.load(work/'ALL_ACTIONS_BEFORE_INDEPENDENT.json')
    assert barrier['worlds'] == 177 and barrier['independent_law_numeric_reads'] == 0
    assert barrier['records'] == result['action_records']
    prep = c.load(HERE/'PREPARATION_RESULT.json',ep['preparation'])
    dataset = c.load(Path(p['dataset_root'])/'DATASET.json',p['dataset'])
    labels,laws = p['labels'],('learned','independent')
    pooled = {law:{label:defaultdict(F) for label in labels} for law in laws}
    totals = {law:{label:{k:F(0) for k in ('calls','fees','completion')} for label in labels} for law in laws}
    roots = {law:{label:[] for label in labels} for law in laws}
    bounds = {label:F(0) for label in labels}
    checked = actions_checked = 0
    eta = F(p['risk']['eta'])
    for case,precase,actions_entry,entry in zip(dataset['cases'],prep['cases'],
                                               result['action_records'],result['evaluation_records']):
        saved = c.load(Path(p['preparation_output'])/precase['case']['file'],precase['case'])
        world = c.load(Path(p['dataset_root'])/case['world']['file'],case['world'])
        actions = c.load(work/actions_entry['actions']['file'],actions_entry['actions'])
        evaluated = c.load(work/entry['file'],entry)
        assert evaluated['name'] == actions['name'] == saved['name'] == case['name']
        assert set(actions['actions']) == set(labels)
        for label,record in actions['actions'].items():
            values = bytes.fromhex(record['hex'])
            assert c.pin(values) == {k:record[k] for k in ('bytes','sha256')}
            assert len(values) == len(saved['keys'])
            assert all(world['masks'][i][a] for (i,_),a in zip(saved['keys'],values))
            actions_checked += len(values)
        for law in laws:
            local = {}
            for label in labels:
                raw = evaluated['full_PMFs'][law][label]
                payoff = {F(reward):F(mass) for reward,mass in raw['payoff']}
                assert len(payoff) == len(raw['payoff'])
                assert sum(payoff.values(),F(0)) == 1 and all(-3 <= x <= 1 for x in payoff)
                assert all(0 < mass <= 1 for mass in payoff.values())
                calls,fees,completion = (F(raw[k]) for k in ('calls','fees','completion'))
                assert 1 <= calls <= 7 and 0 <= fees <= 2 and 0 <= completion <= 1
                local[label] = independently_aggregate(payoff,calls,eta)
                assert local[label]['mean'] == F(raw['mean'])
                for metric,value in local[label].items():
                    contains(evaluated['laws'][law][label][metric],value)
                    checked += 1
                for reward,mass in payoff.items():
                    pooled[law][label][reward] += mass/177
                for key in totals[law][label]:
                    totals[law][label][key] += F(raw[key])/177
                if law == 'learned':
                    bound = F(evaluated['laws'][law][label]['greedy_regret_bound']['exact'])
                    bounds[label] += bound/177
            for label in labels:
                gap = local['exact_consistent_teacher']['F_eta']-local[label]['F_eta']
                contains(evaluated['laws'][law][label]['teacher_gap'],gap)
                if law == 'learned':
                    assert 0 <= gap <= F(evaluated['laws'][law][label]['greedy_regret_bound']['exact'])
                roots[law][label].append(local[label]['mean']-local['e6']['mean'])
    global_values = {}
    for law in laws:
        global_values[law] = {}
        for label in labels:
            value = independently_aggregate(pooled[law][label],totals[law][label]['calls'],eta)
            value.update(totals[law][label])
            global_values[law][label] = value
        for label in labels:
            value = global_values[law][label]
            value['teacher_gap'] = global_values[law]['exact_consistent_teacher']['F_eta']-value['F_eta']
            if law == 'learned':
                value['greedy_regret_bound'] = bounds[label]
            for metric,number in value.items():
                contains(result['metrics'][law][label][metric],number)
                contains(result['differences_from_e6'][law][label][metric],
                         number-global_values[law]['e6'][metric])
                checked += 2
            baseline = global_values[law]['e6']
            assert result['three_hard_budgets'][law][label] == dict(mean=value['mean']>=baseline['mean'],
                risk=value['pooled_CVaR95']<=baseline['pooled_CVaR95'],calls=value['calls']<=baseline['calls'])
            delta = roots[law][label]
            root = result['root_mean_changes'][law][label]
            assert (root['positive'],root['negative'],root['equal']) == (
                sum(x>0 for x in delta),sum(x<0 for x in delta),sum(x==0 for x in delta))
            contains(root['minimum'],min(delta));contains(root['maximum'],max(delta))
    import numpy as np
    gram_pin = prep['gram']
    with np.load(io.BytesIO(c.read(Path(p['preparation_output'])/gram_pin['file'],gram_pin)),allow_pickle=False) as z:
        gram,rhs,constant = z['gram'],z['rhs'],F(float(z['constant']))
    fit = c.load(Path(ep['fit_root'])/'RESULT.json')
    margin = F(p['fit']['ridge'])/2
    before = time.process_time()
    spd = [sylvester_integer(g,margin) for g in gram]
    proof_cpu = time.process_time()-before
    radius = F(p['fit']['radius'])
    objectives = {}
    for label,filename in (('direct','DIRECT159.f64le'),('adam','ADAM159.f64le')):
        delta = np.frombuffer(c.read(Path(ep['fit_root'])/filename,fit[label]['parameters']),dtype='<f8').reshape(3,53)
        mu = F(fit[label]['certificate']['multiplier'])
        norm,objective,residual = F(0),constant,F(0)
        for a in range(3):
            x = [F(float(v)) for v in delta[a]]
            for i in range(53):
                product = sum((F(float(gram[a,i,j]))*x[j] for j in range(53)),F(0))
                b = F(float(rhs[a,i]))
                norm += x[i]*x[i]
                objective += x[i]*product-2*x[i]*b
                residual += (product+mu*x[i]-b)**2
        lower = objective+mu*(norm-radius*radius)-residual/(margin+mu)
        assert norm <= radius*radius
        certificate = fit[label]['certificate']
        assert norm == F(certificate['norm_squared']) and objective == F(certificate['objective'])
        assert lower == F(certificate['lower_bound']) and residual == F(certificate['residual_squared'])
        objectives[label] = objective
    report = dict(schema='hepta-risk159-independent-verification-v1',completed=True,
        result=c.pin(c.read(HERE/'EVALUATION_RESULT.json')),scientific_protocol=ep['scientific_protocol'],
        worlds=177,labels=7,laws=2,saved_PMFs_verified=177*7*2,legal_action_words_verified=actions_checked,
        outward_scalar_checks=checked,pooled_CVaR_method='independent left VaR plus positive-tail expectation',
        independent_integer_Bareiss_SPD=spd,SPD_CPU_seconds=proof_cpu,
        direct_objective=float(objectives['direct']),adam_objective=float(objectives['adam']),
        direct_is_better_quadratic_fit=objectives['direct'] < objectives['adam'],
        both_fitted_models_fail_all_three_development_budgets=all(
            not any(result['three_hard_budgets'][law][label].values())
            for law in laws for label in ('direct159','adam159')),
        teacher_passes_three_budgets_both_laws=all(all(result['three_hard_budgets'][law]['exact_consistent_teacher'].values()) for law in laws),
        new_Actor_calls=0,new_head_forwards=0,new_PMF_or_policy_DPs=0,new_gradients=0,new_worlds=0,
        CPU_seconds=time.process_time()-start)
    c.save(HERE,'INDEPENDENT_VERIFICATION.json',report)
    print(c.encoded(report).decode())


if __name__ == '__main__':
    main()
