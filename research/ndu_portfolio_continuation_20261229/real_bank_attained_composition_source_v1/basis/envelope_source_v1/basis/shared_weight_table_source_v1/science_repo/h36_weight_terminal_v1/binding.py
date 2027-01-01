"""Canonical declared identities; no claim that a digest authenticates an owner."""
from fractions import Fraction
from math import gcd
import json

from .common import (canonical, sha, digest, identifier, integer,
                     bounded_int, need)
from .contract import Binding, VERSION, PARENT_GENERATION

FIELDS = frozenset(("schema", "purpose", "evidence_kind", "family_id",
    "parent_generation", "source_generation", "task_digest",
    "owner_snapshot_digest", "execution_budget_digest", "objective_version_digest",
    "law_digest", "fee_clock_digest", "base_graph_digest", "target_tuple_digest",
    "owner_run_id", "owner_epoch", "owner_revision", "slot", "progress",
    "tail_mode", "members", "paid", "epsilon"))
SHA_FIELDS = ("source_generation", "task_digest", "owner_snapshot_digest",
    "execution_budget_digest", "objective_version_digest", "law_digest",
    "fee_clock_digest", "base_graph_digest", "target_tuple_digest")


def read_binding(raw, expected, member_records):
    need(type(raw) is bytes and 0 < len(raw) <= 16384, "BINDING_BYTES")
    digest(expected)
    need(sha(raw) == expected, "EXPECTED_BINDING_SHA")
    value = json.loads(raw.decode("ascii"))
    need(type(value) is dict and set(value) == FIELDS
         and canonical(value) == raw, "CANONICAL_BINDING")
    need(value["schema"] == VERSION
         and value["purpose"] == "RECORDED_OUTPUT_ARITHMETIC_ONLY"
         and value["parent_generation"] == PARENT_GENERATION, "NEW_FAMILY_VERSION")
    need(value["evidence_kind"] in
         ("PROVIDED_RECORDS_UNAUTHENTICATED", "SYNTHETIC_ORDINARY"),
         "EXPLICIT_EVIDENCE_KIND")
    for key in SHA_FIELDS:
        digest(value[key])
    identifier(value["family_id"])
    identifier(value["owner_run_id"])
    for key in ("owner_epoch", "owner_revision"):
        integer(value[key], 0, (1 << 63)-1, "BOUNDARY_COUNTER")
    slot = integer(value["slot"], 0, 35, "READY_SLOT")
    p = value["progress"]
    need(type(p) is list and len(p) == 4, "PROGRESS_AXIS")
    p = tuple(integer(x, 0, top, "PROGRESS_COORDINATE")
              for x, top in zip(p, (32, 2, 2, 8)))
    need(type(value["tail_mode"]) is bool and sum(p) <= slot
         and (value["tail_mode"] or sum(p) == slot), "REAL_SLOT_BOUNDARY")
    need(type(member_records) is tuple and 1 <= len(member_records) <= 4,
         "FINITE_FULL_OUTPUT_BANK")
    members = value["members"]
    need(type(members) is list and len(members) == len(member_records),
         "MEMBER_AXIS")
    ids, pins = [], []
    for member in members:
        need(type(member) is dict and set(member) == {"id", "sha256"},
             "MEMBER_IDENTITY_FIELDS")
        ids.append(identifier(member["id"]))
        pins.append(digest(member["sha256"]))
    need(len(set(ids)) == len(ids), "UNIQUE_COMPONENT_IDS")
    paid = value["paid"]
    need(type(paid) is list and len(paid) == len(ids)
         and all(type(x) is bool for x in paid) and any(paid), "FIXED_PAID_FACE")
    epsilon = value["epsilon"]
    need(type(epsilon) is dict and set(epsilon) == {"numerator", "denominator"},
         "EPSILON_FIELDS")
    n = bounded_int(epsilon["numerator"], 512, "EPSILON_NUMERATOR")
    d = bounded_int(epsilon["denominator"], 512, "EPSILON_DENOMINATOR")
    need(n >= 0 and d > 0 and gcd(n, d) == 1
         and n * sum(paid) <= d, "NONEMPTY_EPSILON_SIMPLEX")
    binding = Binding(raw, expected, value["evidence_kind"], slot, p,
        value["tail_mode"], tuple(paid), Fraction(n, d), tuple(ids), tuple(pins))
    return binding, value


def admit_weights(binding, weights, m):
    need(type(weights) is tuple and len(weights) == len(binding.paid),
         "FULL_WEIGHT_AXIS")
    denominator = 1
    m.p["weight_prefix"] = []
    for i, w in enumerate(weights):
        def row():
            nonlocal denominator
            need(type(w) is Fraction, "EXACT_FRACTION_WEIGHT")
            bounded_int(w.numerator, 128, "WEIGHT_NUMERATOR")
            bounded_int(w.denominator, 128, "WEIGHT_DENOMINATOR")
            need(w.denominator > 0 and 0 <= w.numerator <= w.denominator,
                 "NONNEGATIVE_WEIGHT")
            need(binding.paid[i] or w == 0, "UNPAID_COORDINATE")
            need(not binding.paid[i] or w >= binding.epsilon, "PAID_EPSILON")
            denominator = denominator // gcd(denominator, w.denominator) * w.denominator
            bounded_int(denominator, 128, "COMMON_WEIGHT_DENOMINATOR")
            m.p["weight_prefix"].append((w.numerator, w.denominator, denominator))
        m.step("weight_row", 64, row)
    integers = tuple(w.numerator * (denominator // w.denominator) for w in weights)
    need(sum(integers) == denominator, "NORMALIZED_FULL_WEIGHTS")
    return integers, denominator
