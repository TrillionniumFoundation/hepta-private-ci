"""Finite adaptive Bernoulli tree and bounded inverse/log impossibility witness.

Exact Fraction enumeration only. No RNG, neural model, or provider call.
"""
import argparse
from fractions import Fraction as F
from itertools import product
from math import comb
import hashlib
import json
from pathlib import Path


N = 3


def adaptive(bits, mode):
    if mode == 0:
        if bits[0]:
            return F(2), 1
        if bits[1]:
            return F(-1), 2
        return F(3 if bits[2] else 0), 3
    if bits[0] == bits[1]:
        return F(5 if bits[0] else -2), 2
    return (F(1, 2) if bits[2] else F(-3, 2)), 3


def expectation(q):
    value = cost = F(0)
    for bits in product((0, 1), repeat=N):
        mass = q**sum(bits) * (1-q)**(N-sum(bits))
        for mode in (0, 1):
            output, used = adaptive(bits, mode)
            value += mass * output / 2
            cost += mass * used / 2
    return value, cost


def ratio(x):
    return f'{x.numerator}/{x.denominator}'


def run():
    coefficients = [F(0)] * (N+1)
    for bits in product((0, 1), repeat=N):
        k = sum(bits)
        coefficients[k] += sum((adaptive(bits, mode)[0] for mode in (0, 1)), F(0)) / (2*comb(N, k))
    nodes = [F(k, 6) for k in range(1, 6)]
    values, rows = [], []
    for q in nodes:
        actual, cost = expectation(q)
        bernstein = sum((coefficients[k]*comb(N,k)*q**k*(1-q)**(N-k) for k in range(N+1)), F(0))
        assert actual == bernstein and 1 <= cost <= N
        values.append(actual);rows.append({'q':ratio(q),'mean':ratio(actual),'mean_queries':ratio(cost)})
    signs = [(-1)**(N+1-k)*comb(N+1,k) for k in range(N+2)]
    adaptive_difference = sum((w*v for w,v in zip(signs,values,strict=True)),F(0))
    inverse_difference = sum((F(w)/q for w,q in zip(signs,nodes,strict=True)),F(0))
    inverse_log_product = F(1)
    for w,q in zip(signs,nodes,strict=True):
        inverse_log_product *= q**(-w)
    assert adaptive_difference == 0 and inverse_difference == F(6,5)
    assert inverse_log_product == F(4096,3645) and inverse_log_product != 1
    cap_rows = []
    for cap in (1,3,8):
        q=F(2,3);r=1-q
        harmonic = [sum((F(1,j) for j in range(1,k+1)),F(0)) for k in range(cap+1)]
        mean_inverse = sum((j*q*r**(j-1) for j in range(1,cap+1)),F(0))+cap*r**cap
        mean_log = sum((harmonic[j-1]*q*r**(j-1) for j in range(1,cap+1)),F(0))+harmonic[cap]*r**cap
        phi = sum((r**j/j for j in range(1,cap+1)),F(0))
        derivative = -sum((r**(j-1) for j in range(1,cap+1)),F(0))
        assert mean_inverse==(1-r**cap)/q and mean_log==phi
        assert derivative==-(1-r**cap)/q and derivative<0
        cap_rows.append({'cap':cap,'q':ratio(q),'mean_min_geometric':ratio(mean_inverse),
                         'mean_capped_harmonic':ratio(mean_log),'Phi_derivative':ratio(derivative),
                         'relative_log_gradient_tail':ratio(r**cap)})
    return {'schema':'hepta.bounded-bernoulli-query.exact-reference.v1','status':'passed',
            'adaptive_max_queries':N,'auxiliary_independent_modes':2,'padded_transcripts':2**N,
            'bernstein_coefficients':list(map(ratio,coefficients)),'rows':rows,
            'fourth_difference_of_adaptive_mean':ratio(adaptive_difference),
            'fourth_difference_of_inverse':ratio(inverse_difference),
            'exp_fourth_difference_of_log_inverse':ratio(inverse_log_product),'bounded_geometric_rows':cap_rows,
            'scope':{'random_draws':0,'Torch_imports':0,'neural_calls':0,'provider_calls':0,
                     'extra_moment_or_score_oracles_excluded_from_no_go':True,
                     'known_analytic_models_not_excluded':True}}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();payload=run();args.output.open('x').write(json.dumps(payload,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':'passed','output_sha256':hashlib.sha256(args.output.read_bytes()).hexdigest()},sort_keys=True))
