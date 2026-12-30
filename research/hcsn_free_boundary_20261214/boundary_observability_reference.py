"""Finite boundary-history reconstruction; report every frozen noisy condition."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from numpy_contact_reference import CENTER, channels, closed_model, physical, prepare

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE/"boundary_observability_protocol_v1.json"
P = json.loads(PROTOCOL.read_text())
B0 = closed_model(CENTER)[0]


def mp_boundary(liquidity):
    r, delta, tax, coupon, principal, sigma, _, maturity = map(mp.mpf, CENTER)
    s2, rate = sigma*sigma, r+liquidity
    a = (r-delta-s2/2)/s2
    z, h = mp.sqrt(a*a+2*r/s2), mp.sqrt(a*a+2*rate/s2)
    eta, scale = 2*r/(s2*(z+a)), sigma*mp.sqrt(maturity)
    p, w = principal/maturity, coupon/(maturity*rate)
    d = mp.exp(-rate*maturity)*(p-w)
    flow = coupon-mp.expm1(-rate*maturity)*(p-w)
    eflow = (1-tax)*coupon-mp.expm1(-rate*maturity)*(p-w)
    cdf = lambda v: mp.erfc(-v/mp.sqrt(2))/2

    def tail(root, other, diagonal=False):
        factor = cdf(-root*scale)*mp.exp((root-other)*(root+other)*scale*scale/2)
        first = (cdf(other*scale)-factor)/(root+other)
        second = (scale*mp.exp(-(root*scale)**2/2)/mp.sqrt(2*mp.pi)
                  -root*scale*scale*cdf(-root*scale)) if diagonal else (cdf(-other*scale)-factor)/(root-other)
        return first+second

    ur, tr, uq, tq = tail(z, a), tail(z, h), tail(h, a), tail(h, h, True)
    s = (flow/(h-a)+d*uq+w*tq)/(s2*(1+h+a)/2+tq/maturity)
    return (eflow/eta+d*ur+(w-s/maturity)*tr)*2/(s2*(z+a+1))


def boundary(z, amplitude):
    ell = CENTER[6]+amplitude*np.tanh(z)
    return np.log(closed_model(physical(ell))[0]/B0)


def drift(state, amplitude):
    a, h, z = state
    ell = CENTER[6]+amplitude*np.tanh(z)
    model = prepare(physical(ell))
    x = a-np.log(model[0]/B0)
    _, _, call, risk = channels(model, np.asarray(x))
    f0 = -(1+.25*call/(1+call))*(x-.05)-1.62*risk
    return np.array([f0+h+P["known_input"], .03*(1.62*risk-h),
                     P["adaptation_rate"]*(2*x-z)])


def derivatives(z, amplitude):
    base = mp_boundary(mp.mpf(float(CENTER[6])))
    fn = lambda q: mp.log(mp_boundary(mp.mpf(float(CENTER[6]))+mp.mpf(amplitude)*mp.tanh(q))/base)
    return float(mp.diff(fn, mp.mpf(z))), float(mp.diff(fn, mp.mpf(z), 2))


def reconstruct(samples, step, amplitude):
    y = samples[2]
    low, high = CENTER[6]-amplitude, CENTER[6]+amplitude
    inverse = lambda ell: np.log(closed_model(physical(ell))[0]/B0)-y
    if not inverse(low) < 0 < inverse(high):
        return {"status": "observation_outside_reachable_boundary_range"}
    ell = brentq(inverse, low, high, xtol=np.nextafter(0., 1.), rtol=4*np.finfo(float).eps)
    scaled = (ell-CENTER[6])/amplitude
    if abs(scaled) >= 1:
        return {"status": "inverse_tanh_endpoint"}
    z = np.arctanh(scaled)
    b1, b2 = derivatives(float(z), amplitude)
    dy = (samples[0]-8*samples[1]+8*samples[3]-samples[4])/(12*step)
    ddy = (-samples[4]+16*samples[3]-30*samples[2]+16*samples[1]-samples[0])/(12*step*step)
    dz = dy/b1
    ddz = (ddy-b2*dz*dz)/b1
    x = (z+dz/P["adaptation_rate"])/2
    dx = (dz+ddz/P["adaptation_rate"])/2
    record = {"status": "partial", "estimated_margin": float(x), "estimated_z": float(z),
              "first_derivative": float(dy), "second_derivative": float(ddy),
              "inverse_b1": float(1/b1), "inverse_h_ddy": float(1/(2*P["adaptation_rate"]*b1))}
    if abs(x) > .08:
        record["status"] = "reconstructed_margin_outside_contact_profile"
        return record
    _, _, call, risk = channels(prepare(physical(ell)), np.asarray(x))
    f0 = -(1+.25*call/(1+call))*(x-.05)-1.62*risk
    h = dx+dy-f0-P["known_input"]
    record.update(status="reconstructed", state=[float(x+y), float(h), float(z)])
    return record


def instantaneous(state, amplitude):
    y = boundary(state[2], amplitude)
    b1, b2 = derivatives(float(state[2]), amplitude)
    da, _, dz = drift(state, amplitude)
    ddz = P["adaptation_rate"]*(2*(da-b1*dz)-dz)
    return [float(y), float(b1*dz), float(b2*dz*dz+b1*ddz)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain previous results")
    start = time.perf_counter()
    mp.mp.dps = P["boundary_derivative_reference"]["precision_digits"]
    rng = np.random.default_rng(P["seed"])
    noise = rng.standard_normal((len(P["relative_initial_states"]), len(P["observation_steps"]), 5))
    rows, reference_errors, integration = [], [], []
    for amplitude in P["amplitudes"]:
        for i, relative in enumerate(P["relative_initial_states"]):
            state = np.array(relative)
            state[0] += boundary(state[2], amplitude)
            ell = CENTER[6]+amplitude*np.tanh(state[2])
            reference_errors.append(abs(float(mp_boundary(mp.mpf(float(ell))))-closed_model(physical(ell))[0]))
            span = 2*max(P["observation_steps"])
            options = P["solver"]
            forward = solve_ivp(lambda t, s: drift(s, amplitude), (0, span), state, dense_output=True, **options)
            backward = solve_ivp(lambda t, s: drift(s, amplitude), (0, -span), state, dense_output=True, **options)
            integration.append({"amplitude": amplitude, "initial_index": i, "forward_success": forward.success,
                                "backward_success": backward.success, "forward_nfev": forward.nfev, "backward_nfev": backward.nfev})
            for j, step in enumerate(P["observation_steps"]):
                sampled_states = np.column_stack((backward.sol(-2*step), backward.sol(-step), state,
                                                  forward.sol(step), forward.sol(2*step)))
                clean = boundary(sampled_states[2], amplitude)
                for sigma in P["observation_noise_std"]:
                    samples = clean+sigma*noise[i, j]
                    row = {"amplitude": amplitude, "initial_index": i, "step": step, "noise_std": sigma,
                           "true_initial_state": state.tolist(), "clean_samples": clean.tolist(),
                           "observed_samples": samples.tolist(), "paired_noise": noise[i, j].tolist()}
                    row.update(reconstruct(samples, step, amplitude))
                    if row["status"] == "reconstructed":
                        row["state_error"] = (np.asarray(row["state"])-state).tolist()
                        row["maximum_state_error"] = float(np.max(abs(np.asarray(row["state"])-state)))
                    rows.append(row)
    amplitude = P["amplitudes"][0]
    base = np.array(P["relative_initial_states"][0]); base[0] += boundary(base[2], amplitude)
    alternatives = [base, base+np.array([.001, 0., 0.]), base+np.array([0., .001, 0.])]
    jets = [instantaneous(s, amplitude) for s in alternatives]
    zero_jets = [instantaneous(s, 0.) for s in alternatives]
    gate = P["noiseless_acceptance"]
    selected = [r for r in rows if r["noise_std"] == 0 and r["step"] == gate["observation_step"]]
    checks = {"all_54_frozen_conditions_retained": len(rows) == 54,
              "all_forward_backward_integrations": all(r["forward_success"] and r["backward_success"] for r in integration),
              "noiseless_frozen_step_state_reconstruction": all(r["status"] == "reconstructed" and r["maximum_state_error"] < gate["maximum_state_error"] for r in selected),
              "independent_high_precision_boundary": max(reference_errors) < gate["maximum_boundary_reference_error"],
              "same_instantaneous_message_different_first_or_second_derivative": jets[0][0] == jets[1][0] == jets[2][0] and jets[0][1] != jets[1][1] and jets[0][1] == jets[2][1] and jets[0][2] != jets[2][2],
              "zero_amplitude_unobservable": all(v == 0 for jet in zero_jets for v in jet)}
    checks = {name: bool(value) for name, value in checks.items()}
    files = [Path(__file__), PROTOCOL, HERE/"numpy_contact_reference.py", HERE/"THEORY_BOUNDARY_OBSERVABILITY_ZH.md"]
    report = {"schema": "hcsn-boundary-observability-result-v1", "status": "pass" if all(checks.values()) else "fail",
              "protocol": P, "checks": checks, "sources": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mp.__version__},
              "integrations": integration, "boundary_reference_errors": list(map(float, reference_errors)), "rows": rows,
              "counterexample_states": [s.tolist() for s in alternatives], "counterexample_output_jets": jets,
              "zero_amplitude_output_jets": zero_jets, "seconds": time.perf_counter()-start,
              "excluded_claims": ["global observability", "unknown-input recovery", "uniform floating error certificate", "noise robustness", "network training", "SNN or Transformer superiority"]}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"status": report["status"], "checks": checks, "seconds": report["seconds"]}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
