"""Declared finite-world experiment using the actual frozen E6 encoder."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import sys
from pathlib import Path
import numpy as np
import context
sys.path.insert(0, str(Path(__file__).resolve().parent / 'source'))
import risk_graph as risk
import risk_summary as summary
import policy

DOMAIN = {'duration': [0.25, 0.5, 0.75, 1.5], 'drive': [-1, 0, 1],
          'reliability': [0.6, 0.75, 0.9], 'read_price': [0.01, 0.05, 0.12],
          'read_delay': [1, 2], 'latency_price': [0.005, 0.01, 0.02],
          'repair_price': [0.01, 0.03, 0.08], 'failure_probability': [0.0, 0.1, 0.25],
          'prior_distance': [0.125, 0.375, 0.75]}


def sample(seed, count, split):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(count):
        p = {'schema': 'joint-current-at-due-fixed-deadline-v1', 'deadline': 6,
             'initial_budget': 3, 'target_tick': 6, 'id': f'ls159-e044/{split}/{i}',
             'packets': [f'packet{k}.json' for k in range(6)], 'packet_sha256': ['0'*64]*6}
        for key, values in DOMAIN.items():
            p[key] = rng.choice(values, size=6).tolist() if key in (
                'duration', 'drive', 'reliability', 'read_price', 'read_delay') else rng.choice(values).item()
        rows.append(p)
    return rows


def graph(ctx, actor, law, enumerate_states, public, model, existing_states=None):
    states = existing_states if existing_states is not None else sorted(
        enumerate_states(ctx, public, True, 5461).values(), key=lambda x: x['tick'])
    index = {context.canonical(s): i for i, s in enumerate(states)}
    masks = [ctx.legal(public, s) for s in states]
    oracle = ctx.Oracle(public, law, model['confusion'])
    edges, posterior, corrections = [], [], []
    for i, s in enumerate(states):
        posterior.append(F(oracle.posterior(s)))
        row = [None]*6
        for a in (1, 2, 3):
            if not masks[i][a]:
                continue
            due = ctx.due_request(public, s, a)
            outcomes = [(F(1), None)]
            if due is not None:
                predictive = oracle.belief(s) @ oracle.transitions[s['tick']] @ oracle.emissions[due-1]
                failure = public['failure_probability']
                raw = [F(float(failure))] + [F(float((1-failure)*predictive[y])) for y in (0, 1)]
                total = sum(raw, F(0))
                assert all(x >= 0 for x in raw) and abs(float(total)-1) < 1e-11
                corrections.append(abs(total-1))
                outcomes = [(raw[0]/total, dict(failure=True, observation_tick=due))] + [
                    (raw[y+1]/total, dict(observation=y, observation_tick=due)) for y in (0, 1)]
            row[a] = []
            for p, completion in outcomes:
                child = ctx.successor(public, s, a, completion)
                j = index[context.canonical(child)]
                assert j > i
                fee = F(float(child['charges']-s['charges']))
                row[a].append((p, j, fee))
            assert sum((p for p, _, _ in row[a]), F(0)) == 1
        edges.append(row)
    return states, {'n': len(states), 'masks': masks, 'edges': edges}, posterior, float(max(corrections, default=F(0)))


def encode(ctx, actor, states, public, counts):
    hidden, outputs, original_actions, representations, base_scores = [], [], [], [], []
    for i, s in enumerate(states):
        mass, bank, pub = actor.represent(public, s)
        h = np.tanh(actor.network['w1'] @ np.r_[pub, mass, bank] + actor.network['b1'])
        out = actor.network['w2'] @ h + actor.network['b2']
        representations.append(tuple(np.asarray(v,dtype=np.float64).copy() for v in (mass,bank,pub)))
        for v in representations[-1]: v.flags.writeable=False
        hidden.append(np.r_[h, 1.0])
        outputs.append(out)
        p = float(actor.sigmoid(out[3]))
        scores = [0., *out[:3], 1-2*p, 2*p-1]
        base_scores.append(scores)
        original_actions.append(int(np.argmax(np.where(ctx.legal(public, s), scores, -np.inf))))
        if i in (0, len(states)//2, len(states)-1):
            original = actor.predict(public, s)
            assert np.array_equal(np.asarray(scores).view('u8'), np.asarray(original['q']).view('u8'))
            counts['original_actor_bit_qualifications'] += 1
        counts['original_encoder_forward_rows'] += 1
    return np.asarray(hidden), np.asarray(outputs), bytes(original_actions), representations, np.asarray(base_scores)


def features(hidden, states, augmented, eta):
    rows = []
    for i, fee in augmented['keys']:
        scale, shift, _ = risk.terms(fee, eta)
        rows.append(np.r_[hidden[i], float(fee), (6-states[i]['tick'])/6, float(shift), float(scale)])
    return np.asarray(rows)


def restricted_teacher(law, posterior, augmented, eta, phi, counts):
    values, actions = [F(0)]*len(phi), bytearray(len(phi))
    targets = [[None]*3 for _ in phi]
    terminal_choices = []
    for n, (i, fee) in enumerate(augmented['keys']):
        d, shift = float(2*posterior[i]-1), float(phi[n, 51])
        terminal_choices.append((0, 4, 5)[int(np.argmax([0., -d-shift, d-shift]))])
    for n in range(len(phi)-1, -1, -1):
        i, fee = augmented['keys'][n]
        scale, _, baseline = risk.terms(fee, eta)
        p = posterior[i]
        plus, minus = 1-fee-5*max(fee-1-eta, F(0)), -1-fee-5*max(fee+1-eta, F(0))
        terminal_values = {0: baseline-risk.COST, 4: (1-p)*plus+p*minus-risk.COST,
                           5: p*plus+(1-p)*minus-risk.COST}
        selected = terminal_choices[n]
        best = terminal_values[selected]
        for a in (1, 2, 3):
            if law['masks'][i][a]:
                expected = sum((probability*values[child] for probability, child, _ in augmented['edges'][n][a]), F(0))
                targets[n][a-1] = (expected-baseline)/scale
                value = expected-risk.COST
                if value > best or (value == best and a < selected):
                    selected, best = a, value
        values[n], actions[n] = best, selected
        counts['restricted_teacher_states'] += 1
    return bytes(actions), targets, values[0], terminal_choices


def prepare(ctx, actor, own, enumerate_states, public, model, eta, counts, teacher=True):
    states, law, posterior, correction = graph(ctx, actor, own, enumerate_states, public, model)
    hidden, out, e6_actions, representations, base_scores = encode(ctx, actor, states, public, counts)
    augmented = risk.augment(law, states, Counter())
    phi = features(hidden, states, augmented, eta)
    w = dict(public=public, states=states, law=law, posterior=posterior, hidden=hidden, out=out,
             e6=e6_actions, augmented=augmented, phi=phi, normalization_max=correction, representations=representations, base_scores=base_scores)
    if teacher:
        actions, targets, root, terminal = restricted_teacher(law, posterior, augmented, eta, phi, counts)
        unrestricted, _, unrestricted_root = risk.teacher(law, posterior, augmented, eta, Counter())
        assert root <= unrestricted_root
        w.update(teacher=actions, targets=targets, unrestricted=unrestricted,
                 restricted_value=root, unrestricted_value=unrestricted_root)
    counts['worlds_prepared'] += 1
    counts['augmented_states'] += len(phi)
    return w


def actions(world, delta, mode='residual'):
    if mode in ('teacher', 'unrestricted'):
        return world[mode]
    answer = bytearray(len(world['phi']))
    for n, (i, _) in enumerate(world['augmented']['keys']):
        if mode == 'e6':
            answer[n] = world['e6'][i]
        else:
            label = 'analytic_belief_only' if mode == 'belief' else 'direct159'
            answer[n] = policy.action(np, world['out'][i, :3], 0., world['phi'][n],
                world['posterior'][i], world['law']['masks'][i], label, delta)[0]
    return bytes(answer)


def evaluate(world, chosen, evaluation=None):
    law, posterior = (world['law'], world['posterior']) if evaluation is None else evaluation
    return risk.policy_pmf(law, posterior, world['augmented'], chosen, Counter())


def pool(pmfs, eta):
    payoff, calls = defaultdict(F), F(0)
    for p in pmfs:
        calls += p['calls']/len(pmfs)
        for reward, mass in p['payoff'].items():
            payoff[reward] += mass/len(pmfs)
    return summary.metrics(payoff, calls, eta)
