"""Correct only the original-bank raw normalization; reuse preserved inputs."""
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp

from bounds import compile_bound

HERE = Path(__file__).resolve().parent


def main():
    started = time.perf_counter()
    protocol = json.loads((HERE/"RAW_CONVERSION_PROTOCOL.json").read_text())
    original = json.loads((HERE/protocol["parent_result"]).read_text())
    settings = json.loads((HERE/"PROTOCOL.json").read_text())
    mp.mp.dps = protocol["dps"]
    tolerance = mp.mpf(protocol["relative_gate"])
    checks, results = [], []
    def check(name, predicate):
        checks.append({"name": name, "passed": bool(predicate)})
    for index, entry in enumerate(original["actual_banks"]):
        rates, weights = [[float.fromhex(x) for x in entry[k]] for k in ("rates_hex", "weights_hex")]
        args = (settings["recoveries"], settings["hazard_upper"], [[0, 1], [1, 0]], rates, weights)
        low = compile_bound(*args)
        raw = compile_bound(*args, coefficient_profile="raw")
        for key in ("C", "D", "log_eta"):
            old, new = mp.mpf(entry["profiles"]["lowpass"][key]), mp.mpf(low[key])
            check(f"lowpass_identity:{index}:{key}", abs(old-new) <= tolerance*(1+abs(old)))
        check(f"raw_C_identity:{index}", abs(mp.mpf(raw["C"])-mp.mpf(low["D"])) <= tolerance*mp.mpf(low["D"]))
        for label, values in (("lowpass", low), ("raw", raw)):
            eta, p, epsilon, d = [mp.mpf(values[k]) for k in ("eta", "success_probability", "epsilon", "D")]
            check(f"positive_moment:{index}:{label}", eta > 0 and p > 0 and eta*(1+2*epsilon*d)/p <= mp.mpf('.5')*(1+tolerance))
        with mp.workdps(160):
            r, w = list(map(mp.mpf, rates)), list(map(mp.mpf, weights))
            c_ref = 2*mp.fsum(v*mp.exp(-l/2)/(l*l) for v, l in zip(w, r))
            d_ref = 2*mp.fsum(v*mp.exp(-l/2)/(l*l*l) for v, l in zip(w, r))
            epsilon_ref = mp.exp(-mp.mpf('1.8'))*(1-mp.exp(-mp.mpf('.25')))*(1-mp.exp(-mp.mpf('.375')))
            # The actual upper-rate sum is the sum of the original F64 inputs.
            epsilon_ref = mp.exp(-sum(mp.mpf(x) for x in settings["hazard_upper"]))*(1-mp.exp(-mp.mpf('.25')))*(1-mp.exp(-mp.mpf('.375')))
            log_p_ref = mp.log(epsilon_ref)-c_ref
            log_eta_ref = min(mp.log(min(r)/2), log_p_ref-mp.log(2)-mp.log(1+2*epsilon_ref*d_ref))
            refs = {"C": c_ref, "D": d_ref, "log_eta": log_eta_ref}
        for key, target in refs.items():
            check(f"independent_raw:{index}:{key}", abs(mp.mpf(raw[key])-target) <= tolerance*(1+abs(target)))
        results.append({"modes": entry["modes"], "requested_kernel_tolerance": entry["requested_kernel_tolerance"],
                        "lowpass": low, "raw": raw,
                        "old_raw_C": entry["profiles"]["raw"]["C"],
                        "raw_C_change": mp.nstr(mp.mpf(raw["C"])-mp.mpf(entry["profiles"]["raw"]["C"]), 40)})
    rejected = False
    try:
        compile_bound([.5], [1], [[1]], [1], [1], coefficient_profile="unknown")
    except ValueError:
        rejected = True
    check("invalid_profile", rejected)
    report = {"schema": "hepta.hcsn.memory-regeneration.raw-conversion.results.v2",
              "parent_sha256": hashlib.sha256((HERE/protocol["parent_result"]).read_bytes()).hexdigest(),
              "source_sha256": {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in ("bounds.py", "qualify_raw_conversion.py", "RAW_CONVERSION_PROTOCOL.json")},
              "checks": checks, "check_count": len(checks), "passed": all(x["passed"] for x in checks),
              "corrected_actual_banks": results, "elapsed_seconds": time.perf_counter()-started,
              "scope": "Targeted original-input raw conversion correction; no waiting-time integration or science grid repeated."}
    path = HERE/"RESULTS.raw_conversion.v2.json"
    with path.open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks), "elapsed_seconds": report["elapsed_seconds"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
