"""Exact outward conversion and independent reference for the HIA budget wire.

The native kernel ranks supplied numerical evidence. This module does not turn
an Agent-supplied hash, price, or coverage flag into production authority.
"""
from fractions import Fraction
from hashlib import sha256
import json
import math
import struct

from generate_ndu_hia import MAGIC_IN, MAGIC_OUT, HEADER, ROW, OUT_HEADER, OUT_ROW, MAX_Q

SCALE = 1 << 32
COMPLETE, PRICED, BOUND, COVERED = 1, 2, 4, 8
MASK64 = (1 << 64) - 1


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def exact(value):
    if type(value) is bool:
        raise ValueError("booleans are not numerical observations")
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("finite numerical observation required")
        return Fraction.from_float(value)
    if type(value) is int or isinstance(value, Fraction):
        return Fraction(value)
    if type(value) is str:
        return Fraction(value)
    raise ValueError("an exact scalar or finite binary64 observation is required")


def floor_q(value):
    x = exact(value) * SCALE
    return x.numerator // x.denominator


def ceil_q(value):
    x = exact(value) * SCALE
    return -((-x.numerator) // x.denominator)


def bounds(pair):
    if type(pair) not in (list, tuple) or len(pair) != 2 or exact(pair[0]) > exact(pair[1]):
        raise ValueError("ordered observation interval required")
    return floor_q(pair[0]), ceil_q(pair[1])


def digest_words(value):
    if type(value) is not str or len(value) != 64 or value != value.lower():
        raise ValueError("exact lower-case SHA-256 identity required")
    raw = bytes.fromhex(value)
    if len(raw) != 32 or not any(raw):
        raise ValueError("nonempty SHA-256 identity required")
    return list(struct.unpack("<4Q", raw))


def coefficient(value):
    if type(value) not in (list, tuple) or len(value) != 2:
        raise ValueError("coefficient is an explicit numerator/denominator")
    n, d = value
    if type(n) is not int or type(d) is not int or not 0 <= n <= 65535 or not 1 <= d <= 65535:
        raise ValueError("coefficient outside the admitted rational profile")
    return n, d


def pack(policy, baseline, candidates, *, policy_sha256, evidence_sha256, parent_sha256, law_sha256):
    """Pack one evaluation law after its caller has verified immutable evidence.

    mean/cvar/calls contain [lower, upper]. cvar is pooled loss-CVaR95 from
    the full law mixture. A coefficient can be a registered research price;
    unknown physical prices must remain unknown in its actual scope.
    """
    if not 1 <= len(candidates) <= 128:
        raise ValueError("one to 128 frozen candidates required")
    if policy["required_flags"] not in (7, 15):
        raise ValueError("complete, priced, owner-bound evidence is required")
    g, gd = coefficient(policy["gamma"])
    c, cd = coefficient(policy["call_price"])
    header = [MAGIC_IN, 1, len(candidates), ROW, OUT_ROW, 32, policy["required_flags"], 0,
              g, gd, c, cd, ceil_q(policy["epsilon"]), ceil_q(policy["mean_delta_floor"]),
              floor_q(policy["risk_delta_ceiling"]), floor_q(policy["calls_delta_ceiling"])]
    for name in ("mean", "cvar", "calls"):
        header.extend(bounds(baseline[name]))
    for identity in (policy_sha256, evidence_sha256, parent_sha256, law_sha256):
        header.extend(digest_words(identity))
    header.extend((floor_q(policy["edit_cost_ceiling"]), 0))
    assert len(header) == 40
    if any(not -MAX_Q <= header[j] <= MAX_Q for j in range(12, 22)) or not 0 <= header[38] <= MAX_Q:
        raise ValueError("quantized policy/parent observation outside bounded domain")
    output = bytearray(struct.pack("<40Q", *(x & MASK64 for x in header)))
    seen = set()
    for index, candidate in enumerate(candidates, 1):
        identity = candidate["sha256"]
        if identity in seen or identity == parent_sha256:
            raise ValueError("candidate identities must be distinct from each other and the parent")
        seen.add(identity)
        row = digest_words(identity)
        for name in ("mean", "cvar", "calls", "edit_cost"):
            row.extend(bounds(candidate[name]))
        if any(not -MAX_Q <= value <= MAX_Q for value in row[4:12]):
            raise ValueError("quantized candidate observation outside bounded domain")
        flags = candidate["flags"]
        if type(flags) is not int or not 0 <= flags <= 15:
            raise ValueError("closed evidence flags required")
        row.extend((flags, index, 0, 0))
        output.extend(struct.pack("<16Q", *(x & MASK64 for x in row)))
    raw = bytes(output)
    code, _ = reference(raw, OUT_HEADER + OUT_ROW * len(candidates))
    if code:
        raise ValueError(f"wire outside bounded native domain: {code}")
    return raw


def signed(word):
    return word - (1 << 64) if word >= 1 << 63 else word


def reference(raw, extent):
    """Independent Python integer specification, never invokes HIA."""
    unchanged = b"\xa5" * extent
    if len(raw) < HEADER:
        return 10, unchanged
    h = list(struct.unpack_from("<40Q", raw))
    invalid = any(h[j] != v for j, v in [(0, MAGIC_IN), (1, 1), (3, ROW), (4, OUT_ROW),
                                        (5, 32), (7, 0), (39, 0)])
    invalid |= not 1 <= h[2] <= 128 or h[6] not in (7, 15)
    invalid |= any(not 0 <= h[j] <= 65535 for j in (8, 9, 10, 11)) or not h[9] or not h[11]
    for j in range(12, 22):
        lower = 0 if j in (12, 20, 21) else -MAX_Q
        invalid |= not lower <= signed(h[j]) <= MAX_Q
    invalid |= not 0 <= signed(h[38]) <= MAX_Q
    invalid |= any(signed(h[j]) > signed(h[j + 1]) for j in (16, 18, 20))
    invalid |= any(not any(h[j:j + 4]) for j in (22, 26, 30, 34))
    if invalid:
        return 11, unchanged
    n = h[2]
    if len(raw) != HEADER + ROW * n or extent != OUT_HEADER + OUT_ROW * n:
        return 12, unchanged
    rows, seen_identities = [], set()
    for i in range(n):
        row = list(struct.unpack_from("<16Q", raw, HEADER + ROW * i))
        x = list(map(signed, row[4:12]))
        bad = any(not (0 if j >= 4 else -MAX_Q) <= v <= MAX_Q for j, v in enumerate(x))
        bad |= any(x[j] > x[j + 1] for j in (0, 2, 4, 6))
        identity = tuple(row[:4])
        bad |= not any(identity) or row[:4] == h[30:34] or identity in seen_identities
        bad |= row[12] > 15 or row[13] != i + 1 or bool(row[14] or row[15])
        if bad:
            return 1000 + i, unchanged
        seen_identities.add(identity)
        rows.append((row, x))
    out_rows = []
    best, best_score, count = 0, 0, 0
    for row, x in rows:
        dm, dr, dc = x[0] - signed(h[17]), x[3] - signed(h[18]), x[5] - signed(h[20])
        rp = -((-h[8] * dr) // h[9])
        cp = -((-h[10] * dc) // h[11])
        score = dm - rp - cp - x[7]
        reasons = (int(row[12] & h[6] != h[6]) +
                   2 * int(dm < signed(h[13])) + 4 * int(dr > signed(h[14])) +
                   8 * int(dc > signed(h[15])) + 16 * int(score <= signed(h[12])) +
                   32 * int(x[7] > signed(h[38])))
        if reasons == 0:
            count += 1
            if score > best_score:
                best, best_score = row[13], score
        values = row[:4] + [row[13], reasons, score, dm, dr, dc, rp, cp]
        out_rows.append(struct.pack("<12Q", *(x & MASK64 for x in values)))
    header = [MAGIC_OUT, 1, n, best, best_score, count, OUT_ROW, 32] + h[22:30]
    return 0, struct.pack("<16Q", *(x & MASK64 for x in header)) + b"".join(out_rows)


def decode(raw):
    h = struct.unpack_from("<16Q", raw)
    if h[0:2] != (MAGIC_OUT, 1) or h[6:8] != (OUT_ROW, 32) or len(raw) != OUT_HEADER + h[2] * OUT_ROW:
        raise ValueError("invalid native selection response")
    rows = []
    for i in range(h[2]):
        values = struct.unpack_from("<12Q", raw, OUT_HEADER + OUT_ROW * i)
        rows.append({"candidate_sha256":struct.pack("<4Q", *values[:4]).hex(),
                     "index":values[4], "rejection_bits":values[5],
                     "score_lower_q32":signed(values[6]), "mean_delta_lower_q32":signed(values[7]),
                     "risk_delta_upper_q32":signed(values[8]), "calls_delta_upper_q32":signed(values[9]),
                     "risk_penalty_upper_q32":signed(values[10]), "call_penalty_upper_q32":signed(values[11])})
    return {"selected_index":h[3], "selected_score_lower_q32":signed(h[4]),
            "eligible_count":h[5], "policy_sha256":struct.pack("<4Q", *h[8:12]).hex(),
            "evidence_sha256":struct.pack("<4Q", *h[12:16]).hex(), "rows":rows}
