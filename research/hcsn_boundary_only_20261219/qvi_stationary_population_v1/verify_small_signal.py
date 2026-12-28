"""Independent high-precision Green integration of the linearized responses."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

import mpmath as mp


def encode(value):
    return {"real": str(mp.re(value)), "imaginary": str(mp.im(value))}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def analytic(case, s):
    v, diffusion, lam, g, r, d = [mp.mpf(case[key]) for key in ("v", "diffusion", "lam", "call_scale", "refractory", "gap")]
    delta = mp.sqrt(v * v + 4 * diffusion * s)
    ls = 2 * s / (v + delta)
    gamma = (v + delta) / (2 * diffusion)
    j0 = 1 / (r + d / v)
    cj = j0 * ls / (-mp.expm1(-s * r - ls * d))
    r1 = -mp.expm1(-ls * d) / s
    rx = (d - v * r1) / s
    e = mp.exp(-lam * d)
    es = mp.exp(-ls * d)
    kappa = lam * (v + diffusion * lam)
    if s == kappa:
        a2 = v + 2 * diffusion * lam
        re = d * e / a2
        rp = e * (d / a2 + lam * d * d / (2 * a2) + lam * d * diffusion / (a2 * a2))
    else:
        re = (e - es) / (s - kappa)
        derivative = (-d * e * (s - kappa) + (e - es) * (v + 2 * diffusion * lam)) / (s - kappa)**2
        rp = re - lam * derivative
    rc = g / lam * (re - r1 + lam * rx)
    fe = -mp.expm1(-lam * d) / (lam * (v + diffusion * lam))
    fp = (2 * v + 3 * diffusion * lam) * (-mp.expm1(-lam * d)) / (lam * (v + diffusion * lam)**2) - d * e / (v + diffusion * lam)
    laplace = (g * lam / (gamma**2 * (gamma + lam)), (gamma + 2 * lam) / (gamma + lam)**2)
    shape = (g * (d / v - fe), lam * (fe - fp))
    cc = -j0 / diffusion * laplace[0] + mp.exp(-s * r) * cj * rc - j0 * shape[0]
    cp = -j0 / diffusion * laplace[1] + mp.exp(-s * r) * cj * rp - j0 * shape[1]
    cm = -j0 / (diffusion * gamma) + mp.exp(-s * r) * cj * r1
    return {"event": cj, "call": cc, "risk": cp, "active_mass": cm, "resolvent_call": rc, "resolvent_risk": rp, "laplace": laplace, "shape": shape, "lambda_s": ls, "gamma_s": gamma, "delta": delta, "j0": j0}


def independent_integrals(case, s, values):
    v, diffusion, lam, g, r, d = [mp.mpf(case[key]) for key in ("v", "diffusion", "lam", "call_scale", "refractory", "gap")]
    delta = values["delta"]
    gamma = values["gamma_s"]

    def green(x):
        return mp.exp(-v * (x - d) / (2 * diffusion)) / delta * (mp.exp(-delta * abs(x - d) / (2 * diffusion)) - mp.exp(-delta * (x + d) / (2 * diffusion)))

    def occupation(x):
        if x <= d:
            return -mp.expm1(-v * x / diffusion) / v
        return -mp.expm1(-v * d / diffusion) * mp.exp(-v * (x - d) / diffusion) / v

    functions = (lambda x: g / lam * (mp.expm1(-lam * x) + lam * x), lambda x: (1 + lam * x) * mp.exp(-lam * x))
    derivatives = (lambda x: -g * mp.expm1(-lam * x), lambda x: -lam * lam * x * mp.exp(-lam * x))
    results = {}
    for index, (name, function, derivative) in enumerate(zip(("call", "risk"), functions, derivatives)):
        reward = mp.quad(lambda x: function(x) * green(x), [0, d, d + 1, mp.inf])
        boundary = mp.quad(lambda x: function(x) * mp.exp(-gamma * x), [0, 1, mp.inf])
        shape = mp.quad(lambda x: derivative(x) * occupation(x), [0, d, d + 1, mp.inf])
        response = -values["j0"] / diffusion * boundary + mp.exp(-s * r) * values["event"] * reward - values["j0"] * shape
        results[name] = {"resolvent": reward, "laplace": boundary, "shape": shape, "response": response}
    gp = mp.diff(green, mp.mpf(0))
    reconstructed = diffusion * (values["j0"] / diffusion * gamma + values["event"] * mp.exp(-s * r) * gp) - v * values["j0"] / diffusion
    results["event_reconstructed"] = reconstructed
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    snapshot = output / "sources"
    snapshot.mkdir()
    identities = {}
    for name in ("verify_small_signal.py", "SMALL_SIGNAL_DEVELOPMENT.json", "SMALL_SIGNAL_ZH.md", "STATIONARY_REWARD_ZH.md"):
        shutil.copy2(here / name, snapshot / name)
        identities[name] = hashlib.sha256((here / name).read_bytes()).hexdigest()
    protocol = json.loads((here / "SMALL_SIGNAL_DEVELOPMENT.json").read_text())
    write(output / "identity.json", {"classification": protocol["classification"], "sources_sha256": identities, "python": sys.version, "mpmath": mp.__version__, "argv": sys.argv})
    mp.mp.dps = protocol["mpmath_digits"]
    checks = []

    def check(name, observed, expected, gate):
        error = abs(observed - expected) / max(1, abs(expected))
        record = {"name": name, "pass": bool(error <= gate), "scaled_error": float(error), "gate": gate, "observed": encode(observed), "expected": encode(expected)}
        checks.append(record)

    try:
        for case in protocol["cases"]:
            v, diffusion, lam, g, r, d = [mp.mpf(case[key]) for key in ("v", "diffusion", "lam", "call_scale", "refractory", "gap")]
            frequencies = [mp.mpc(*pair) for pair in protocol["complex_frequencies"]]
            if protocol["include_removable_resonance_s_equal_kappa"]:
                frequencies.append(lam * (v + diffusion * lam))
            records = []
            for s in frequencies:
                values = analytic(case, s)
                independent = independent_integrals(case, s, values)
                for index, name in enumerate(("call", "risk")):
                    for part, expected in (("resolvent", values["resolvent_" + name]), ("laplace", values["laplace"][index]), ("shape", values["shape"][index]), ("response", values[name])):
                        check(case["name"] + ":" + str(s) + ":" + name + ":" + part, independent[name][part], expected, protocol["quadrature_scaled_gate"])
                check(case["name"] + ":" + str(s) + ":event_shape_flux", independent["event_reconstructed"], values["event"], protocol["algebra_scaled_gate"])
                check(case["name"] + ":" + str(s) + ":total_mass", values["active_mass"] + values["event"] * (-mp.expm1(-s * r)) / s, 0, protocol["algebra_scaled_gate"])
                records.append({"s": encode(s), "responses": {name: encode(values[name]) for name in ("event", "call", "risk", "active_mass")}})
            def stationary_means(x):
                n = -mp.expm1(-lam * x)
                e = mp.exp(-lam * x)
                fe = n / (lam * (v + diffusion * lam))
                fc = g / lam * (fe - x / v + lam * (x*x/(2*v) + diffusion*x/(v*v)))
                fp = (2*v+3*diffusion*lam)*n/(lam*(v+diffusion*lam)**2)-x*e/(v+diffusion*lam)
                return fc/(r+x/v), fp/(r+x/v)
            targets = {"event": 1 / (v * (r + d / v)**2), "call": -mp.diff(lambda x: stationary_means(x)[0], d), "risk": -mp.diff(lambda x: stationary_means(x)[1], d), "active_mass": -r / (v * (r + d / v)**2)}
            probes = []
            for s in protocol["zero_frequency_probes"]:
                values = analytic(case, mp.mpf(s))
                probes.append({"s": s, "scaled_errors": {name: float(abs(values[name]-target)/max(1,abs(target))) for name,target in targets.items()}})
            final = analytic(case, mp.mpf(protocol["zero_frequency_probes"][-1]))
            for name, target in targets.items():
                check(case["name"] + ":dc:" + name, final[name], target, protocol["final_dc_scaled_gate"])
            write(output / (case["name"] + ".json"), {"case": case, "frequencies": records, "zero_frequency_probes": probes})
            print(json.dumps({"case": case["name"], "elapsed_seconds": time.perf_counter()-started}), flush=True)
        summary = {"classification": protocol["classification"], "all_pass": all(item["pass"] for item in checks), "check_count": len(checks), "checks": checks, "seconds": time.perf_counter()-started}
        write(output / "summary.json", summary)
        print(json.dumps({key:summary[key] for key in ("classification", "all_pass", "check_count", "seconds")}), flush=True)
        return 0 if summary["all_pass"] else 1
    except Exception:
        write(output / "failure.json", {"traceback":traceback.format_exc(), "checks":checks, "seconds":time.perf_counter()-started})
        raise


if __name__ == "__main__":
    sys.exit(main())
