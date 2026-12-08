"""Two public classes, one content step: exact virtual-root PGFs and cap bias.

Pure Fraction algebra. No RNG, Torch, native model, codec, or provider call.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from bernoulli_tilted_actor_composition_reference import Jet, Z, a_bound, row_second_bound
from tilted_actor_path_reference import Dual, ZERO, exact_text, plus, scale


HORIZON = 1
CAP = 12
CLASSES = ((F(1, 3), F(1, 3), (F(1, 5), F(0)), (F(1), F(1, 2))),
           (F(2, 3), F(2, 3), (F(0), F(1, 7)), (F(1, 2), F(3, 4))))


def poly(value=0, degree=0):
    out = [F(0)] * (CAP + 1)
    if degree <= CAP:
        out[degree] = F(value)
    return out


def padd(left, right):
    return [a + b for a, b in zip(left, right, strict=True)]


def pmul(left, right):
    return [sum((left[j] * right[k-j] for j in range(k+1)), F(0)) for k in range(CAP+1)]


def pscale(c, value):
    return [c * x for x in value]


def inverse(value):
    assert value[0] != 0
    out = [1 / value[0]] + [F(0)] * CAP
    for k in range(1, CAP+1):
        out[k] = -sum((value[j] * out[k-j] for j in range(1, k+1)), F(0)) / value[0]
    return out


def pdiv(left, right):
    return pmul(left, inverse(right))


def solve(mode):
    class_cost, trial_cost = (1, 2) if mode == 'primitive' else (0, 1)
    ztrial = Z * Z if trial_cost == 2 else Z
    zclass = Z if class_cost else Jet(F(1))
    data, qglobal = [], Dual(F(0))
    max_score_square = F(0)
    for mass, probability, derivative, payoff_c in CLASSES:
        p = Dual(probability, derivative)
        q = (1-p) * payoff_c[0] + p * payoff_c[1]
        c = 2*q / (1+q)
        qglobal += mass*c
        attempts = ((1-p, payoff_c[0]), (p, payoff_c[1]))
        scores = [(scale(1/ap.value, ap.gradient), ap.value*leaf_c) for ap, leaf_c in attempts]
        a0, a1 = ztrial * (1-q.value), ztrial * q.value
        f0, f1 = (a0/2)/(1-a0/2), a1/(1-a0/2)
        outer = a1/(1-a0)
        factor = 1/(1-a0) - F(1, 2)/(1-a0/2)
        grad, gsecond = ZERO, F(0)
        gp = [poly(), poly()]
        ptrial = poly(1, trial_cost)
        pa0 = pscale(1-q.value, ptrial)
        halfden = padd(poly(1), pscale(-F(1, 2), pa0))
        full_den = padd(poly(1), pscale(-1, pa0))
        pfactor = padd(inverse(full_den), pscale(-F(1, 2), inverse(halfden)))
        for score, probability_c in scores:
            edge = ztrial * probability_c * factor
            grad = plus(grad, scale(-edge.value, score))
            sq = sum(t*t for t in score)
            max_score_square = max(max_score_square, sq)
            gsecond += edge.value * sq
            for direction in range(2):
                gp[direction] = padd(gp[direction], pscale(-score[direction]*probability_c, pmul(ptrial,pfactor)))
        assert grad == scale(-1/c.value, c.gradient)
        data.append({'mass':mass,'c':c,'f0':f0,'f1':f1,'outer':outer,'gradient':grad,'gsecond':gsecond,
                     'pf0':pdiv(pscale(F(1,2),pa0),halfden),'pf1':pdiv(pscale(q.value,ptrial),halfden),'gp':gp})
    reject = zclass*sum((r['mass']*r['f0'] for r in data), Jet(F(0)))
    preject = pmul(poly(1,class_cost),sum_polys([pscale(r['mass'],r['pf0']) for r in data]))
    root, total = Jet(F(0)), Jet(F(0))
    gradient, wrong_physical, gsecond = ZERO, ZERO, F(0)
    capped_gradient = ZERO
    rows=[]
    for r in data:
        selected = zclass*r['mass']*r['f1']/(1-reject)
        pselected = pdiv(pmul(poly(r['mass'],class_cost),r['pf1']),padd(poly(1),pscale(-1,preject)))
        assert selected.value == r['mass']*r['c'].value/qglobal.value
        root += selected
        total += selected*r['outer']  # Fresh outer future, given the accepted class.
        gradient = plus(gradient,scale(selected.value,r['gradient']))
        wrong_physical = plus(wrong_physical,scale(r['mass'],r['gradient']))
        gsecond += selected.value*r['gsecond']
        capped_gradient = plus(capped_gradient,tuple(sum(pmul(pselected,v),F(0)) for v in r['gp']))
        rows.append({'public_mass':exact_text(r['mass']),'C':exact_text(r['c'].value),
                     'accepted_mass':exact_text(selected.value),'conditional_gradient':list(map(exact_text,r['gradient']))})
    target = scale(-1/qglobal.value,qglobal.gradient)
    assert root.value == total.value == 1 and gradient == target and gradient != wrong_physical
    n=HORIZON+1; bound=row_second_bound(n)+30*row_second_bound(HORIZON)+24*n*(n+1)
    assert total.first <= (8*HORIZON+10 if mode=='primitive' else 8*HORIZON)
    assert root.second+root.first <= row_second_bound(n)
    assert total.second+total.first <= bound and gsecond <= 10*max_score_square
    bias2=sum((a-b)**2 for a,b in zip(capped_gradient,target,strict=True))
    assert bias2 <= 10*max_score_square*bound/(CAP*CAP)
    assert capped_gradient[0]*target[1] != capped_gradient[1]*target[0]
    return {'cost_mode':mode,'classes':rows,'global_C':exact_text(qglobal.value),
            'log_global_U_gradient':list(map(exact_text,target)),
            'incorrect_unweighted_class_gradient':list(map(exact_text,wrong_physical)),
            'root_cost_mean':exact_text(root.first),'root_cost_second':exact_text(root.second+root.first),
            'total_cost_mean':exact_text(total.first),'total_cost_second':exact_text(total.second+total.first),
            'gradient_second':exact_text(gsecond),'score_square_bound':exact_text(max_score_square),
            'cap':CAP,'capped_gradient':list(map(exact_text,capped_gradient)),
            'cap_direction_changed':True,'cap_bias_squared':exact_text(bias2),'total_second_bound':exact_text(bound)}


def sum_polys(values):
    result=poly()
    for value in values:
        result=padd(result,value)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();results=[solve(mode) for mode in ('K','primitive')]
    assert results[0]['log_global_U_gradient']==results[1]['log_global_U_gradient']
    payload={'schema':'hepta.global-catalog.virtual-root.exact-reference.v1','status':'passed',
             'models':1,'public_classes':2,'horizon':HORIZON,'modes':results,
             'scope':{'random_draws':0,'Torch_imports':0,'neural_calls':0,'provider_calls':0,'optimizer_updates':0,
                      'native_catalog_qualified':False,'infinite_retries_analytically_summed':True,
                      'finite_cap_coefficients_exactly_computed':True},
             'dependencies':{name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                             for name in ('bernoulli_tilted_actor_composition_reference.py','tilted_actor_path_reference.py')}}
    args.output.open('x').write(json.dumps(payload,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':'passed','output_sha256':hashlib.sha256(args.output.read_bytes()).hexdigest()},sort_keys=True))
