"""Closed-loop edit experiment on an offline multi-channel pressure simulator.

Only the simulator has plant parameters. The editor receives command/observation
tuples. Native HIA Q38 applies the controller on every step. This file imports
no device, network, gradient, GPU or model-serving interface.
"""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from random import Random

if __package__:
    from . import hia_q38 as h
else:
    import hia_q38 as h

Q, S = h.Q, h.S
N, DEN = 8, 1_000_000
ALL = tuple(range(N))
START = ((S, 0, 0, 0),) * N
ZERO = (0,) * 20
TOL = Q // 100
PROBE = (25, 60, 31, 67, 46, 57, 20, 73, 39, 52, 27, 64)
CHECK = (36, 71, 22, 50, 69, 41, 62, 29, 48, 54, 33, 66)


def require(ok, text):
    if not ok:
        raise ArithmeticError(text)


def nearest(num, den):
    """Nearest integer, ties to even, with exact Python integers."""
    if den <= 0:
        raise ValueError("non-positive denominator")
    q, r = divmod(num, den)
    return q + int(2*r > den or (2*r == den and q % 2 == 1))


def identity(obj):
    return sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def plant(seed, stress=False, *, intermediate=False):
    """A hidden heterogeneous fixture, dimensionless pressure scale.

    The family contains mild curvature and load effects outside the learner's
    assumed inverse class. There is no live hardware and no stochastic noise.
    """
    rng = Random(seed)
    gains = [(rng.randint(1210000, 1350000), rng.randint(25000, 85000),
              rng.randint(105000, 174000), rng.randint(-7000, 7000),
              rng.randint(35000, 67000), rng.randint(1500, 6500))
             for _ in ALL]

    def observe(i, u, prev, extra):
        g, lag, bias, curve, load, bend = gains[i]
        # Load is normalized to one with all eight channels active.
        n = N-1
        val = (g*u + lag*prev - bias*Q)*Q*n*n
        val += curve*(u-Q//2)**2*n*n
        val -= ((2 if intermediate else 3 if stress else 1)*load*extra*n + bend*extra**2)*Q*Q
        return min(Q, max(0, nearest(val, DEN*Q*n*n)))

    return observe


@dataclass(frozen=True)
class Episode:
    active: tuple
    goals: tuple
    initial: int


def curriculum(seq, pair):
    # Disjoint physical subgroups for the 2-channel phase, one per channel pair.
    step = 2 if pair else 1
    return tuple(Episode(ALL[j:j+step], tuple(tuple(Q*seq[(t+3*i) % len(seq)]//100
                         for i in ALL) for t in range(len(seq))), Q//2)
                 for j in range(0, N, step))


def unseen(seed, reserved=(), *, routing=False):
    """New active sets and targets, with separately drawn initial states."""
    rng = Random(seed)
    edges = {Q*x//100 for x in PROBE+CHECK}
    def target():
        x = rng.randint(Q//5, 73*Q//100)
        while x in edges:
            x = rng.randint(Q//5, 73*Q//100)
        return x
    sizes = ((3, 16), (4, 16), (5, 16), (6, 4), (7, 8), (8, 1)) if reserved else tuple((j, 24) for j in (3, 4, 5, 6))
    if routing:
        sizes = ((3, 15), (4, 15), (5, 15))
    seen = {ep.active for ep in reserved}
    return tuple(Episode(group, tuple(tuple(target() for _ in ALL) for _ in range(12)),
                         rng.randint(Q//4, 3*Q//4))
                 for n, count in sizes
                 for group in rng.sample([g for g in combinations(ALL, n) if g not in seen], count))


def coefficients(model, extra):
    """The host prepares coefficients. HIA computes the command u."""
    require(0 <= extra < N, "bad context")
    rows = []
    for i, row in enumerate(model):
        a, b, d, c = row[:4]
        if len(row) == 5 and extra:
            a = nearest(3*a, 4)
        rows.append((i, i+N, a, b, d+nearest(extra*c, N-1)))
    return tuple(rows) + ((0, 0, 0, 0, 0),)*(20-N)


def replay(engine, observe, model, episodes):
    traces = [[] for _ in ALL]
    passed = 0
    for ep in episodes:
        prev, carry = [ep.initial]*N, ZERO
        extra = len(ep.active)-1
        rows = coefficients(model, extra)
        ok = True
        for targets in ep.goals:
            normalized = list(targets)
            for i, row in enumerate(model):
                if extra and len(row) == 5:
                    if 4*targets[i] > 3*Q:
                        raise ValueError("outside expanded coordinate domain")
                    normalized[i] = nearest(4*targets[i], 3)
            x = tuple(normalized) + tuple(Q-y for y in prev) + (0,)*(32-2*N)
            command, carry = engine.step(x, rows, carry)
            for i in ep.active:
                result = observe(i, command[i], prev[i], extra)
                traces[i].append((targets[i], prev[i], command[i], result))
                ok &= abs(targets[i]-result) <= TOL
                prev[i] = result
        passed += int(ok)
    return traces, passed


def loss(rows):
    return sum(abs(goal-out) for goal, _, _, out in rows)


def det(m):
    (a, b, c), (d, e, f), (g, h_, i) = m
    return a*(e*i-h_*f) - b*(d*i-f*g) + c*(d*h_-e*g)


def propose(samples, parent_row, pair):
    """Inverse regression from observations, no access to plant or oracle labels."""
    if len(samples) < 3 or any(out in (0, Q) for _, _, _, out in samples):
        raise ValueError("unidentified or clipped observations")
    if not pair:
        x = [(out, Q-prev, Q) for _, prev, _, out in samples]
        gram = [[sum(z[i]*z[j] for z in x) for j in range(3)] for i in range(3)]
        rhs = [sum(z[i]*row[2] for z, row in zip(x, samples, strict=True)) for i in range(3)]
        den = det(gram)
        if den <= 0:
            raise ValueError("rank deficient")
        def solve(j):
            replaced = [[rhs[i] if col == j else gram[i][col] for col in range(3)]
                        for i in range(3)]
            return nearest(S*det(replaced), den)
        return (solve(0), solve(1), solve(2), 0)
    a, b, d = parent_row[:3]
    residual = sum(S*u-a*out-b*(Q-prev)-d*Q for _, prev, u, out in samples)
    return a, b, d, nearest((N-1)*residual, Q*len(samples))


def changed(model, role, row):
    return model[:role] + (row,) + model[role+1:]


def new_field(row):
    if not (len(row) in (4, 5) and all(type(z) is int and 0 <= z <= S for z in row)):
        return False
    if len(row) == 4:
        return sum(row) <= S
    a, b, d, c, lifted = row
    return lifted == 1 and a+b+d <= S and nearest(3*a, 4)+b+d+c <= S


def transact(engine, observe, prior, proposed, role, expected, pair):
    """Immutable candidate. No write until both task and retention replays pass."""
    if expected != identity(prior):
        return prior, "stale_parent"
    if len(proposed) != N or not all(map(new_field, proposed)):
        return prior, "field_domain"
    if any(prior[j] != proposed[j] for j in ALL if j != role):
        return prior, "unrelated_write"
    validation = curriculum(CHECK, pair)
    old = replay(engine, observe, prior, validation)[0]
    new = replay(engine, observe, proposed, validation)[0]
    if loss(new[role]) >= loss(old[role]):
        return prior, "failed_validation"
    if any(new[j] != old[j] for j in ALL if j != role):
        return prior, "protected_replay"
    if pair:
        single = curriculum(CHECK, False)
        if replay(engine, observe, prior, single) != replay(engine, observe, proposed, single):
            return prior, "single_replay"
    return proposed, "adopted"


def learn(engine, observe):
    stages, log, records = [START], [], []
    for pair in (False, True):
        todo = set(ALL)
        for _ in ALL:
            parent = stages[-1]
            traces = replay(engine, observe, parent, curriculum(PROBE, pair))[0]
            # One role per generation. Priority is chosen from measured error.
            role = max(sorted(todo), key=lambda j: loss(traces[j]))
            if loss(traces[role]) == 0:
                break
            todo.remove(role)
            row = propose(traces[role], parent[role], pair)
            candidate = changed(parent, role, row)
            nxt, verdict = transact(engine, observe, parent, candidate, role, identity(parent), pair)
            records.append((role, pair, traces[role]))
            log.append(dict(generation=len(stages), context_size=1+int(pair), role=role,
                            probe_mae_ppm=nearest(DEN*loss(traces[role]), len(PROBE)*Q),
                            row_q38=row, verdict=verdict, child_digest=identity(nxt)))
            stages.append(nxt)
    return stages, log, records


def controls(engine, observe, stages, log, records):
    final = stages[-1]
    r = log[-1]["role"]
    alias = changed(final, (r+1) % N, (0, 0, 0, 0))
    tests = [("stale_parent", final, identity(START)),
             ("unrelated_write", alias, identity(final)),
             ("field_domain", changed(final, r, (S, 0, 0, 1)), identity(final)),
             ("failed_validation", changed(final, r, (0, 0, 0, 0)), identity(final))]
    verdicts = []
    for expected, trial, base in tests:
        result, verdict = transact(engine, observe, final, trial, r, base, True)
        require(result is final and verdict == expected, "rejected candidate escaped")
        verdicts.append(verdict)
    try:
        propose([(0, Q//2, Q//2, Q//2)]*4, START[0], False)
    except ValueError as err:
        require(str(err) == "rank deficient", "unexpected failure")
        verdicts.append("rank_deficient")
    else:
        raise ArithmeticError("rank deficient edit accepted")
    # A recovery test deliberately discards the current working version, then
    # reconstructs the parent from a serialized checkpoint and restarts episodes.
    old = stages[-2]
    ref = replay(engine, observe, old, curriculum(CHECK, True))
    snapshot = json.dumps(old)
    working = final
    require(identity(working) != identity(old), "unchanged generation")
    working = tuple(map(tuple, json.loads(snapshot)))
    require(identity(working) == identity(old), "checkpoint mismatch")
    require(replay(engine, observe, working, curriculum(CHECK, True)) == ref,
            "rollback changed trace")
    # Positive control. Storing all observations also reproduces these weights.
    rebuilt = START
    for role, pair, samples in records:
        rebuilt = changed(rebuilt, role, propose(samples, rebuilt[role], pair))
    require(rebuilt == final, "data-replay reconstruction failed")
    return dict(rejected=verdicts, parent_episode_replay_exact=True,
                reconstruction_from_all_selected_observations_exact=True)


def score(engine, observe, model, episodes):
    traces, n = replay(engine, observe, model, episodes)
    errors = sorted(abs(t-y) for row in traces for t, _, _, y in row)
    return dict(episodes_passed=n, episodes_total=len(episodes),
                steps_total=len(errors), steps_within_tolerance=sum(e <= TOL for e in errors),
                mae_ppm=nearest(DEN*sum(errors), len(errors)*Q),
                p95_ppm=nearest(DEN*errors[(95*len(errors)-1)//100], Q))


def reset_each_generation(engine, observe, log):
    # Follow the same role schedule. No weights, probe records or outputs
    # survive to the next generation. Give this baseline prior role selection.
    events = []
    for edit in log:
        active = START
        pair, role = edit["context_size"] == 2, edit["role"]
        trace = replay(engine, observe, active, curriculum(PROBE, pair))[0][role]
        candidate = changed(active, role, propose(trace, active[role], pair))
        active, verdict = transact(engine, observe, active, candidate, role,
                                   identity(active), pair)
        events.append(verdict)
    return active, events


def readapt(engine, observe, origin, expand):
    # Fresh pair-only pressures, same physical driver, new load regime.
    # If the learned row exceeds the convex budget, a separately declared
    # narrower target domain allows an alternate input coordinate.
    model = origin
    todo = set(ALL)
    events = []
    for _ in ALL:
        data = replay(engine, observe, model, curriculum(PROBE, True))[0]
        role = max(sorted(todo), key=lambda i: loss(data[i]))
        todo.remove(role)
        row = propose(data[role], model[role], True)
        if expand and not new_field(row):
            row = row + (1,)
        candidate = changed(model, role, row)
        model, verdict = transact(engine, observe, model, candidate, role, identity(model), True)
        events.append(dict(role=role, expanded=len(row) == 5, verdict=verdict))
    return model, events


def select_bank(engine, observe, banks):
    # Requires two independently resettable diagnostic steps. Pilot responses
    # enter selection, challenge observations do not. This abstention threshold
    # has no statistical guarantee outside the simulated regime family.
    pilot = Episode((0, 1), ((Q*49//100,)*N,), Q//2)
    errors = []
    for bank in banks:
        readings = replay(engine, observe, bank, (pilot,))[0]
        errors.append(max(loss(readings[0]), loss(readings[1])))
    plausible = [j for j, error in enumerate(errors) if error <= Q//500]
    return (plausible[0] if len(plausible) == 1 else None), errors


def route_test(engine, seed, parent, adapted, reserved):
    tasks = list(unseen(seed+12357, reserved, routing=True))
    require(not set(ep.active for ep in tasks).intersection(ep.active for ep in reserved),
            "routing panel overlap")
    Random(91+seed).shuffle(tasks)
    banks = (parent, adapted)
    trace = []
    # Ground truth is exposed to the evaluator only. The selector can only
    # call the observation function and compare errors on the pilot.
    for j, ep in enumerate(tasks):
        regime = (1, 3, 2, 3, 1, 2)[j % 6]
        observe = plant(seed, regime == 3, intermediate=regime == 2)
        bank, pilot = select_bank(engine, observe, banks)
        passed = None if bank is None else replay(engine, observe, banks[bank], (ep,))[1]
        trace.append((regime, bank, passed, pilot))
    return {str(r): dict(episodes=len(rows), abstained=sum(x[1] is None for x in rows),
                  parent_selected=sum(x[1] == 0 for x in rows),
                  shifted_selected=sum(x[1] == 1 for x in rows),
                  executed_passes=sum(x[2] == 1 for x in rows), pilot_errors_q24=rows[0][3])
            for r in (1, 2, 3) for rows in [[x for x in trace if x[0] == r]]}


def trial(engine, seed, detailed=False):
    observe = plant(seed)
    stages, log, records = learn(engine, observe)
    checks = controls(engine, observe, stages, log, records)
    cold, reset_checks = reset_each_generation(engine, observe, log)
    shifted = plant(seed, stress=True)
    narrow, narrow_log = readapt(engine, shifted, stages[-1], False)
    extended, extended_log = readapt(engine, shifted, stages[-1], True)
    if any(len(row) == 5 for row in extended):
        bad = Episode(ALL, ((3*Q//4 + 1,)*N,), Q//2)
        try:
            replay(engine, shifted, extended, (bad,))
        except ValueError as err:
            require(str(err) == "outside expanded coordinate domain", "unexpected gate failure")
        else:
            raise ArithmeticError("unrepresentable input accepted")
    # The challenge panel is instantiated only after all edits and control
    # checks. No challenge information enters the replay gate above.
    challenge = unseen(seed+9871)
    final = stages[-1]
    reset = changed(START, log[-1]["role"], final[log[-1]["role"]])
    results = dict(frozen=score(engine, observe, START, challenge),
                   reset_each_generation=score(engine, observe, cold, challenge),
                   last_role_only=score(engine, observe, reset, challenge),
                   single_only=score(engine, observe, stages[N], challenge),
                   inherited=score(engine, observe, final, challenge),
                   inherited_load_shift=score(engine, plant(seed, stress=True), final, challenge))
    fresh = unseen(seed+12092, challenge)
    require(not set(ep.active for ep in fresh).intersection(ep.active for ep in challenge),
            "fresh panel overlap")
    stress = dict(original=score(engine, shifted, final, fresh),
                  same_coordinates=score(engine, shifted, narrow, fresh),
                  adaptive_coordinates=score(engine, shifted, extended, fresh),
                  returned_to_original_load=score(engine, observe, extended, fresh))
    routing = route_test(engine, seed, final, extended, challenge+fresh)
    out = dict(seed=seed, reset_verdicts=reset_checks, supplemental_routing=routing,
               supplemental_shift_recovery=dict(same_coordinate_updates=narrow_log,
                 adaptive_updates=extended_log, fresh_sequences=stress, adaptive_q38_rows=extended),
               adopted=sum(e["verdict"] == "adopted" for e in log),
               controls=checks, challenge=results, final_q38_rows=final)
    if detailed:
        out["edits"] = log
        out["frozen_evaluation_by_generation"] = [
            score(engine, observe, state, challenge) for state in stages]
    return out


def run():
    engine = h.CarryNative()
    trials = [trial(engine, seed, j == 0) for j, seed in enumerate((4713, 6298, 8231))]
    return dict(schema="hepta.offline.pressure.q38.v1", backend=engine.backend,
                elf_sha256=h.ELF, assembly_sha256=h.ASSEMBLY, native_calls=engine.calls,
                controller_rows=N, field_scale=S, signal_scale=Q, tolerance_q24=TOL,
                generations_per_seed=2*N, trials=trials,
                scope="Offline simulated feedback. No online deployment or autonomous goal editing.")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
