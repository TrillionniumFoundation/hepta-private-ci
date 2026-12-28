"""Qualify raw-history inference against scalar, exact-budget, and HIA references."""
import argparse
import copy
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np
import torch

from artifact import Q, canonical, sha
from projective_model import load_model
from reference import integer_bayes, observation_aliasing_bound, run_episode


def cpu(value):
    return value.detach().cpu().numpy().copy()


def group_inputs(group):
    episodes = group["episodes"]
    return (np.array([e["raw_q24"] for e in episodes], dtype=np.int64),
            np.array([e["price_profile"] for e in episodes], dtype=np.int64),
            [e["prior_q24"] for e in episodes], [e["budget_q24"] for e in episodes])


def invalid_checks(model, raw, prices, state):
    rejected = []
    def reject(name, call):
        try:
            call()
        except ValueError:
            rejected.append(name)
            return
        raise AssertionError("invalid case was accepted: " + name)
    sample = raw[:1, :1].copy()
    indices = prices[:1, :1].copy()
    start = model.start([Q // 2], [int(sample[0, 0, 5])], "invalid-check")
    reject("float_raw", lambda: model(sample.astype(float), indices, start))
    reject("bool_raw", lambda: model(sample.astype(bool), indices, start))
    for column, value, name in ((0, Q // 2, "fractional_action"), (1, 2 * Q, "invalid_observation"),
            (2, int(sample[0, 0, 2]) + 1, "duration_profile_mismatch"),
            (3, int(sample[0, 0, 3]) + 1, "power_profile_mismatch"),
            (4, int(sample[0, 0, 4]) + 1, "resource_profile_mismatch"),
            (5, int(sample[0, 0, 5]) + 1, "budget_changed"), (0, -1, "negative_raw")):
        changed = sample.copy()
        changed[0, 0, column] = value
        reject(name, lambda changed=changed: model(changed, indices, start))
    reject("boolean_price_profile", lambda: model(sample, [[True]], start))
    reject("unknown_price_profile", lambda: model(sample, [[2]], start))
    reject("boolean_prior", lambda: model.start([True], [0], "invalid-check"))
    reject("prior_out_of_range", lambda: model.start([Q + 1], [0], "invalid-check"))
    reject("boolean_budget", lambda: model.start([0], [False], "invalid-check"))
    reject("empty_scope", lambda: model.start([0], [0], ""))
    reject("unknown_scan", lambda: model(sample, indices, start, scan="unregistered"))
    snapshot = model.snapshot(state)
    reject("cross_scope_restore", lambda: model.restore(snapshot, "different-scope"))
    for name, edit in (
            ("wrong_numeric_identity", lambda x: x.update(model_identity="0" * 64)),
            ("extra_snapshot_field", lambda x: x.update(authorization=True)),
            ("bool_posterior", lambda x: x["posterior"][0].__setitem__(0, False)),
            ("nonfinite_posterior", lambda x: x["posterior"][0].__setitem__(0, float("nan"))),
            ("unnormalized_posterior", lambda x: x["posterior"][0].__setitem__(0, .5)),
            ("bool_event_count", lambda x: x["event_count"].__setitem__(0, True)),
            ("negative_spent", lambda x: x["spent_units"].__setitem__(0, -1)),
            ("ledger_outside_history", lambda x: x["spent_units"].__setitem__(0, (1 << 63) - 1)),
            ("unknown_snapshot_price", lambda x: x["price_profile"].__setitem__(0, 2)),
            ("epoch_outside_history", lambda x: x["profile_epoch"].__setitem__(0, 66))):
        altered = copy.deepcopy(snapshot)
        edit(altered)
        reject(name, lambda altered=altered: model.restore(altered, state.scope))
    ended = model.restore(snapshot, state.scope)
    if not np.all(ended.event_count == 64):
        raise AssertionError("invalid-check fixture must end at 64 events")
    reject("event_cap", lambda: model(raw[:len(ended.posterior), :1], prices[:len(ended.posterior), :1], ended))
    immutable = 0
    for name in ("posterior", "spent_units", "budget_q24", "event_count", "price_profile", "profile_epoch"):
        try:
            getattr(state, name).setflags(write=True)
        except ValueError:
            immutable += 1
        else:
            raise AssertionError("state backing memory became writable")
    return dict(rejected=rejected, count=len(rejected), immutable_arrays=immutable)


def qualify(weights, cases, output, native_source, native_bundle, native_binding):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    data = json.loads(Path(cases).read_text())
    torch.set_num_threads(4)
    torch.set_grad_enabled(False)
    torch.backends.cuda.matmul.allow_tf32 = False
    if not torch.cuda.is_available():
        raise RuntimeError("this qualification requires actual GPU forward evaluation")
    model = load_model(weights, "cuda", data["model_identity"])
    model.verify_weight_identity()
    spec = importlib.util.spec_from_file_location("projective_native_reference", native_source)
    native_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native_module)
    native = native_module.NativeBayes(native_bundle, native_binding)
    costs = tuple(tuple(Fraction.from_float(float(x)) for x in row) for row in model.artifact.arrays["action_cost"])
    den = model.manifest["cost_denominator"]
    event_q24 = np.rint(model.artifact.arrays["event_weights"] * Q).astype(np.int64)
    protocol = dict(schema="hcsn.projective-compact-protocol.v1", model_identity=model.identity,
        cases_sha256=sha(cases), qualifier_sha256=sha(__file__), reference_sha256=sha(Path(__file__).with_name("reference.py")),
        tests=data["tests"], raw_inputs_only=True, posterior_input_coordinate=False,
        device="cuda/ROCm", gpu_forward_only=True, optimizer_steps=0, gpu_weight_updates=0,
        native_binding=native_binding, native_source_sha256=sha(native_source),
        exact_budget_scope=model.manifest["exact_compatibility_scope"],
        unsupported_profile_mismatch="rejected; not full v2 input compatibility")
    (output / "PROTOCOL.json").write_bytes(canonical(protocol) + b"\n")
    report = dict(schema="hcsn.projective-compact-result.v1", passed=False, protocol=protocol, groups=[])
    retained = {}
    totals = dict(events=0, posterior_error=0., feature_error=0., root_error=0.,
        scan_error=0., stream_error=0., reference_q24_changed_coordinates=0,
        reference_q24_max_units=0, reference_decision_mismatches=0,
        ledger_mismatches=0, root_feasibility_mismatches=0,
        native_calls=0, native_integer_mismatches=0, native_vs_fp64_max=0.)
    try:
        for group_index, group in enumerate(data["groups"]):
            raw, prices, priors, budgets = group_inputs(group)
            initial = model.start(priors, budgets, "qualification:" + group["name"])
            result = model(raw, prices, initial, "associative")
            sequential = model(raw, prices, initial, "sequential")
            references = [run_episode(e, costs, den) for e in group["episodes"]]
            reference_p = np.array([[v["posterior"] for v in e] for e in references])
            reference_features = np.array([[v["features"] for v in e] for e in references])
            reference_q = np.array([[v["feature_q24"] for v in e] for e in references], dtype=np.int64)
            reference_spent = np.array([[v["spent_units"] for v in e] for e in references], dtype=np.int64)
            reference_actions = np.array([[v["selected_action"] for v in e] for e in references], dtype=np.int64)
            reference_roots = np.array([[[(-np.inf if x is None else x) for x in v["roots"]] for v in e] for e in references])
            reference_feasible = np.array([[v["feasible"] for v in e] for e in references], dtype=bool)
            y, post, q = cpu(result["features"]), cpu(result["posterior"])[..., 1], cpu(result["feature_q24"])
            roots, feasible = cpu(result["root_values"]), cpu(result["root_feasible"])
            finite = np.isfinite(reference_roots) & np.isfinite(roots)
            group_metrics = dict(name=group["name"], episodes=len(priors), events=int(post.size),
                posterior_error=float(np.max(np.abs(post - reference_p))),
                feature_error=float(np.max(np.abs(y - reference_features))),
                root_error=float(np.max(np.abs(roots[finite] - reference_roots[finite]), initial=0)),
                scan_error=float(np.max(np.abs(y - cpu(sequential["features"])))),
                reference_q24_changed_coordinates=int(np.count_nonzero(q != reference_q)),
                reference_q24_max_units=int(np.max(np.abs(q - reference_q))),
                reference_decision_mismatches=int(np.count_nonzero(cpu(result["selected_action"]) != reference_actions)),
                ledger_mismatches=int(np.count_nonzero(cpu(result["spent_units"]) != reference_spent)),
                root_feasibility_mismatches=int(np.count_nonzero(feasible != reference_feasible)),
                stream_error=0., native_calls=0, native_integer_mismatches=0, native_vs_fp64_max=0.)
            if raw.shape[1] > 1:
                boundaries = sorted(set((0, min(3, raw.shape[1]), min(11, raw.shape[1]), raw.shape[1])))
                carried, chunks = initial, []
                for first, last in zip(boundaries[:-1], boundaries[1:]):
                    chunk = model(raw[:, first:last], prices[:, first:last], carried)
                    chunks.append(cpu(chunk["features"]))
                    carried = model.restore(json.loads(canonical(model.snapshot(chunk["state"]))), initial.scope)
                group_metrics["stream_error"] = float(np.max(np.abs(np.concatenate(chunks, axis=1) - y)))
                if not np.array_equal(carried.spent_units, result["state"].spent_units):
                    raise AssertionError("chunking changed the exact ledger")
            native_values = np.zeros_like(post, dtype=np.int64)
            for i, episode in enumerate(group["episodes"]):
                actual, integer = episode["prior_q24"], episode["prior_q24"]
                for t, raw_event in enumerate(episode["raw_q24"]):
                    a, o = raw_event[0] // Q, raw_event[1] // Q
                    actual = native.update(actual, a, o)
                    integer = integer_bayes(integer, a, o, event_q24)
                    native_values[i, t] = actual
                    group_metrics["native_calls"] += 1
                    group_metrics["native_integer_mismatches"] += int(actual != integer)
                    group_metrics["native_vs_fp64_max"] = max(group_metrics["native_vs_fp64_max"], abs(actual / Q - post[i, t]))
            for key in totals:
                value = group_metrics[key]
                if key.endswith("error") or key.endswith("max") or key == "reference_q24_max_units":
                    totals[key] = max(totals[key], value)
                else:
                    totals[key] += value
            retained.update({f"g{group_index}_" + name: array for name, array in dict(
                posterior=post, reference_posterior=reference_p, features=y, reference_features=reference_features,
                feature_q24=q, reference_feature_q24=reference_q, selected_action=cpu(result["selected_action"]),
                reference_action=reference_actions, spent_units=cpu(result["spent_units"]),
                reference_spent_units=reference_spent, root_feasible=feasible, native_posterior_q24=native_values).items()})
            report["groups"].append(group_metrics)
            if group["name"] == "shifted_priors_64_events":
                report["input_and_state_rejections"] = invalid_checks(model, raw, prices, result["state"])
            if group["name"] == "retained_raw_v2":
                base = model(raw, np.zeros_like(prices), initial)
                edited = model(raw, np.ones_like(prices), initial)
                unchanged = torch.equal(result["posterior"], base["posterior"]) and torch.equal(result["posterior"], edited["posterior"])
                report["cost_edit_rollback"] = dict(physical_posterior_bitwise_preserved=unchanged,
                    price_profile_identities=[p["policy_identity"] for p in model.manifest["profiles"]],
                    epochs=cpu(result["profile_epoch"])[0].tolist(),
                    mixed_vs_base_changed_actions=int(np.count_nonzero(cpu(result["selected_action"]) != cpu(base["selected_action"]))),
                    all_edit_vs_base_changed_actions=int(np.count_nonzero(cpu(edited["selected_action"]) != cpu(base["selected_action"]))),
                    rollback_profile=prices[0].tolist(), mixed_spent_units=result["state"].spent_units.tolist(),
                    all_base_spent_units=base["state"].spent_units.tolist(), past_cost_not_reset=bool(np.any(result["state"].spent_units != base["state"].spent_units)))
                one = model.start(priors[:1], budgets[:1], "cold-process-scope")
                prefix = model(raw[:1, :4], prices[:1, :4], one)
                request = dict(schema="hcsn.projective-cold-call.v1", model_identity=model.identity,
                    snapshot=model.snapshot(prefix["state"]), raw_q24=raw[:1, 4:].tolist(), price_profile=prices[:1, 4:].tolist())
                request_path, response_path = output / "COLD_REQUEST.json", output / "COLD_RESPONSE.json"
                request_path.write_bytes(canonical(request) + b"\n")
                command = [sys.executable, str(Path(__file__).with_name("cold_resume.py")), "--weights", str(weights),
                    "--request", str(request_path), "--output", str(response_path), "--scope", one.scope]
                run = subprocess.run(command, text=True, capture_output=True, timeout=60)
                if run.returncode != 0:
                    raise AssertionError("cold process failed: " + run.stderr)
                cold = json.loads(response_path.read_text())
                cold_error = float(np.max(np.abs(np.asarray(cold["posterior"])[..., 1] - post[:1, 4:])))
                if cold_error > data["tests"]["fp64_posterior_atol"] or cold["feature_q24"] != q[:1, 4:].tolist():
                    raise AssertionError("cold process continuation differs")
                report["cold_process"] = dict(returncode=run.returncode, posterior_error=cold_error,
                    q24_equal=True, final_spent_equal=cold["snapshot"]["spent_units"] == result["state"].spent_units[:1].tolist(),
                    final_epoch=cold["snapshot"]["profile_epoch"], model_identity=cold["model_identity"],
                    stdout=run.stdout, stderr=run.stderr, device="cpu", source_sha256=sha(Path(__file__).with_name("cold_resume.py")))
        report["totals"] = totals
        report["observation_aliasing"] = observation_aliasing_bound(costs[0])
        checks = dict(independent_posterior=totals["posterior_error"] <= data["tests"]["fp64_posterior_atol"],
            independent_values=totals["feature_error"] <= data["tests"]["fp64_features_atol"] and totals["root_error"] <= 4 * data["tests"]["fp64_features_atol"],
            associative_matches_sequential=totals["scan_error"] <= data["tests"]["fp64_scan_atol"],
            stateful_chunking=totals["stream_error"] <= data["tests"]["fp64_scan_atol"],
            exact_budget=totals["ledger_mismatches"] == totals["root_feasibility_mismatches"] == 0,
            native_integer_oracle=totals["native_integer_mismatches"] == 0,
            source_weights_unchanged=model.verify_weight_identity() == model.identity,
            cost_edit_preserves_physics=report["cost_edit_rollback"]["physical_posterior_bitwise_preserved"],
            rollback_retains_past_cost=report["cost_edit_rollback"]["past_cost_not_reset"],
            actual_cold_process=report["cold_process"]["final_spent_equal"],
            observation_aliasing_positive=report["observation_aliasing"]["brier_excess_lower_bound"] > 0)
        report.update(checks=checks, passed=all(checks.values()), model_identity=model.identity,
            torch=torch.__version__, hip=torch.version.hip, gpu=torch.cuda.get_device_name(),
            optimizer_steps=0, gpu_weight_updates=0, trainable_parameters=sum(p.numel() for p in model.parameters()),
            exact_algorithm_baseline="independent scalar Bayes and rational Bellman recursion; no quality gain over the exact algorithm is claimed",
            universal_q24_rounding_identity_proved=False, broad_foundation_capability_proved=False,
            elapsed_seconds=time.monotonic() - started)
        with (output / "FORWARD_ARRAYS.npz").open("xb") as f:
            np.savez_compressed(f, **retained)
        report["forward_arrays_sha256"] = sha(output / "FORWARD_ARRAYS.npz")
    except BaseException:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        (output / "QUALIFICATION.json").write_bytes(canonical(report) + b"\n")
    print(json.dumps(dict(passed=report["passed"], totals=totals, groups=len(report["groups"]),
                         aliasing=report["observation_aliasing"], edit=report["cost_edit_rollback"])))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "cases", "output", "native-source", "native-bundle", "native-binding"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    qualify(args.weights, args.cases, args.output, args.native_source, args.native_bundle, args.native_binding)
