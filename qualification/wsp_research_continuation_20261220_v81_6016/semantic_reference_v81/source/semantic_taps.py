"""Five source-fixed causal taps. No law, label, policy or model calls."""
from dataclasses import dataclass
import json
from exact_words import Counts, FloatToken, decode_word, need, public_word

TAP_NAMES = ("remaining_ticks", "information_age", "completion_next_boundary",
             "broken_remaining_ticks", "remaining_latency_charge")
TASK_SCHEMA = "joint-current-at-due-fixed-deadline-v1"

def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def parse_json(raw, numeric_tokens=False):
    def reject(_):
        raise ValueError("nonfinite JSON constant")
    options = {"object_pairs_hook": pairs, "parse_constant": reject}
    if numeric_tokens:
        options["parse_float"] = FloatToken
    return json.loads(raw, **options)

@dataclass(frozen=True)
class PublicClock:
    durations: tuple
    latency_price: object
    original_words: tuple

def prepare_public(public, count):
    need(type(public) is dict and public.get("schema") == TASK_SCHEMA
         and type(public.get("deadline")) is int and public["deadline"] == 6
         and type(public.get("target_tick")) is int and public["target_tick"] == 6,
         "fixed task schema and deadline")
    values = public["duration"]
    need(type(values) is list and len(values) == 6, "six durations")
    words = tuple(public_word(x) for x in values+[public["latency_price"]])
    exact = tuple(count.operation("public_word_lifts", decode_word(w, 64)) for w in words)
    need(all(0 < x <= 2 for x in exact[:6]) and exact[6] >= 0, "public duration and price domain")
    count.event("public_words", 7)
    return PublicClock(exact[:6], exact[6], words)

def evaluate(clock, state, count):
    need(type(clock) is PublicClock and type(state) is dict and state.get("terminal") is False,
         "policy-facing nonterminal state")
    tick, history = state["tick"], state["history"]
    need(type(tick) is int and 0 <= tick <= 6, "integer tick")
    need(type(history) is list and len(history) <= 6, "bounded observed history")
    last, seen = 0, set()
    for item in history:
        need(type(item) is dict, "observed record")
        source, observed, value = item["source_tick"], item["observation_tick"], item["observation"]
        need(type(source) is int and type(observed) is int and 0 <= source < observed <= tick
             and observed not in seen and type(value) is int and value in (0, 1), "observed chronology")
        seen.add(observed); last = max(last, observed)
        count.event("history_records")
    need(type(state["broken"]) is bool, "literal broken flag")
    pending, due_next = state["pending"], False
    if pending is not None:
        need(type(pending) is dict and type(pending.get("source_tick")) is int
             and type(pending.get("due_tick")) is int
             and 0 <= pending["source_tick"] <= tick < pending["due_tick"] <= 6,
             "existing pending request")
        due_next = pending["due_tick"] == tick+1
    remaining = count.make(6-tick, 6, "remaining")
    age = count.make(tick-last, 6, "age")
    completion = count.make(int(due_next), 1, "completion")
    broken = remaining if state["broken"] else count.make(0, 1, "broken_zero")
    total = count.make(0, 1, "schedule_initial")
    for duration in clock.durations[tick:]:
        total = count.add(total, duration, "schedule_additions")
    latency = count.multiply(clock.latency_price, total, "latency_products")
    count.event("states"); count.event("tap_values", 5)
    return (remaining, age, completion, broken, latency)
