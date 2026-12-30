"""Fresh pressure panel: recycle a staggered sentinel as an interpolation node."""
import json
from random import Random

if __package__:
    from . import meta_hia_guard as guard
else:
    import meta_hia_guard as guard

m, env, h = guard.m, guard.env, guard.h
MODES = guard.MODES + ("one_channel_shift",)
ARMS = ("always_full", "learned", "retry_two", "reuse_two", "reuse_four")


def read_subset(engine, meter, pilot, subset):
    rows, upper, _ = pilot
    ep = env.Episode(subset, ((m.nearest(49*m.Q, 100),)*m.N,), m.Q//2)
    traces = env.replay(engine, meter, rows, (ep,))[0]
    return {i: (len(subset)-1, m.missing_input(rows[i], traces[i][0])) for i in subset}


def interpolated(rows, upper, subset_values):
    bank = {}
    for e in range(1, 8):
        controls = []
        for i, (a, b, d, _) in enumerate(rows):
            t, f = subset_values[i]
            # Samples at 0, t/7 and 1, effective coefficient multiplies e/7.
            coeff = m.nearest(7*(7-e)*f + t*(e-t)*upper[i], t*(7-t))
            row = (a, b, d, coeff, 1)
            if not env.new_field(row):
                return None
            controls.append(row)
        bank[e] = tuple(controls)
    return bank


def execute(engine, observe, policy, arm, order, evaluation):
    meter = m.Meter(observe)
    pilot = m.first_probe(engine, meter, True)
    rows, upper, signal = pilot
    action = policy.pick(engine, m.context(signal, True))
    if arm == "always_full":
        action = m.FULL
    checked = action == m.CHEAP and arm not in ("learned", "always_full")
    upgrade = False
    size = 4 if arm == "reuse_four" else 2
    if checked:
        seen = read_subset(engine, meter, pilot, order[:size])
        upgrade = max(abs(f-m.nearest(upper[i]*t, 7))
                      for i, (t, f) in seen.items()) * 1000 > 3*m.S
    if upgrade and arm.startswith("reuse"):
        rest = read_subset(engine, meter, pilot, order[size:])
        m.require(not set(rest) & set(seen), "repeated channel")
        controller = interpolated(rows, upper, {**seen, **rest})
    else:
        controller = m.fit(engine, meter, pilot, m.FULL if upgrade else action, True)
    expected = 32+8*action
    if checked:
        expected += size
        if upgrade:
            expected += 8 if arm == "retry_two" else 8-size
    m.require(meter.observations == expected, "measurement accounting")
    score = m.evaluate(engine, observe, controller, evaluation)
    return dict(calibration=meter.observations, tested=checked, upgraded=upgrade,
                pilot_id=env.identity(pilot), **score)


def plant(seed, curvature, mode):
    if mode != "one_channel_shift":
        return guard.plant(seed, curvature, mode)
    baseline = guard.plant(seed, curvature, "ordinary")
    shifted = guard.plant(seed, curvature, "global_shift")
    def sparse(i, *args):
        return (shifted if i == 7 else baseline)(i, *args)
    return sparse


def run():
    engine = h.CarryNative()
    policy = guard.policy_snapshot()
    tasks = m.plants(78391, [(3000, 8000), (17000, 24000), (47500, 59500)], 24)
    rng = Random(97531)
    rows = {key: [] for key in MODES}
    observations = []
    for seed, curvature, family in tasks:
        order = tuple(rng.sample(m.ALL, m.N))
        evaluation = m.challenge(seed+8_765_432, False)
        pilots = set()
        for mode in MODES:
            observe = plant(seed, curvature, mode)
            measures = {arm: execute(engine, observe, policy, arm, order, evaluation)
                        for arm in ARMS}
            pilots.update(rec["pilot_id"] for rec in measures.values())
            rows[mode].append(measures)
            observations.append([seed, family, mode, order[:4],
                                 *[[rec["calibration"], rec["passed_episodes"]]
                                   for rec in measures.values()]])
        m.require(len(pilots) == 1, "paired plant mandatory observations differ")
    m.require(env.identity(vars(policy)) == guard.PIN, "changed policy")
    return dict(schema="hepta.pressure.probe-reuse.q38.v1", backend=engine.backend,
                native_calls=engine.calls, elf_sha256=h.ELF, assembly_sha256=h.ASSEMBLY,
                second_order_state=guard.PIN, distinct_base_plants=len(tasks),
                additional_outer_policy_training=0, mandatory_observations_match=True,
                summaries={mode: guard.summarize(rows[mode], ARMS) for mode in MODES},
                observation_columns=["seed", "family", "condition", "first_four",
                                    *[arm+" [calibration, passed episodes]" for arm in ARMS]],
                observations=observations)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
