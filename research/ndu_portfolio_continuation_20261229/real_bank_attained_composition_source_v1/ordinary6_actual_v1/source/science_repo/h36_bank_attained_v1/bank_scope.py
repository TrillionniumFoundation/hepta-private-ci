"""A new arithmetic state declaration, separate from the stopped bank owner."""
from fractions import Fraction
from math import gcd
import json

from h36_weight_terminal_v1.common import (
    canonical, sha, need, identifier, digest, integer, bounded_int)
from h36_weight_terminal_v1.topology import fee_clock_record

SCOPE_VERSION = "hepta.h36-bank-arithmetic-request.v1"
FIELDS = frozenset(("schema", "purpose", "family_id", "slot", "progress",
    "tail_mode", "epsilon", "fee_clock_digest", "law"))


def parse_scope(raw, expected, m):
    def read():
        need(type(raw) is bytes and 0 < len(raw) <= 16384, "NEW_BANK_SCOPE_BYTES")
        digest(expected)
        need(sha(raw) == expected, "EXPECTED_NEW_BANK_SCOPE")
        doc = json.loads(raw.decode("ascii"))
        need(type(doc) is dict and set(doc) == FIELDS and canonical(doc) == raw,
             "CANONICAL_NEW_BANK_SCOPE")
        need(doc["schema"] == SCOPE_VERSION
             and doc["purpose"] == "OFFLINE_BANK_RECONSTRUCTION_ARITHMETIC"
             and doc["law"] == "FIXED_ORIGINAL_DETERMINISTIC_SUCCESS",
             "EXPLICIT_COUNTERFACTUAL_ARITHMETIC_SCOPE")
        identifier(doc["family_id"])
        slot = integer(doc["slot"], 0, 35, "ARITHMETIC_SLOT")
        progress = doc["progress"]
        need(type(progress) is list and len(progress) == 4, "FOUR_PROGRESS_AXES")
        progress = tuple(integer(x, 0, bound, "PROGRESS_COORDINATE")
                         for x, bound in zip(progress, (32, 2, 2, 8)))
        tail = doc["tail_mode"]
        need(type(tail) is bool and sum(progress) <= slot
             and (tail or sum(progress) == slot), "LEGAL_ARITHMETIC_STATE")
        epsilon = doc["epsilon"]
        need(type(epsilon) is dict and set(epsilon) == {"numerator", "denominator"},
             "EPSILON_FIELDS")
        n = bounded_int(epsilon["numerator"], 512, "EPSILON_NUMERATOR")
        d = bounded_int(epsilon["denominator"], 512, "EPSILON_DENOMINATOR")
        need(n >= 0 and d > 0 and 2*n <= d and gcd(n, d) == 1,
             "NONEMPTY_TWO_COMPONENT_FACE")
        digest(doc["fee_clock_digest"])
        need(doc["fee_clock_digest"] == sha(canonical(fee_clock_record())),
             "UNCHANGED_ORIGINAL_FEE_AND_CLOCK")
        return doc, (slot, progress, tail, Fraction(n, d))
    return m.step("binding", 65536, read)
