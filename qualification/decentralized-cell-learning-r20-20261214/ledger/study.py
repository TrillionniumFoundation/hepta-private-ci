"""Run local positive, interrupted-work and exact accounting controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys

from audit import verify as audit
from ledger import BETA, MAX_ATTEMPTS, P, PINS, Ledger, canonical, digest, modules, schedule

HERE = Path(__file__).resolve().parent
TRUSTED_SHA = 'c384fc704e0f66baedddd1e527259f0dede6c1e109aac3df7708276f08d5ac44'
CLAIM_SHA = '25da991a300ab51baeadd0e691a66d97b7dcb767980c9363446ed3b78066c1f7'
COST_SHA = '8cbb9d7ac7d00c204f0ce8435ca0a0ee2e5e4094ed1b28e73696d0c212fa586d'


def save(path, value):
    with path.open('xb') as stream:
        stream.write(canonical(value)+b'\n')


def snapshot(r17):
    values = []
    for name, expected in [('trusted_state.json', TRUSTED_SHA), ('honest_claim.json', CLAIM_SHA)]:
        raw = (r17/'witness/results'/name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        values.append(json.loads(raw))
    return values


def refusal(function, contains):
    try:
        function()
    except ValueError as error:
        assert contains in str(error), (contains, error)
        return str(error)
    raise AssertionError('expected conservative refusal')


def independent_capital(v2, gains):
    caps, total, direct = (F(1),)*8, F(0), [F(1)]*8
    for k, gain in enumerate(gains):
        score = gain/F(5, 4)
        denominator = 1
        while denominator <= k+1:
            denominator *= 2
        adaptive = F(max(0, min(denominator//2, (total*denominator)//(2*k))), denominator) if k else F(0)
        bets = [F(1, 2**j) for j in range(1, 8)]+[adaptive]
        direct = [x*(1+b*score) for x, b in zip(direct, bets, strict=True)]
        caps, total, capital = v2.advance_mixture_capital(caps, k, total, score)
        assert tuple(direct) == caps and sum(direct)/8 == capital
    return dict(exact=v2.pair(capital), decimal=float(capital), updates=len(gains))


def finite_math():
    total, bound, transition = F(0), F(0), []
    previous = 0
    for j in range(1, MAX_ATTEMPTS+1):
        allocation, pairs = schedule(j)
        assert allocation == BETA*(F(1, j)-F(1, j+1))
        assert F(1, P**(2*pairs)) <= allocation
        assert pairs == 1 or F(1, P**(2*pairs-2)) > allocation
        total += allocation
        bound += F(1, P**(2*pairs))
        assert total == BETA*j/(j+1) and bound <= total
        if pairs != previous:
            transition.append([j, 2*pairs])
        previous = pairs
    # One step on F5. The next error row depends only on an earlier transcript.
    vectors = list(itertools.product(range(5), repeat=2))
    kernel_pair_counts = []
    for previous_transcript in itertools.product(vectors, repeat=2):
        row = (1, sum(map(sum, previous_transcript)) % 5)
        passes = [v for v in vectors if sum(x*y for x, y in zip(row, v, strict=True)) % 5 == 0]
        assert len(passes) == 5
        kernel_pair_counts.append(len(passes)**2)
    assert len(kernel_pair_counts) == 625 and set(kernel_pair_counts) == {25}
    independent_two_attempts = 1-F(24, 25)**2
    same_challenges_reread = F(1, 25)
    assert independent_two_attempts <= 2*F(1, 25)
    assert same_challenges_reread > F(1, 625)
    # A single revealed rank-one error fixture suffices to show repeated reads
    # have the original event, not a squared event.
    return dict(schedule_prefixes=MAX_ATTEMPTS, transitions=transition, allocated=str(total),
                all_attempt_error_bound=str(bound), finite_f5_histories=len(kernel_pair_counts),
                conditional_wrong_claim_probability='1/25', independent_two_attempts=str(independent_two_attempts),
                retained_pair_repeated_probability=str(same_challenges_reread),
                finite_cap_two_vector_bound=str(F(MAX_ATTEMPTS, P*P)))


def worker(args):
    w, v2 = modules(args.r17/'witness/witness.py', args.chain)
    db = Ledger(args.output/'attempts.sqlite', w, v2)
    trusted, claim = snapshot(args.r17)
    key, ep = digest(args.name), digest('main-episode')
    if args.mode == 'reserve':
        ordinal = db.reserve(key, ep, trusted, claim)
        print(ordinal)
        return
    key = digest('crash-'+args.mode)
    db.reserve(key, ep, trusted, claim)
    token = digest('work-'+args.mode)
    db.start(token, ep, key, F(1, 25))
    if args.mode == 'intent':
        os._exit(71)
    if args.mode == 'challenge':
        db._launch(key, token)
        db._prepare(key, token)
        db.challenge(key, token)
        os._exit(72)
    assert args.mode == 'result'
    db.calculate(key, token)
    os._exit(73)


def run(args):
    assert not args.output.exists()
    args.output.mkdir()
    w, v2 = modules(args.r17/'witness/witness.py', args.chain)
    trusted, claim = snapshot(args.r17)
    cost_path = args.r19/'cost/cost_model.py'
    assert hashlib.sha256(cost_path.read_bytes()).hexdigest() == COST_SHA
    spec = importlib.util.spec_from_file_location('r20_r19_cost', cost_path)
    cost = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = cost
    spec.loader.exec_module(cost)
    freeze = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.iterdir()
              if p.is_file() and (p.suffix == '.py' or p.name == 'PROTOCOL.md')}
    save(args.output/'FROZEN.json', dict(files=freeze, source_modules=PINS, r19_cost=COST_SHA,
                                       trusted_state=TRUSTED_SHA, claim=CLAIM_SHA))
    db = Ledger.create(args.output/'attempts.sqlite', w, v2)
    terms = v2.MixtureTerms(digest('unchanged-comparator'), digest(['local-development-strategy', freeze]),
                            digest('no-fresh-user-sampling'), digest('declared-arithmetic-cost-fixture'),
                            cost_cap=F(1, 4), minimum_clusters=1, maximum_clusters=128)
    ep, context = digest('main-episode'), digest('fixed-historical-development-context')
    db.open_episode(ep, digest('synthetic-member-main'), context, terms)
    def child(mode, name='honest'):
        p = subprocess.run([sys.executable, '-B', str(HERE/'study.py'), 'worker',
                            '--r17', str(args.r17), '--r19', str(args.r19), '--chain', str(args.chain),
                            '--output', str(args.output), '--mode', mode, '--name', name],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return dict(mode=mode, returncode=p.returncode, stdout=p.stdout.decode(), stderr=p.stderr.decode())
    with ThreadPoolExecutor(4) as pool:
        writers = list(pool.map(lambda _: child('reserve'), range(4)))
    assert all(r == dict(mode='reserve', returncode=0, stdout='1\n', stderr='') for r in writers)
    key = digest('honest')
    token = digest('honest-run')
    db.start(token, ep, key, F(1, 100))
    runtime = [dict(name='honest', **db.calculate(key, token))]
    assert runtime[-1]['result']['passed']
    db.finish(token, F(1, 100), F(1, 100))
    before = db.export()
    pair = db.challenge(key)
    assert all(db.challenge(key) == pair for _ in range(16)) and db.export() == before
    errors = {}
    errors['repeat_execution'] = refusal(lambda: db.start(token, ep, key, F(1, 100)), 'cannot execute again')
    same_float = copy.deepcopy(claim)
    same_float['binding']['shape'][0] = float(same_float['binding']['shape'][0])
    errors['float_alias'] = refusal(lambda: db.reserve(key, ep, trusted, same_float), 'attempt conflict')
    same_bool = copy.deepcopy(claim)
    pos = next((i,j) for i,row in enumerate(same_bool['Q']) for j,value in enumerate(row) if value in (0,1))
    same_bool['Q'][pos[0]][pos[1]] = bool(same_bool['Q'][pos[0]][pos[1]])
    errors['bool_alias'] = refusal(lambda: db.reserve(key, ep, trusted, same_bool), 'attempt conflict')
    errors['wrong_phase'] = refusal(lambda: db.start(digest('bad-phase'), ep, key, 0, 'external-predecision'), 'numeric execution phase')
    altered = copy.deepcopy(claim)
    altered['u'][0] += 1
    bad = digest('norm-incorrect')
    db.reserve(bad, ep, trusted, altered)
    bt = digest('incorrect-run')
    db.start(bt, ep, bad, F(3, 50))
    runtime.append(dict(name='deterministic-precheck-refusal', **db.calculate(bad, bt)))
    assert runtime[-1]['result']['passed'] is False
    db.finish(bt, F(3, 50), F(3, 50))
    interruptions = [child(mode) for mode in ('intent', 'challenge', 'result')]
    assert [x['returncode'] for x in interruptions] == [71, 72, 73]
    assert all(not x['stdout'] and not x['stderr'] for x in interruptions)
    retained = db.export()
    assert len(retained['attempts']) == 5 and len(retained['executions']) == 5
    assert sum(x['cost'] is None for x in retained['executions'].values()) == 3
    db.close()
    db = Ledger(args.output/'attempts.sqlite', w, v2)
    assert db.export() == retained
    rt = digest('physical-replay-run')
    db.start(rt, ep, key, F(1, 50))
    runtime.append(dict(name='physical-replay', **db.calculate(key, rt)))
    db.finish(rt, F(1, 50), F(1, 50))
    assert db.challenge(key) == pair and db.export()['numerical_risk'] == retained['numerical_risk']
    external = digest('external-proposal-work')
    db.start(external, ep, cap=F(1, 50), phase='external-predecision')
    db.finish(external, F(1, 50), F(1, 50))
    args_close = (ep, key, (0, 0), (0, 0), (F(1, 5), F(1, 5)), (F(1, 50), F(1, 50)))
    errors['context'] = refusal(lambda: db.close_episode(*args_close, digest('another-task')), 'context mismatch')
    result = db.close_episode(*args_close, context)
    assert result['attempt_cost'] == ['11/100', '23/100']
    assert result['lower'] == '-1/20' and result['upper'] == '7/100'
    assert len(result['unknown_execution_costs']) == 3
    errors['frozen_episode'] = refusal(lambda: db.start(digest('late-run'), ep, key, 0), 'frozen')
    assert db.close_episode(*args_close, context) == result
    # Unknown costs stay open until supplied. An overrun is retained and blocks an export.
    for suffix, cap, actual in [('unbounded', None, F(1, 50)), ('overrun', F(1, 100), F(1, 50))]:
        episode, token2 = digest(suffix), digest(suffix+'-work')
        db.open_episode(episode, digest(suffix+'-member'), context, terms)
        db.start(token2, episode, cap=cap, phase='external-predecision')
        if cap is None:
            errors['unbounded'] = refusal(lambda: db.close_episode(episode, None, (0, 0), (0, 0), (0, 0), (0, 0), context), 'unbounded')
        db.finish(token2, actual, actual)
        if cap is not None:
            errors['overrun'] = refusal(lambda: db.close_episode(episode, None, (0, 0), (0, 0), (0, 0), (0, 0), context), 'exceeded')
        else:
            errors['cross_episode'] = refusal(lambda: db.close_episode(episode, key, (0, 0), (0, 0), (0, 0), (0, 0), context), 'absent')
            db.close_episode(episode, None, (0, 0), (0, 0), (0, 0), (0, 0), context)
    frozen = db.export()
    audit_result = audit((args.output/'attempts.sqlite').resolve(), w, v2)
    assert audit_result['head'] == frozen['head']
    db.close()
    # All these gains are declared arithmetic examples. No statistical trial is registered.
    full_gain = F(result['lower'])
    selected_cost = min(F(t['cost'][0]) for t in frozen['executions'].values()
                        if t['attempt'] == result['terminal']['selected'] and t['cost'] is not None)
    terminal = result['terminal']
    winner_gain = (F(terminal['parent_loss'][0])-F(terminal['candidate_loss'][1]) +
                   v2.unpair(terms.wire()['cost_weight'])*(F(terminal['parent_cost'][0])-
                        selected_cost-F(terminal['followup_cost'][0])))
    assert full_gain == F(-1,20) and winner_gain == F(17,100)
    full = independent_capital(v2, [full_gain]*128)
    winner_only = independent_capital(v2, [winner_gain]*128)
    assert full['decimal'] < 1 and winner_only['decimal'] > 240
    episodes = [cost.Episode(True, F(1, 5), F(23, 100), F(1, 50), 0, 0),
                cost.Episode(False, F(1, 10), F(3, 100), 0, F(1, 50), F(1, 10))]
    paid = cost.direct_costs(episodes)
    assert paid == (F(3, 10), F(2, 5))
    assert cost.expanded_savings(episodes) == paid[0]-paid[1] == -F(1, 10)
    report = dict(schema='hepta-r20-local-attempt-experiment-v1', actual_native_chain_operations=0,
                  new_training_or_user_samples=0, production_adoptions=0, numerical_risk=frozen['numerical_risk'],
                  parallel_reservations=writers, interruption_receipts=interruptions, controls=errors,
                  main_episode=ep, measurement=result, audit=audit_result, mathematics=finite_math(),
                  v2_arithmetic=dict(full_cost=full, winner_only=winner_only, full_cost_gain=str(full_gain),
                                     winner_only_gain=str(winner_gain), physical_costs_are_synthetic=True),
                  r19_accounting=dict(baseline=str(paid[0]), candidate=str(paid[1]), savings='-1/10'),
                  randomness_assumed=True, external_cost_authenticity_verified=False,
                  current_owner_state_verified=False, useful_work_authorized=False,
                  adoption_authorized=False, settlement_authorized=False)
    save(args.output/'summary.json', report)
    save(args.output/'retained.json', frozen)
    save(args.output/'runtime.json', runtime)
    print(json.dumps(dict(passed=True, audit=audit_result, controls=len(errors), sources=PINS,
                         unknown_costs=3, full_cost_capital=full['decimal'], winner_only_capital=winner_only['decimal'])))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['run', 'worker'])
    for name in ('r17', 'r19', 'chain', 'output'):
        parser.add_argument('--'+name, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument('--mode')
    parser.add_argument('--name')
    a = parser.parse_args()
    (run if a.operation == 'run' else worker)(a)
