"""Delayed, costed self-calibration of an eight-channel synthetic pressure bank.

The tested controller sees only delayed diagnostic observations. All scored task
outcomes are sealed from the controller. A simulated instrument reset separates
one-step trials. No device interfaces or gradient training are used.
"""
from itertools import combinations
import json
from random import Random

if __package__:
    from . import meta_hia as m
else:
    import meta_hia as m

h, env = m.h, m.env
ALL, N, Q, S = m.ALL, m.N, m.Q, m.S
require, nearest = m.require, m.nearest
DEADLINE, ROUNDS = 6, 24
ARMS = ("frozen", "fixed_pair", "random_pair", "round_robin", "deadline",
        "full", "deadline_no_order")
# Grouping depends only on the announced upper latency, never on the plant.
PARTS = {1: (4, 4), 2: (4, 4), 3: (2, 3, 3), 4: (2, 2, 2, 2),
         5: (2, 2, 2, 2), 6: (2, 2, 2, 2)}


def partition(arm, delay, seed):
    window = (max(1, DEADLINE-delay) if arm.startswith("deadline")
              else 1 if arm == "full" else 4)
    if arm == "confirmed":
        require(delay == 2, "confirmation profile requires latency bound 2")
        window = 2
    order = list(ALL)
    Random(1471+seed).shuffle(order)
    groups = [[] for _ in range(window)]
    if arm in ("matched", "confirmed"):
        require(delay == 2, "matched-load study requires latency bound 2")
        groups[0].append(tuple(order[:4]))
        groups[window//2].append(tuple(order[4:]))
        return groups
    offset = 0
    for j, size in enumerate(PARTS[window]):
        groups[j % window].append(tuple(order[offset:offset+size]))
        offset += size
    require(offset == N, "partition")
    return groups


def schedule(arm, windows, tick, rng):
    if arm == "frozen":
        return []
    if arm == "fixed_pair":
        return [(0, 1)]
    if arm == "random_pair":
        return [tuple(rng.sample(ALL, 2))]
    return windows[tick % len(windows)]


def physical(seed, family, victim, amplitude, clock):
    """Independent observer. Hidden arguments are never passed to the policy."""
    rng = Random(198723+seed)
    base = m.simulator(seed, rng.randint(2000, 14500), endpoint=True)
    def observe(i, command, prev, e):
        value = base(i, command, prev, e)
        if i != victim or not clock[0]:
            return value
        # The cubic alternative is identical at e=1, invisible to pair probes.
        shape = (e-1 if family == "blind_node" else 2)
        return max(0, min(Q, value-nearest(Q*amplitude*e*(7-e)*shape, 98*m.DEN)))
    return observe


def measure(engine, observe, pilot, group):
    """Return actual inverse residuals on the probed subset, one cost per output."""
    ep = env.Episode(group, ((nearest(49*Q, 100),)*N,), Q//2)
    traces = env.replay(engine, observe, pilot[0], (ep,))[0]
    return [(i, len(group)-1, m.missing_input(pilot[0][i], traces[i][0])) for i in group]


def propose(pilot, i, node, f):
    """Direct Q38 update for the four-active-channel task (e=3).

    Interpolate the observed missing command at loads 0, node/7 and 1.
    The HIA holder multiplies the returned coefficient by e/7.
    """
    rows, upper, _ = pilot
    a, b, d, _ = rows[i]
    c = nearest(28*f + node*(3-node)*upper[i], node*(7-node))
    row = (a, b, d, c, 1)
    require(env.new_field(row), "outside the guarded Q38 profile")
    return row


class Observer:
    """Versioned row editor, isolated from all scored task results."""

    def __init__(self, pilot, anchors, ordered, confirm):
        self.pilot = pilot
        self.reference = {i:(node, f) for i, node, f in anchors}
        self.model = [None]*N
        for i, node, f in anchors:
            self.model[i] = propose(pilot, i, node, f)
        self.latest = [-1]*N
        self.ordered = ordered
        self.events = []
        self.confirm = confirm
        self.last_positive = [None]*N
        self.writes = []
        self.stale = self.changed = 0

    def report(self, tick, acquired, observations):
        for i, node, f in observations:
            if acquired <= self.latest[i]:
                self.stale += 1
                if self.ordered:
                    continue
            prev_node, old_f = self.reference[i]
            require(prev_node == node, "incompatible diagnostic coordinate")
            draft = propose(self.pilot, i, node, f)
            self.latest[i] = acquired
            if old_f != f:
                self.events.append((tick, acquired, i))
                if self.confirm:
                    previous = self.last_positive[i]
                    self.last_positive[i] = (acquired, f)
                    if (previous is None or previous[1] != f or
                            acquired-previous[0] < 2):
                        continue
            else:
                self.last_positive[i] = None
            if draft != self.model[i]:
                self.changed += 1
                self.model[i] = draft
                self.writes.append((tick, acquired, i, old_f != f))


def hidden_fixture(seed, family):
    rng = Random(seed+84531)
    victim = rng.randrange(N)
    onset = rng.randrange(3, 9)
    duration = 2 if family == "pulse" else 10
    amplitude = rng.randint(94000, 112000)
    return victim, onset, duration, amplitude


def one(engine, seed, family, delay, arm):
    victim, onset, duration, strength = hidden_fixture(seed, family)
    drift = [False]
    source = physical(seed, family, victim, strength, drift)
    probes = m.Meter(source)
    pilot = m.first_probe(engine, probes, True)
    plan = partition(arm, delay, seed)
    anchors = [record for groups in plan for group in groups
               for record in measure(engine, probes, pilot, group)]
    require(probes.observations == 40, "baseline accounting")
    editor = Observer(pilot, anchors, ordered=arm != "deadline_no_order",
                      confirm=arm == "confirmed")
    queued = [[] for _ in range(ROUNDS+delay+1)]
    tasks, choices = Random(seed+237), Random(seed+335)
    latencies = Random(seed+741)
    # The evaluator seals target responses. Only the separate probe queue
    # calls editor.report. Task pressure does not seed later diagnostics.
    scored = m.Meter(source)
    good = 0
    drift_good = 0
    after_good = after = 0
    cleared_good = cleared = 0
    bad_ticks = []
    first_hit = None
    in_time = 0
    for tick in range(ROUNDS):
        drift[0] = onset <= tick < onset+duration
        latency = latencies.randint(0, delay) if family == "jitter" else delay
        for group in schedule(arm, plan, tick, choices):
            values = measure(engine, probes, pilot, group)
            queued[tick+latency].append((tick, values))
        for acquired, records in queued[tick]:
            editor.report(tick, acquired, records)
        if editor.events and first_hit is None:
            first_hit = tick-onset+1
            in_time = int(first_hit <= DEADLINE)
        goals = tuple(tasks.randint(Q//4, 67*Q//100) for _ in ALL)
        initial = tasks.randint(Q//4, 3*Q//4)
        episodes = [env.Episode(group, (goals,), initial) for group in (ALL[:4], ALL[4:])]
        _, passed = env.replay(engine, scored, tuple(editor.model), episodes)
        ok = int(passed == 2)
        good += ok
        if not ok:
            bad_ticks.append(tick-onset)
        if drift[0]:
            drift_good += ok
            if tick-onset+1 >= DEADLINE:
                after_good += ok
                after += 1
        elif tick >= onset+duration:
            cleared_good += ok
            cleared += 1
    require(scored.observations == ROUNDS*N, "sealed observations")
    unsettled = sum(len(vals) for batch in queued[ROUNDS:] for _, vals in batch)
    require(all(i == victim and onset <= acquired < onset+duration
                for _, acquired, i in editor.events), "spurious alarm")
    activations = [t-onset+1 for t, _, _, changed in editor.writes if changed]
    return dict(first=first_hit, timely=in_time, first_write=min(activations, default=None),
                written_timely=int(any(a <= DEADLINE for a in activations)),
                written=int(bool(activations)),
                during=int(first_hit is not None and first_hit <= duration),
                monitoring=probes.observations-40, correct=good,
                active_correct=drift_good, active_steps=duration,
                late_correct=after_good, late_steps=after,
                returned_correct=cleared_good, returned_steps=cleared,
                edits=editor.changed, stale=editor.stale, pending=unsettled,
                bad_relative_ticks=bad_ticks)


def aggregate(records):
    first = [r["first"] for r in records if r["first"] is not None]
    result = dict(plants=len(records), detected=len(first),
                  maximum_observed_detection=max(first, default=None),
                  total_rounds=len(records)*ROUNDS, baseline=40*len(records),
                  sealed_task_outputs=N*ROUNDS*len(records),
                  missed_or_late=len(records)-sum(r["timely"] for r in records))
    for key in ("written", "written_timely", "timely", "during", "monitoring", "correct", "active_correct",
                "active_steps", "late_correct", "late_steps", "returned_correct",
                "returned_steps", "edits", "stale", "pending"):
        result[key] = sum(r[key] for r in records)
    return result


def enumerate_limits():
    results = []
    for d in range(DEADLINE+1):
        window = DEADLINE-d
        groups = partition("deadline", d, 1777)
        # Arbitrary phase of an onset. These times are measured in decisions,
        # counting the first affected decision as one.
        ages = []
        for phase in range(len(groups)):
            for victim in ALL:
                lag = next(j for j in range(len(groups))
                           if any(victim in g for g in groups[(phase+j) % len(groups)]))
                ages.append(1+lag+d)
        require(max(ages) == max(1, window)+d, "attainment")
        results.append(dict(delay=d, window=window,
                   measurements_per_period=sum(len(g) for batch in groups for g in batch),
                   phases_times_victims=len(ages), worst=max(ages), minimum=min(ages),
                   all_timely=all(j <= DEADLINE for j in ages)))
    # Tightness of the lower bound for uniform random k-subsets on one window.
    misses = []
    for k in range(N+1):
        sets = list(combinations(ALL, k))
        counts = [sum(i not in g for g in sets) for i in ALL]
        require(all(x*N == (N-k)*len(sets) for x in counts), "subset identity")
        misses.append([k, counts[0], len(sets)])
    return dict(cyclic=results, uniform_subset_miss_counts=misses)


def confirmation_proof():
    # Every support of fewer than two distinct positive epochs, or with spread
    # below two, can be mimicked by a pulse lasting at most two epochs.
    ok_masks = []
    for mask in range(16):
        sampled = [j for j in range(4) if mask & (1 << j)]
        if sampled and sampled[-1]-sampled[0] >= 2:
            ok_masks.append(mask)
    require(min(i.bit_count() for i in ok_masks) == 2, "mask minimum")
    counts = []
    for phase in (0, 1):
        for channel in ALL:
            groups = partition("confirmed", 2, 2112)
            sampled = [j for j in range(4) if any(channel in g for g in groups[(phase+j)%2])]
            require(len(sampled) == 2 and sampled[1]-sampled[0] == 2, "pairing")
            for start in range(-1, 4):
                require(sum(start <= j < start+2 for j in sampled) <= 1,
                        "pulse mimics persistent")
            counts.append(sampled[1]+1+2)
    return dict(valid_observation_masks=ok_masks, phase_channel_cases=len(counts),
                earliest=min(counts), latest=max(counts))


def run():
    engine = h.CarryNative()
    summary, traces = {}, []
    suites = [("persistent", d) for d in (0, 2, 3, 5, 6)]
    suites += [("jitter", 5), ("pulse", 2), ("blind_node", 2)]
    for j, (family, delay) in enumerate(suites):
        label = f"{family}_d{delay}"
        samples = list(range(893000+j*100, 893000+j*100+16))
        table = {}
        for arm in ARMS:
            records = [one(engine, seed, family, delay, arm) for seed in samples]
            table[arm] = aggregate(records)
            for seed, entry in zip(samples, records, strict=True):
                traces.append([label, seed, arm, entry["first"], entry["monitoring"],
                               entry["stale"], entry["bad_relative_ticks"]])
        summary[label] = table
        if family == "persistent" and delay < DEADLINE:
            require(table["deadline"]["timely"] == len(samples), "coverage bound failed")
    first_calls = engine.calls
    followup = {}
    for j, family in enumerate(("persistent", "pulse", "blind_node", "jitter")):
        table = {}
        for arm in ("frozen", "deadline", "matched", "confirmed", "full"):
            records = [one(engine, seed, family, 2, arm)
                       for seed in range(946000+j*100, 946000+j*100+16)]
            table[arm] = aggregate(records)
        check = table["confirmed"]
        if family == "pulse":
            require(check["written"] == 0, "expired pulse accepted")
        else:
            require(check["written_timely"] == 16, "persistent confirmation failure")
        followup[family] = table
    return dict(schema="hepta.pressure.delayed-cover.v2", backend=engine.backend,
                initial_native_calls=first_calls, followup_native_calls=engine.calls-first_calls,
                confirmation_checks=confirmation_proof(), followup_delay_two=followup,
                native_calls=engine.calls, elf_sha256=h.ELF, assembly_sha256=h.ASSEMBLY,
                deadline=DEADLINE, rounds=ROUNDS, seeds_per_suite=16, proof_checks=enumerate_limits(),
                summaries=summary, trace_columns=["suite", "seed", "arm", "first",
                "monitoring", "stale_reports", "failed_ticks_relative_to_onset"], traces=traces)


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
