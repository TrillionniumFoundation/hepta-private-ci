"""SOURCE_ONLY. Five fixed observable taps; no policy/Oracle/DP or module-time work."""
import json
import struct
from tap_exact import need

TAP_NAMES = ("remaining_ticks", "information_age",
             "completion_next_boundary", "broken_remaining_ticks",
             "remaining_latency_charge")
DEADLINE = 6

class NumberToken(str):
    """An original JSON numeric token, distinguished from original string values."""

def read_world_json(raw):
    def bad(token):
        raise ValueError("nonfinite JSON token: "+token)
    return json.loads(raw, parse_float=NumberToken, parse_constant=bad)

def stored_binary64(value, exact, count):
    """The original JSON-to-F64 interpretation, then independent integer bit decode.
    The future entry must establish the declared Python image and RN environment.
    No public_features/NumPy/Actor is invoked.
    """
    need(type(value) is int or type(value) is NumberToken, "original numeric token")
    if type(value) is int:
        need(abs(value).bit_length() <= 1075, "bounded original integer literal")
    else:
        need(0 < len(value) <= 128, "bounded original F64 token")
    x = float(value)
    word = int.from_bytes(struct.pack("<d", x), "little")
    exponent = (word >> 52) & 2047
    need(exponent != 2047, "finite public scalar")
    if type(value) is int:
        need(int(x) == value, "original integer exactly representable as F64")
    sign = -1 if word >> 63 else 1
    mantissa = word & ((1 << 52)-1)
    if exponent:
        mantissa |= 1 << 52
        shift = exponent-1023-52
    else:
        shift = -1074
    n, d = sign*mantissa, 1
    if shift >= 0:
        n <<= shift
    else:
        d <<= -shift
    q = exact.make(n, d, "public_binary64_decodes", cap=4096)
    count["public_F64_words"] = count.get("public_F64_words", 0)+1
    return q, "%016x" % word

def prepare_public(public, exact, count):
    need(type(public) is dict and public.get("schema") ==
         "joint-current-at-due-fixed-deadline-v1"
         and public.get("deadline") == public.get("target_tick") == DEADLINE,
         "same current-at-due fixed deadline task")
    duration = public["duration"]
    need(type(duration) is list and len(duration) == DEADLINE, "six public durations")
    decoded = [stored_binary64(v, exact, count) for v in duration]
    price, word = stored_binary64(public["latency_price"], exact, count)
    need(price >= 0 and all(0 < v <= 2 for v, _ in decoded),
         "original nonnegative charge and finite duration domain")
    return {"duration": tuple(v for v, _ in decoded), "latency_price": price,
            "source_words": {"duration": [w for _, w in decoded],
                             "latency_price": word}}

def evaluate_taps(public, state, exact, count):
    """Uses tick/history/pending/broken and the public deterministic clock schedule."""
    need(type(state) is dict and state.get("terminal") is False,
         "original nonterminal policy-facing state")
    tick = state["tick"]
    need(type(tick) is int and 0 <= tick <= DEADLINE, "fixed integer tick")
    history = state["history"]
    need(type(history) is list and len(history) <= DEADLINE, "bounded observed history")
    last, seen = 0, set()
    for item in history:
        exact.checkpoint("history_metadata", count.get("history_records", 0))
        need(type(item) is dict, "observation record")
        source, observed = item["source_tick"], item["observation_tick"]
        need(type(source) is int and type(observed) is int
             and 0 <= source < observed <= tick and observed not in seen
             and type(item["observation"]) is int and item["observation"] in (0, 1),
             "same observed-at-completion chronology")
        seen.add(observed);last = max(last, observed)
        count["history_records"] = count.get("history_records", 0)+1
    need(type(state["broken"]) is bool, "literal broken flag")
    pending = state["pending"]
    due_next = False
    if pending is not None:
        need(type(pending) is dict
             and type(pending["source_tick"]) is int
             and type(pending["due_tick"]) is int
             and 0 <= pending["source_tick"] <= tick < pending["due_tick"] <= DEADLINE,
             "same existing pending request")
        due_next = pending["due_tick"] == tick+1
    remaining = exact.make(DEADLINE-tick, DEADLINE, "remaining_feature_constructions", cap=4096)
    age = exact.make(tick-last, DEADLINE, "age_feature_constructions", cap=4096)
    completion = exact.make(int(due_next), 1, "completion_feature_constructions", cap=4096)
    broken = remaining if state["broken"] else exact.make(0, 1, "broken_zero_constructions", cap=4096)
    total = exact.make(0, 1, "schedule_sum_initializers", cap=4096)
    for v in public["duration"][tick:]:
        total = exact.add(total, v, "deterministic_duration_sum_additions")
    latency = exact.multiply(public["latency_price"], total, "latency_feature_products", cap=4096)
    taps = (remaining, age, completion, broken, latency)
    need(len(taps) == 5 and all(v >= 0 for v in taps), "fixed five nonnegative taps")
    for v in taps:
        exact.observe(v, 4096)
    count["selected_states_evaluated"] = count.get("selected_states_evaluated", 0)+1
    count["tap_values"] = count.get("tap_values", 0)+len(taps)
    return taps

