"""Host-only fixed boundary checks; no scientific imports, seeds or native calls."""

import argparse
import hashlib
import json
import os
import resource
import struct
import time
from fractions import Fraction
from pathlib import Path

BASE = 1 << 16
MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1
RADIUS = 1 << 27


def require(condition, message):
    if not condition:
        raise ValueError(message)


def i64(value):
    require(-(1 << 63) <= value < 1 << 63, "signed64 intermediate")
    return value


def add32(high, low, term):
    """Simulate only the proposed SSA decomposition, including wrap casts."""
    i64(term)
    require(0 <= low <= MASK32, "low32 domain")
    bits = term & MASK64
    term_high = bits >> 32
    if term_high >= 1 << 31:
        term_high -= 1 << 32
    summed = low + (bits & MASK32)
    require(summed < 1 << 33, "low addition width")
    result = (i64(i64(high + term_high) + (summed >> 32)), summed & MASK32)
    require(
        result[0] * (1 << 32) + result[1] == high * (1 << 32) + low + term,
        "preflight accumulator equivalence",
    )
    require(abs(result[0]) < 1 << 35, "valid-frame preflight high width")
    return result


def limbs(value):
    require(0 <= value < 1 << 192, "unsigned192 domain")
    return [(value >> (16 * index)) & (BASE - 1) for index in range(12)]


def multiply(left, right, counters):
    require(
        0 <= left < 1 << 75 and 0 <= right < 1 << 75,
        "only proved moment-domain operands",
    )
    first, second = limbs(left), limbs(right)
    carry, answer = 0, []
    for column in range(12):
        total = carry
        for index in range(column + 1):
            total += first[index] * second[column - index]
            counters["limb_products"] += 1
        require(total < 1 << 36, "Comba column signed64/u64 bound")
        counters["maximum_comba_full"] = max(counters["maximum_comba_full"], total)
        answer.append(total & (BASE - 1))
        carry = total >> 16
        require(carry <= 12 * (BASE - 1), "Comba carry induction")
    result = sum(digit << (16 * index) for index, digit in enumerate(answer))
    require(carry == 0 and result == left * right, "no omitted high product bits")
    return result


def scaled_compare(left, left_scale, right, right_scale, counters):
    first, second = limbs(left), limbs(right)
    lc = rc = comparison = 0
    for x, y in zip(first, second, strict=True):
        a, b = x * left_scale + lc, y * right_scale + rc
        require(0 <= a < 1 << 27 and 0 <= b < 1 << 27, "scaled limb width")
        ad, bd = a & (BASE - 1), b & (BASE - 1)
        if ad != bd:
            comparison = (ad > bd) - (ad < bd)
        lc, rc = a >> 16, b >> 16
        counters["scaled_limb_pairs"] += 1
    require(lc == rc == 0, "scaled192 comparison lost high carry")
    exact = (left * left_scale > right * right_scale) - (
        left * left_scale < right * right_scale
    )
    require(comparison == exact, "low-to-high comparison precedence")
    return comparison


def quantize(numerator, denominator, lower, upper, counters):
    require(denominator > 0, "positive determinant")
    original, comparisons = (lower, upper), 0
    while lower < upper:
        midpoint = lower + (upper - lower + 1) // 2
        odd = 2 * midpoint - 1
        sign = (numerator > 0) - (numerator < 0)
        threshold_sign = (odd > 0) - (odd < 0)
        cmp = scaled_compare(abs(numerator), 2, denominator, abs(odd), counters)
        passed = (
            (cmp >= 0 if odd > 0 else cmp <= 0)
            if sign == threshold_sign
            else sign > threshold_sign
        )
        if passed:
            lower = midpoint
        else:
            upper = midpoint - 1
        comparisons += 1
    value = Fraction(numerator, denominator) + Fraction(1, 2)
    rounded = value.numerator // value.denominator
    require(
        lower == min(original[1], max(original[0], rounded)),
        "projected half-up quantization",
    )
    require(comparisons <= (9 if original == (64, 512) else 11), "binary search bound")
    return lower, comparisons


def fold(rows):
    a = b = c = e = energy = 0
    ah = al = bh = bl = 0
    physical = [Fraction() for _ in range(5)]
    require(len(rows) <= 512, "fixed ABI count")
    for index, row in enumerate(rows):
        hx, hy, zx, zy, ticks, ux, uy = row
        require(
            all(type(v) is int for v in row) and 0 <= ticks <= 512,
            "fixed ABI scalar domain",
        )
        require(
            hx * hx + hy * hy <= RADIUS**2
            and zx * zx + zy * zy <= RADIUS**2
            and max(abs(ux), abs(uy)) <= 4096,
            "fixed ABI balls/drive",
        )
        rx, ry = (
            i64(zx - hx - i64(16 * ticks * ux)),
            i64(zy - hy - i64(16 * ticks * uy)),
        )
        require(max(abs(rx), abs(ry)) <= 9 * (1 << 25), "residual bound")
        az, bz = i64(i64(ux * zx) + i64(uy * zy)), i64(i64(-uy * zx) + i64(ux * zy))
        cr, er = i64(i64(ux * rx) + i64(uy * ry)), i64(i64(-uy * rx) + i64(ux * ry))
        at, bt = i64(ticks * ticks * az), i64(ticks * ticks * bz)
        ah, al = add32(ah, al, at)
        bh, bl = add32(bh, bl, bt)
        a += at
        b += bt
        c -= 65536 * ticks * cr
        e += 65536 * ticks * er
        energy += ticks * ticks * (ux * ux + uy * uy)
        require(
            (ah * (1 << 32) + al, bh * (1 << 32) + bl) == (a, b), "full prefix identity"
        )
        require(a * a + b * b <= (index + 1) ** 2 * (1 << 115), "prefix AB norm bound")
        require(
            max(abs(c), abs(e)) < 1 << 75 and energy <= 1 << 52, "prefix CE/Q bound"
        )
        dt = Fraction(ticks, 256)
        h, z, u = (
            [Fraction(x, 1 << 24) for x in (hx, hy)],
            [Fraction(x, 1 << 24) for x in (zx, zy)],
            [Fraction(x, 4096) for x in (ux, uy)],
        )
        residual = [z[k] - h[k] - dt * u[k] for k in range(2)]
        additions = [
            dt**2 * (u[0] * z[0] + u[1] * z[1]),
            dt**2 * (-u[1] * z[0] + u[0] * z[1]),
            -dt * (u[0] * residual[0] + u[1] * residual[1]),
            dt * (-u[1] * residual[0] + u[0] * residual[1]),
            dt**2 * sum(x * x for x in u),
        ]
        physical = [x + y for x, y in zip(physical, additions, strict=True)]
    converted = [
        x * (1 << power)
        for x, power in zip(physical, (52, 52, 60, 60, 40), strict=True)
    ]
    require(converted == [a, b, c, e, energy], "independent physical-unit scale/sign")
    return a, b, c, e, energy


def signed_add(first, second, counters):
    a, b = abs(first), abs(second)
    addition = first * second >= 0
    if addition:
        left, right, sign = a, b, (first + second > 0) - (first + second < 0)
    else:
        left, right = max(a, b), min(a, b)
        sign = ((first > 0) - (first < 0)) if a >= b else ((second > 0) - (second < 0))
    carry, digits = 0, []
    for x, y in zip(limbs(left), limbs(right), strict=True):
        if addition:
            full = x + y + carry
            require(full <= 131071, "magnitude addition width")
            digits.append(full & (BASE - 1))
            carry = full >> 16
        else:
            difference = x - y - carry
            require(-65536 <= difference <= 65535, "signed borrow width")
            carry = int(difference < 0)
            digits.append(difference + BASE if carry else difference)
        counters["signed_limb_updates"] += 1
    magnitude = sum(value << (16 * index) for index, value in enumerate(digits))
    if magnitude == 0:
        sign = 0
    require(
        carry == 0 and sign * magnitude == first + second,
        "signed192 addition/canonical zero",
    )
    return sign * magnitude


def cases():
    m = RADIUS
    return [
        ("empty", [], 1),
        ("zero-time", [(m, 0, -m, 0, 0, 4096, 4096)], 512),
        ("zero-drive", [(m, 0, -m, 0, 512, 0, 0)], 512),
        ("full-domain-width-witness", [(m, 0, -m, 0, 512, 4096, 4096)], 512),
        ("reflected-drive", [(m, 0, -m, 0, 512, -4096, 4096)], 512),
        ("orthogonal-state", [(0, m, m, 0, 512, 4096, -4096)], 512),
        (
            "nonzero-rows-cancel",
            [(m, 0, m, 0, 512, 4096, 4096), (-m, 0, -m, 0, 512, 4096, 4096)],
            256,
        ),
        ("small-det", [(0, 0, 1, 0, 1, 1, 0)], 1),
        ("small-det-negative-B", [(0, 0, 0, -1, 1, 1, 0)], 1),
    ]


def verify_case(name, rows, counters):
    a, b, c, e, energy = fold(rows)
    values = {"A": a, "B": b, "C": c, "E": e, "Q": energy}

    def product(x, y):
        magnitude = multiply(abs(x), abs(y), counters)
        return ((x * y > 0) - (x * y < 0)) * magnitude

    det = signed_add(product(a, a), product(b, b), counters)
    nl = signed_add(product(a, c), -product(b, e), counters)
    no = signed_add(product(b, c), product(a, e), counters)
    require(det == a * a + b * b <= 1 << 133, "tight determinant upper bound")
    require(
        nl == a * c - b * e and no == b * c + a * e, "exact matrix inverse numerators"
    )
    require(nl * nl + no * no == det * (c * c + e * e), "complex-product norm identity")
    limit = 19 * (1 << 137)
    require(
        abs(a * c) + abs(b * e) <= limit and abs(b * c) + abs(a * e) <= limit,
        "uncancelled products bounded before signed accumulation",
    )
    require(
        max(abs(nl), abs(no)) < 1 << 142 and 1537 * det < 1 << 144,
        "numerator and comparison width",
    )
    require((a == b == 0) == (det == 0), "preflight zero test iff HOLD")
    values.update(D=det, NL=nl, NO=no)
    candidate, searches = None, None
    if det:
        lam, count_l = quantize(nl, det, 64, 512, counters)
        omg, count_o = quantize(no, det, -768, 768, counters)
        candidate, searches = [lam, omg], [count_l, count_o]
    if name == "full-domain-width-witness":
        expected = {
            "A": -(1 << 66),
            "B": 1 << 66,
            "C": 10 * (1 << 71),
            "E": 1 << 74,
            "Q": 1 << 52,
            "D": 1 << 133,
            "NL": -18 * (1 << 137),
            "NO": 1 << 138,
        }
        require(values == expected, "closed-form legal width witness")
        require(
            det.bit_length() == 134 and abs(nl).bit_length() == 142,
            "128-bit insufficiency witness",
        )
    if name == "nonzero-rows-cancel":
        require(
            all(
                row[4] != 0 and (row[2] or row[3]) and (row[5] or row[6])
                for row in rows
            )
            and a == b == 0
            and c != 0,
            "any-informative precheck counterexample",
        )
    return {
        "name": name,
        "rows": len(rows),
        "statistics": {k: str(v) for k, v in values.items()},
        "bit_lengths": {k: abs(v).bit_length() for k, v in values.items()},
        "outcome": "candidate" if det else "HOLD",
        "coefficients_q8": candidate,
        "quantizer_comparisons": searches,
    }


def check_quantizer(counters):
    count = 0
    for lower, upper in ((64, 512), (-768, 768)):
        for denominator in (2, 1 << 128):
            for value in sorted(
                {lower - 1, lower, lower + 1, 0, upper - 1, upper, upper + 1}
            ):
                for offset in (-1, 0, 1):
                    numerator = (2 * value - 1) * denominator // 2 + offset
                    quantize(numerator, denominator, lower, upper, counters)
                    count += 1
    scaled_compare(18 * (1 << 137), 2, 1 << 133, 1537, counters)
    require(1537 * (1 << 133) < 1 << 144, "maximum conservative threshold width")
    signed_add(19 * (1 << 137), -19 * (1 << 137), counters)
    carry = 0
    for _ in range(12):
        full = 12 * (BASE - 1) ** 2 + carry
        require(full < 1 << 36, "worst column sum proof probe")
        carry = full >> 16
        require(carry <= 12 * (BASE - 1), "worst carry induction probe")
    return count


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    source = Path(__file__).resolve().parent
    raw = args.source_manifest.read_bytes()
    require(
        hashlib.sha256(raw).hexdigest() == args.source_pin, "external design source pin"
    )
    manifest = json.loads(raw)
    names = {"MATH_CONTRACT_ZH.md", "HIA_DESIGN_ZH.md", "README.md", "verify_bounds.py"}
    require(set(manifest["files"]) == names, "complete fixed design source closure")
    captured = {}
    for name in names:
        data = (source / name).read_bytes()
        require(
            manifest["files"][name]
            == {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)},
            "design source differs",
        )
        captured[name] = data
    output = args.output.resolve()
    require(output != source and source not in output.parents, "output outside source")
    output.mkdir(parents=True, exist_ok=False)
    counters = {
        "limb_products": 0,
        "maximum_comba_full": 0,
        "scaled_limb_pairs": 0,
        "signed_limb_updates": 0,
    }
    write(
        output / "STARTED.json",
        {
            "source_pin": args.source_pin,
            "new_native_calls": 0,
            "new_research_seeds": 0,
            "scope": "fixed arithmetic boundary check",
        },
    )
    records = []
    for name, pattern, repeats in cases():
        rows = pattern * repeats
        result = verify_case(name, rows, counters)
        encoded = b"".join(struct.pack("<iiiiHhh", *row) for row in rows)
        with (output / (name + ".bin")).open("xb") as handle:
            handle.write(encoded)
        result.update(
            pattern=pattern,
            repeats=repeats,
            source_bytes=len(encoded),
            source_sha256=hashlib.sha256(encoded).hexdigest(),
        )
        records.append(result)
    probes = check_quantizer(counters)
    require(
        args.source_manifest.read_bytes() == raw
        and all(
            (source / name).read_bytes() == value for name, value in captured.items()
        ),
        "source changed during boundary check",
    )
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {
        "schema": "hepta.native-iv-design.fixed-boundaries.v1",
        "status": "PASS_ARITHMETIC_ONLY",
        "source_pin": args.source_pin,
        "source_unchanged": True,
        "cases": records,
        "fixed_abi_frames": len(records),
        "fixed_rows_checked": sum(r["rows"] for r in records),
        "ratio_primitive_probes": probes,
        "host_simulation_counters": counters,
        "new_native_calls": 0,
        "new_research_seeds": 0,
        "quality_labels": 0,
        "native_iv_qualified": False,
        "limitations": [
            "finite fixtures supplement the analytic full-domain proof",
            "host limb simulation is not native execution",
            "ratio probes are not additional ABI observations",
        ],
        "runtime": {
            "wall_ns": time.perf_counter_ns() - started,
            "cpu_ns": time.process_time_ns() - cpu,
            "maxrss_kib": usage.ru_maxrss,
        },
    }
    write(output / "RESULT.json", result)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "status",
                    "fixed_abi_frames",
                    "fixed_rows_checked",
                    "ratio_primitive_probes",
                    "new_native_calls",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
