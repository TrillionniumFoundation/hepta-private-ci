"""Finite, frozen protocol for the bandwidth-conditioned boundary decoder."""

import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np

from boundary_channel_bounds import prove


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    started = time.perf_counter()
    protocol_path = HERE/"boundary_decode_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    proof = prove()
    core = proof["profiles"][1]
    derivative_low = core["normalized_boundary_derivative_lower"]["display_only"]
    spec = importlib.util.spec_from_file_location("frozen_boundary_field", ROOT/"reference/liquidity_field.py")
    field = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(field)
    static = field.prepare_numpy(ROOT/"reference/liquidity_field_table_v1.json",
                                 protocol["table_sha256"])
    n, period, harmonic_cap = protocol["samples"], protocol["period"], protocol["harmonic_cap"]
    eta, amplitude = protocol["eta"], protocol["amplitude"]
    omega = 2*np.pi*np.fft.fftfreq(n, d=period/n)
    times = np.arange(n)*(period/n)
    margin = .05+.04*np.sin(2*np.pi*times/period)+.015*np.cos(6*np.pi*times/period)
    margin_modes = np.fft.fft(margin)
    adaptation = np.fft.ifft(margin_modes*2*eta/(eta+1j*omega)).real
    low, high = protocol["z_interval"]
    if not np.all((adaptation >= low) & (adaptation <= high)):
        raise ValueError("synthetic adaptation outside the proved profile")

    def message(z):
        liquidity = static["mid"] + amplitude*np.tanh(z)
        return field.condition_numpy(static, liquidity)["b"]/protocol["message_scale"]

    clean = message(adaptation)
    attainable_low, attainable_high = message(np.array([low, high], dtype=np.float64))
    band = np.abs(np.fft.fftfreq(n)*n) <= harmonic_cap
    frequency_cap = 2*np.pi*harmonic_cap/period
    inverse_gain = float(np.sqrt(eta*eta+frequency_cap*frequency_cap)/(2*eta*derivative_low))
    noise = np.random.default_rng(protocol["noise_seed"]).normal(size=n)
    noise /= np.sqrt(np.mean(noise*noise))
    cases = []
    for rms in protocol["noise_rms"]:
        received = clean+rms*noise
        projected = np.clip(received, attainable_low, attainable_high)
        left, right = np.full(n, low), np.full(n, high)
        for _ in range(protocol["inverse_iterations"]):
            middle = (left+right)/2
            choose_left = message(middle) < projected
            left = np.where(choose_left, middle, left)
            right = np.where(choose_left, right, middle)
        recovered_z = (left+right)/2
        z_modes = np.fft.fft(recovered_z)*band
        recovered_x = np.fft.ifft(.5*(1+1j*omega/eta)*z_modes).real
        error = float(np.sqrt(np.mean((recovered_x-margin)**2)))
        measured_noise = float(np.sqrt(np.mean((received-clean)**2)))
        budget = inverse_gain*measured_noise+protocol["bound_check_slack"]
        cases.append({"noise_rms": rms, "measured_noise_rms": measured_noise,
                      "decoded_margin_rms_error": error,
                      "analytical_budget_evaluated_in_binary64_with_slack": budget,
                      "projected_message_count": int(np.count_nonzero(projected != received)),
                      "bound_comparison_pass": bool(error <= budget),
                      "samples": {"indices": list(range(0,n,64)),
                                  "true_margin": margin[::64].tolist(),
                                  "decoded_margin": recovered_x[::64].tolist(),
                                  "received_message": received[::64].tolist()}})
    checks = {"rational_channel_bound_pass": proof["status"] == "pass",
              "noiseless_decoder": cases[0]["decoded_margin_rms_error"] <= protocol["noiseless_rms_budget"],
              "all_declared_noise_bounds": all(c["bound_comparison_pass"] for c in cases)}
    result = {"schema": "hepta-hcsn-boundary-decoder-result-v1",
              "protocol": protocol, "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "proof_sources": proof["sources"], "checks": checks, "pass": all(checks.values()),
              "known_frequency_cap": frequency_cap,
              "uniform_core_boundary_derivative_lower": derivative_low,
              "decoder_noise_gain_upper_display": inverse_gain,
              "margin_range": [float(margin.min()),float(margin.max())],
              "adaptation_range": [float(adaptation.min()),float(adaptation.max())],
              "cases": cases, "elapsed_seconds": time.perf_counter()-started,
              "device": "CPU", "claim": "finite discrete-Fourier decoder check with no learned parameters"}
    output = HERE/"boundary_decode_v1.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"pass": result["pass"], "noise_gain_upper": inverse_gain,
                      "cases": [{k:v for k,v in c.items() if k != "samples"} for c in cases]}, indent=2))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
