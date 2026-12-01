"""Independent rational certificate over every retained ACT input.

No floating interval helper is used. F16/F32 values are exact dyadic rationals;
the GELU enclosure and squared Cauchy inequality remain rational throughout.
"""
import argparse
import hashlib
import json
import time
from fractions import Fraction as F
from pathlib import Path

from reachability import load_base, read_safetensors


def dyad(values):
    ratios = [float(x).as_integer_ratio() for x in values]
    den = max(d for _, d in ratios)
    return [n * (den // d) for n, d in ratios], den


def main(args):
    start = time.process_time()
    raw = args.act_block.read_bytes()
    protocol = json.loads((args.run / "PROTOCOL.json").read_text())
    assert hashlib.sha256(raw).hexdigest() == protocol["act_block_sha256"]
    w0, b0, w2, b2 = load_base(raw)
    coeff = [dyad(w[:768]) for w in w0]
    output = [F(float(x)) - F(float(y)) for x, y in zip(w2[0], w2[1], strict=True)]
    output_norm2 = sum(F(float(x)) ** 2 for x in w2.ravel())
    original_rows = json.loads((args.run / "ROWS.private.json").read_text())
    captures = {}
    for line in (args.study / "JOURNAL.jsonl").read_text().splitlines():
        x = json.loads(line)
        if (x["event"] == "FULL_CAPTURE_RETURN_OR_FAILURE" and
            x["profile"] == "LEGACY_RAW_CAUSAL_QUOTES_V1" and not x["grad_enabled"]
            and len(x["row_ids"]) == 1):
            captures[x["row_ids"][0]] = x["raw_tensor_artifact"]
    proofs = []
    for row in original_rows:
        artifact = captures[row["row_id"]]
        path = args.study / artifact["name"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["feature_sha256"]
        xint, xden = dyad(read_safetensors(path)["act_input"][0, :768])
        hidden = []
        for j, (wint, wden) in enumerate(coeff):
            base = F(sum(a * b for a, b in zip(wint, xint, strict=True)), wden * xden) + F(float(b0[j]))
            low = base + sum(min(F(0), 2 * F(float(w))) for w in w0[j, 768:])
            high = base + sum(max(F(0), 2 * F(float(w))) for w in w0[j, 768:])
            hidden.append((max(low, F(0)) - F(2, 5), max(high, F(0))))
        margin = F(float(b2[0])) - F(float(b2[1]))
        margin += sum(w * (lo if w >= 0 else hi) for w, (lo, hi) in zip(output, hidden, strict=True))
        for width in (64, 256):
            bound = row["mask" + str(width)]
            h2 = sum(max(abs(lo), abs(hi)) ** 2 for lo, hi in hidden[:width])
            d2 = 2 * F(1, 200) ** 2 * output_norm2 * h2
            assert margin > 0 and margin ** 2 > d2
            assert F(bound["parent_margin_lower"]) <= margin
            assert F(bound["perturbation_upper"]) ** 2 >= d2
            assert F(bound["required_budget_multiplier_lower"]) ** 2 <= margin ** 2 / d2
            proofs.append({"row_id": row["row_id"], "width": width,
                           "margin": str(margin), "change_squared": str(d2), "passed": True})
    (args.run / "EXACT_PROOFS.private.json").write_text(json.dumps(proofs, indent=2) + "\n")
    result = {"rows": len(original_rows), "independent_exact_certificates": len(proofs),
              "linear_coordinates_checked": len(original_rows) * 256 * 768,
              "transcendental_approximation_used": False, "all_passed": True,
              "domain": protocol["domain"], "cpu_seconds": time.process_time() - start}
    (args.run / "EXACT_VERIFICATION.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("act-block", "run", "study"):
        p.add_argument("--" + name, type=Path, required=True)
    main(p.parse_args())
