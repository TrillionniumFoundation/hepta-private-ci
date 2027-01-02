"""Source-only raw-word packet binder. No IO, SDK, float conversion or search.
Inputs must first be authenticated by a separately frozen owner against the original
saved data/source descriptors. This function proves algebraic equality, not provenance.
Running it is separately charged exact arithmetic, not zero-cost metadata.
"""
from fractions import Fraction
from math import gcd
from hashlib import sha256
import re
import struct
from reference_original379 import (
    INPUT_BYTES, D, FEATURE_MAX_ABS_WORD, integer64, check_structure, need,
)

_HEX = re.compile(r"(?:0|[1-9a-f][0-9a-f]*|-[1-9a-f][0-9a-f]*)\Z")
_POS = re.compile(r"[1-9a-f][0-9a-f]*\Z")
_GAMMA = Fraction(99, D)
_TINY = Fraction(196, 1 << 1074)


class Meter:
    def __init__(self, checkpoint):
        need(callable(checkpoint), "CHECKPOINT_REQUIRED")
        self.checkpoint, self.counts = checkpoint, {}

    def tick(self, name, count=1):
        self.checkpoint()
        self.counts[name] = self.counts.get(name, 0) + count

    def q(self, wire):
        self.tick("saved_rational_values_parsed")
        need(type(wire) is dict and set(wire) == {"numerator_hex", "denominator_hex"},
             "RATIONAL_WIRE")
        n, d = wire["numerator_hex"], wire["denominator_hex"]
        need(type(n) is str and type(d) is str and len(n) <= 8193 and len(d) <= 8192,
             "RATIONAL_TEXT_CAP")
        need(_HEX.fullmatch(n) is not None and _POS.fullmatch(d) is not None,
             "CANONICAL_HEX")
        n, d = int(n, 16), int(d, 16)
        need(abs(n).bit_length() <= 32768 and d.bit_length() <= 32768 and gcd(abs(n), d) == 1,
             "CANONICAL_REDUCED_RATIONAL")
        return Fraction(n, d)

    def vector(self, wire, n):
        need(type(wire) is list and len(wire) == n, "BOUNDED_RATIONAL_VECTOR")
        return tuple(self.q(x) for x in wire)


def bind_packet(domain_wire, protected_meta, protected_f64_raw, rms_wire, rms_raw,
                candidate_raw, current_raw, parent_raw, checkpoint):
    """No existing F32 word is rounded/replaced. All raw F64 words must agree exactly
    with original saved rationals. Headers carry no authority/certificate booleans.
    protected_meta is the original354 frozen {row_id,original_index,role,sign,
    required,features}; every rational uses the original canonical hex wire.
    """
    m = Meter(checkpoint)
    need(type(protected_f64_raw) is bytes and len(protected_f64_raw) == 138768,
         "354_EXACT_49_F64_ROWS")
    need(type(rms_raw) is bytes and len(rms_raw) == 384, "48_EXACT_RMS_F64_WORDS")
    cw, cv, aw, av, pw, pv = check_structure(candidate_raw, current_raw, parent_raw)
    need(type(domain_wire) is dict and domain_wire.get("schema") == "hepta.primary12.domain.v1",
         "ORIGINAL_DOMAIN_SCHEMA")
    rows = domain_wire.get("rows")
    need(type(rows) is list and len(rows) == 379, "ALL_ORIGINAL_379_ROWS")
    need(type(protected_meta) is list and len(protected_meta) == 354,
         "ALL_ORIGINAL_PROTECTED_ROWS")
    rms = m.vector(rms_wire, 48)
    raw_rms = tuple(Fraction(integer64(x), 1 << 1074) for x in struct.unpack("<48Q", rms_raw))
    need(rms == raw_rms and all(x > 0 for x in rms), "EXACT_POSITIVE_ORIGINAL_RMS")
    m.tick("raw_RMS_word_equality", 48)
    current = tuple(Fraction(x, 1 << 149) for x in av)
    parent = tuple(Fraction(x, 1 << 149) for x in pv)
    old_indices = tuple(48 * r + j for r in range(2) for j in range(24))
    old_words = domain_wire.get("original_old24_words")
    need(type(old_words) is list and len(old_words) == 48 and
         all(type(x) is int and 0 <= x < 1 << 32 for x in old_words) and
         tuple(old_words) == tuple(aw[i] for i in old_indices), "ORIGINAL_OLD48_BITS")
    old_cost = sum((rms[j] * abs(current[48+j]-current[j]-parent[48+j]+parent[j])
                    for j in range(24)), Fraction())
    cost = tuple(rms[24+2*k] + rms[25+2*k] for k in range(12))
    hessian = tuple((rms[24+2*k]**2 + rms[25+2*k]**2)/2 for k in range(12))
    a0 = tuple(current[72+2*k] - current[24+2*k] for k in range(12))
    need(m.vector(domain_wire.get("a0"), 12) == a0, "ANCHOR_POINT_EQUALITY")
    need(m.vector(domain_wire.get("cost"), 12) == cost, "ORIGINAL_LINEAR_COST_EQUALITY")
    need(m.vector(domain_wire.get("hessian_diagonal"), 12) == hessian,
         "ORIGINAL_HALF_A_H_A_UNITS")
    need(m.q(domain_wire.get("old_cost")) == old_cost, "ORIGINAL_OLD_COST")
    need(domain_wire.get("original_contract_rows") == 367 and
         domain_wire.get("finite_word_hull_rows") == 12 and
         domain_wire.get("original_protected_rows") == 354, "ORIGINAL_ROW_PARTITION")
    expected = []
    zero, one = Fraction(), Fraction(1)
    for k in range(12):
        expected.append(("a_nonnegative_"+str(k), zero,
                         tuple(one if j == k else zero for j in range(12)),
                         {"kind":"NONNEGATIVE_PRIMARY_TYPE", "coordinate":k}))
    expected.append(("original_parent_budget", Fraction(4)-old_cost, tuple(-x for x in cost),
                     {"kind":"ORIGINAL_PARENT_L1_BUDGET", "budget":4}))
    ids, indices = set(), set()
    row_chunks = []
    for i, item in enumerate(protected_meta):
        m.tick("original_protected_row_mappings")
        need(type(item) is dict and set(item) == {
            "row_id","original_index","role","sign","required","features"}, "ORIGINAL_ROW_SCHEMA")
        ident, index, role, sign = (item[k] for k in ("row_id","original_index","role","sign"))
        need(type(ident) is int and 0 <= ident < 1 << 64 and ident not in ids, "UNIQUE_ROW_ID")
        need(type(index) is int and 0 <= index < 384 and index not in indices, "UNIQUE_TRAIN_INDEX")
        need(type(role) is str and 0 < len(role) <= 128 and type(sign) is int and sign in (-1,1),
             "ORIGINAL_ROLE_AND_SIGN")
        ids.add(ident); indices.add(index)
        raw = protected_f64_raw[392*i:392*(i+1)]
        raw_words = struct.unpack("<49Q", raw)
        need(all((x & ((1 << 63)-1)) <= FEATURE_MAX_ABS_WORD for x in raw_words[:48]),
             "ORIGINAL_FINITE_FEATURE_WORD_DOMAIN")
        h = m.vector(item["features"], 48)
        from_raw = tuple(Fraction(integer64(x), 1 << 1074) for x in raw_words[:48])
        required = m.q(item["required"])
        need(h == from_raw and required == Fraction(integer64(raw_words[48]), 1 << 1074)
             and required >= 0 and all(x >= 0 for x in h[24:]), "EXACT_RAW_PROTECTION_VALUES")
        m.tick("raw_feature_and_margin_word_equality", 49)
        b = sum((h[j]*(current[48+j]-current[j]) for j in range(24)), zero)
        magnitude = sum((abs(h[j])*(abs(current[j])+abs(current[48+j])) for j in range(24)), zero)
        coefficients = tuple(sign*(h[24+2*k]-h[25+2*k]) -
                             _GAMMA*(h[24+2*k]+h[25+2*k]) for k in range(12))
        constant = sign*b - _GAMMA*magnitude - _TINY - required
        expected.append(("protected_"+str(ident), constant, coefficients,
                         {"kind":"ORIGINAL_PROTECTED_TRAIN_ROW","row_id":ident,
                          "original_index":index,"role":role,"sign":sign}))
        row_chunks.append(raw + struct.pack("<3Q", int(sign == -1), i, 0))
    maximum = Fraction(((1 << 24)-1) << 105)
    for k in range(12):
        expected.append(("finite_halfword_max_"+str(k), maximum,
                         tuple(-one if j == k else zero for j in range(12)),
                         {"kind":"FINITE_F32_HALFWORD_HULL", "coordinate":k}))
    need(len(expected) == 379, "FIXED_EXPECTED_PARTITION")
    names = set()
    for original, (name, constant, coefficients, origin) in zip(rows, expected):
        m.tick("original379_exact_row_equalities")
        need(type(original) is dict and set(original) == {"name","constant","coefficients","origin"},
             "ORIGINAL_DOMAIN_ROW_SCHEMA")
        need(original["name"] == name and name not in names and original["origin"] == origin,
             "ORIGINAL_DOMAIN_ROW_IDENTITY")
        names.add(name)
        need(m.q(original["constant"]) == constant and
             m.vector(original["coefficients"], 12) == coefficients, "EXACT_ORIGINAL_ROW_FORM")
    packet = (struct.pack("<8Q",0x31573347,1,48,354,379,1223,INPUT_BYTES,0) +
              candidate_raw + current_raw + parent_raw + rms_raw + b"".join(row_chunks))
    need(len(packet) == INPUT_BYTES, "EXACT_PACKET_SIZE")
    return {
        "packet": packet,
        "packet_sha256": sha256(packet).hexdigest(),
        "candidate_sha256": sha256(candidate_raw).hexdigest(),
        "current_sha256": sha256(current_raw).hexdigest(),
        "original_parent_sha256": sha256(parent_raw).hexdigest(),
        "original_protected_raw_sha256": sha256(protected_f64_raw).hexdigest(),
        "original_RMS_raw_sha256": sha256(rms_raw).hexdigest(),
        "all379_row_forms_equal": True,
        "original_protected_rows": 354,
        "counts": dict(m.counts),
        "native_result": None,
        "actual_task_provenance_authenticated": False,
        "actual_backend_readout_checked": False,
        "production_adoption_authorized": False,
    }
