"""Independent exact input-word lift and CPython binary64 cross-check.

No HIA or frozen reference_words import. Fraction-to-float conversion is a
separate RNE path, used only on strictly normal bounded values. Exact rational
D_S retains the stored h+hn column sum, rather than inverting a transition.
"""
from fractions import Fraction
import math
import struct


def need(condition, message):
    if not condition:
        raise ValueError(message)


def w(raw, offset):
    return struct.unpack_from("<Q", raw, offset)[0]


def q(word):
    value = struct.unpack("<d", struct.pack("<Q", word))[0]
    need(math.isfinite(value) and value > 0 and (word >> 52) != 0,
         "positive normal input word")
    return Fraction.from_float(value)


def rn(number):
    value = float(number)
    word = struct.unpack("<Q", struct.pack("<d", value))[0]
    need(math.isfinite(value) and value > 0 and 0 < (word >> 52) < 2047,
         "normal independent rounded operation")
    return word


def tree(values):
    work = list(values)
    while len(work) > 1:
        work = [rn(q(work[i]) + q(work[i + 1])) if i + 1 < len(work) else work[i]
                for i in range(0, len(work), 2)]
    return work[0]


def check(source, output):
    need(len(source) == 21072 and len(output) == 17648, "complete byte extents")
    old, new, before, after = source[64:1776], source[1776:3488], source[3488:], output[64:]
    cursor, history = w(before, 16), w(before, 64)
    need(old[128:1184] == new[128:1184], "exact unchanged dynamics")
    need(output[:8] == b"GPEOUT01" and
         struct.unpack_from("<7Q", output, 8) ==
         (1, w(source, 16), w(before, 72), w(source, 24), cursor, 1, 1),
         "complete header echoes and distinct generation")
    allowed = set(range(32, 64)) | set(range(72, 80)) | set(range(128, 152))
    allowed |= set(range(160, 17584))
    need(all(before[i] == after[i] for i in range(17584) if i not in allowed),
         "cursor/history/sequence/lineage and every unchanged byte")
    need(after[32:64] == new[32:64] and w(after, 72) == w(source, 24),
         "new tag and generation")
    old_products, new_products = [], []
    for i in range(33):
        for j in range(33):
            old_products.append(rn(q(w(old, 1184 + 8 * i)) * q(w(old, 1448 + 8 * j))))
            new_products.append(rn(q(w(new, 1184 + 8 * i)) * q(w(new, 1448 + 8 * j))))
    need(tree(old_products) == w(before, 144) and tree(new_products) == w(after, 144),
         "independent full prior-product tree metadata")
    ratios = [rn(q(b) / q(a)) for a, b in zip(old_products, new_products, strict=True)]
    need(all(Fraction(1, 4) <= q(r) <= 4 for r in ratios), "actual rounded ratio bound")
    masses = [w(before, 160 + 8 * i) for i in range(2178)]
    exact_tau = [q(mass) * q(ratios[i % 1089]) for i, mass in enumerate(masses)]
    rounded_tau = [rn(v) for v in exact_tau]
    total = tree(rounded_tau)
    expected_masses = [rn(q(v) / q(total)) for v in rounded_tau]
    need(expected_masses == [w(after, 160 + 8 * i) for i in range(2178)],
         "all 2178 words through an independent binary64 rounding path")
    floor_word = (959 - 14 * cursor) << 52
    need(all(floor_word <= v <= 0x3FF0000000000000 for v in expected_masses) and
         0x3FF0000000000000 - 8192 <= tree(expected_masses) <= 0x3FF0000000000000 + 4096,
         "original codec floor and pairwise tolerance")
    if cursor == 0:
        exact = (Fraction(1), Fraction(1, 2))
    else:
        y = (history >> (cursor - 1)) & 1
        denominator, numerator = Fraction(0), Fraction(0)
        for index, mass in enumerate(exact_tau):
            node, plus = index % 1089, index >= 1089
            i, j = divmod(node, 33)
            lp = q(w(old, (128 if plus else 392) + 8 * i))
            ly = lp if y else q(w(old, (392 if plus else 128) + 8 * i))
            scale = Fraction(1) if cursor == 1 else q(w(old, 656 + 8 * j)) + q(w(old, 920 + 8 * j))
            denominator += mass / (ly * scale)
            numerator += mass * lp / ly
        exact = (sum(exact_tau, Fraction(0)) / denominator, numerator / denominator)
    errors = [abs(q(w(after, 128 + 8 * i)) / exact[i] - 1) for i in range(2)]
    need(all(error < Fraction(1, 1 << 48) for error in errors), "exact raw-lift relative bound")
    if cursor == 0:
        need((w(after, 128), w(after, 136)) == (0x3FF0000000000000, 0x3FE0000000000000),
             "seed metadata exactly one/half")
    return {"exact_values": exact, "relative_error": [
            {"numerator_hex": hex(v.numerator), "denominator_hex": hex(v.denominator)}
            for v in errors], "bound": "strictly < 2^-48",
            "full_mass_word_checks": 2178, "fresh_history_bit_replay": False}
