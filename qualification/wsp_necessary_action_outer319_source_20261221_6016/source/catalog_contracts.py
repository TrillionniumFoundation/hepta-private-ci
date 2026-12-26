"""Shared bounded exact-arithmetic contracts; no model or evaluator entrypoint."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import re
import time


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(raw):
    need(type(raw) is bytes, "immutable bytes for identity")
    return hashlib.sha256(raw).hexdigest()


def digest_object(value):
    return digest(canonical(value))


def hash_word(value):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
         "complete lower-case SHA256")
    return value


@dataclass(frozen=True)
class DomainIdentity:
    kind: str
    digest: str
    world_digest: str
    case_id: str
    states: int
    root: int

    def validate(self):
        need(self.kind == "finite_saved_policy_catalog",
             "this qualification admits only a saved-policy catalog")
        hash_word(self.digest)
        hash_word(self.world_digest)
        need(type(self.case_id) is str and self.case_id != "", "fixed case id")
        need(type(self.states) is int and 0 < self.states <= 25000,
             "finite state axis")
        need(type(self.root) is int and 0 <= self.root < self.states,
             "fixed root in state axis")


class Budget:
    """A count ledger and cooperative ceiling, subordinate to process limits.

    Counters are incremented before the corresponding operation. A failed or
    interrupted operation may therefore have an intent count without a result;
    callers retain completed-node records separately. No timing claim is made
    by the presence of a ceiling.
    """
    def __init__(self, limits):
        need(type(limits) is dict and set(limits) == {
            "cpu_seconds", "wall_seconds", "max_fraction_bits", "count_caps"},
            "complete arithmetic budget")
        self.cpu_limit = limits["cpu_seconds"]
        self.wall_limit = limits["wall_seconds"]
        self.max_bits = limits["max_fraction_bits"]
        need(type(self.cpu_limit) in (int, float) and 0 < self.cpu_limit <= 300,
             "bounded cooperative CPU ceiling")
        need(type(self.wall_limit) in (int, float) and 0 < self.wall_limit <= 360,
             "bounded cooperative wall ceiling")
        need(type(self.max_bits) is int and 64 <= self.max_bits <= 16384,
             "bounded stored rational bit length")
        self.caps = dict(limits["count_caps"])
        need(self.caps and all(type(k) is str and type(v) is int and v >= 0
                              for k, v in self.caps.items()), "explicit count caps")
        self.counts = {k: 0 for k in self.caps}
        self.cpu_start = time.process_time()
        self.wall_start = time.monotonic()
        self.max_numerator_bits = 0
        self.max_denominator_bits = 0

    def check(self):
        need(time.process_time() - self.cpu_start <= self.cpu_limit,
             "cooperative CPU ceiling")
        need(time.monotonic() - self.wall_start <= self.wall_limit,
             "cooperative wall ceiling")

    def add(self, name, amount=1):
        need(name in self.caps and type(amount) is int and amount >= 0,
             "predeclared counter")
        self.counts[name] += amount
        need(self.counts[name] <= self.caps[name], "count ceiling: " + name)
        self.check()

    def fraction(self, value, label):
        need(type(value) is Fraction, "exact rational: " + label)
        nb = abs(value.numerator).bit_length()
        db = value.denominator.bit_length()
        need(value.denominator > 0 and nb <= self.max_bits and db <= self.max_bits,
             "bounded stored rational: " + label)
        self.max_numerator_bits = max(self.max_numerator_bits, nb)
        self.max_denominator_bits = max(self.max_denominator_bits, db)
        return value

    def parse_saved(self, text):
        need(type(text) is str and 0 < len(text) <= 8192,
             "bounded original rational text")
        need(re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?", text) is not None,
             "canonical rational grammar")
        self.add("saved_value_fraction_parses")
        q = self.fraction(Fraction(text), "saved exact value")
        need(str(q) == text, "canonical saved Fraction spelling")
        return q

    def snapshot(self):
        return {
            "counts": dict(self.counts),
            "max_stored_numerator_bits": self.max_numerator_bits,
            "max_stored_denominator_bits": self.max_denominator_bits,
            "worker_process_cpu_seconds": time.process_time() - self.cpu_start,
            "worker_elapsed_wall_seconds": time.monotonic() - self.wall_start,
            "timing_scope": "worker cooperative ledger, not parent waited-child rusage",
        }
