"""Standalone, inference-only GPU qualification of the complete structured stem.

Usage: python gpu_qualify.py --device 0 < gpu_input.json > gpu_result.json
Use --validate-only to check the JSON contract without importing torch.
Exit codes: 0 qualified/input-only validation, 1 numerical failure,
2 invalid input, 3 unavailable GPU/dependency or execution failure.

Only JSON decoding, validation, and comparison with supplied CPU observations
run on the host. Analytic Call/Put/Hit channels, physical-time renewal, the
three-timescale memory bank, feature assembly, all eleven heads, and action
selection run on the selected GPU. Each profile starts 27 independent states.
This is floating-point qualification of the finite structured control model.
The separate HIA Q24 executable is not exercised by this script.
"""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
import time


INPUT_SCHEMA = "hepta.hcsn.stem.gpu-input.v1"
OUTPUT_SCHEMA = "hepta.hcsn.stem.gpu-qualification.v1"
ROLES = ("Representation", "MemoryRead", "Predictor", "Value", "Decision",
         "Evaluator", "Planner", "Router", "ActionProposal", "Plasticity", "Communication")
ACTIONS = ("ACT", "WAIT", "OBSERVE", "STOP")
EVENT_FIELDS = ("risk", "evidence", "progress", "uncertainty", "budget", "dt")
BUDGETS = {"float64": 1e-10, "float32": 3e-5}
MAX_INPUT_BYTES = 8 * 1024 * 1024


def _number(value, path, lower=None, upper=None):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{path}: finite real number required")
    if (lower is not None and value < lower) or (upper is not None and value > upper):
        raise ValueError(f"{path}: number outside [{lower}, {upper}]")
    return float(value)


def _array(value, shape, path, lower=None, upper=None):
    if not shape:
        return _number(value, path, lower, upper)
    if not isinstance(value, list) or len(value) != shape[0]:
        raise ValueError(f"{path}: expected shape {shape}")
    return [_array(item, shape[1:], f"{path}[{i}]", lower, upper)
            for i, item in enumerate(value)]


def _sha256(value, path):
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError(f"{path}: lowercase SHA256 hex digest required")
    return value


def _required_cases():
    cases = {}
    for horizon in (19.3, 23.7, 29.1):
        for recovery in (1.2, 1.7, 2.2):
            for risk in (0., 1.):
                events = ((risk, 0., 0., 0., 1., horizon),
                          (0., 0., 0., 0., 1., recovery))
                cases[events] = "history_risk"
    for horizon in (9., 17., 31.):
        for uncertainty in (.51, .6, .7):
            events = ((0., 0., 0., 0., 1., horizon),
                      (0., 0., 0., uncertainty, 1., .17))
            cases[events] = "new_rule"
    return cases


def validate_payload(payload):
    """Check actual scenario coverage before importing torch or touching a GPU."""
    if not isinstance(payload, dict) or payload.get("schema") != INPUT_SCHEMA:
        raise ValueError(f"schema must be {INPUT_SCHEMA}")
    _sha256(payload.get("protocol_sha256"), "protocol_sha256")
    sources = payload.get("source_sha256")
    if not isinstance(sources, dict) or not sources:
        raise ValueError("source_sha256: nonempty path-to-digest mapping required")
    for path, digest in sources.items():
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
            raise ValueError("source_sha256: relative source paths required")
        _sha256(digest, f"source_sha256.{path}")
    profiles = payload.get("profiles")
    if not isinstance(profiles, list) or len(profiles) != 2:
        raise ValueError("exactly two profiles, before and after, required")
    normalized, required = {}, _required_cases()
    for profile in profiles:
        if not isinstance(profile, dict) or profile.get("name") not in ("before", "after"):
            raise ValueError("profile name must be before or after")
        name = profile["name"]
        if name in normalized:
            raise ValueError("duplicate profile name")
        weights = _array(profile.get("weights"), (11, 4, 26), f"{name}.weights", -8., 8.)
        _sha256(profile.get("model_id"), f"{name}.model_id")
        cases = profile.get("cases")
        if not isinstance(cases, list) or len(cases) != 27:
            raise ValueError(f"{name}: exactly 18 history-risk and 9 new-rule cases required")
        checked, seen = [], set()
        for case in cases:
            if not isinstance(case, dict):
                raise ValueError(f"{name}: case must be an object")
            case_name, group = case.get("name"), case.get("group")
            if not isinstance(case_name, str) or not case_name or any(c["name"] == case_name for c in checked):
                raise ValueError(f"{name}: nonempty unique case names required")
            if not isinstance(group, str) or not group or case.get("expected_action") not in ACTIONS:
                raise ValueError(f"{name}.{case_name}: group and expected_action required")
            events, reference = case.get("events"), case.get("reference")
            if not isinstance(events, list) or len(events) != 2 or not isinstance(reference, list) or len(reference) != 2:
                raise ValueError(f"{name}.{case_name}: two events and two reference observations required")
            event_values, observations = [], []
            for tick, (event, ref) in enumerate(zip(events, reference)):
                path = f"{name}.{case_name}[{tick}]"
                if not isinstance(event, dict) or not isinstance(ref, dict):
                    raise ValueError(f"{path}: event and reference objects required")
                values = tuple(_number(event.get(key), f"{path}.{key}", 0., 3600. if key == "dt" else 1.)
                               for key in EVENT_FIELDS)
                state = _array(ref.get("state"), (20,), f"{path}.state", -1e-12, 1 + 1e-12)
                features = _array(ref.get("features"), (26,), f"{path}.features", -1e-12, 1 + 1e-12)
                heads = _array(ref.get("heads"), (11, 4), f"{path}.heads")
                clock = _number(ref.get("clock"), f"{path}.clock", 0.)
                if features != [1., *values[:5], *state]:
                    raise ValueError(f"{path}: CPU features disagree with event/state ordering")
                scores = heads[ROLES.index("Decision")]
                action = ACTIONS[max(range(4), key=scores.__getitem__)] if values[4] > 0 else "WAIT"
                if ref.get("action") != action:
                    raise ValueError(f"{path}: CPU action disagrees with Decision argmax/budget")
                event_values.append(values)
                observations.append(dict(state=state, features=features, heads=heads, clock=clock, action=action))
            signature = tuple(event_values)
            if signature not in required or signature in seen:
                raise ValueError(f"{name}.{case_name}: unexpected or duplicate fixed scenario")
            seen.add(signature)
            checked.append(dict(name=case_name, group=group, scenario_family=required[signature],
                                expected_action=case["expected_action"], events=event_values, reference=observations))
        if seen != set(required):
            raise ValueError(f"{name}: required scenario coverage incomplete")
        normalized[name] = dict(name=name, model_id=profile["model_id"], weights=weights, cases=checked)
    before, after = normalized["before"], normalized["after"]
    if before["weights"] == after["weights"] or before["model_id"] == after["model_id"]:
        raise ValueError("before/after profiles require different actual weights and model identities")
    after_cases = {c["name"]: c for c in after["cases"]}
    if set(after_cases) != {c["name"] for c in before["cases"]}:
        raise ValueError("before/after case names must match")
    for case in before["cases"]:
        other = after_cases[case["name"]]
        if case["events"] != other["events"] or case["group"] != other["group"]:
            raise ValueError("before/after scenarios must be identical")
        for left, right in zip(case["reference"], other["reference"]):
            if any(left[key] != right[key] for key in ("state", "features", "clock")):
                raise ValueError("readout-only edits cannot change CPU state/features/clock")
    return [before, after]


def gpu_forward(torch, events, weights):
    """Evaluate every forward operation on GPU tensors, without model imports."""
    count, ticks, _ = events.shape
    options = dict(device=events.device, dtype=events.dtype, requires_grad=False)
    b = torch.full((count, 4), .25, **options)
    ready = torch.full((count, 4), .5, **options)
    memory = torch.zeros((count, 4, 3), **options)
    clock = torch.zeros(count, **options)
    taus = torch.tensor((.25, 2., 16.), **options)
    one = torch.ones((count, 1), **options)
    histories = {key: [] for key in ("state", "features", "heads", "clock", "action")}
    guard = dict(grad_enabled=torch.is_grad_enabled(), inference_mode_enabled=torch.is_inference_mode_enabled(),
                 requires_grad_any=False, grad_fn_any=False, all_cuda=True, floating_dtype_consistent=True,
                 inspected_tensor_count=0)
    for tick in range(ticks):
        event = events[:, tick, :]
        signals, dt = event[:, :4], event[:, 5:6]
        x = .825 - 1.65 * signals
        y = torch.clamp_min(x, 0.)
        z, channel_gap = torch.exp(-y), -torch.expm1(-y)
        # Independent reduced rational constants from the pinned channel law.
        call = channel_gap**2 * ((469 / 2474) * (2 + z) + (2944 / 11133) * (3 + 2*z + z**2))
        call = call + (640 / 3711) * (y * z**4 - channel_gap)
        put = (1 + 3*y) * torch.exp(-3*y)
        hit = torch.where(x >= 0, (.625 + .5*y) * z**2,
                          1 - .375 * torch.exp(2 * torch.clamp_max(x, 0.)))
        call, put, hit = (torch.clamp(value, 0., 1.) for value in (call, put, hit))
        lam = .5 + hit
        equilibrium = .5 / lam
        db, da = torch.exp(-.75 * dt), torch.exp(-lam * dt)
        gap = (lam - .75) * dt
        absolute = torch.abs(gap)
        near = absolute < 1e-5
        safe = torch.where(near, torch.ones_like(absolute), absolute)
        slower = torch.where(gap >= 0, db, da)
        integral = dt * slower * (-torch.expm1(-absolute) / safe)
        series = dt * db * (1 + gap * (-.5 + gap * (1/6 - gap/24)))
        integral = torch.where(near, series, integral)
        g = .75 * .25 * hit * integral
        steady = (3*call + 9*put + 4*equilibrium*hit) / 16
        rb = -torch.expm1(-.75 * dt) * steady - g * equilibrium
        ra = -torch.expm1(-lam * dt) * equilibrium
        b, ready = db*b + g*ready + rb, da*ready + ra
        decay = torch.exp(-dt[:, :, None] / taus[None, None, :])
        memory = decay*memory + (1 - decay)*signals[:, :, None]
        clock = clock + event[:, 5]
        state = torch.cat((b, ready, memory.reshape(count, 12)), dim=1)
        features = torch.cat((one, event[:, :5], state), dim=1)
        # Explicit product/reduction avoids TF32 matrix multiplication paths.
        heads = (weights[None, :, :, :] * features[:, None, None, :]).sum(dim=-1)
        decision = torch.argmax(heads[:, ROLES.index("Decision"), :], dim=-1)
        action = torch.where(event[:, 4] > 0, decision, torch.ones_like(decision))
        for key, value in zip(histories, (state, features, heads, clock, action)):
            histories[key].append(value)
        observed = (events, weights, taus, one, x, y, z, channel_gap, call, put, hit, lam,
                    equilibrium, db, da, gap, absolute, near, safe, slower, integral, series,
                    g, steady, rb, ra, b, ready, decay, memory, clock, state, features, heads, action)
        for tensor in observed:
            guard["requires_grad_any"] |= tensor.requires_grad
            guard["grad_fn_any"] |= tensor.grad_fn is not None
            guard["all_cuda"] &= tensor.device.type == "cuda"
            guard["floating_dtype_consistent"] &= not tensor.is_floating_point() or tensor.dtype == events.dtype
            guard["inspected_tensor_count"] += 1
    return {key: torch.stack(value, dim=1) for key, value in histories.items()}, guard


def _flatten(value):
    if isinstance(value, (list, tuple)):
        for item in value:
            yield from _flatten(item)
    else:
        yield value


def _max_error(actual, reference):
    differences = [abs(a - b) for a, b in zip(_flatten(actual), _flatten(reference))]
    if not all(math.isfinite(value) for value in differences):
        raise ArithmeticError("nonfinite GPU output/error")
    return max(differences, default=0.)


def compare_profile(profile, actual, budget):
    keys = ("state", "features", "heads", "clock")
    maximum = {key: 0. for key in keys}
    maximum_role = {role: 0. for role in ROLES}
    cases, action_matches, target_matches = [], 0, 0
    for index, case in enumerate(profile["cases"]):
        reference = case["reference"]
        errors = {key: _max_error(actual[key][index], [r[key] for r in reference]) for key in keys}
        for key in keys:
            maximum[key] = max(maximum[key], errors[key])
        for ri, role in enumerate(ROLES):
            error = _max_error([h[ri] for h in actual["heads"][index]], [r["heads"][ri] for r in reference])
            maximum_role[role] = max(maximum_role[role], error)
        actions = [ACTIONS[item] for item in actual["action"][index]]
        expected = [r["action"] for r in reference]
        agreement = sum(a == b for a, b in zip(actions, expected))
        target_match = actions[-1] == case["expected_action"]
        action_matches += agreement
        target_matches += target_match
        cases.append(dict(name=case["name"], group=case["group"], scenario_family=case["scenario_family"],
                          max_absolute_error=errors, gpu_actions=actions, cpu_actions=expected,
                          cpu_action_matches=agreement, expected_final_action=case["expected_action"],
                          final_target_match=target_match, numeric_pass=all(e <= budget for e in errors.values())))
    observations = sum(len(c["events"]) for c in profile["cases"])
    return dict(profile=profile["name"], model_id=profile["model_id"], case_count=len(cases),
                observation_count=observations, max_absolute_error=maximum, max_head_error_by_role=maximum_role,
                cpu_action_agreement=dict(matches=action_matches, total=observations, all_match=action_matches == observations),
                target_action_agreement=dict(matches=target_matches, total=len(cases), all_match=target_matches == len(cases)),
                numeric_pass=all(value <= budget for value in maximum.values()), cases=cases)


def qualify(torch, profiles, device_index):
    if not torch.cuda.is_available():
        raise RuntimeError("torch.cuda.is_available() is false; GPU inference was not executed")
    device = torch.device("cuda", device_index)
    properties = torch.cuda.get_device_properties(device)
    device_info = dict(index=device_index, name=properties.name, total_memory_bytes=properties.total_memory,
                       torch_version=str(torch.__version__), hip_version=torch.version.hip,
                       cuda_version=torch.version.cuda, torch_interface="cuda (also used by ROCm)")
    results = []
    with torch.cuda.device(device), torch.inference_mode():
        for dtype_name, budget in BUDGETS.items():
            dtype = getattr(torch, dtype_name)
            for profile in profiles:
                events = torch.tensor([c["events"] for c in profile["cases"]], device=device, dtype=dtype, requires_grad=False)
                weights = torch.tensor(profile["weights"], device=device, dtype=dtype, requires_grad=False)
                original_weights = weights.clone()
                torch.cuda.synchronize(device)
                started = time.perf_counter()
                output, guard = gpu_forward(torch, events, weights)
                torch.cuda.synchronize(device)
                elapsed = time.perf_counter() - started
                actual = {key: value.cpu().tolist() for key, value in output.items()}
                result = compare_profile(profile, actual, budget)
                weights_unchanged = bool(torch.equal(weights, original_weights))
                grad_pass = (not guard["grad_enabled"] and guard["inference_mode_enabled"]
                             and not guard["requires_grad_any"] and not guard["grad_fn_any"]
                             and guard["all_cuda"] and guard["floating_dtype_consistent"])
                result.update(dtype=dtype_name, absolute_error_budget=budget, relative_tolerance=0.,
                              synchronized_forward_seconds=elapsed, gradient_guard=guard,
                              weights_unchanged=weights_unchanged, gradient_guard_pass=grad_pass,
                              actual_outputs_sha256=hashlib.sha256(json.dumps(actual, sort_keys=True,
                                  separators=(",", ":"), allow_nan=False).encode()).hexdigest(),
                              max_weight_input_rounding_error=_max_error(weights.cpu().tolist(), profile["weights"]),
                              max_event_input_rounding_error=_max_error(events.cpu().tolist(), [c["events"] for c in profile["cases"]]))
                result["passed"] = result["numeric_pass"] and result["cpu_action_agreement"]["all_match"] and grad_pass and weights_unchanged
                results.append(result)
    return device_info, results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", type=int, default=0, help="selected torch CUDA/ROCm device index")
    parser.add_argument("--validate-only", action="store_true", help="validate input only; does not import torch")
    args = parser.parse_args(argv)
    report = dict(schema=OUTPUT_SCHEMA, passed=False, gpu_executed=False,
                  predeclared_absolute_error_budgets=BUDGETS, relative_tolerance=0.,
                  forward_scope="GPU analytic channels, elapsed-time renewal, 3-timescale memory, 26 features, 11x4 heads, action",
                  timing_scope="one synchronized 27-case forward per profile/dtype; excludes upload and CPU comparison; not a performance benchmark",
                  roles=ROLES, optimizer_steps=0, backward_calls=0)
    try:
        if args.device < 0:
            raise ValueError("device index must be nonnegative")
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError("input exceeds 8 MiB")
        payload = json.loads(raw)
        profiles = validate_payload(payload)
        report.update(input_sha256=hashlib.sha256(raw).hexdigest(), protocol_sha256=payload["protocol_sha256"],
                      declared_source_sha256=payload["source_sha256"],
                      coverage_per_profile=dict(Counter(c["scenario_family"] for c in profiles[0]["cases"])),
                      model_ids={p["name"]: p["model_id"] for p in profiles})
        source = Path(__file__) if "__file__" in globals() else None
        report["executed_script_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest() if source and source.is_file() else None
        report["source_digest_scope"] = "input digests identify caller-supplied sources; source files/protocol are not available for independent verification"
        if args.validate_only:
            report.update(status="input_validated_not_executed", input_validated=True)
            code = 0
        else:
            import torch
            device_info, results = qualify(torch, profiles, args.device)
            passed = all(item["passed"] for item in results)
            report.update(status="qualified" if passed else "numerical_qualification_failed", passed=passed,
                          gpu_executed=True, device=device_info, results=results,
                          all_target_actions_match=all(r["target_action_agreement"]["all_match"] for r in results),
                          target_action_scope="reported separately from numerical equivalence; baseline may intentionally fail a new target rule")
            code = 0 if passed else 1
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        report.update(status="invalid_input", error_type=type(error).__name__, error=str(error))
        code = 2
    except Exception as error:
        report.update(status="execution_blocked_or_failed", error_type=type(error).__name__, error=str(error),
                      execution_scope="no successful GPU qualification result; partial execution may have occurred")
        code = 3
    print(json.dumps(report, indent=2, allow_nan=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
