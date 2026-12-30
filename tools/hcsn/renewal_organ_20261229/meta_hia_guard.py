"""Fresh-seed, costed sentinel extension to meta_hia.py. No further fitting."""
import json
from pathlib import Path
from random import Random

if __package__:
    from . import meta_hia as m
else:
    import meta_hia as m

env, h = m.env, m.h
PIN = "49c20646108447a79bbcc78834525a4414d8931b8f1de6df221e2e7df5dbf133"
ARMS = ("always_full", "manual", "learned", "manual_sentinel",
        "learned_sentinel", "learned_staggered")
MODES = ("ordinary", "global_shift", "partial_shift")


def policy_snapshot():
    data = json.loads(Path(__file__).with_name("meta_hia.json").read_text())
    state = data["revised_endpoint_probe"]["frozen_policy"]
    m.require(env.identity(state) == PIN, "unexpected policy")
    policy = m.Policy()
    policy.fields, policy.count, policy.wins = state["fields"], state["count"], state["wins"]
    return policy


def plant(seed, curvature, mode):
    normal = m.simulator(seed, curvature, endpoint=True)
    shifted = m.simulator(seed, curvature, alias=True, endpoint=True)
    if mode == "ordinary":
        return normal
    if mode == "global_shift":
        return shifted
    if mode != "partial_shift":
        raise ValueError("unknown pressure fixture")
    # A hidden change on channels 2-7 evades a fixed sentinel on 0-1.
    def partial(i, *args):
        return (normal if i < 2 else shifted)(i, *args)
    return partial


def sentinel(engine, meter, pilot, pair):
    """A single two-channel step. Both outputs are charged to the arm."""
    rows, upper, _ = pilot
    ep = env.Episode(pair, ((m.nearest(49*m.Q, 100),)*m.N,), m.Q//2)
    data = env.replay(engine, meter, rows, (ep,))[0]
    residuals = []
    for i in pair:
        f = m.missing_input(rows[i], data[i][0])
        residuals.append(abs(f - m.nearest(upper[i], 7)))
    # Absolute discrepancy in command units, independent of plant identity.
    return max(residuals)*1000 > 3*m.S


def execute(engine, observe, policy, arm, scheduled_pair, evaluation):
    meter = m.Meter(observe)
    pilot = m.first_probe(engine, meter, True)
    if arm == "always_full":
        action = m.FULL
    elif arm.startswith("manual"):
        action = int(pilot[2] >= 68000)
    else:
        action = policy.pick(engine, m.context(pilot[2], True))
    check = action == m.CHEAP and arm.endswith(("sentinel", "staggered"))
    upgraded = False
    if check:
        pair = scheduled_pair if arm.endswith("staggered") else (0, 1)
        upgraded = sentinel(engine, meter, pilot, pair)
        if upgraded:
            action = m.FULL
    controller = m.fit(engine, meter, pilot, action, True)
    m.require(meter.observations == 32 + 8*action + 2*check, "uncharged diagnostic")
    score = m.evaluate(engine, observe, controller, evaluation)
    return dict(calibration=meter.observations, tested=check, upgraded=upgraded,
                action=action, pilot_id=env.identity(pilot), **score)


def summarize(rows, arms=ARMS):
    out = {}
    for arm in arms:
        values = [r[arm] for r in rows]
        cost = sum(v["calibration"] for v in values)
        out[arm] = dict(plants=len(values), plants_passed=sum(v["passed"] for v in values),
                        episodes=sum(v["episodes"] for v in values),
                        episodes_passed=sum(v["passed_episodes"] for v in values),
                        refused=sum(v["refused"] for v in values),
                        paired_checks=sum(v["tested"] for v in values),
                        escalations=sum(v["upgraded"] for v in values),
                        maximum_calibration=max(v["calibration"] for v in values),
                        calibration=cost, audit=sum(v["audit_observations"] for v in values),
                        calibration_percent_saved=round(100*(1-cost/(40*len(values))), 3))
    return out


def run():
    engine = h.CarryNative()
    policy = policy_snapshot()
    # New control coefficients, new challenges and an independent probe schedule.
    tasks = m.plants(66381, [(3000, 8000), (17000, 24000), (47500, 59500)], 24)
    rng = Random(7431)
    rows = {key: [] for key in MODES}
    observations = []
    for seed, curvature, family in tasks:
        scheduled_pair = tuple(sorted(rng.sample(m.ALL, 2)))
        evaluation = m.challenge(seed+8_765_432, False)
        pilots = set()
        for mode in MODES:
            observe = plant(seed, curvature, mode)
            measures = {arm: execute(engine, observe, policy, arm, scheduled_pair,
                                     evaluation) for arm in ARMS}
            pilots.update(rec["pilot_id"] for rec in measures.values())
            rows[mode].append(measures)
            observations.append([seed, family, mode, scheduled_pair,
                                 *[[rec["calibration"], rec["passed_episodes"]]
                                   for rec in measures.values()]])
        m.require(len(pilots) == 1, "paired plant mandatory observations differ")
    m.require(env.identity(vars(policy)) == PIN, "controller changed after freeze")
    return dict(schema="hepta.pressure.sentinel.q38.v1", backend=engine.backend,
                native_calls=engine.calls, elf_sha256=h.ELF, assembly_sha256=h.ASSEMBLY,
                second_order_state=PIN, distinct_base_plants=len(tasks),
                additional_outer_policy_training=0, mandatory_observations_match=True,
                summaries={mode: summarize(rows[mode]) for mode in MODES},
                observation_columns=["seed", "family", "condition", "staggered_pair",
                                     *[arm+" [calibration, passed episodes]" for arm in ARMS]],
                observations=observations)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
