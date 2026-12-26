"""Frozen nonlinear and paired-pulse study of the clean four-state field.

Independent DOP853 uses the exact calibrated wire identity. Short declared
SSPRK3 windows execute the actual boundary emission/Newton-receiver prototype.
All model durations and wall-clock costs are recorded separately.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.integrate import solve_ivp


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"learning"))
from causal_network import AugmentedFlow
from independent_review import IndependentField


LOW = np.array([-1., 0., -2., -2.])
HIGH = np.array([.3, 1.62, .6, .6])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, payload):
    encoded = json.dumps(payload, indent=2, allow_nan=False)+"\n"
    with path.open("x") as handle:
        handle.write(encoded)


class IndependentCausalField:
    def __init__(self, theta):
        self.theta = np.array(theta)
        self.reference = IndependentField(ROOT/"reference/liquidity_field_table_v1.json", [[0.]], 4.)
        self.calls = 0
        self.minimum = np.full(4, np.inf)
        self.maximum = np.full(4, -np.inf)

    def rhs(self, state, drive):
        self.calls += 1
        self.minimum = np.minimum(self.minimum, state)
        self.maximum = np.maximum(self.maximum, state)
        x, h, z, w = state
        gain, eta, amplitude, ratio = self.theta
        c = self.reference.channels(x, z, amplitude)
        restoring = 1+.25*c["call"]/(1+c["call"])
        received = ratio*z/2+(1-ratio)*w/2
        dz = eta*(2*x-z)
        force = self.reference.force(x)[0]
        return np.array([-restoring*(x-.05)-1.62*c["risk"]+h+drive+gain*received-c["bz"]*dz+force,
                         .03*(1.62*c["risk"]-h), dz, eta*ratio*(z-w)])

    def equilibrium(self):
        c = self.reference.channels(.05, .1, self.theta[2])
        return np.array([.05, 1.62*c["risk"], .1, .1])


class PiecewiseTrajectory:
    def __init__(self, pieces, events, field, solver, total_time):
        self.pieces, self.events, self.field, self.solver = pieces, events, field, solver
        self.total_time = total_time

    def at(self, times):
        scalar = np.ndim(times) == 0
        times = np.atleast_1d(np.asarray(times, dtype=np.float64))
        output = np.empty((len(times), 4))
        for index, (start, end, solution) in enumerate(self.pieces):
            mask = (times >= start) & (times <= end if index == len(self.pieces)-1 else times < end)
            if np.any(mask):
                output[mask] = solution.sol(times[mask]).T
        if np.any(times < 0) or np.any(times > self.total_time):
            raise ValueError("requested time outside trajectory")
        return output[0] if scalar else output


def pulse_drive(t, bias, onsets, pulse):
    return bias+sum(pulse["amplitude"] for onset in onsets if onset <= t < onset+pulse["width"])


def integrate(theta, initial, duration, onsets, protocol, refined=False, include_phase=False):
    solver = protocol["refined_reference_solver" if refined else "reference_solver"]
    pulse = protocol["pulse"]
    bias = -theta[0]*protocol["parameters"]["rest_margin"]
    points = sorted(set([0., duration]+[float(v) for onset in onsets
                        for v in (onset, onset+pulse["width"]) if 0 < v < duration]))
    field = IndependentCausalField(theta)
    pieces, events = [], {"spike_down": [], "recovery_up": [], "phase_up": []}
    names = ["spike_down", "recovery_up"]+(["phase_up"] if include_phase else [])
    state = initial.copy()
    minimum_speed = protocol["event_contract"]["transverse_speed_min_abs"]
    duplicate_tolerance = protocol["event_contract"]["deduplication_time_tolerance"]
    for start, end in zip(points, points[1:]):
        drive = pulse_drive((start+end)/2, bias, onsets, pulse)
        def rhs(t, value):
            return field.rhs(value, drive)
        def downward(t, value):
            return value[0]
        def upward(t, value):
            return value[0]
        def phase(t, value):
            return value[0]-.05
        downward.direction, upward.direction, phase.direction = -1, 1, 1
        event_functions = [downward, upward]+([phase] if include_phase else [])
        solution = solve_ivp(rhs, (start, end), state, dense_output=True,
                             events=event_functions, **solver)
        if not solution.success:
            raise RuntimeError(solution.message)
        pieces.append((start, end, solution))
        for name, times, states in zip(names, solution.t_events, solution.y_events):
            for event_time, event_state in zip(times, states):
                if events[name] and event_time-events[name][-1]["time"] <= duplicate_tolerance:
                    continue
                speed = field.rhs(event_state, drive)[0]
                direction = -1 if name == "spike_down" else 1
                qualified = direction*speed >= minimum_speed
                events[name].append({"time": float(event_time), "state": event_state.tolist(),
                                     "margin_speed": float(speed), "qualified_transverse": bool(qualified)})
        state = solution.y[:, -1].copy()
    return PiecewiseTrajectory(pieces, events, field, solver, duration)


def excursion(states):
    return float(max(0., np.max(LOW-states), np.max(states-HIGH)))


def series_summary(events, tail_start, count):
    qualified = [event for event in events if event["qualified_transverse"]]
    times = np.array([event["time"] for event in qualified])
    intervals = np.diff(times)
    states = np.array([event["state"] for event in qualified])
    returns = np.max(np.abs(np.diff(states, axis=0)), axis=1) if len(states) >= 2 else np.array([])
    last_intervals, last_returns = intervals[-count:], returns[-count:]
    tail = [event for event in qualified if event["time"] >= tail_start]
    spread = (float(np.ptp(last_intervals)/np.mean(last_intervals)) if len(last_intervals) else None)
    return {"raw_event_count": len(events), "qualified_event_count": len(qualified),
            "tail_qualified_count": len(tail), "last_intervals": last_intervals.tolist(),
            "last_section_return_inf": last_returns.tolist(),
            "last_interval_mean": float(np.mean(last_intervals)) if len(last_intervals) else None,
            "last_interval_relative_spread": spread,
            "last_return_max_inf": float(np.max(last_returns)) if len(last_returns) else None}


def trajectory_summary(trajectory, protocol, kind):
    section = protocol["autonomous" if kind == "autonomous" else "pulse"]
    count = int(round(trajectory.total_time/section["sample_step"]))
    times = np.linspace(0, trajectory.total_time, count+1)
    states = trajectory.at(times)
    tail_start = max(0., trajectory.total_time-protocol["autonomous"]["summary_tail_length"])
    spike = series_summary(trajectory.events["spike_down"], tail_start, protocol["autonomous"]["last_intervals"])
    phase = series_summary(trajectory.events["phase_up"], tail_start, protocol["autonomous"]["last_intervals"])
    diagnostic = protocol["recurrence_diagnostic"]
    recent = [event for event in trajectory.events["spike_down"] if event["qualified_transverse"]]
    last_count = diagnostic["last_intervals"]
    recurrent = False
    if spike["tail_qualified_count"] >= diagnostic["minimum_tail_spikes"] and len(recent) > last_count:
        interval = np.diff([event["time"] for event in recent])[-last_count:]
        returned = np.max(np.abs(np.diff([event["state"] for event in recent], axis=0)), axis=1)[-last_count:]
        recurrent = (np.ptp(interval)/np.mean(interval) <= diagnostic["relative_interval_spread_max"]
                     and np.max(returned) <= diagnostic["section_return_max_inf"])
    domain_error = excursion(states)
    visited_error = float(max(0., np.max(LOW-trajectory.field.minimum), np.max(trajectory.field.maximum-HIGH)))
    stride = protocol["autonomous"]["trajectory_artifact_stride"] if kind == "autonomous" else 4
    indices = np.unique(np.r_[np.arange(0, len(times), stride), len(times)-1]).astype(int)
    tail_mask = times >= tail_start
    return {
        "duration_model_time": trajectory.total_time,
        "solver": trajectory.solver, "rhs_evaluations_including_event_speeds": trajectory.field.calls,
        "accepted_sample_domain_excursion": domain_error, "visited_rhs_state_domain_excursion": visited_error,
        "sampled_state_min": states.min(axis=0).tolist(), "sampled_state_max": states.max(axis=0).tolist(),
        "tail_sampled_state_min": states[tail_mask].min(axis=0).tolist(),
        "tail_sampled_state_max": states[tail_mask].max(axis=0).tolist(),
        "spike_summary": spike, "phase_summary_separate_from_spikes": phase,
        "finite_spiking_recurrence_diagnostic": bool(recurrent),
        "events": trajectory.events,
        "trajectory_sample": {"times": times[indices].tolist(), "states": states[indices].tolist()},
        "domain_checks_pass": bool(domain_error <= protocol["budgets"]["reference_accepted_sample_domain_excursion"]
                                   and visited_error <= protocol["budgets"]["reference_visited_domain_excursion"]),
        "periodic_or_global_attractor_proven": False,
    }


def compare_events(left, right, start=0., end=np.inf):
    out = {}
    for name in ("spike_down", "recovery_up"):
        a = np.array([event["time"] for event in left[name] if event["qualified_transverse"] and start < event["time"] < end])
        b = np.array([event["time"] for event in right[name] if event["qualified_transverse"] and start < event["time"] < end])
        same_count = len(a) == len(b)
        out[name] = {"reference_count": int(len(a)), "other_count": int(len(b)),
                     "same_count": same_count,
                     "maximum_time_error": float(np.max(np.abs(a-b))) if same_count and len(a) else 0. if same_count else None}
    return out


def ssprk_window(reference, theta, onsets, start, duration, protocol):
    model = AugmentedFlow(protocol["parameters"]["graph"])
    dt = protocol["ssprk3_checks"]["dt"]
    steps = int(round(duration/dt))
    if abs(steps*dt-duration) > 1e-12:
        raise ValueError("SSPRK window must align to its declared grid")
    state = reference.at(start)
    output = [state.copy()]
    events = {"spike_down": [], "recovery_up": []}
    bias = -theta[0]*protocol["parameters"]["rest_margin"]
    for step in range(steps):
        t = start+step*dt
        drive = pulse_drive(t, bias, onsets, protocol["pulse"])
        old = state.copy()
        state, _, _, stages = model.step(state, theta, dt, drive=drive)
        output.append(state.copy())
        for name, direction in (("spike_down", -1), ("recovery_up", 1)):
            crossing = old[0] > 0 >= state[0] if direction < 0 else old[0] < 0 <= state[0]
            if crossing:
                fraction = old[0]/(old[0]-state[0])
                event_time = t+dt*fraction
                event_state = old+fraction*(state-old)
                speed = model.rhs(event_state, theta, drive)[0]
                events[name].append({"time": float(event_time), "state": event_state.tolist(),
                                     "margin_speed": float(speed),
                                     "qualified_transverse": bool(direction*speed >= protocol["event_contract"]["transverse_speed_min_abs"])})
    times = start+np.arange(steps+1)*dt
    error = float(np.max(np.abs(np.array(output)-reference.at(times))))
    event_comparison = compare_events(reference.events, events, start, start+duration)
    time_ok = all(item["same_count"] and item["maximum_time_error"] <= protocol["budgets"]["ssprk3_event_time_max_abs"]
                  for item in event_comparison.values())
    return {"start_model_time": start, "duration_model_time": duration, "dt": dt, "steps": steps,
            "all_actual_six_stage_states_checked": True, "stage_vectors": 6*steps,
            "maximum_trajectory_error": error, "event_comparison": event_comparison,
            "finite_inverse_evaluations": model.inverse_evaluations,
            "maximum_visited_inverse_error": model.max_visited_inverse_error,
            "pass": bool(error <= protocol["budgets"]["ssprk3_trajectory_max_abs"] and time_ok)}


def refinement_check(original, refined, protocol, kind):
    dt = protocol["autonomous" if kind == "autonomous" else "pulse"]["sample_step"]
    times = np.linspace(0, original.total_time, int(round(original.total_time/dt))+1)
    error = float(np.max(np.abs(original.at(times)-refined.at(times))))
    events = compare_events(original.events, refined.events)
    good_events = all(row["same_count"] and row["maximum_time_error"] <= protocol["budgets"]["refined_reference_event_time_max_abs"]
                      for row in events.values())
    return {"maximum_trajectory_error": error, "event_comparison": events,
            "refined_solver": refined.solver, "refined_rhs_evaluations": refined.field.calls,
            "pass": bool(error <= protocol["budgets"]["refined_reference_trajectory_max_abs"] and good_events)}


def common_record(protocol, probe_sha, family):
    p = protocol["parameters"]
    theta = np.array([family["gain"], p["eta"], p["boundary_amplitude"], p["receiver_ratio"]])
    return theta, {"protocol_sha256": sha(HERE/"causal_spiking_protocol.json"), "probe_sha256": probe_sha,
                   "family": family, "theta": theta.tolist(), "constant_bias": -theta[0]*p["rest_margin"],
                   "wire": "independent reference uses exact clean identity; SSPRK executes frozen finite inverse"}


def autonomous_job(job, protocol, probe_sha, directory):
    started, cpu_started = time.perf_counter(), time.process_time()
    family, initial_policy = job["family"], job["initial"]
    theta, record = common_record(protocol, probe_sha, family)
    point = IndependentCausalField(theta).equilibrium()
    initial = point+np.array([.001, 0, 0, 0]) if initial_policy["name"] == "local" else np.array(initial_policy["state"])
    trajectory = integrate(theta, initial, protocol["autonomous"]["duration_model_time"], [], protocol, include_phase=True)
    record.update(kind="autonomous", initial_name=initial_policy["name"], initial_state=initial.tolist(),
                  summary=trajectory_summary(trajectory, protocol, "autonomous"))
    windows = [ssprk_window(trajectory, theta, [], w["start"], w["duration"], protocol)
               for w in protocol["ssprk3_checks"]["autonomous_windows_all_cases"]]
    event_rule = protocol["ssprk3_checks"]["event_window"]
    if family["name"] == event_rule["family"] and initial_policy["name"] == event_rule["initial"]:
        events = [e for e in trajectory.events["spike_down"] if e["qualified_transverse"] and e["time"] >= 1024.]
        record["event_window_applicable"] = bool(events)
        if events:
            windows.append(ssprk_window(trajectory, theta, [], events[0]["time"]-2., 4., protocol))
    record["ssprk3_windows"] = windows
    if family["name"] == "above" and initial_policy["name"] == "local":
        refined = integrate(theta, initial, trajectory.total_time, [], protocol, refined=True, include_phase=True)
        record["refinement"] = refinement_check(trajectory, refined, protocol, "autonomous")
    record["numerical_verification_pass"] = bool(record["summary"]["domain_checks_pass"] and all(w["pass"] for w in windows)
                                                and record.get("refinement", {"pass": True})["pass"])
    record["wallclock_seconds"] = time.perf_counter()-started
    record["cpu_process_seconds"] = time.process_time()-cpu_started
    name = f"autonomous_{family['name']}_{initial_policy['name']}.json"
    write_new(directory/name, record)
    return [name]


def pulse_job(job, protocol, probe_sha, directory):
    family = job["family"]
    theta, common = common_record(protocol, probe_sha, family)
    field = IndependentCausalField(theta)
    initial = field.equilibrium()
    residual = float(np.max(np.abs(field.rhs(initial, common["constant_bias"]))))
    duration = protocol["pulse"]["duration_model_time"]
    definitions = [("no_pulse", []), ("first_only", [0.])]+[
        (f"pair_{int(value)}", [0., value]) for value in protocol["pulse"]["second_onsets"]]
    trajectories, filenames = {}, []
    for name, onsets in definitions:
        started, cpu_started = time.perf_counter(), time.process_time()
        trajectory = integrate(theta, initial, duration, onsets, protocol)
        trajectories[name] = trajectory
        record = dict(common)
        record.update(kind="pulse", pulse_case=name, pulse_onsets=onsets, initial_state=initial.tolist(),
                      numerical_equilibrium_rhs_max_abs=residual,
                      summary=trajectory_summary(trajectory, protocol, "pulse"))
        windows = [ssprk_window(trajectory, theta, onsets, rule["start"], rule["duration"], protocol)
                   for rule in protocol["ssprk3_checks"]["pulse_windows"]
                   if rule["family"] == family["name"] and rule["pulse_case"] == name]
        record["ssprk3_windows"] = windows
        if family["name"] == "above" and name == "pair_16":
            refined = integrate(theta, initial, duration, onsets, protocol, refined=True)
            record["refinement"] = refinement_check(trajectory, refined, protocol, "pulse")
        record["numerical_verification_pass"] = bool(
            record["summary"]["domain_checks_pass"] and all(w["pass"] for w in windows)
            and record.get("refinement", {"pass": True})["pass"]
            and residual <= protocol["budgets"]["numerical_equilibrium_rhs_max_abs"])
        record["wallclock_seconds"] = time.perf_counter()-started
        record["cpu_process_seconds"] = time.process_time()-cpu_started
        filename = f"pulse_{family['name']}_{name}.json"
        write_new(directory/filename, record)
        filenames.append(filename)
        print(json.dumps({"completed": filename, "numerical_pass": record["numerical_verification_pass"]}), flush=True)
    window = protocol["pulse"]["response_window"]
    comparison_window = protocol["pulse"]["event_comparison_window"]
    step = protocol["pulse"]["sample_step"]
    first_times = np.arange(0., window+step/2, step)
    first_response = float(np.max(np.abs(trajectories["first_only"].at(first_times)[:, 0]
                                        -trajectories["no_pulse"].at(first_times)[:, 0])))
    comparisons = []
    for onset in protocol["pulse"]["second_onsets"]:
        pair = trajectories[f"pair_{int(onset)}"]
        first_only = trajectories["first_only"]
        times = np.arange(onset, onset+window+step/2, step)
        gap = pair.at(times)-first_only.at(times)
        def window_events(trajectory):
            return [e for e in trajectory.events["spike_down"]
                    if e["qualified_transverse"] and onset < e["time"] <= onset+comparison_window]
        a, b = window_events(first_only), window_events(pair)
        comparisons.append({
            "second_onset": onset, "continuous_comparison_window": [onset, onset+window],
            "maximum_margin_difference_from_first_only": float(np.max(np.abs(gap[:, 0]))),
            "state_rms_difference_from_first_only": float(np.sqrt(np.mean(gap*gap))),
            "margin_response_relative_to_first_pulse": float(np.max(np.abs(gap[:, 0]))/first_response) if first_response else None,
            "first_only_events_in_fixed_window": [e["time"] for e in a],
            "pair_events_in_fixed_window": [e["time"] for e in b],
            "first_only_first_latency": a[0]["time"]-onset if a else None,
            "pair_first_latency": b[0]["time"]-onset if b else None,
            "first_event_advance_against_first_only": a[0]["time"]-b[0]["time"] if a and b else None,
            "incremental_event_count_in_fixed_window": len(b)-len(a),
            "interpretation": "phase and incremental response against identical first-pulse history; an existing next spike is not newly attributed",
        })
    filename = f"pulse_comparison_{family['name']}.json"
    write_new(directory/filename, dict(common, kind="pulse_comparison",
              first_pulse_maximum_margin_response=first_response, comparisons=comparisons,
              absolute_refractory_proven=False, monotonically_recovering_response_claimed=False))
    filenames.append(filename)
    return filenames


def run_job(job, protocol, probe_sha, directory):
    directory = Path(directory)
    try:
        return (autonomous_job if job["kind"] == "autonomous" else pulse_job)(job, protocol, probe_sha, directory)
    except Exception as error:
        name = "failure_"+job["kind"]+"_"+job["family"]["name"]+("_"+job["initial"]["name"] if "initial" in job else "")+".json"
        write_new(directory/name, {"job": job, "error": repr(error), "traceback": traceback.format_exc(),
                                   "protocol_sha256": sha(HERE/"causal_spiking_protocol.json"),
                                   "probe_sha256": probe_sha, "completed": False})
        return [name]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError("a new output directory is required")
    started = time.perf_counter()
    protocol_path = HERE/"causal_spiking_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen source changed: "+name)
    probe_sha = sha(Path(__file__))
    args.output_dir.mkdir(parents=True)
    write_new(args.output_dir/"execution_manifest.json", {
        "schema": "hepta-hcsn-causal-spiking-execution-manifest-v1",
        "protocol_sha256": sha(protocol_path), "probe_sha256": probe_sha,
        "protocol": protocol, "numpy": np.__version__, "scipy": scipy.__version__,
        "cpu_workers": protocol["execution"]["cpu_workers"], "completed": False})
    jobs = [dict(kind="autonomous", family=family, initial=initial)
            for family in protocol["families"] for initial in protocol["initial_states"]]
    jobs += [dict(kind="pulse", family=family) for family in protocol["families"]]
    files = []
    with ProcessPoolExecutor(max_workers=protocol["execution"]["cpu_workers"]) as pool:
        futures = [pool.submit(run_job, job, protocol, probe_sha, str(args.output_dir)) for job in jobs]
        for future in as_completed(futures):
            completed = future.result()
            files.extend(completed)
            print(json.dumps({"completed_job_files": completed}), flush=True)
    failures = [name for name in files if name.startswith("failure_")]
    records = [json.loads((args.output_dir/name).read_text()) for name in files if not name.startswith("failure_")]
    numerical = [record for record in records if "numerical_verification_pass" in record]
    result = {"schema": "hepta-hcsn-causal-spiking-result-v1",
              "protocol_sha256": sha(protocol_path), "probe_sha256": probe_sha,
              "files": {name: sha(args.output_dir/name) for name in sorted(files)},
              "failures": failures, "numerical_case_count": len(numerical),
              "numerical_verification_pass": bool(not failures and all(r["numerical_verification_pass"] for r in numerical)),
              "total_wallclock_seconds": time.perf_counter()-started,
              "sum_recorded_cpu_process_seconds": sum(r.get("cpu_process_seconds", 0) for r in records),
              "cpu_workers": protocol["execution"]["cpu_workers"],
              "model_time_is_not_wallclock": True,
              "scope": protocol["scope"], "global_attraction_or_absolute_refractory_proven": False}
    write_new(args.output_dir/"summary.json", result)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
