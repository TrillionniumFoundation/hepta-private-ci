"""Complete the frozen causal panel using immutable successful-prefix arrays."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def identity(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify(manifest_sha):
    path = ROOT / "SOURCE_FREEZE.json"
    if identity(path)["sha256"] != manifest_sha:
        raise ValueError("Manifest identity differs")
    rows = json.loads(path.read_text())["files"]
    for row in rows:
        if Path(row["file"]).name != row["file"] or identity(ROOT / row["file"]) != row:
            raise ValueError("Frozen member differs: " + row["file"])
    required = {"coupled_flow.py", "population_flow.py", "qualification_io_frozen.py",
                "qualify_causal_population.py", "protocol.json", "run_once.py",
                "prefix_recovery.py", "ORIGINAL_PREFIX_MEMBERS.json"}
    if not required.issubset({row["file"] for row in rows}):
        raise ValueError("Required frozen dependency missing")
    return rows


def call(rec, name, kind, function, arguments, inputs, rejection=None):
    rec.save(name + "_input", inputs)
    rec.calls[kind] = rec.calls.get(kind, 0) + 1
    if rec.recovery.contains(name):
        if rejection is not None:
            raise RuntimeError("A rejected call cannot be recovered as a success")
        started = time.perf_counter()
        try:
            result = rec.recovery.recover(name, inputs)
        finally:
            recovered_seconds = time.perf_counter() - started
            rec.seconds["recovery_read"] += recovered_seconds
        rec.reused_calls[kind] = rec.reused_calls.get(kind, 0) + 1
        rec.save(name + "_output", result)
        rec.check(name + "_outcome", True, execution="immutable_original_result",
                  original_input_exact_match=True)
        rec.call_costs.append({"name": name, "kind": kind, "seconds": 0.,
                               "execution": "immutable_original_result",
                               "recovery_read_seconds": recovered_seconds,
                               "raised": False, "expected_rejection": False})
        return result
    rec.fresh_calls[kind] = rec.fresh_calls.get(kind, 0) + 1
    started = time.perf_counter()
    result, failure, partial = None, None, None
    expected = False
    try:
        result = function(*arguments)
    except Exception as error:
        partial = getattr(error, "partial_trace", None)
        failure = {"exception_type": type(error).__name__, "reason": str(error),
                   "traceback": traceback.format_exc()}
        expected = rejection is not None and isinstance(error, rejection)
    finally:
        elapsed = time.perf_counter() - started
        rec.seconds["scientific_calls"] += elapsed
        if not hasattr(rec, "call_costs"):
            rec.call_costs = []
        rec.call_costs.append({"name": name, "kind": kind, "seconds": elapsed,
                               "raised": failure is not None,
                               "expected_rejection": expected})
    if failure is not None:
        if partial is not None:
            rec.save(name + "_partial_trace", partial)
        rec.json(name + "_failure", failure)
        rec.check(name + "_outcome", expected,
                  expected_rejection=rejection.__name__ if rejection else None, **failure)
        if not expected:
            raise RuntimeError("Unexpected call failure: " + name)
        return None
    rec.save(name + "_output", result)
    rec.check(name + "_outcome", rejection is None)
    return result


def make_panel(p):
    cells = []
    for length in p["queue_lengths"]:
        cell = copy.deepcopy(p["base_cell"])
        cell["queue_length"] = length
        cells.append(cell)
    L = np.zeros((4, 20))
    grid = p["base_cell"]["spacing"] * np.arange(1, 9, dtype=float)
    for i, layout in enumerate(p["layout"]):
        L[2*i, layout["active_start"]:layout["active_stop"]] = grid
        L[2*i+1, layout["queue_start"]:layout["queue_stop"]] = 1.
    config = {"cells": cells, "L": L, "alpha": p["alpha"],
              "filter_eta_limit": p["filter_eta_limit"]}
    for key in ("W", "Z", "H", "B", "beta"):
        config[key] = np.asarray(p[key], dtype=float)
    x0 = np.concatenate([np.concatenate((p["initial_active"][i],
                         np.full(length, p["initial_queue_total"][i] / length)))
                         for i, length in enumerate(p["queue_lengths"])])
    b0 = np.asarray(p["initial_boundary"], dtype=float)
    n = np.arange(p["steps"], dtype=float)
    u = np.stack((np.sin(2*np.pi*n/17), np.cos(2*np.pi*n/19)), axis=1) / 8
    directions = {key: np.asarray(p["directions"][key], dtype=float)
                  for key in p["direction_order"] if key != "u"}
    directions["u"] = (np.sin(2*np.pi*(n+1)/13)[:, None] * np.array([.25, -1/3])
                       + np.cos(2*np.pi*(n+1)/7)[:, None] * np.array([.1, .15]))
    a = np.linspace(-.2, .7, 20)
    s = np.asarray(p["objective"]["boundary_weights"], dtype=float)
    ew = (.2 + .1*np.sin(2*np.pi*n/11))[:, None] * np.array([1., .7])
    return config, u, x0, b0, directions, a, s, ew


def forward_call(rec, network, name, config, u, x0, b0, order=None, rejection=None):
    return call(rec, name, "network_forward", network.forward,
                (config, u, x0, b0, order),
                {"config": config, "u": u, "x0": x0, "b0": b0, "cell_order": order},
                rejection)


def reverse_call(rec, network, name, trace, source, xb, bb, eb, feedback=True):
    return call(rec, name, "network_reverse", network.reverse,
                (trace, xb, bb, eb, feedback),
                {"trace_source": source, "xbar_T": xb, "bbar_T": bb,
                 "ebar": eb, "include_feedback": feedback})


def loss(trace, a, s, target, ew):
    residual = float(a @ trace["x"][-1] + s @ trace["b"][-1] - target)
    event_loss = float(np.sum(ew * trace["e"]))
    return {"loss": .5 * residual**2 + event_loss, "residual": residual,
            "event_loss": event_loss, "terminal_loss": .5 * residual**2}


def perturb(config, u, x0, b0, key, direction, amount):
    c, v, x, b = copy.deepcopy(config), u.copy(), x0.copy(), b0.copy()
    if key == "channels":
        for i, cell in enumerate(c["cells"]):
            cell["weight_call"] += amount * direction[i, 0]
            cell["weight_risk"] += amount * direction[i, 1]
    elif key in ("W", "Z", "H", "beta"):
        c[key] = c[key] + amount * direction
    elif key == "u":
        v += amount * direction
    elif key == "x0":
        x += amount * direction
    elif key == "b0":
        b += amount * direction
    else:
        raise ValueError("Unknown direction block")
    return c, v, x, b


def run_panel(rec, network, kernel, p):
    config, u, x0, b0, directions, a, s, ew = make_panel(p)
    rec.save("fixed_panel", {"config": config, "u": u, "x0": x0, "b0": b0,
                            "directions": directions, "a": a, "s": s, "event_weights": ew})
    for i, layout in enumerate(p["layout"]):
        xs = slice(layout["active_start"], layout["queue_stop"])
        rec.check("initial_direction_cell_" + str(i) + "_zero_mass",
                  float(directions["x0"][xs].sum()) == 0.)
    rec.check("initial_direction_preserves_zero_support",
              np.all(directions["x0"][x0 == 0] == 0))
    base = forward_call(rec, network, "base", config, u, x0, b0)
    value = loss(base, a, s, p["objective"]["target"], ew)
    rec.json("base_loss", value)
    xb, bb = value["residual"] * a, value["residual"] * s
    full = reverse_call(rec, network, "full_adjoint", base, "base_output", xb, bb, ew)
    wrong = reverse_call(rec, network, "omitted_feedback_adjoint", base, "base_output",
                         xb, bb, ew, False)
    tol = p["tolerances"]
    mass = np.stack([base["x"][:, l["active_start"]:l["queue_stop"]].sum(axis=1)
                     for l in p["layout"]], axis=1)
    rec.close("cell_mass_conservation", mass - mass[0], np.zeros_like(mass), tol["mass"])
    rec.check("state_nonnegative", np.min(base["x"]) >= 0)
    rec.check("finite_state_boundary_events",
              np.isfinite(base["x"]).all() and np.isfinite(base["b"]).all()
              and np.isfinite(base["e"]).all())
    rec.check("nonzero_events_both_cells", np.all(base["e"].sum(axis=0) > 1e-4))
    rec.check("nonzero_releases_both_cells", np.all(base["releases"].sum(axis=0) > 1e-4))
    boundary_bound = max(np.max(np.abs(b0)), np.linalg.norm(config["B"], ord=np.inf))
    rec.check("boundary_invariant_box", np.max(np.abs(base["b"])) <= boundary_bound + tol["boundary"])
    rec.check("filter_inside_declared_range",
              np.max(np.abs(base["eta"])) <= config["filter_eta_limit"])

    directional = {key: float(np.sum(full[key] * directions[key])) for key in p["direction_order"]}
    wrong_directional = {key: float(np.sum(wrong[key] * directions[key])) for key in p["direction_order"]}
    rec.json("directional_adjoints", {"full": directional, "omitted_feedback": wrong_directional})
    fd_rows = []
    for block in p["direction_order"]:
        for j, requested in enumerate(p["finite_difference"]["steps"]):
            plus_step, minus_step = float(requested), float(-requested)
            plus_values = perturb(config, u, x0, b0, block, directions[block], plus_step)
            minus_values = perturb(config, u, x0, b0, block, directions[block], minus_step)
            prefix = "fd_" + block.lower() + "_" + str(j)
            plus = forward_call(rec, network, prefix + "_plus", *plus_values)
            minus = forward_call(rec, network, prefix + "_minus", *minus_values)
            lp = loss(plus, a, s, p["objective"]["target"], ew)
            lm = loss(minus, a, s, p["objective"]["target"], ew)
            denom = plus_step - minus_step
            fd = (lp["loss"] - lm["loss"]) / denom
            record = {"block": block, "step_index": j, "plus_step": plus_step,
                      "minus_step": minus_step, "actual_scalar_denominator": denom,
                      "plus_loss": lp, "minus_loss": lm, "fd": fd,
                      "full_adjoint": directional[block],
                      "omitted_feedback_adjoint": wrong_directional[block],
                      "absolute_full_error": abs(fd-directional[block]),
                      "absolute_omitted_error": abs(fd-wrong_directional[block])}
            rec.json(prefix + "_comparison", record)
            rec.close(prefix + "_full_gradient", directional[block], fd,
                      p["finite_difference"]["absolute_tolerance"],
                      p["finite_difference"]["relative_tolerance"])
            fd_rows.append(record)
    diff = max(abs(directional[key]-wrong_directional[key]) for key in p["direction_order"])
    wrong_error = max(row["absolute_omitted_error"] for row in fd_rows)
    nc = p["feedback_negative_control"]
    rec.check("omitted_feedback_changes_a_direction",
              diff >= nc["minimum_difference_from_full_direction"], observed=diff)
    rec.check("omitted_feedback_fails_fd_control",
              wrong_error >= nc["minimum_direction_error_against_fd"], observed=wrong_error)

    tangent = call(rec, "combined_jvp", "network_jvp", network.jvp,
                   (base, directions), {"trace_source": "base_output", "directions": directions})
    lhs = float(xb @ tangent["dx"][-1] + bb @ tangent["db"][-1]
                + np.sum(ew * tangent["de"]))
    rhs = sum(directional.values())
    rec.json("jvp_vjp_pair", {"tangent_loss": lhs, "reverse_pairing": rhs,
                            "absolute_error": abs(lhs-rhs)})
    rec.close("independent_jvp_vjp_pair", lhs, rhs, tol["jvp_vjp_absolute"], tol["jvp_vjp_relative"])
    for i, l in enumerate(p["layout"]):
        dm = tangent["dx"][:, l["active_start"]:l["queue_stop"]].sum(axis=1)
        rec.close("tangent_cell_" + str(i) + "_zero_mass", dm, np.zeros_like(dm), tol["mass"])

    mass_adjoint = reverse_call(rec, network, "mass_adjoint", base, "base_output",
                                np.ones_like(x0), np.zeros_like(b0), np.zeros_like(ew))
    rec.close("mass_adjoint_initial_state", mass_adjoint["x0"], np.ones_like(x0), tol["gradient_zero"])
    for key in p["direction_order"]:
        if key != "x0":
            rec.close("mass_adjoint_zero_" + key, mass_adjoint[key],
                      np.zeros_like(mass_adjoint[key]), tol["gradient_zero"])

    reordered = forward_call(rec, network, "reversed_cell_order", config, u, x0, b0, [1, 0])
    for key in ("x", "b", "m", "I", "eta", "e", "releases"):
        rec.check("synchronous_order_invariance_" + key,
                  np.array_equal(base[key], reordered[key]))

    causal = p["causality"]
    k = causal["future_index"]
    future_u = u.copy()
    future_u[k, causal["input_column"]] += causal["increment"]
    future = forward_call(rec, network, "future_input", config, future_u, x0, b0)
    rec.check("future_input_state_prefix", np.array_equal(base["x"][:k+1], future["x"][:k+1]))
    rec.check("future_input_boundary_extra_delay", np.array_equal(base["b"][:k+2], future["b"][:k+2]))
    rec.check("future_input_event_prefix", np.array_equal(base["e"][:k], future["e"][:k]))
    state_effect = float(np.max(np.abs(future["x"][k+1]-base["x"][k+1])))
    boundary_effect = float(np.max(np.abs(future["b"][k+2]-base["b"][k+2])))
    rec.check("future_input_nonzero_next_state_response",
              state_effect >= causal["minimum_first_state_response"], observed=state_effect)
    rec.check("future_input_nonzero_delayed_boundary_response",
              boundary_effect >= causal["minimum_delayed_boundary_response"], observed=boundary_effect)

    split = p["warm_state"]["split_index"]
    first = forward_call(rec, network, "chunk_first", config, u[:split], x0, b0)
    second = forward_call(rec, network, "chunk_second", config, u[split:],
                          first["x"][-1], first["b"][-1])
    for key in ("x", "b"):
        joined = np.concatenate((first[key][:-1], second[key]), axis=0)
        rec.check("warm_state_forward_" + key, np.array_equal(base[key], joined))
    for key in ("m", "I", "eta", "e", "releases"):
        joined = np.concatenate((first[key], second[key]), axis=0)
        rec.check("warm_state_forward_" + key, np.array_equal(base[key], joined))
    right_bar = reverse_call(rec, network, "chunk_second_adjoint", second,
                             "chunk_second_output", xb, bb, ew[split:])
    left_bar = reverse_call(rec, network, "chunk_first_adjoint", first,
                            "chunk_first_output", right_bar["x0"], right_bar["b0"], ew[:split])
    for key in ("channels", "W", "Z", "H", "beta"):
        rec.close("warm_state_gradient_" + key, left_bar[key] + right_bar[key],
                  full[key], tol["decoupled"])
    rec.close("warm_state_gradient_u", np.concatenate((left_bar["u"], right_bar["u"]), axis=0),
              full["u"], tol["decoupled"])
    for key in ("x0", "b0"):
        rec.close("warm_state_gradient_" + key, left_bar[key], full[key], tol["decoupled"])

    dc = copy.deepcopy(config)
    for key in ("W", "Z", "H"):
        dc[key] = np.zeros_like(dc[key])
    separated = forward_call(rec, network, "decoupled", dc, u, x0, b0)
    dl = loss(separated, a, s, p["objective"]["target"], ew)
    rec.json("decoupled_loss", dl)
    dxb, dbb = dl["residual"] * a, dl["residual"] * s
    separated_reverse = reverse_call(rec, network, "decoupled_adjoint", separated,
                                     "decoupled_output", dxb, dbb, ew)
    for i, l in enumerate(p["layout"]):
        active_slice = slice(l["active_start"], l["active_stop"])
        queue_slice = slice(l["queue_start"], l["queue_stop"])
        independent = call(rec, "independent_cell_" + str(i), "core_forward", kernel.forward,
                           (dc["cells"][i], u[:, i], x0[active_slice], x0[queue_slice]),
                           {"config": dc["cells"][i], "inputs": u[:, i],
                            "active": x0[active_slice], "queue": x0[queue_slice]})
        rec.close("decoupled_active_" + str(i), separated["x"][:, active_slice],
                  independent["active"], tol["decoupled"])
        rec.close("decoupled_queue_" + str(i), separated["x"][:, queue_slice],
                  independent["queue"], tol["decoupled"])
        rec.close("decoupled_events_" + str(i), separated["e"][:, i],
                  independent["events"], tol["decoupled"])
        rec.close("decoupled_releases_" + str(i), separated["releases"][:, i],
                  independent["releases"], tol["decoupled"])
        local_reverse = call(rec, "independent_cell_adjoint_" + str(i), "core_reverse",
                             kernel.reverse, (independent, dxb[active_slice], dxb[queue_slice], ew[:, i]),
                             {"trace_source": "independent_cell_" + str(i) + "_output",
                              "active_bar_T": dxb[active_slice], "queue_bar_T": dxb[queue_slice],
                              "event_bar": ew[:, i]})
        rec.close("decoupled_channels_" + str(i), separated_reverse["channels"][i],
                  local_reverse["weight_gradient"], tol["decoupled"])
        rec.close("decoupled_input_gradient_" + str(i), separated_reverse["u"][:, i],
                  local_reverse["input_gradient"], tol["decoupled"])
        rec.close("decoupled_initial_active_gradient_" + str(i), separated_reverse["x0"][active_slice],
                  local_reverse["initial_active_gradient"], tol["decoupled"])
        rec.close("decoupled_initial_queue_gradient_" + str(i), separated_reverse["x0"][queue_slice],
                  local_reverse["initial_queue_gradient"], tol["decoupled"])
    decay = (1-dc["alpha"]) ** np.arange(p["steps"]+1, dtype=float)
    forcing = dc["B"] @ np.tanh(dc["beta"])
    independent_b = decay[:, None]*b0 + (1-decay[:, None])*forcing
    rec.close("decoupled_filter_trajectory", separated["b"], independent_b, tol["decoupled"])
    rec.close("decoupled_boundary_initial_gradient", separated_reverse["b0"],
              decay[-1]*dbb, tol["decoupled"])
    # At zero W/Z/H, their parameter gradients need not vanish. They are saved,
    # but only the shared core-variable gradients above are compared.

    bad_filter = copy.deepcopy(config)
    bad_filter["beta"][0] = 2.
    forward_call(rec, network, "reject_filter_range", bad_filter, u, x0, b0,
                 rejection=network.DomainError)
    forward_call(rec, network, "reject_input_shape", config, u[:, :1], x0, b0,
                 rejection=network.DomainError)
    forward_call(rec, network, "reject_duplicate_order", config, u, x0, b0,
                 [0, 0], network.DomainError)
    return {"base_loss": value, "maximum_mass_change": float(np.max(np.abs(mass-mass[0]))),
            "total_events_by_cell": base["e"].sum(axis=0).tolist(),
            "total_releases_by_cell": base["releases"].sum(axis=0).tolist(),
            "maximum_boundary_magnitude": float(np.max(np.abs(base["b"]))),
            "maximum_filter_argument": float(np.max(np.abs(base["eta"]))),
            "directional_gradients": directional, "omitted_feedback_directional_gradients": wrong_directional,
            "fd_rows": fd_rows, "maximum_fd_error": max(r["absolute_full_error"] for r in fd_rows),
            "maximum_omitted_feedback_fd_error": wrong_error,
            "maximum_full_vs_omitted_direction_difference": diff,
            "jvp_vjp_absolute_error": abs(lhs-rhs),
            "future_input_next_state_effect": state_effect,
            "future_input_delayed_boundary_effect": boundary_effect,
            "decoupled_loss": dl}


def run(output, manifest_sha, source_commit):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    before = verify(manifest_sha)
    helper = load_module("hcsn_causal_records", ROOT / "qualification_io_frozen.py")
    rec = helper.Records(output)
    rec.json("source_identity_before", before)
    p = json.loads((ROOT / "protocol.json").read_text())
    rec.json("protocol_used", p)
    rec.call_costs, rec.fresh_calls, rec.reused_calls = [], {}, {}
    rec.seconds["recovery_read"], rec.seconds["prefix_validation"] = 0., 0.
    recovery_module = load_module("hcsn_immutable_prefix", ROOT / "prefix_recovery.py")
    recovery_started = time.perf_counter()
    rec.recovery = recovery_module.Recovery(ROOT)
    rec.seconds["prefix_validation"] += time.perf_counter() - recovery_started
    rec.json("original_prefix_manifest", rec.recovery.manifest)
    rec.json("runtime", {"numpy": np.__version__, "python": platform.python_version(),
                        "source_commit": source_commit, "manifest_sha256": manifest_sha,
                        "historical_panel_replays": 0})
    network = load_module("hcsn_coupled_qualification", ROOT / "coupled_flow.py")
    kernel = load_module("hcsn_population_independent", ROOT / "population_flow.py")
    failures = []
    metrics = None
    try:
        metrics = run_panel(rec, network, kernel, p)
    except Exception as error:
        detail = {"exception_type": type(error).__name__, "reason": str(error),
                  "traceback": traceback.format_exc()}
        failures.append(detail)
        rec.json("panel_failure", detail)
        rec.check("panel_completed", False, **detail)
    recovery_started = time.perf_counter()
    original_after = rec.recovery.verify()
    rec.seconds["prefix_validation"] += time.perf_counter() - recovery_started
    rec.json("original_prefix_identity_after", original_after)
    rec.check("original_prefix_names_reused_once", rec.recovery.used == p["recovery"]["call_order"],
              observed=rec.recovery.used)
    for kind, expected in p["expected_fresh_calls"].items():
        rec.check("fresh_call_count_" + kind, rec.fresh_calls.get(kind, 0) == expected,
                  observed=rec.fresh_calls.get(kind, 0), expected=expected)
    for kind, expected in p["expected_reused_calls"].items():
        rec.check("reused_call_count_" + kind, rec.reused_calls.get(kind, 0) == expected,
                  observed=rec.reused_calls.get(kind, 0), expected=expected)
    after = verify(manifest_sha)
    rec.json("source_identity_after", after)
    rec.check("frozen_sources_unchanged", before == after)
    for kind, expected in p["expected_calls"].items():
        rec.check("call_count_" + kind, rec.calls.get(kind, 0) == expected,
                  observed=rec.calls.get(kind, 0), expected=expected)
    costs = getattr(rec, "call_costs", [])
    by_kind = {}
    for row in costs:
        by_kind[row["kind"]] = by_kind.get(row["kind"], 0.) + row["seconds"]
    rec.json("call_costs", {"calls": costs, "seconds_by_kind": by_kind,
                          "scope": "Disjoint fresh top-level calls; reused original outputs have zero new scientific seconds and separate recovery time. Parent costs remain in the original receipt."})
    rec.json("artifact_manifest_before_summary", {"files": list(rec.files),
             "scope": "Artifacts through call_costs. Excludes this manifest and final summary; the complete archive identity covers them."})
    artifact_manifest_sha256 = identity(output / "artifact_manifest_before_summary.json")["sha256"]
    before_summary = time.perf_counter() - started
    failed = [row for row in rec.checks if not row["passed"]]
    summary = {"schema": "hcsn.causal-population.completion.v1",
               "source_commit": source_commit, "manifest_sha256": manifest_sha,
               "passed": not failed and not failures, "checks_total": len(rec.checks),
               "checks_failed": len(failed), "failed_checks": failed, "exceptions": failures,
               "counts": rec.calls, "fresh_scientific_calls": rec.fresh_calls,
               "reused_original_calls": rec.reused_calls, "original_prefix_used": rec.recovery.used,
               "metrics": metrics, "checks": rec.checks,
               "artifact_manifest_sha256": artifact_manifest_sha256,
               "scientific_call_seconds_by_kind": by_kind,
               "source_before": before, "source_after": after,
               "wall_before_summary_seconds": before_summary,
               "phase_seconds_before_summary": dict(rec.seconds),
               "unclassified_before_summary_seconds": before_summary-sum(rec.seconds.values()),
               "scope": "Two cells, fixed finite grid/queue and moderate filter. Complete causal feedback gradients; no training, continuum or foundation-model claim."}
    rec.json("summary", summary)
    print(json.dumps({"passed": summary["passed"], "checks_total": summary["checks_total"],
                      "checks_failed": summary["checks_failed"], "exceptions": len(failures),
                      "wall_including_summary_seconds": time.perf_counter()-started,
                      "phase_seconds_after_summary": rec.seconds}, allow_nan=False))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{64}", args.manifest_sha256):
        parser.error("Full manifest SHA256 required")
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        parser.error("Full source commit required")
    raise SystemExit(run(args.output, args.manifest_sha256, args.source_commit))
