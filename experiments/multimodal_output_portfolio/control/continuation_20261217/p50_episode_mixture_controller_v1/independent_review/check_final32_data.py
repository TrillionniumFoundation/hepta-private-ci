"""Pure saved-data addendum; does not import or run the prepared controller."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

HERE = Path(__file__).resolve().parent
PREP = HERE.parent / 'p50_episode_mixture_controller_v1'
checks = []

def check(name, value):
    checks.append({'name': name, 'passed': bool(value)})
    if not value:
        raise ValueError(name)

def q(value):
    return F(int(value[0]), int(value[1]))

def pair(value):
    return [str(value.numerator), str(value.denominator)]

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    (HERE/name).write_bytes(raw)

old_raw = (HERE/'REPORT.json').read_bytes()
old = json.loads(old_raw)
check('prior_8627_data_review_passed', old['passed'] and old['check_count'] == 8627)
delivery = json.loads((PREP/'DELIVERY.json').read_bytes())
for row in delivery['publication_entries']:
    pin = identity((PREP/row['name']).read_bytes())
    check('final_payload:'+row['name'], all(pin[k] == row[k] for k in pin))
rows = []
for old_row in old['roots']:
    d = old_row['denominator']
    k = (d-1).bit_length()
    failure = F((1 << k)-d, 1 << k)**32 if d > 1 else F(0)
    success = 1-failure
    name = old_row['domain']+':'+str(old_row['context'])
    check(name+':support_weights', sum(old_row['integer_weights']) == d)
    check(name+':32_bit_budget', k <= 16 and 32*k+8 <= 520)
    check(name+':failure_bound', 0 <= failure < F(1, 1 << 32))
    check(name+':saturated_text_floor', q(old_row['mixture_floor_slack'][0]) == 0)
    check(name+':all_original_mixture_floors', all(q(v) >= 0 for v in old_row['mixture_floor_slack']))
    check(name+':nontrivial_failure_iff_two_columns', (failure > 0) == (old_row['support'] == 2))
    rows.append({'domain': old_row['domain'], 'context': old_row['context'], 'denominator': d,
                 'width_bits': k, 'attempts': 32, 'integer_weights': old_row['integer_weights'],
                 'P_UNKNOWN_given_root_iid_full_tape': pair(failure),
                 'P_success_given_root_iid_full_tape': pair(success),
                 'unconditional_text_mean_if_UNKNOWN_is_FAIL_zero': pair(success),
                 'text_floor_residual_if_UNKNOWN_is_FAIL_zero': pair(-failure),
                 'member_floor_differences': old_row['member_floor_differences']})
groups = []
for domain in ['public_history', 'actor_feature']:
    group = [r for r in rows if r['domain'] == domain]
    success = [q(r['P_success_given_root_iid_full_tape']) for r in group]
    posterior = [s/sum(success) for s in success]
    check(domain+':eight_roots', len(group) == 8)
    check(domain+':success_conditioned_prior_normalized', sum(posterior) == 1)
    check(domain+':success_conditioned_prior_not_uniform', any(p != F(1,8) for p in posterior))
    check(domain+':three_FAIL_text_violations', sum(q(r['text_floor_residual_if_UNKNOWN_is_FAIL_zero']) < 0 for r in group) == 3)
    groups.append({'domain': domain, 'P_success': pair(sum(success)/8),
                   'P_root_given_success': [pair(p) for p in posterior],
                   'uniform_prior_preserved': False})
save('FINAL32_SAMPLING_ADDENDUM.json', {
    'schema': 'hepta.p50.episode-mixture.runtime-peer.final32.v1',
    'prior_report': identity(old_raw), 'prior_report_sampling_attempts': 64,
    'prior_data_checks_repeated': False, 'final_sampling_attempts': 32,
    'source': delivery['source'], 'rows': rows, 'global_conditioning': groups,
    'passed': True, 'check_count': len(checks),
    'scope': 'Only saved integers/Fractions and final payload identities; full fair independent bit tape is an explicit probability premise.',
    'controller_imports_or_executions': 0, 'model_LP_DP_exp_log_or_rng_calls': 0,
    'without_UNKNOWN_payoff_complete_NDU_defined': False,
    'uniform_ticket_interface_actual_entropy_verified': False})
save('FINAL32_CHECKS.json', {'schema': 'hepta.p50.final32.checks.v1', 'passed': True,
                            'count': len(checks), 'checks': checks})
print(json.dumps({'passed': True, 'checks': len(checks), 'prepared_controller_executed': False}))
