"""Independent integer oracle over recorded v3 moments. No torch or Fraction.

Usage: python audit_moment_bits.py <unpacked-CLOUD_EVIDENCE-directory>.
No forecast or claim about ability to reconstruct the live episode source.
"""
import hashlib
import json
from pathlib import Path
import sys

INPUT = "0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59"
MASK = (1 << 52) - 1
UNIT = 1 << 1074
INVERSE_SCALE = UNIT * UNIT


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def integer(hex_bits):
    """Exact signed units of 2^-1074 for one finite binary64."""
    bits = int(hex_bits, 16)
    require(0 <= bits < (1 << 64) and f"{bits:016x}" == hex_bits, "IEEE width")
    exponent = (bits >> 52) & 2047
    require(exponent < 2047, "nonfinite")
    n = bits & MASK
    if exponent:
        n = ((1 << 52) + n) << (exponent - 1)
    return -n if bits >> 63 else n


def rne(n):
    """Return unsigned IEEE bits for exact n * 2^-2148, ties to even."""
    sign = int(n < 0) << 63
    n = abs(n)
    shift = max(1074, n.bit_length() - 53)
    q, r = divmod(n, 1 << shift)
    half = 1 << (shift - 1)
    q += int(r > half or (r == half and q % 2))
    if q == 1 << 53:
        q >>= 1
        shift += 1
    if q < 1 << 52:
        require(shift == 1074, "subnormal shift")
        return sign | q
    exponent = shift - 1073
    require(1 <= exponent < 2047, "unrepresentable moment")
    return sign | (exponent << 52) | (q & MASK)


def normalized(n):
    if n == 0:
        return ["0", 0]
    zeros = min(2148, (abs(n) & -abs(n)).bit_length() - 1)
    return [str(n >> zeros), 2148 - zeros]


def check(case, expected_ids, epoch):
    require(case["epoch_digest"] == epoch, "epoch")
    ids = [row["row_id"] for row in case["rows"]]
    require(ids == expected_ids and case["examples"] == len(ids), "source coverage/order")
    z = [[integer(x) for x in row["features_bits_hex"]] + [UNIT] for row in case["rows"]]
    y = [[integer(t) for t in row["targets_bits_hex"]] for row in case["rows"]]
    require(all(len(v) == 8 for v in z) and all(len(t) == 1 for t in y), "shape")
    # Full rectangular matrices, not a triangle followed by mirroring.
    gram = [sum(v[i] * v[j] for v in z) for i in range(8) for j in range(8)]
    cross = [sum(v[i] * t[0] for v, t in zip(z, y, strict=True)) for i in range(8)]
    require(gram[-1] == len(ids) * INVERSE_SCALE, "bias count")
    serialized = [gram[i * 8 + j] for i in range(8) for j in range(i + 1)] + cross
    require([normalized(n) for n in serialized] == case["exact"], "exact dyadics")
    for key, n, dim in [("gram", gram, [8, 8]), ("cross", cross, [8, 1])]:
        require(case[key]["shape"] == dim, "matrix shape")
        require(case[key]["bits"] == [rne(x) for x in n], "single rounding IEEE bits")
    return {"name": case["name"], "rows": ids, "wire_exact_entries": len(serialized),
            "rounded_matrix_entries": len(gram) + len(cross),
            "max_scaled_magnitude_bits": max(abs(x).bit_length() for x in serialized),
            "max_reduced_numerator_bits": max(abs(int(x)).bit_length() for x, _ in case["exact"]),
            "max_reduced_denominator_exponent": max(e for _, e in case["exact"])}


def main(root):
    require(hashlib.sha256((root / "INPUTS.tar.xz").read_bytes()).hexdigest() == INPUT, "frozen archive")
    pins = {}
    def fetch(name):
        raw = (root / name).read_bytes()
        pins[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)
    data = fetch("DATA.json")
    require(pins["DATA.json"] == "32d5146bdf2b3224cb023daa6b2a61753c7d35b9942dfd3e2680c1720a542a37", "data")
    ep = fetch("outputs/EPOCH.json")["digest"]
    a, b = data["row_ids"]
    merged = [row for pair in zip(a, b, strict=True) for row in pair]
    work = [("baseline/CASE.json", a + b), ("episode-0/CASE.json", a),
            ("episode-1/CASE.json", b), ("MERGED.json", merged)]
    checks = [check(fetch("outputs/" + name), ids, ep) for name, ids in work]
    print(json.dumps({"schema": "hepta.dyadic-v3.independent-integer-review.v1", "epoch_digest": ep,
                      "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "files_sha256": pins, "input_sha256": INPUT, "checks": checks,
                      "integer_products": 12 * 72, "new_model_calls": 0, "new_solver_calls": 0,
                      "new_user_examples": 0, "scope": "reported rows to moments only"},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]))

