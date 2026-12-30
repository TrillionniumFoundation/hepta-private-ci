"""Second-order edit experiment for the offline eight-channel pressure simulator.

The outer Q38 policy selects a calibration experiment. It learns solely from
selected-action cost and outcome. No simulator coefficients enter either fit.
"""
import json
from random import Random

if __package__:
    from . import evolve_hia as env
else:
    import evolve_hia as env

h = env.h
Q, S, N, DEN = env.Q, env.S, env.N, env.DEN
ALL, ZERO, require, nearest = env.ALL, env.ZERO, env.require, env.nearest
CHEAP, FULL = 0, 1
BINS = (16000, 18000, 20000, 22000, 24000, 26000)
ENDPOINT_BINS = (54000, 61000, 68000, 75000, 82000, 89000)
WIDTH = len(BINS)+1
ARMS = ("fixed_linear", "fixed_quadratic", "manual", "reset", "learned")


def simulator(seed, curvature_ppm, alias=False, endpoint=False):
    base = env.plant(seed)
    def observe(i, u, prev, extra):
        y = base(i, u, prev, extra)
        # Higher-order load contribution. Matched shift vanishes for both
        # mandatory calibration loads (0 and either 3 or 7 extra channels).
        v = curvature_ppm*extra*extra
        if alias:
            v += (60000*extra*(7-extra) if endpoint else 44000*extra*(extra-3))
        return max(0, min(Q, y - nearest(Q*v, DEN*49)))
    return observe


class Meter:
    def __init__(self, observe):
        self.observe = observe
        self.observations = 0

    def __call__(self, *args):
        self.observations += 1
        return self.observe(*args)


def once(engine, meter, model, group_size, t, prev):
    # All eight channels are measured, in independently reset groups.
    goals = ((nearest(t*Q, 100),)*8,)
    episodes = [env.Episode(ALL[j:j+group_size], goals, nearest(prev*Q, 100))
                for j in range(0, N, group_size)]
    return [row[0] for row in env.replay(engine, meter, model, episodes)[0]]


def missing_input(row, obs):
    a, b, d, _ = row
    _, prev, command, out = obs
    require(0 < out < Q, "saturation")
    return nearest(command*S-a*out-b*(Q-prev)-d*Q, Q)


def first_probe(engine, meter, endpoint):
    design = [once(engine, meter, env.START, 1, t, p)
              for t, p in ((25, 25), (25, 75), (68, 25))]
    rows = tuple(env.propose(x, env.START[i], False)
                 for i, x in enumerate(zip(*design, strict=True)))
    require(all(env.new_field(row) for row in rows), "invalid inverse")
    obs = (once(engine, meter, rows, 8, 52, 50) if endpoint else
           once(engine, meter, rows, 4, 47, 50))
    f = tuple(missing_input(row, o) for row, o in zip(rows, obs, strict=True))
    signal = (nearest(sum(nearest(abs(fi)*DEN, row[0]) for fi, row in zip(f, rows)), N)
              if endpoint else nearest(sum(map(abs, f))*DEN, S*N))
    require(meter.observations == 32, "pilot sample accounting")
    return rows, f, signal


def fit(engine, meter, pilot, action, endpoint):
    # Lagrange interpolation of the missing input at loads 0, 3/7 and 1.
    rows, first, _ = pilot
    middle, full = (None, first) if endpoint else (first, None)
    if action == FULL:
        obs = (once(engine, meter, rows, 4, 47, 50) if endpoint else
               once(engine, meter, rows, 8, 52, 50))
        second = tuple(missing_input(row, o) for row, o in zip(rows, obs, strict=True))
        if endpoint:
            middle = second
        else:
            full = second
    bank = {}
    for e in range(1, 8):
        fitted = []
        for i, (a, b, d, _) in enumerate(rows):
            # Effective c multiplies e/7 in the existing HIA adapter.
            # If e=3, c*e/7 reconstructs the middle observation.
            c = (full[i] if middle is None else nearest(7*middle[i], 3) if full is None else
                 nearest(7*(7-e)*middle[i] + 3*(e-3)*full[i], 12))
            row = (a, b, d, c, 1)
            if not env.new_field(row):
                return None
            fitted.append(row)
        bank[e] = tuple(fitted)
    return bank


def challenge(seed, training):
    rng = Random(seed)
    episodes = []
    # Different target values, active sets and dynamic trajectories from probes.
    for count in ((3, 5, 7, 8) if training else (2, 3, 5, 6, 7, 8)):
        active = tuple(sorted(rng.sample(ALL, count)))
        goals = tuple(tuple(rng.randint(Q//4+1, 67*Q//100) for _ in ALL)
                      for _ in range(4 if training else 8))
        episodes.append(env.Episode(active, goals, rng.randint(Q//4, 3*Q//4)))
    return episodes


def evaluate(engine, observe, bank, episodes):
    # The qualification authority sees the new plant's response, never its
    # parameters. Its output cannot alter weights on the withheld panels.
    if bank is None:
        return dict(passed=False, passed_episodes=0, episodes=len(episodes),
                    refused=True, worst_ppm=None, audit_observations=0)
    meter = Meter(observe)
    passed, worst = 0, 0
    for ep in episodes:
        traces, success = env.replay(engine, meter, bank[len(ep.active)-1], (ep,))
        worst = max(worst, max(abs(t-y) for row in traces for t, _, _, y in row))
        passed += success
    return dict(passed=passed == len(episodes), passed_episodes=passed, episodes=len(episodes),
                refused=False, worst_ppm=nearest(DEN*worst, Q),
                audit_observations=meter.observations)


def context(signal, endpoint):
    return sum(signal >= cut for cut in (ENDPOINT_BINS if endpoint else BINS))


class Policy:
    """One direct-edit pair of Q38 value weights per observable context."""

    def __init__(self):
        self.fields = [[S//2, S//2] for _ in range(WIDTH)]
        self.count = [[0, 0] for _ in range(WIDTH)]
        self.wins = [[0, 0] for _ in range(WIDTH)]

    def pick(self, engine, k, explore=False):
        # Export 14 independently written HIA scores. Only the active pair
        # receives unit input. Exploration tests each arm once per context.
        x = tuple(Q*int(i == k) for i in range(32))
        rows = tuple((j, j, field, 0, 0) for j in range(WIDTH)
                     for field in self.fields[j]) + ((0, 0, 0, 0, 0),)*(20-2*WIDTH)
        y, _ = engine.step(x, rows, ZERO)
        require(y[2*k:2*k+2] == tuple(q*Q//S for q in self.fields[k]),
                "HIA policy score mismatch")
        if explore and 0 in self.count[k]:
            return FULL if self.count[k][FULL] == 0 else CHEAP
        return CHEAP if y[2*k] > y[2*k+1] else FULL

    def update(self, k, action, passed, observations):
        # Only one chosen arm is updated. A rejected controller earns zero.
        # Charge 1/128 of an all-success reward per measurement beyond 32.
        require(observations in (32, 40), "sample cost")
        self.count[k][action] += 1
        self.wins[k][action] += int(passed)
        self.fields[k][action] = nearest(
            S*self.wins[k][action]*(128 - (observations-32)),
            128*self.count[k][action])


def plants(seed, ranges, per_family):
    rng = Random(seed)
    tasks = [(seed*1000+family*100+j, rng.randint(lo, hi), family)
             for family, (lo, hi) in enumerate(ranges) for j in range(per_family)]
    rng.shuffle(tasks)
    return tasks


def learn(engine, endpoint):
    policy = Policy()
    history = []
    for seed, curvature, _ in plants(21440 if endpoint else 7303, [(0, 2500), (8500, 15500), (31000, 49000)], 40):
        observe = simulator(seed, curvature, endpoint=endpoint)
        meter = Meter(observe)
        pilot = first_probe(engine, meter, endpoint)
        k = context(pilot[2], endpoint)
        action = policy.pick(engine, k, True)
        bank = fit(engine, meter, pilot, action, endpoint)
        audit = evaluate(engine, observe, bank, challenge(1_000_000+seed, True))
        policy.update(k, action, audit["passed"], meter.observations)
        history.append((k, action, int(audit["passed"]), meter.observations,
                        audit["audit_observations"], policy.fields[k][action]))
    return policy, history


def panel(engine, policy, tasks, alias, endpoint):
    data = []
    frozen = env.identity(vars(policy))
    for seed, curvature, family in tasks:
        observe = simulator(seed, curvature, alias, endpoint)
        episodes = challenge(9_000_000+seed, False)
        row = dict(seed=seed, family=family, results={})
        for arm in ARMS:
            meter = Meter(observe)
            pilot = first_probe(engine, meter, endpoint)
            k = context(pilot[2], endpoint)
            if arm == "fixed_linear":
                action = CHEAP
            elif arm == "fixed_quadratic":
                action = FULL
            elif arm == "manual":
                action = int(pilot[2] >= (68000 if endpoint else 18000))
            elif arm == "reset":
                action = Policy().pick(engine, k)
            else:
                action = policy.pick(engine, k)
                row.update(signal=pilot[2], context=k, pilot_digest=env.identity(pilot))
            bank = fit(engine, meter, pilot, action, endpoint)
            audit = evaluate(engine, observe, bank, episodes)
            row["results"][arm] = dict(action=action, samples=meter.observations, **audit)
        data.append(row)
    require(env.identity(vars(policy)) == frozen, "test contaminated training state")
    return data


def summary(data):
    result = {}
    for arm in ARMS:
        values = [row["results"][arm] for row in data]
        sample_count = sum(r["samples"] for r in values)
        baseline = 40*len(values)
        result[arm] = dict(plants=len(values), all_episodes_passed=sum(r["passed"] for r in values),
            episodes=sum(r["episodes"] for r in values),
            successes=sum(r["passed_episodes"] for r in values),
            refusals=sum(r["refused"] for r in values), calibration_observations=sample_count,
            audit_observations=sum(r["audit_observations"] for r in values),
            short_plans=sum(r["action"] == CHEAP for r in values),
            percent_fewer_calibration=round(100*(1-sample_count/baseline), 3))
    return result


def experiment(endpoint):
    engine = h.CarryNative()
    policy, history = learn(engine, endpoint)
    training_calls = engine.calls
    tasks = plants(44921 if endpoint else 9317, [(3500, 7000), (18000, 27000), (50000, 60000)], 24)
    test = panel(engine, policy, tasks, False, endpoint)
    # Paired diagnostic shift on the same low-curvature plants. This is NOT
    # an additional independent sample. The pilot must be exactly unchanged.
    shifted = panel(engine, policy, [t for t in tasks if t[2] == 0], True, endpoint)
    prior = {r["seed"]:r for r in test}
    for r in shifted:
        old = prior[r["seed"]]
        require(r["pilot_digest"] == old["pilot_digest"], "alias pilot mismatch")
    return dict(schema="hepta.pressure.probe-policy.q38.v1", backend=engine.backend,
        native_calls=engine.calls, training_native_calls=training_calls,
        elf_sha256=h.ELF, assembly_sha256=h.ASSEMBLY,
        training_cost=dict(plants=len(history), calibration=sum(x[3] for x in history),
                           outcomes=sum(x[4] for x in history), passed=sum(x[2] for x in history)),
        history_columns=["bin", "action", "success", "calibration", "outcome", "weight_q38"],
        history=history, frozen_policy=vars(policy), bins_ppm=ENDPOINT_BINS if endpoint else BINS,
        withheld=summary(test), withheld_by_family=[summary([r for r in test if r["family"] == i])
                                                     for i in range(3)], paired_shift=summary(shifted),
        outcomes=[[r["seed"], r["family"], r["signal"], r["results"]["learned"]["action"],
                  *[r["results"][a]["passed_episodes"] for a in ARMS]] for r in test+shifted],
        outcome_columns=["seed", "family_index", "signal_ppm", "chosen_action", *ARMS],
        same_pilot_exact=len(shifted))


def run():
    return dict(initial_middle_probe=experiment(False), revised_endpoint_probe=experiment(True))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
