"""One bounded same-process-anchor rank-one construction, source only.

The native pass/fail is never inferred from the conditional arithmetic bound.
The caller retains all parent anchor captures and freezes this returned bundle
before its first candidate forward. No protection output enters construction.
"""
from fractions import Fraction
import base64
import hashlib
import struct
from exact_binary32_rne import round_binary32_exact

V, D = 50304, 128
ROWS = (0, 2502, 4797)
DEN = 1 << 149
BITS = 4096
ARITHMETIC_CAP = 50000
DECODE_CAP = 605568
RESERVE = Fraction(1, 64)
UNIT_ROUNDOFF = Fraction(1, 1 << 24)
ETA_STORAGE = Fraction(1, 1 << 150)
ETA_NODE = Fraction(1, 1 << 126)
DEPTH, NODES = 128, 255


def require(ok, code):
    if not ok:
        raise ValueError(code)


class Work:
    def __init__(self, trace):
        require(type(trace) is dict and trace == {}, "EMPTY_CONSTRUCTION_TRACE")
        self.t = trace
        trace.update(cells_attempted=0, cells_completed=0, input_words_decoded=0,
                     fraction_operations=0, rne_attempted=0, rne_returned=0,
                     copied_parent_words=0, conditional_certificates_passed=0,
                     max_fraction_bits=0, candidate_native_execution_claimed=False)

    def check(self, x):
        require(type(x) is Fraction, "FRACTION_REQUIRED")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.t["max_fraction_bits"] = max(self.t["max_fraction_bits"], bits)
        require(bits <= BITS, "CONSTRUCTION_FRACTION_BIT_CAP")
        return x

    def op(self, operation, a, b):
        self.t["fraction_operations"] += 1
        require(self.t["fraction_operations"] <= ARITHMETIC_CAP, "CONSTRUCTION_WORK_CAP")
        if operation == "add":
            x = a + b
        elif operation == "sub":
            x = a - b
        elif operation == "mul":
            x = a * b
        elif operation == "div":
            require(b != 0, "NONZERO_CONSTRUCTION_DIVISOR")
            x = a / b
        else:
            raise ValueError("UNKNOWN_FRACTION_OPERATION")
        return self.check(x)

    def decode(self, word):
        self.t["input_words_decoded"] += 1
        require(self.t["input_words_decoded"] <= DECODE_CAP, "CONSTRUCTION_DECODE_CAP")
        exponent, fraction = (word >> 23) & 255, word & 0x7fffff
        require(exponent != 255, "FINITE_CONSTRUCTION_F32")
        n = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
        return self.check(Fraction(-n if word >> 31 else n, DEN))


def record(x):
    require(type(x) is Fraction, "FRACTION_RECORD")
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def construct(parent_rows, anchors, targets, trace, progress):
    """Return complete absolute 12x3x128 F32 rows and an exact audit record.

    anchors is twelve native parent dictionaries with raw hidden/logits bytes.
    It must be produced by the current caller, never by a protection fixture.
    """
    require(type(parent_rows) is bytes and len(parent_rows) == 1536,
            "THREE_PARENT_ROWS_BYTES")
    require(type(anchors) is list and len(anchors) == 12 and
            type(targets) is list and len(targets) == 12 and
            all(type(x) is int and x in ROWS for x in targets), "TWELVE_TARGET_ANCHORS")
    require(type(progress) is dict and progress == {}, "EMPTY_CONSTRUCTION_PROGRESS")
    progress.update(schema="pft.cell.same-device-robust-rankone.construction.v1",
        completed=False, parent_rows=identity(parent_rows), cells=[], candidate=None,
        candidate_base64=None, reserve_parameter=record(RESERVE), trace=trace,
        exact_same_anchor_required_for_bound=True, native_arithmetic_contract_verified=False,
        conditional_bound_is_not_a_native_pass=True,
        whole_vocabulary_unmodified_competitors_must_match_parent=True,
        protection_data_used_in_construction=False, geometry_changed=False,
        candidate_frozen_before_first_candidate_forward=False)
    w = Work(trace)
    zero, one = Fraction(0), Fraction(1)
    pwords = list(struct.unpack("<384I", parent_rows))
    parent = [[w.decode(pwords[r * D + k]) for k in range(D)] for r in range(3)]
    depth_u = w.op("mul", Fraction(DEPTH), UNIT_ROUNDOFF)
    denominator = w.op("sub", one, depth_u)
    gamma = w.op("div", depth_u, denominator)
    beta = w.op("div", w.op("mul", Fraction(NODES), ETA_NODE), denominator)
    alpha = w.op("add", UNIT_ROUNDOFF,
                 w.op("mul", gamma, w.op("add", one, UNIT_ROUNDOFF)))
    require(zero < alpha < one, "POSITIVE_CLOSED_RESERVE_DENOMINATOR")
    progress.update(gamma=record(gamma), alpha=record(alpha), beta=record(beta))
    records, bundles = progress["cells"], []
    for cell, (anchor, target) in enumerate(zip(anchors, targets)):
        trace["cells_attempted"] += 1
        require(type(anchor) is dict and set(anchor) == {"hidden", "logits", "call_id"} and
                type(anchor["call_id"]) is int and anchor["call_id"] == cell + 1 and
                type(anchor["hidden"]) is bytes and len(anchor["hidden"]) == 512 and
                type(anchor["logits"]) is bytes and len(anchor["logits"]) == 4 * V,
                "NATIVE_PARENT_ANCHOR_SHAPE")
        hwords = struct.unpack("<128I", anchor["hidden"])
        require(all((x & 0x7fffffff) <= 0x43800000 and
                    not (0 < (x & 0x7fffffff) < 0x00800000) for x in hwords),
                "ANCHOR_DOMAIN_AND_NO_INPUT_SUBNORMAL")
        h = [w.decode(x) for x in hwords]
        best, competitor = None, None
        for index, (word,) in enumerate(struct.iter_unpack("<I", anchor["logits"])):
            value = w.decode(word)
            if index != target and (best is None or value > best):
                best, competitor = value, index
        require(best is not None, "FULL_VOCABULARY_COMPETITOR")
        row = ROWS.index(target)
        s = a = absolute = l1 = zero
        for pk, hk in zip(parent[row], h):
            product = w.op("mul", pk, hk)
            s = w.op("add", s, w.op("mul", hk, hk))
            a = w.op("add", a, product)
            absolute = w.op("add", absolute, abs(product))
            l1 = w.op("add", l1, abs(hk))
        require(s > 0, "NONZERO_NATIVE_ANCHOR")
        storage_constant = w.op("mul", ETA_STORAGE, l1)
        constant = w.op("add", w.op("mul", alpha, absolute),
                       w.op("add", w.op("mul", w.op("add", one, gamma), storage_constant), beta))
        wanted = w.op("add", best, w.op("add", one, RESERVE))
        numerator = w.op("add", w.op("sub", wanted, a), constant)
        delta = max(zero, w.op("div", numerator, w.op("sub", one, alpha)))
        coefficient = w.op("div", delta, s)
        words = list(pwords)
        real_score = real_abs = zero
        rounded_records = []
        cell_record = {"cell": cell, "target": target, "parent_call_id": anchor["call_id"],
            "completed": False, "anchor_hidden": identity(anchor["hidden"]),
            "parent_native_logits": identity(anchor["logits"]), "parent_competitor": competitor,
            "parent_competitor_native_exact": record(best), "anchor_norm_squared": record(s),
            "parent_target_exact_dot": record(a), "parent_target_absolute_products": record(absolute),
            "anchor_l1": record(l1), "delta": record(delta),
            "rank_one_coefficient": record(coefficient), "rounding_records": rounded_records}
        records.append(cell_record)
        for k, (pk, hk) in enumerate(zip(parent[row], h)):
            ideal = w.op("add", pk, w.op("mul", coefficient, hk))
            trace["rne_attempted"] += 1
            rounded = round_binary32_exact(ideal, zero_sign=0)
            trace["rne_returned"] += 1
            rounded_records.append({"coordinate": k, "ideal": record(ideal),
                "rounding_status": rounded["status"], "word_hex": format(rounded["bits"], "08x"),
                "value": None if rounded["value"] is None else record(rounded["value"]),
                "error": None if rounded["error"] is None else record(rounded["error"])})
            require(rounded["status"] == "finite", "CONSTRUCTION_OVERFLOW")
            word, value = rounded["bits"], w.check(rounded["value"])
            require(not (0 < (word & 0x7fffffff) < 0x00800000), "NO_STORED_TARGET_SUBNORMAL")
            words[row * D + k] = word
            product = w.op("mul", value, hk)
            real_score = w.op("add", real_score, product)
            real_abs = w.op("add", real_abs, abs(product))
            w.check(rounded["error"])
        trace["copied_parent_words"] += 2 * D
        ideal_score = w.op("add", a, delta)
        storage_error = abs(w.op("sub", real_score, ideal_score))
        native_error = w.op("add", w.op("mul", gamma, real_abs), beta)
        require(w.op("add", real_abs, native_error) < Fraction(1 << 127),
                "CONDITIONAL_NO_FIRST_OVERFLOW")
        lower = w.op("sub", w.op("sub", ideal_score, storage_error), native_error)
        conditional = lower >= wanted
        require(conditional, "CLOSED_FORM_CONDITIONAL_BOUND")
        trace["conditional_certificates_passed"] += 1
        bundle = struct.pack("<384I", *words)
        bundles.append(bundle)
        cell_record.update(ideal_target_score=record(ideal_score),
            stored_target_exact_dot=record(real_score), stored_absolute_products=record(real_abs),
            storage_error_exact=record(storage_error), conditional_native_error_bound=record(native_error),
            conditional_target_lower=record(lower), wanted_target_score=record(wanted),
            conditional_certificate_passed=conditional, absolute_patch=identity(bundle), completed=True)
        trace["cells_completed"] += 1
    payload = b"".join(bundles)
    require(len(payload) == 18432 and trace["input_words_decoded"] == DECODE_CAP and
            trace["rne_attempted"] == trace["rne_returned"] == 1536 and
            trace["copied_parent_words"] == 3072, "COMPLETE_FIXED_CONSTRUCTION")
    progress.update(completed=True, candidate=identity(payload),
        candidate_base64=base64.b64encode(payload).decode("ascii"),
        candidate_frozen_before_first_candidate_forward=True)
    return payload, progress
