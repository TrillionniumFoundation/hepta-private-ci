"""Exact fixed binary-tree reduction bounds; no filter or native execution."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time

RULE_HASHES = {
    "h13_lower_n33": "d5406372beef07c409e8a812022ea1a86576eb9bc33514f8dfc04e9856dc6b84",
    "p21_upper_n33": "c700ae71af7494640e8e9f1d7c6169bdb28c53a1fcaab4f1d8aa4be62d749e37",
    "symmetric22_lower_n33": "93fe40f7b2a12b3fce59cb38a3216e91ac5bbfc38012cc9a07c920f3270ccfa9",
    "symmetric22_upper_n33": "ef7e470140940fdf76528cfa003a4609c7712d7b6c3d84c87cd54c41928fd52c",
    "uniform_lower_n33": "961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1",
    "uniform_upper_n33": "b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1",
}
LIMIT_BITS = 65536
ROUND_BITS = 128
STARTED = time.monotonic()
CHECKS = 0


def check(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(label)
    if time.monotonic() - STARTED >= 15:
        raise TimeoutError("exact inequality review wall limit")


def bounded(q):
    check(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= LIMIT_BITS,
          "bounded retained Fraction")
    return q


def power_two(n):
    return F(2**n) if n >= 0 else F(1, 2**(-n))


def qhex(q):
    return [format(q.numerator, "x"), format(q.denominator, "x")]


def ceiling(q):
    bounded(q)
    scale = 1 << ROUND_BITS
    result = F(-((-q.numerator * scale) // q.denominator), scale)
    check(0 <= result - q < F(1, scale), "outward reported upper bound")
    return qhex(result)


def literal(text):
    # Only stdlib decoding, never candidate forward arithmetic.
    v = float.fromhex(text)
    check(v.hex() == text, "canonical original binary64")
    return F.from_float(v)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024**2, 2 * 1024**2))
    signal.alarm(20)
    source = Path(__file__).read_bytes()
    source_sha = hashlib.sha256(source).hexdigest()
    records = []
    for name, expected in sorted(RULE_HASHES.items()):
        path = Path(args.rules) / ("RULE_" + name + ".json")
        raw = path.read_bytes()
        check(len(raw) < 1024**2 and hashlib.sha256(raw).hexdigest() == expected,
              "complete original qualified rule identity")
        obj = json.loads(raw)
        check(obj["config"]["nodes"] == 33 and len(obj["nodes"]) == 33, "fixed node count")
        xs = [literal(row["f64_node_hex"]) for row in obj["nodes"]]
        ws = [literal(row["f64_weight_hex"]) for row in obj["nodes"]]
        coefficients = xs + [1-x for x in xs]
        check(min(coefficients) >= power_two(-11), "minimum exact literal coefficient")
        check(min(ws) >= power_two(-20), "minimum exact literal weight")
        check(F(7, 8) <= sum(ws) <= F(9, 8), "bounded exact literal weight sum")
        check(all(xs[i] < xs[i+1] for i in range(32)), "ordered original nodes")
        records.append({"rule": name, "bytes": len(raw), "sha256": expected,
                        "coefficient_min": qhex(min(coefficients)),
                        "weight_min": qhex(min(ws)), "weight_sum": qhex(sum(ws))})
    u, delta = power_two(-53), power_two(-1074)
    sigma = 12*u/(1-12*u)
    check(sigma >= 12*u and sigma < 1, "fixed depth twelve sum coefficient")
    for n, depth in ((1089, 11), (2178, 12)):
        levels = 0; additions = 0; width = n
        while width > 1:
            additions += width//2; width = (width+1)//2; levels += 1
        check(levels == depth and additions == n-1, "fixed pairwise tree work and depth")
    for degree in range(3):
        check((1-u*u)**(degree+1) >= 1-sigma*sigma, "signed moment double sided bound")
    l, r = 1-u, 1+u
    ml, mu = l/(1+sigma), r/(1-sigma)
    a = power_two(-11)
    check(F(81, 64)*r*(1+sigma) < 2, "initial product sum below two")
    check(F(1, 4)*power_two(-40)*l*l > power_two(-44), "initial mass lower bound")
    check(l**320 > F(1, 2), "positive state retained error factor")
    check(power_two(-44-11*64)*l**320 > power_two(-749), "minimum state")
    check(power_two(-749)*a*a*l*l > power_two(-774), "positive summary intermediate")
    local_e_low = a*ml*l**4*(1-sigma)
    local_e_high = (1-a)*mu*r**4*(1+sigma)
    check(0 < local_e_low < local_e_high < 1, "local evidence stays interior")
    check((l**6*(1-sigma)/(1+sigma))**64 > F(1, 2), "cumulative evidence extra factor")
    check((local_e_low*l)**64 > power_two(-706), "cumulative evidence normal")
    rows = []
    for t in range(65):
        k = 2 if t == 0 else 5*t-1
        lo, hi = bounded(ml*(l/r)**k), bounded(mu*(r/l)**k)
        errors = [bounded(max(F(0), 1-lo*l**j*(1-sigma), hi*r**j*(1+sigma)-1))
                  for j in range(3)]
        e0, e1, e2 = errors
        z = bounded(2*e0+2*u*(1+e0)+delta)
        cph = bounded(e2/2+e1+e1*e1/2+4*u*(1+e1)**2+4*delta)
        cpz = bounded(2*e1+(1+e1)*z+4*u*(1+e1)*(1+z)+4*delta)
        chz = bounded(e1+(1+e1)*z/2+4*u*(1+e1)*(1+z)+4*delta)
        forecast_layers = 2 if t == 0 else 5
        forecast = bounded(max(F(0), 1-lo*l**forecast_layers*(1-sigma),
                               hi*r**forecast_layers*(1+sigma)-1))
        if t:
            el = bounded(l**(t+k)*(1-sigma)/(r*r*(1+sigma)))
            eh = bounded(r**(t+k)*(1+sigma)/(l*l*(1-sigma)))
            evidence = bounded(max(1-el, eh-1))
        else:
            evidence = F(0)
        values = {"positive_probability_relative": e0, "positive_one_product_relative": e1,
                  "positive_two_product_relative": e2, "signed_z_absolute": z,
                  "covariance_ph_absolute": cph, "covariance_pz_absolute": cpz,
                  "covariance_hz_absolute": chz, "forecast_relative": forecast,
                  "cumulative_evidence_relative": evidence}
        rows.append({"observations": t, "path_error_layers": k,
                     "upper_bounds_qhex": {n: ceiling(v) for n, v in values.items()}})
    check(Path(__file__).read_bytes() == source, "checker source unchanged")
    result = {"schema": "hepta.gaussian-node.pairwise-roundoff.exact-inequalities.r0",
              "status": "passed_exact_arithmetic_under_explicit_rounding_assumptions",
              "source_sha256": source_sha, "original_rules": records, "horizons": rows,
              "unit_roundoff": qhex(u), "pairwise_depth12_error_coefficient": qhex(sigma),
              "pairwise_source_implemented": False, "binary64_runtime_qualification": False,
              "parent_checker_git_blob": "c66b02efd50467b73b79e71b19a5aef0c64bab0a",
              "reduction_depth_maximum": 12, "native_calls": 0, "HIA_calls": 0,
              "candidate_imports": 0, "candidate_forward_calls": 0, "Gaussian_constructor_calls": 0,
              "original_scientific_reexecutions": 0, "checks_before_output": CHECKS,
              "elapsed_before_output_seconds": time.monotonic()-STARTED,
              "source_literal_decode_is_not_model_execution": True}
    data = (json.dumps(result, sort_keys=True, indent=2)+"\n").encode()
    check(len(data) < 2*1024**2, "result size")
    output = Path(args.output)
    with open(output, "xb") as handle:
        os.chmod(output, 0o600)
        handle.write(data); handle.flush(); os.fsync(handle.fileno())
    check(output.read_bytes() == data, "saved result exact")
    signal.alarm(0)
    print(json.dumps({"status": result["status"], "bytes": len(data),
                      "sha256": hashlib.sha256(data).hexdigest(), "horizons": 65,
                      "candidate_forward_calls": 0, "elapsed_seconds": time.monotonic()-STARTED}))


if __name__ == "__main__":
    main()
