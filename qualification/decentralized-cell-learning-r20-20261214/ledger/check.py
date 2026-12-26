"""Read-only replay of a retained run; never draws challenges or opens a trial."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import secrets

from audit import verify, sha
from ledger import BETA, MAX_ATTEMPTS, P, PINS, modules
from study import COST_SHA, CLAIM_SHA, TRUSTED_SHA, finite_math, independent_capital


def load(path):
    return json.loads(path.read_bytes())


def check(args):
    def forbidden(*args, **kwargs):
        raise AssertionError('a read-only replay must not issue a new challenge')
    secrets.randbelow = forbidden
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in args.result.iterdir() if p.is_file()}
    frozen = load(args.result/'FROZEN.json')
    here = Path(__file__).resolve().parent
    for name, expected in frozen['files'].items():
        assert hashlib.sha256((here/name).read_bytes()).hexdigest() == expected
    assert frozen['source_modules'] == PINS
    assert frozen['r19_cost'] == COST_SHA and frozen['trusted_state'] == TRUSTED_SHA and frozen['claim'] == CLAIM_SHA
    assert hashlib.sha256((args.r19/'cost/cost_model.py').read_bytes()).hexdigest() == COST_SHA
    w, v2 = modules(args.r17/'witness/witness.py', args.chain)
    retained, summary = load(args.result/'retained.json'), load(args.result/'summary.json')
    result = verify((args.result/'attempts.sqlite').resolve(), w, v2)
    assert result == summary['audit'] and result['head'] == retained['head']
    semantic = dict(
        episodes={k: dict(body={j:q[j] for j in ('key', 'member', 'context', 'terms')}, closed=q['closed'])
                  for k,q in retained['episodes'].items()},
        attempts={k: dict(body={j:q[j] for j in ('key', 'episode', 'input')}, index=q['ordinal'],
                         prepared=q['prepared'], challenges=q['challenges'], result=q['result'])
                  for k,q in retained['attempts'].items()},
        tickets={k: dict(body={j:q[j] for j in ('token', 'episode', 'attempt', 'cap', 'phase')},
                        cost=q['cost'], launched=q['launched']) for k,q in retained['executions'].items()})
    assert sha(semantic) == result['semantic_sha256']
    j = len(retained['attempts'])
    assert j <= MAX_ATTEMPTS and F(retained['numerical_risk']['allocated']) == BETA*j/(j+1)
    for attempt in retained['attempts'].values():
        allowance = BETA/(attempt['ordinal']*(attempt['ordinal']+1))
        vectors = 2
        while F(1, P**vectors) > allowance:
            vectors += 2
        assert attempt['allocation'] == str(allowance) and 2*attempt['pairs'] == vectors
    exact_error = sum((F(1, P**(2*a['pairs'])) for a in retained['attempts'].values()), F(0))
    assert str(exact_error) == retained['numerical_risk']['error_bound'] and exact_error <= BETA*j/(j+1)
    assert summary['numerical_risk'] == retained['numerical_risk']
    for key in ('owner_authenticity_verified', 'sampling_authenticity_verified', 'complete_cost_authenticity_verified',
                'remote_rollback_resistance', 'useful_work_authorized', 'adoption_authorized', 'settlement_authorized'):
        assert retained[key] is False
    for key in ('external_cost_authenticity_verified', 'current_owner_state_verified', 'useful_work_authorized',
                'adoption_authorized', 'settlement_authorized'):
        assert summary[key] is False
    assert summary['mathematics'] == finite_math()
    episode = retained['episodes'][summary['main_episode']]
    assert summary['measurement'] == episode['closed']
    terminal = episode['closed']['terminal']
    rho = v2.unpair(episode['terms']['cost_weight'])
    ticket_costs = []
    selected_costs = []
    for ticket in retained['executions'].values():
        if ticket['episode'] != summary['main_episode']:
            continue
        ticket_costs.append(F(ticket['cost'][1]) if ticket['cost'] is not None else F(ticket['cap']))
        if ticket['attempt'] == terminal['selected'] and ticket['cost'] is not None:
            selected_costs.append(F(ticket['cost'][0]))
    loss_difference = F(terminal['parent_loss'][0])-F(terminal['candidate_loss'][1])
    full_gain = loss_difference+rho*(F(terminal['parent_cost'][0])-sum(ticket_costs)-F(terminal['followup_cost'][1]))
    winner_gain = loss_difference+rho*(F(terminal['parent_cost'][0])-min(selected_costs)-F(terminal['followup_cost'][0]))
    assert str(full_gain) == episode['closed']['lower'] == summary['v2_arithmetic']['full_cost_gain']
    assert str(winner_gain) == summary['v2_arithmetic']['winner_only_gain']
    assert summary['v2_arithmetic']['full_cost'] == independent_capital(v2, [full_gain]*128)
    assert summary['v2_arithmetic']['winner_only'] == independent_capital(v2, [winner_gain]*128)
    assert all(summary[key] == 0 for key in ('actual_native_chain_operations', 'new_training_or_user_samples', 'production_adoptions'))
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in args.result.iterdir() if p.is_file()}
    assert before == after
    return dict(passed=True, source_identity_verified=True, result_bytes_unchanged=True,
                fresh_challenges=0, audit=result, mathematical_schedule_prefixes=MAX_ATTEMPTS,
                v2_updates_recomputed=256, adoption_authorized=False, settlement_authorized=False)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('r17', 'r19', 'chain', 'result'):
        parser.add_argument('--'+name, type=lambda s: Path(s).resolve(), required=True)
    print(json.dumps(check(parser.parse_args()), sort_keys=True))
