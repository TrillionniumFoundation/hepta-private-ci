"""Independent outward-decimal readback of the fixed normalized stored law.

The native program never receives the historical graph. This reader uses its
states/edges only after execution to check full causal coverage and fee words.
It reconstructs normalized probabilities from the original F64 T/C bytes,
not from native probability bands or the historical raw-law values.
"""

from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
import hashlib
import json
import math
import struct
import time


PRECISION = 100
DOWN = Context(prec=PRECISION, rounding=ROUND_FLOOR, Emin=-999999, Emax=999999)
UP = Context(prec=PRECISION, rounding=ROUND_CEILING, Emin=-999999, Emax=999999)


def point(value):
    if isinstance(value, float):
        assert math.isfinite(value)
        value = Decimal.from_float(value)
    else:
        value = Decimal(value)
    return value, value


ZERO, ONE, HALF = point(0), point(1), point("0.5")


def add(a, b):
    return DOWN.add(a[0], b[0]), UP.add(a[1], b[1])


def sub(a, b):
    return DOWN.subtract(a[0], b[1]), UP.subtract(a[1], b[0])


def mul(a, b):
    return (min(DOWN.multiply(x, y) for x in a for y in b),
            max(UP.multiply(x, y) for x in a for y in b))


def positive_mul(a, b):
    assert a[0] >= 0 and b[0] >= 0
    return DOWN.multiply(a[0], b[0]), UP.multiply(a[1], b[1])


def div(a, b):
    assert b[0] > 0
    return mul(a, (DOWN.divide(Decimal(1), b[1]), UP.divide(Decimal(1), b[0])))


def total(values):
    answer = ZERO
    for value in values:
        answer = add(answer, value)
    return answer


def normalized(values):
    denominator = total(values)
    return [div(value, denominator) for value in values]


def encode_band(value):
    return [str(x) for x in value]


def words(hexadecimal, count):
    raw = bytes.fromhex(hexadecimal)
    assert len(raw) == count * 8
    values = list(struct.unpack("<" + "d" * count, raw))
    assert all(math.isfinite(value) for value in values)
    return values


def fword(value):
    return struct.pack("<d", value).hex()


def native_band(hexadecimal, declared=None):
    values = words(hexadecimal, 2)
    assert values[0] <= values[1]
    if declared is not None:
        assert [fword(x) for x in values] == [fword(x) for x in declared]
    return Decimal.from_float(values[0]), Decimal.from_float(values[1])


def enclosed(inner, outer):
    assert outer[0] <= inner[0] <= inner[1] <= outer[1], (inner, outer)


def tagged(value):
    if isinstance(value, float):
        return ["f64", fword(value)]
    if isinstance(value, dict):
        return {key: tagged(item) for key, item in value.items()}
    if isinstance(value, list):
        return [tagged(item) for item in value]
    return value


def state_key(state):
    return json.dumps(tagged(state), sort_keys=True, separators=(",", ":"))


def chosen(scores, mask):
    assert mask[0]
    best = 0
    for index in range(1, 6):
        if mask[index] and scores[index] > scores[best]:
            best = index
    return best


class Law:
    def __init__(self, model, public, deadline):
        self.public, self.deadline = public, deadline
        assert model["fit"] == 53 and model["head_dimensions"] == [85, 48, 4]
        self.coords = model["coordinates"]
        self.transition = []
        for dt, drive in zip(public["duration"], public["drive"]):
            matches = [item for item in model["core"]["tables"]
                       if fword(item["dt"]) == fword(dt) and item["drive"] == drive]
            assert len(matches) == 1
            matrix = matches[0]["matrix"]
            assert len(matrix) == 33 and all(len(row) == 33 for row in matrix)
            self.transition.append([normalized([point(x) for x in row]) for row in matrix])
        confusion = [normalized([point(x) for x in row]) for row in model["confusion"]]
        self.emissions = []
        for reliability in public["reliability"]:
            r, complement = point(reliability), sub(ONE, point(reliability))
            pairs = [[add(positive_mul(r, confusion[sign][y]),
                          positive_mul(complement, confusion[1-sign][y]))
                      for y in range(2)] for sign in range(2)]
            self.emissions.append([pairs[int(x > 0)] for x in self.coords])
        prior = [ZERO] * 33
        for sign in (-1, 1):
            positions = [i for i in range(31) if self.coords[i] == sign * public["prior_distance"]]
            assert len(positions) == 1, "fixed fixture prior must be an exact stored grid point"
            prior[positions[0]] = add(prior[positions[0]], HALF)
        self.cache = {(0, ()): prior}

    def check(self):
        assert time.monotonic() < self.deadline, "readback cooperative deadline"

    def step(self, mass, tick):
        self.check()
        matrix = self.transition[tick]
        return [total(positive_mul(value, matrix[i][j]) for i, value in enumerate(mass))
                for j in range(33)]

    def mass(self, tick, history):
        self.check()
        key = (tick, history)
        if key in self.cache:
            return self.cache[key]
        assert tick > 0 and all(1 <= t <= tick and y in (0, 1) for t, y in history)
        prefix = tuple((t, y) for t, y in history if t < tick)
        mass = self.step(self.mass(tick-1, prefix), tick-1)
        observations = [y for t, y in history if t == tick]
        assert len(observations) <= 1
        if observations:
            mass = normalized([positive_mul(value, self.emissions[tick-1][i][observations[0]])
                               for i, value in enumerate(mass)])
        self.cache[key] = mass
        return mass

    def endpoint(self, history):
        return total(value for value, x in zip(self.mass(6, history), self.coords) if x > 0)

    def branches(self, state):
        history = tuple((o["observation_tick"], o["observation"]) for o in state["history"])
        next_mass = self.step(self.mass(state["tick"], history), state["tick"])
        emissions = self.emissions[state["tick"]]
        predictive = [total(positive_mul(value, emissions[i][y])
                            for i, value in enumerate(next_mass)) for y in range(2)]
        failure = point(self.public["failure_probability"])
        success = sub(ONE, failure)
        return failure, positive_mul(success, predictive[0]), positive_mul(success, predictive[1])


def verify_world(model, public, historical, audit, native_quality, deadline):
    rows = audit["rows"]
    assert len(rows) == len(historical["states"]) == native_quality["states_enumerated"]
    old_map = {state_key(state): i for i, state in enumerate(historical["states"])}
    new_map = {state_key(row["state"]): i for i, row in enumerate(rows)}
    assert len(old_map) == len(new_map) == len(rows) and set(old_map) == set(new_map)
    law = Law(model, public, deadline)
    endpoints, probability_rows, decisions = [], [], []
    swapped = gates = branch_count = 0
    for i, row in enumerate(rows):
        law.check()
        state = row["state"]
        key_bytes = bytes.fromhex(row["state_key_hex"])
        assert json.loads(key_bytes) == state and hashlib.sha256(key_bytes).hexdigest() == row["state_sha256"]
        assert row["native_state_index"] == i
        old_i = old_map[state_key(state)]
        assert row["legal"] == historical["masks"][old_i]
        assert row["native_body_call_indicator"] == 1 and row["native_additional_head_call_indicator"] == 0
        before, after = words(row["baseline_scores_f64_le_hex"], 6), words(row["candidate_scores_f64_le_hex"], 6)
        old, new = chosen(before, row["legal"]), chosen(after, row["legal"])
        assert (old, new) == (row["baseline_action"], row["candidate_action"])
        history = tuple((o["observation_tick"], o["observation"]) for o in state["history"])
        posterior = law.endpoint(history)
        endpoints.append(posterior)
        native_endpoint = native_band(row["verifier_endpoint_f64_le_hex"], row["verifier_endpoint"])
        enclosed(posterior, native_endpoint)
        eligible = old in (4, 5) and before[4] != before[5]
        assert row["policy_gate_eligible"] == row["actual_policy_endpoint_calls"] == int(eligible)
        assert row["actual_verifier_endpoint_calls"] == 1 and row["shared_endpoint_reuse_count"] == 0
        gates += int(eligible)
        if eligible:
            policy_endpoint = native_band(row["policy_endpoint_f64_le_hex"], row["policy_endpoint"])
            assert policy_endpoint == native_endpoint
            desired = 5 if policy_endpoint[0] > HALF[0] else 4 if policy_endpoint[1] < HALF[0] else old
        else:
            assert row["policy_endpoint"] is None and row["policy_endpoint_f64_le_hex"] is None
            desired = old
        expected = list(before)
        if desired != old:
            expected[4], expected[5] = expected[5], expected[4]
            assert (old, desired) in ((4, 5), (5, 4))
            assert posterior[0] > HALF[0] if desired == 5 else posterior[1] < HALF[0]
        assert [fword(x) for x in after] == [fword(x) for x in expected]
        assert new == desired and row["swapped"] == (new != old)
        swapped += int(new != old)
        decisions.append((old, new))
        native_edges = row["branches"]
        old_edges = [(a+1, state_key(historical["states"][edge[1]]), fword(edge[2]))
                     for a, edges in enumerate(historical["edges"][old_i]) for edge in edges]
        observed_edges = [(edge["action"], state_key(rows[edge["next_native_state_index"]]["state"]),
                           edge["fee_f64_le_hex"]) for edge in native_edges]
        assert sorted(old_edges) == sorted(observed_edges), "full causal support or fee word changed"
        probability = []
        due_cache = None
        for edge in native_edges:
            action, target = edge["action"], edge["next_native_state_index"]
            following = rows[target]["state"]
            assert following["tick"] == state["tick"] + 1
            pending = ({"due_tick": state["tick"] + public["read_delay"][state["tick"]]}
                       if action == 2 else state["pending"])
            due = pending is not None and pending["due_tick"] == state["tick"] + 1
            if not due:
                band = ONE
                assert following["history"] == state["history"]
            else:
                if due_cache is None:
                    due_cache = law.branches(state)
                if following["history"] == state["history"]:
                    assert following["broken"]
                    band = due_cache[0]
                else:
                    assert following["history"][:-1] == state["history"]
                    band = due_cache[following["history"][-1]["observation"] + 1]
            enclosed(band, native_band(edge["normalized_probability_f64_le_hex"], edge["normalized_probability"]))
            probability.append((action, target, band, point(words(edge["fee_f64_le_hex"], 1)[0])))
            branch_count += 1
        probability_rows.append(probability)
    order = sorted(range(len(rows)), key=lambda i: rows[i]["state"]["tick"], reverse=True)
    baseline, candidate, delta = [[ZERO] * len(rows) for _ in range(3)]
    def value(i, action, values):
        if action == 0:
            return ZERO
        if action in (4, 5):
            positive = sub(mul(point(2), endpoints[i]), ONE)
            return positive if action == 5 else sub(ZERO, positive)
        return total(mul(p, sub(values[target], fee))
                     for a, target, p, fee in probability_rows[i] if a == action)
    for i in order:
        old, new = decisions[i]
        baseline[i], candidate[i] = value(i, old, baseline), value(i, new, candidate)
        if old in (0, 4, 5):
            if old == new:
                delta[i] = ZERO
            else:
                margin = sub(endpoints[i], HALF) if new == 5 else sub(HALF, endpoints[i])
                assert margin[0] > 0
                delta[i] = mul(point(4), margin)
        else:
            assert old == new
            delta[i] = total(positive_mul(p, delta[target])
                             for a, target, p, fee in probability_rows[i] if a == old)
        independent = sub(candidate[i], baseline[i])
        assert max(delta[i][0], independent[0]) <= min(delta[i][1], independent[1])
        assert delta[i][0] >= 0
    assert rows[0]["state"]["tick"] == 0 and not rows[0]["state"]["history"]
    native_root = tuple(Decimal.from_float(native_quality["root_gross_gain"][key]) for key in ("lo", "hi"))
    enclosed(delta[0], native_root)
    assert native_quality["changed_actions"] == swapped and native_quality["actual_policy_endpoint_calls"] == gates
    assert native_quality["actual_verifier_endpoint_calls"] == len(rows)
    assert native_quality["changed_stop_or_continuation_actions"] == 0
    assert native_quality["all_state_gross_noninferiority"] and native_quality["closed_nonnegative_delta_proof"]
    return {"states":len(rows),"all_historical_full_states_and_fee_words_match":True,
            "independent_endpoint_bands_contained":len(rows),"independent_branch_bands_contained":branch_count,
            "all_state_gross_delta_nonnegative":True,"swapped_terminal_actions":swapped,
            "policy_endpoint_calls":gates,"verifier_endpoint_calls":len(rows),
            "root_baseline":encode_band(baseline[0]),"root_candidate":encode_band(candidate[0]),
            "root_delta":encode_band(delta[0]),"posterior_cache_entries":len(law.cache)}, delta[0]
