"""One frozen T400 trajectory of the zero-contact oscillator; no search."""

import gzip
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from model import ContactOscillator
from proof import derive

HERE = Path(__file__).resolve().parent


def main():
    for name in ("RESULTS.json", "raw_trajectory.json.gz"):
        if (HERE / name).exists():
            raise FileExistsError("preserve the frozen observation; output already exists")
    protocol_bytes = (HERE / "protocol.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    certificate = derive()
    if certificate["status"] != "pass":
        raise ValueError("exact contact signs and identities did not pass")
    model = ContactOscillator()
    gain, duration = protocol["gain"], protocol["duration"]
    calls = 0
    def rhs(t, state):
        nonlocal calls
        calls += 1
        if calls > protocol["solver"]["max_rhs_calls"]:
            raise RuntimeError("frozen RHS budget exceeded")
        return model.rhs(state, gain)
    def contact(t, state):
        return state[0]
    contact.direction, contact.terminal = 0, False
    settings = protocol["solver"]
    grid = np.linspace(0, duration, int(round(duration / protocol["output_step"])) + 1)
    start, cpu = time.perf_counter(), time.process_time()
    solution = solve_ivp(rhs, (0, duration), model.initial(), method=settings["method"],
                         rtol=settings["rtol"], atol=settings["atol"], max_step=settings["max_step"],
                         t_eval=grid, events=contact)
    solver_wall, solver_cpu = time.perf_counter() - start, time.process_time() - cpu
    states = solution.y.T
    x, h = states[:, 0], states[:, 1]
    q = (x - model.low) * (model.high - x) / (-model.low * model.high)
    guards = np.array([model.guard(value)[0] for value in x])
    channels = np.array([model.channels(value) for value in x])
    events = []
    for t, state in zip(solution.t_events[0], solution.y_events[0]):
        velocity = float(rhs(t, state)[0])
        direction = int(np.sign(velocity))
        events.append({"time": float(t), "state": state.tolist(), "x_velocity": velocity,
                       "direction": direction, "side_transition": "down_to_default_side" if direction < 0
                       else "up_to_recovery_side" if direction > 0 else "zero_velocity"})
    upward = [event for event in events if event["direction"] > 0]
    downward = [event for event in events if event["direction"] < 0]
    up_times, down_times = [event["time"] for event in upward], [event["time"] for event in downward]
    equilibrium = model.equilibrium(gain)
    eq_field, jac, _ = model.derivatives(equilibrium, gain)
    trace_ref = certificate["exact"]["trace"]["approximate_display_only"]
    det_ref = certificate["exact"]["determinant"]["approximate_display_only"]
    consistency = {"equilibrium": equilibrium.tolist(), "field": eq_field.tolist(),
                   "jacobian": jac.tolist(), "trace_error": abs(float(np.trace(jac)) - trace_ref),
                   "determinant_error": abs(float(np.linalg.det(jac)) - det_ref)}
    consistency["passed"] = bool(np.max(abs(eq_field)) <= 5e-14 and consistency["trace_error"] <= 5e-14
                                  and consistency["determinant_error"] <= 5e-14)
    floor = certificate["exact"]["q_uniform_lower_bound"]["approximate_display_only"]
    low = certificate["exact"]["inner_low"]["approximate_display_only"]
    high = certificate["exact"]["inner_high"]["approximate_display_only"]
    sampled_inside = bool(np.all(x >= low) and np.all(x <= high) and np.all(h >= 0)
                          and np.all(h <= gain) and np.all(q >= floor))
    raw = {"schema": "hcsn-zero-contact-raw-v1", "coordinate": "x=log(V/Vb)", "gain": gain,
           "time": solution.t.tolist(), "state": states.tolist(), "call": channels[:, 0].tolist(),
           "risk": channels[:, 1].tolist(), "clock": q.tolist(), "guard": guards.tolist()}
    raw_bytes = json.dumps(raw, separators=(",", ":"), allow_nan=False).encode()
    compressed = gzip.compress(raw_bytes, compresslevel=6, mtime=0)
    unchanged = (HERE / "protocol.json").read_bytes() == protocol_bytes and derive()["status"] == "pass"
    finished = bool(solution.success and solution.t[-1] == duration)
    passed = finished and unchanged and sampled_inside and consistency["passed"]
    result = {"schema": "hcsn-zero-contact-observation-v1", "passed": bool(passed),
              "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
              "source_sha256": protocol["source_sha256"], "source_unchanged": unchanged,
              "coordinate": "x=log(V/Vb); x=0 iff V=Vb", "boundary_constant": model.boundary,
              "duration": duration, "solver_success": bool(solution.success), "solver_message": solution.message,
              "finished_frozen_horizon": finished, "sample_count": len(x),
              "sampled_x_min": float(x.min()), "sampled_x_max": float(x.max()),
              "sampled_h_min": float(h.min()), "sampled_h_max": float(h.max()),
              "sampled_q_min": float(q.min()), "sampled_q_max": float(q.max()),
              "guard_active_sample_fraction": float(np.mean(guards != 0)), "guard_abs_max": float(abs(guards).max()),
              "sampled_inside_display_bounds_and_clock_floor": sampled_inside,
              "final_state": states[-1].tolist(), "final_velocity": rhs(duration, states[-1]).tolist(),
              "events": events, "upward_count": len(upward), "downward_count": len(downward),
              "upward_times": up_times, "downward_times": down_times,
              "upward_return_intervals": np.diff(up_times).tolist(), "downward_return_intervals": np.diff(down_times).tolist(),
              "minimum_abs_detected_crossing_velocity": min(abs(e["x_velocity"]) for e in events) if events else None,
              "local_equilibrium_consistency": consistency,
              "raw": {"filename": "raw_trajectory.json.gz", "compression": "gzip level6 mtime0",
                      "compressed_bytes": len(compressed), "uncompressed_bytes": len(raw_bytes),
                      "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
                      "uncompressed_sha256": hashlib.sha256(raw_bytes).hexdigest()},
              "runtime": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                          "device": "local CPU", "solver_wall_seconds": solver_wall, "solver_process_seconds": solver_cpu,
                          "total_wall_seconds": time.perf_counter() - start, "solver_nfev": solution.nfev,
                          "rhs_calls_including_event_and_final_diagnostics": calls},
              "claims": {"real_saved_field_periodic_orbit_exists": True, "periodic_orbit_transversely_crosses_zero_contact": True,
                         "unique_cycle": False, "stability_rate": False, "network_or_biological_advantage": False,
                         "boundary_only_varying_message": False, "training_or_hardware_advantage": False},
              "limits": protocol["limits"]}
    with (HERE / "raw_trajectory.json.gz").open("xb") as stream:
        stream.write(compressed)
    with (HERE / "RESULTS.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": bool(passed), "upward_count": len(upward), "downward_count": len(downward),
                      "upward_times": up_times, "downward_times": down_times,
                      "qmin": result["sampled_q_min"], "runtime": result["runtime"]}, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
