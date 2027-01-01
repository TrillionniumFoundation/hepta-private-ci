"""Independently recompute the saved fixed24 arithmetic without candidate imports."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource

BASE = Path('/home/agent/ndu-r399-recovery')
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
checks = []


def check(name, condition):
    checks.append(dict(name=name, passed=bool(condition)))
    if not condition:
        raise AssertionError(name)


def decode(value):
    if type(value) is dict:
        if set(value) == {'numerator_hex', 'denominator_hex'}:
            return F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
        return {key: decode(item) for key, item in value.items()}
    if type(value) is list:
        return [decode(item) for item in value]
    return value


raw = (BASE/'native_embedding24_normal_actual_v1/RESULT.original.json').read_bytes()
identity = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
check('whole original result', identity == dict(bytes=189016,
      sha256='a85a2269cb312a177d5e0fe182f31cd2031063ae23ad2e3ec7f1b934416df892'))
original = decode(json.loads(raw))
q = original['qualification']
calls = {row['id']: row for row in q['calls']}
check('original fixed24 status', original['status'] == q['status'] == 'PASS'
      and len(calls) == 24 and q['calls_entered'] == 24 and q['calls_returned'] == 12
      and q['expected_refusals'] == 12 and q['reference_entered'] == q['reference_returned'] == 15)
for index in range(1, 13):
    label = 'P%02d' % index
    row = calls[label]
    values, journal = row['inputs'], row['journal']
    if row['kind'] == 'embedding':
        evaluation, b, d, eta, scale, (low, high) = values
        m, second, variance = (evaluation['fields'][key] for key in ('mean','second','variance'))
        check(label+'.moment domain', variance == second-m*m and low <= m <= high
              and 0 <= variance <= (m-low)*(high-m))
        terminal = (1+b*eta/scale)*m - b*second/(2*scale) - b*eta*eta/(2*scale)
        constant = b*d*(1-(scale+1/scale)/2)
        expected = dict(mean=m, variance=variance, eta=eta, scale=scale,
                        terminal_expectation=terminal, outer_constant=constant, value=terminal+constant)
        type_name, operations = 'EmbeddedValue', 19
    else:
        b, d, (low, high), eta, scale = values
        h_eta = max((right-left for left,right in zip(eta,eta[1:])), default=F(0))
        h_scale = max((right-left for left,right in zip(scale,scale[1:])), default=F(0))
        check(label+'.grid coverage', eta[0] == low and eta[-1] == high and scale[0] == 1
              and scale[-1]**2 >= 1+(high-low)**2/(4*d))
        expected = dict(payoff_lower=low,payoff_upper=high,eta_mesh=h_eta,scale_mesh=h_scale,
                        scale_maximum=scale[-1],grid_pairs=len(eta)*len(scale),
                        optimization_error_upper_bound=b*(h_eta*h_eta+d*h_scale*h_scale)/8)
        type_name, operations = 'OuterGridBound', len(eta)+len(scale)+10
    check(label+'.independent returned value', row['returned_value'] == dict(dataclass=type_name,fields=expected))
    check(label+'.prepared return', journal['prepared_result'] == row['returned_value']
          and journal['status'] == 'COMPLETE' and row['returned'] and row['exception'] is None)
    check(label+'.work', journal['checked_operations'] == operations)
for row in q['references'][:9]:
    label, inputs = row['label'], row['inputs']
    evaluation,b,d,eta,scale,(low,high) = inputs
    atoms = row['atoms']
    mass = mean = second = F(0)
    for index, atom in enumerate(atoms):
        p,y = atom['probability'],atom['payoff']
        mass += p
        mean += p*y
        second += p*y*y
        check(label+'.atomic prefix %d' % index, atom == dict(index=index,probability=p,payoff=y,total=mass,mean=mean,second=second)
              and p >= 0 and low <= y <= high)
    variance = second-mean*mean
    check(label+'.atomic moments', mass == 1 and row['moments'] == dict(mean=mean,second=second,variance=variance))
    terminal = sum(a['probability']*(a['payoff']-b*(a['payoff']-eta)**2/(2*scale)) for a in atoms)
    constant = b*d*(1-(scale+1/scale)/2)
    psi = row['result']['lambda_star']
    check(label+'.positive exact risk root', psi >= 1 and psi*psi == 1+variance/d)
    original_value = mean-b*d*(psi-1)
    gap = b*((mean-eta)**2+d*(scale-psi)**2)/(2*scale)
    check(label+'.whole transformed reference', row['result'] == dict(terminal=terminal,constant=constant,value=terminal+constant,original=original_value,gap=gap,lambda_star=psi)
          and original_value-terminal-constant == gap and gap >= 0)
for row in q['references'][9:12]:
    b,d,(low,high),eta,scale = row['inputs']
    result = row['result']
    m,psi = result['mean'],result['lambda_star']
    em = max((eta[i]-eta[i-1] for i in range(1,len(eta))),default=F(0))
    sm = max((scale[i]-scale[i-1] for i in range(1,len(scale))),default=F(0))
    we = min(eta,key=lambda x:(abs(x-m),x))
    ws = min(scale,key=lambda x:(abs(x-psi),x))
    expected = dict(required_square=1+(high-low)**2/(4*d),actual_square=scale[-1]**2,
                    bound=b*(em*em+d*sm*sm)/8,mean=m,lambda_star=psi,
                    witness_eta=we,witness_scale=ws,
                    witness_gap=b*((we-m)**2+d*(ws-psi)**2)/(2*ws),
                    witness_variance=d*(psi*psi-1),maximum_witness_variance=(m-low)*(high-m))
    check(row['label']+'.complete grid reference', result == expected and row['status'] == 'COMPLETE')
errors = (
    'exact Evaluation required', 'exact Fraction required', 'beta or delta outside fixed support',
    'inconsistent evaluation moments', 'variance outside bounded moment support',
    'embedding parameter outside fixed support', 'fraction bit bound',
    'finite exact parameter grid required', 'strictly increasing parameter grid required',
    'complete parameter interval endpoints required', 'scale grid misses uniform variance envelope',
    'fraction bit bound')
for index,message in enumerate(errors,1):
    label = 'N%02d' % index
    row = calls[label]
    expected = dict(type='ValueError',message=message)
    check(label+'.exact original refusal', row['status'] == 'EXPECTED_REFUSAL' and not row['returned']
          and row['returned_value'] is None and row['exception'] == row['journal']['first_error'] == expected
          and row['journal']['status'] == 'REFUSED')
large_mean = calls['N07']['inputs'][0]['fields']['mean']
check('N07 independently derived bit failure', (large_mean*large_mean).denominator.bit_length() == 257
      and calls['N07']['journal']['checked_operations'] == 1)
tiny_delta = calls['N12']['inputs'][1]
check('N12 independently derived bit failure', (F(16)/tiny_delta).numerator.bit_length() == 259
      and calls['N12']['journal']['checked_operations'] == 6)
equalities = conditions = 0
for row in q['checks']:
    label,e = row['label'],row['evidence']
    if type(e) is dict and set(e) == {'actual','expected'}:
        outcome = e['actual'] == e['expected']
        equalities += 1
    else:
        conditions += 1
        if label.endswith('.return_expected'):
            call = calls[label.split('.')[0]]
            outcome = call['expected_error'] is None and call['returned']
        elif '.reference.atom.' in label:
            low,high = calls[label.split('.')[0]]['inputs'][-1]
            outcome = e['probability'] >= 0 and low <= e['payoff'] <= high
        elif label.endswith('.lambda_positive'):
            outcome = e >= 1
        elif label.endswith('.lower_bound'):
            outcome = e['gap'] >= 0
        elif '.strict.' in label:
            outcome = e > 0
        elif label.endswith('.coverage'):
            outcome = e['actual_square'] >= e['required_square']
        elif label.endswith('.witness_support'):
            b,d,(low,high),eta,scale = calls[label.split('.')[0]]['inputs']
            outcome = low <= e['mean'] <= high and 1 <= e['lambda_star'] <= scale[-1]
        elif label.endswith('.witness_moments'):
            outcome = 0 <= e['witness_variance'] <= e['maximum_witness_variance']
        elif label.endswith('.witness_error'):
            outcome = 0 <= e['witness_gap'] <= e['bound']
        elif label == 'EDIT_EXACT.lower':
            outcome = e['true_gain'] >= e['auxiliary_gain']
        elif label == 'EDIT_APPROX.no_false_acceptance':
            outcome = e['auxiliary_gain'] > 0 and e['true_gain'] < 0 and e['accepted_gain_lower'] <= e['true_gain']
        elif label == 'ALTERNATING.strict_reversal':
            outcome = e['old']['value'] > e['new']['value'] and e['old']['original'] < e['new']['original']
        else:
            raise ValueError('unknown conditional assertion '+label)
    check('original assertion '+label, row['passed'] is True and outcome)
check('all467 original assertions', equalities == 374 and conditions == 93 and len(q['checks']) == 467)
check('fixed work and scopes', sum(c['journal']['checked_operations'] for c in q['calls']) == 274
      and max(c['journal']['maximum_fraction_bits'] for c in q['calls']) == 259
      and q['actual_terminal_law_admitted'] is False and q['policy_activation'] is False
      and q['global_training_optimum_claimed'] is False and original['new_model_calls'] == 0)
report = dict(schema='hepta.embedding24.root-independent-math.v1',status='PASS',
              check_count=len(checks),checks=checks,original_result_pin=identity,
              recomputed_returns=12,original_exact_refusals=12,
              original_assertions=467,equality_assertions=equalities,condition_assertions=conditions,
              candidate_calls=0,candidate_imports=0,native_calls=0,square_root_calls=0,
              scope='Saved exact arithmetic, auxiliary gaps, grid bounds and declared refusals; no model or terminal-law admission.')
out = json.dumps(report,sort_keys=True,separators=(',',':'))+'\n'
destination = BASE/'R399_EMBEDDING24_ROOT_MATH_REVIEW.json'
with destination.open('x') as stream:
    stream.write(out)
if json.loads(destination.read_text()) != report:
    raise ValueError('complete mathematical report')
print(json.dumps(dict(status=report['status'],checks=len(checks),bytes=len(out.encode()),
                     sha256=hashlib.sha256(out.encode()).hexdigest())))
