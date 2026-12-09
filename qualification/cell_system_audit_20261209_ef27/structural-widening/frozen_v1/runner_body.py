"""Execute the frozen widening protocol on original vendored Hepta sources."""

import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback


def write_json(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def main():
    root = Path(__file__).resolve().parent
    output = root / "output"
    output.mkdir(exist_ok=False)
    protocol = json.loads((root / "protocol.json").read_text())
    source_manifest = json.loads((root / "source_manifest.json").read_text())
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    result = dict(
        schema="hepta.structural-widening-result.v1", status="running",
        source_ref=protocol["source_ref"], started_at=datetime.now(timezone.utc).isoformat(),
        protocol_sha256=hashlib.sha256((root / "protocol.json").read_bytes()).hexdigest(),
        source_manifest_sha256=hashlib.sha256((root / "source_manifest.json").read_bytes()).hexdigest(),
        independent_scientific_tasks=0, product_api_changes=0, owner_adoptions=0,
        wrapper_state_rebindings=0, software_cell_splits=0, ci_approval_authority=False,
        merge_authority=False, adoption_authority=False, cases=[])
    ledger, calls, physical_deltas = [], {}, []
    write_json(output / "RESULT.json", result)
    exit_code = 2
    try:
        for item in source_manifest["files"]:
            data = (root / "vendor" / item["path"]).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"] or blob != item["git_blob"]:
                raise ValueError("source bytes changed: " + item["path"])
        import numpy as np
        result.update(numpy=np.__version__, numpy_file=np.__file__, python=sys.version,
                      python_executable=sys.executable, platform=platform.platform(),
                      repository_numpy_pin="2.3.5", repository_numpy_pin_satisfied=np.__version__ == "2.3.5",
                      environment_scope="Numerical research observation; no repository CI qualification.")
        sys.path.insert(0, str(root / "vendor/scripts"))
        from hepta_pred1.models import Model
        from hepta_cells.cfc import CfCModel
        from hepta_cells.temporal import TemporalConfig, TemporalKernel

        dims = protocol["dimensions"]
        h, wide_h, d, a, k = (dims["narrow_hidden"], dims["wide_hidden"], dims["input"],
                              dims["action"], dims["output"])
        indices = np.asarray(protocol["duplication_indices"], dtype=int)
        c = np.eye(h)[:, indices]
        average = c.T / np.sum(c, axis=1)[None, :]
        cx, ax = np.zeros((d + h, d + wide_h)), np.zeros((d + wide_h, d + h))
        cx[:d, :d], ax[:d, :d] = np.eye(d), np.eye(d)
        cx[d:, d:], ax[d:, d:] = c, average
        ca, aa = np.zeros((h + a, wide_h + a)), np.zeros((wide_h + a, h + a))
        ca[:h, :wide_h], aa[:wide_h, :h] = c, average
        ca[h:, wide_h:], aa[wide_h:, h:] = np.eye(a), np.eye(a)
        raw_ax, raw_aa = ax.copy(), aa.copy()
        raw_ax[d:, d:], raw_aa[:wide_h, :h] = c.T, c.T
        matrices = dict(C=c, A=average, Cx=cx, Ax=ax, Ca=ca, Aa=aa)

        def invoke(function, *args, **kwargs):
            name = function.__qualname__
            count = calls.setdefault(name, dict(attempted=0, returned=0, unwound=0))
            count["attempted"] += 1
            try:
                value = function(*args, **kwargs)
            except BaseException:
                count["unwound"] += 1
                raise
            count["returned"] += 1
            return value

        def transform(kind, values, mode="map"):
            transformed = {}
            for name, value in values.items():
                if name == "by":
                    transformed[name] = value.copy()
                    continue
                if value.ndim == 1:
                    right = average if mode == "collapse" else c.T if mode == "pullback" else c
                    transformed[name] = value @ right
                    continue
                if name == "Wh":
                    left, right = aa, c
                    if mode == "raw":
                        left = raw_aa
                    elif mode == "collapse":
                        left, right = ca, average
                elif name == "Wy":
                    left, right = average, np.eye(k)
                    if mode == "raw":
                        left = c.T
                    elif mode == "collapse":
                        left = c
                elif kind == "gru" and name.startswith("U"):
                    left, right = average, c
                    if mode == "raw":
                        left = c.T
                    elif mode == "collapse":
                        left, right = c, average
                elif kind == "cfc":
                    left, right = ax, c
                    if mode == "raw":
                        left = raw_ax
                    elif mode == "collapse":
                        left, right = cx, average
                else:
                    left, right = np.eye(d), c
                    if mode == "collapse":
                        right = average
                if mode == "pullback":
                    left, right = left.T, right.T
                transformed[name] = left @ value @ right
            return transformed

        def closeness(actual, expected):
            actual, expected = np.asarray(actual), np.asarray(expected)
            if actual.shape != expected.shape:
                return dict(passed=False, shape_mismatch=[list(actual.shape), list(expected.shape)])
            difference = np.abs(actual - expected)
            threshold = protocol["absolute_tolerance"] + protocol["relative_tolerance"] * np.maximum(np.abs(actual), np.abs(expected))
            return dict(
                passed=bool(np.isfinite(actual).all() and np.isfinite(expected).all() and np.all(difference <= threshold)),
                maximum_absolute_error=float(difference.max()),
                maximum_tolerance_ratio=float(np.max(difference / threshold)),
                numeric_exact_equal=bool(np.array_equal(actual, expected)),
                bitwise_equal=bool(actual.dtype == expected.dtype and actual.shape == expected.shape
                                   and actual.tobytes(order="C") == expected.tobytes(order="C")))

        def group_error(left, right):
            return max(float(np.max(np.abs(left[name] - right[name]))) for name in left)

        def model_digest(model):
            parts = [str(model.steps).encode()]
            for label, group in (("p", model.params), ("m", model.m), ("v", model.v)):
                for name, value in sorted(group.items()):
                    parts.extend((label.encode(), name.encode(), value.dtype.str.encode(),
                                  str(value.shape).encode(), value.tobytes(order="C")))
            return hashlib.sha256(b"\0".join(parts)).hexdigest()

        data_rng = np.random.default_rng(protocol["training_data_seed"])
        inputs, batches = dict(matrices), []
        total_batches = protocol["warm_adam_updates_per_case"] + protocol["continuation_updates_per_arm"]
        for batch_index in range(total_batches):
            x = data_rng.normal(0, 0.5, (protocol["training_batch_episodes"], protocol["training_events_per_episode"], d))
            x[:, :, -1] = data_rng.uniform(0.05, 1.0, x.shape[:2])
            actions = data_rng.normal(0, 0.4, (len(x), a))
            allowed = np.eye(k, dtype=bool)[data_rng.integers(0, k, len(x))]
            batches.append((x, actions, allowed))
            inputs.update({f"batch{batch_index}__x": x, f"batch{batch_index}__actions": actions,
                           f"batch{batch_index}__allowed": allowed})
        serve_rng = np.random.default_rng(protocol["serving_data_seed"])
        observations = serve_rng.normal(0, 0.5, (protocol["serving_events"], d))
        observations[:, -1] = serve_rng.uniform(0.05, 1.0, len(observations))
        actions = serve_rng.normal(0, 0.4, (len(observations) + 1, a))
        inputs.update(observations=observations, serving_actions=actions)
        np.savez_compressed(output / "inputs.npz", **inputs)
        write_json(output / "FROZEN.json", dict(
            protocol_sha256=result["protocol_sha256"], source_manifest_sha256=result["source_manifest_sha256"],
            inputs_sha256=hashlib.sha256((output / "inputs.npz").read_bytes()).hexdigest(),
            generated_before_model_construction=True))

        def trajectory(model, observations, actions, initial=None):
            state = model.initial_state() if initial is None else {"fast": np.array(initial, copy=True)}
            hidden, logits = [state["fast"].copy()], [invoke(model.predict_from_state, state, actions[0:1])]
            for index, observation in enumerate(observations):
                state = invoke(model.observe, observation[None], state)
                hidden.append(state["fast"].copy())
                logits.append(invoke(model.predict_from_state, state, actions[index + 1:index + 2]))
            return np.asarray(hidden), np.asarray(logits)

        class GradientCarrier:
            """Private narrow optimizer state with disclosed wide-derived gradients."""
            def __init__(self, parent):
                self.params, self.m, self.v = (copy.deepcopy(parent.params),
                                              copy.deepcopy(parent.m), copy.deepcopy(parent.v))
                self.steps = parent.steps
                self.loss, self.gradients = None, None

            def loss_and_grads(self, x, action, allowed_mask, sample_weights=None, **kwargs):
                return self.loss, {name: value.copy() for name, value in self.gradients.items()}

        counts = {"gru": (139, 403), "diag_ssm": (63, 155), "cfc": (171, 499)}
        for kind in protocol["kernels"]:
            for seed in protocol["seeds"]:
                case_started_wall, case_started_cpu = time.perf_counter(), time.process_time()
                case = dict(kind=kind, seed=seed, status="running", checks={}, negative_controls={},
                            continuation=[], steps=[],
                            constrained_optimizer_scope="Common narrow p/m/v/step; wide BPTT executor optimizer arrays are unused.")
                result["cases"].append(case)
                raw = {}

                def archive(prefix, model):
                    raw[prefix + "__steps"] = np.asarray(model.steps, dtype=np.int64)
                    for label, group in (("p", model.params), ("m", model.m), ("v", model.v)):
                        for name, value in group.items():
                            raw[prefix + "__" + label + "__" + name] = value.copy()

                def step(model, batch, prefix, gradient_source="actual_source_BPTT"):
                    if isinstance(model, GradientCarrier):
                        loss, gradients = model.loss, model.gradients
                    else:
                        loss, gradients = invoke(model.loss_and_grads, *batch)
                    archive(prefix + "__before", model)
                    for name, value in gradients.items():
                        raw[prefix + "__gradient__" + name] = value.copy()
                    before = model.steps
                    entry = dict(case=f"{kind}:{seed}", arm=prefix, status="attempted",
                                 gradient_source=gradient_source, before_steps=before,
                                 loss_before=float(loss),
                                 saved_raw_gradient_norm=float(np.sqrt(sum(np.sum(v**2) for v in gradients.values()))))
                    ledger.append(entry)
                    try:
                        returned = invoke(Model.fit_step, model, *batch,
                                          lr=protocol["learning_rate"], clip=protocol["gradient_norm_cap"])
                        entry.update(status="returned", returned_loss=float(returned),
                                     saved_loss_matches_fit=bool(returned == loss))
                    except BaseException as error:
                        entry.update(status="unwound", error=f"{type(error).__name__}: {error}")
                        raise
                    finally:
                        delta = model.steps - before
                        physical_deltas.append(delta)
                        entry.update(after_steps=model.steps, physical_step_delta=delta)
                        archive(prefix + "__after", model)
                        case["steps"].append(dict(entry))
                        write_json(output / "training_ledger.json", ledger)
                    return loss, gradients

                try:
                    factory = CfCModel if kind == "cfc" else Model
                    parent = factory(kind, d, a, k, h, seed)
                    for index in range(protocol["warm_adam_updates_per_case"]):
                        step(parent, batches[index], f"warm{index}")
                    archive("parent", parent)
                    parent_digest = model_digest(parent)
                    wide_initial = factory(kind, d, a, k, wide_h, seed)
                    wide_initial.params = transform(kind, parent.params)
                    wide_initial.m = transform(kind, parent.m)
                    wide_initial.v = transform(kind, parent.v)
                    wide_initial.steps = parent.steps
                    archive("wide_initial", wide_initial)
                    case["parameter_counts"] = dict(narrow=parent.parameter_count,
                                                    wide=wide_initial.parameter_count,
                                                    constrained_independent=parent.parameter_count)
                    case["checks"]["actual_parameter_counts"] = dict(
                        passed=(parent.parameter_count, wide_initial.parameter_count) == counts[kind])
                    collapsed = transform(kind, wide_initial.params, "collapse")
                    for name in parent.params:
                        case["checks"]["left_inverse:" + name] = closeness(collapsed[name], parent.params[name])
                    narrow_hidden, narrow_logits = trajectory(parent, observations, actions)
                    wide_hidden, wide_logits = trajectory(wide_initial, observations, actions)
                    raw.update(initial_narrow_hidden=narrow_hidden, initial_narrow_logits=narrow_logits,
                               initial_wide_hidden=wide_hidden, initial_wide_logits=wide_logits)
                    case["checks"]["initial_state"] = closeness(wide_hidden, narrow_hidden @ c)
                    case["checks"]["initial_logits"] = closeness(wide_logits, narrow_logits)
                    cut = protocol["cutover_after_events"]
                    mapped_hidden = narrow_hidden[cut] @ c
                    mid_hidden, mid_logits = trajectory(wide_initial, observations[cut:], actions[cut:], mapped_hidden)
                    raw.update(mapped_cutover_hidden=mapped_hidden, midstream_hidden=mid_hidden, midstream_logits=mid_logits)
                    case["checks"]["midstream_state"] = closeness(mid_hidden, narrow_hidden[cut:] @ c)
                    case["checks"]["midstream_logits"] = closeness(mid_logits, narrow_logits[cut:])
                    wrong_head = copy.deepcopy(wide_initial)
                    wrong_head.params["Wy"] = c.T @ parent.params["Wy"]
                    _, wrong_head_logits = trajectory(wrong_head, observations, actions)
                    wrong_initial = np.concatenate((narrow_hidden[cut], np.zeros_like(narrow_hidden[cut])), axis=1)
                    _, wrong_hidden_logits = trajectory(wide_initial, observations[cut:], actions[cut:], wrong_initial)
                    raw.update(wrong_head_logits=wrong_head_logits, wrong_cutover_hidden=wrong_initial,
                               wrong_hidden_logits=wrong_hidden_logits)
                    case["negative_controls"].update(
                        missing_Wy_average_compensation=float(np.max(np.abs(wrong_head_logits - narrow_logits))),
                        zero_extra_hidden_coordinates=float(np.max(np.abs(wrong_hidden_logits - narrow_logits[cut:]))))
                    narrow_wrapper = TemporalKernel("widening-research", TemporalConfig(d, a, k, h, seed, kind))
                    wide_wrapper = TemporalKernel("widening-research", TemporalConfig(d, a, k, wide_h, seed, kind))
                    old_wrapper_state = narrow_wrapper.initial_state("fixed-episode")
                    original_state_json = json.dumps(old_wrapper_state, sort_keys=True)
                    case["wrapper_state_before"] = json.loads(original_state_json)
                    try:
                        wide_wrapper.observe(old_wrapper_state, observations[0],
                                             episode_id="fixed-episode", cursor=0)
                    except ValueError as error:
                        case["wrapper_rejection"] = str(error)
                        case["checks"]["wrapper_old_width_rejected"] = dict(passed=True)
                    else:
                        case["checks"]["wrapper_old_width_rejected"] = dict(passed=False)
                    case["checks"]["wrapper_original_state_unchanged"] = dict(
                        passed=json.dumps(old_wrapper_state, sort_keys=True) == original_state_json)
                    case["wrapper_state_after"] = copy.deepcopy(old_wrapper_state)
                    reference = copy.deepcopy(parent)
                    standard_raw = copy.deepcopy(wide_initial)
                    standard_raw.m = transform(kind, parent.m, "raw")
                    standard_raw.v = transform(kind, parent.v, "raw")
                    standard_t = copy.deepcopy(wide_initial)
                    common = GradientCarrier(parent)
                    common_wide = copy.deepcopy(wide_initial)
                    for index in range(protocol["continuation_updates_per_arm"]):
                        batch = batches[protocol["warm_adam_updates_per_case"] + index]
                        _, reference_gradient = step(reference, batch, f"continue{index}__narrow_reference")
                        step(standard_raw, batch, f"continue{index}__wide_raw_copied_moments")
                        step(standard_t, batch, f"continue{index}__wide_same_T_moments")
                        common_wide.params = transform(kind, common.params)
                        wide_loss, wide_gradient = invoke(common_wide.loss_and_grads, *batch)
                        common.loss, common.gradients = wide_loss, transform(kind, wide_gradient, "pullback")
                        for name in wide_gradient:
                            raw[f"continue{index}__wide_BPTT_gradient__" + name] = wide_gradient[name].copy()
                        for name in common.gradients:
                            case["checks"][f"pullback{index}:" + name] = closeness(common.gradients[name], reference_gradient[name])
                        step(common, batch, f"continue{index}__common_narrow_pullback",
                             gradient_source="actual_wide_BPTT_then_T_transpose; original_narrow_Adam")
                        common_wide.params = transform(kind, common.params)
                        for name, value in common_wide.params.items():
                            raw[f"continue{index}__common_wide_parameter__" + name] = value.copy()
                        for label, group, expected in (("p", common.params, reference.params),
                                                        ("m", common.m, reference.m),
                                                        ("v", common.v, reference.v)):
                            for name in group:
                                case["checks"][f"common{index}:{label}:{name}"] = closeness(group[name], expected[name])
                        case["checks"][f"common{index}:step"] = dict(passed=common.steps == reference.steps)
                        _, ref_logits = trajectory(reference, observations, actions)
                        _, common_logits = trajectory(common_wide, observations, actions)
                        _, raw_logits = trajectory(standard_raw, observations, actions)
                        _, t_logits = trajectory(standard_t, observations, actions)
                        raw.update({f"continue{index}__reference_logits": ref_logits,
                                    f"continue{index}__common_logits": common_logits,
                                    f"continue{index}__raw_moments_logits": raw_logits,
                                    f"continue{index}__T_moments_logits": t_logits})
                        case["checks"][f"common{index}:fresh_replay_logits"] = closeness(common_logits, ref_logits)
                        row = dict(
                            step=index + 1, common_parameter_error=group_error(common.params, reference.params),
                            raw_moments_logit_difference=float(np.max(np.abs(raw_logits - ref_logits))),
                            T_moments_logit_difference=float(np.max(np.abs(t_logits - ref_logits))),
                            raw_moments_parameter_difference=group_error(standard_raw.params, transform(kind, reference.params)),
                            T_moments_parameter_difference=group_error(standard_t.params, transform(kind, reference.params)),
                            raw_moments_image_residual=group_error(standard_raw.params, transform(kind, transform(kind, standard_raw.params, "collapse"))),
                            T_moments_image_residual=group_error(standard_t.params, transform(kind, transform(kind, standard_t.params, "collapse"))))
                        case["continuation"].append(row)
                    case["negative_controls"]["wide_raw_copied_moments"] = max(row["raw_moments_logit_difference"] for row in case["continuation"])
                    case["negative_controls"]["wide_same_T_moments"] = max(row["T_moments_logit_difference"] for row in case["continuation"])
                    case["checks"]["original_warm_parent_unchanged"] = dict(passed=model_digest(parent) == parent_digest)
                    archive("parent_final", parent)
                    case["checks"]["step_budget"] = dict(passed=len(case["steps"]) == 10 and all(s["physical_step_delta"] == 1 for s in case["steps"]))
                    case["status"] = "passed" if all(value["passed"] for value in case["checks"].values()) else "failed"
                except BaseException as error:
                    case.update(status="failed", error=f"{type(error).__name__}: {error}",
                                traceback=traceback.format_exc())
                finally:
                    np.savez_compressed(output / f"case-{kind}-{seed}.npz", **raw)
                    case.update(wall_seconds=time.perf_counter() - case_started_wall,
                                process_cpu_seconds=time.process_time() - case_started_cpu)
                    write_json(output / f"case-{kind}-{seed}.json", case)
                    write_json(output / "RESULT.json", result)
        negatives = {}
        for kind in protocol["kernels"]:
            rows = [case for case in result["cases"] if case["kind"] == kind]
            negatives[kind] = {
                name: any(case.get("negative_controls", {}).get(name, 0) > protocol["negative_control_minimum_absolute_difference"] for case in rows)
                for name in protocol["negative_controls"]}
        result.update(negative_control_gates=negatives, physical_optimizer_steps=sum(physical_deltas),
                      physical_optimizer_step_deltas=physical_deltas,
                      optimizer_budget_gate=len(physical_deltas) == protocol["expected_physical_optimizer_steps"]
                      and all(delta == 1 for delta in physical_deltas))
        passed = (all(case["status"] == "passed" for case in result["cases"])
                  and all(all(values.values()) for values in negatives.values())
                  and result["optimizer_budget_gate"]
                  and len(result["cases"]) == protocol["expected_cases"])
        result["status"] = "passed" if passed else "failed"
        exit_code = 0 if passed else 1
    except BaseException as error:
        result.update(status="failed", error=f"{type(error).__name__}: {error}",
                      traceback=traceback.format_exc())
    finally:
        result.update(exit_code=exit_code, wall_seconds=time.perf_counter() - started_wall,
                      process_cpu_seconds=time.process_time() - started_cpu,
                      measurement_scope="Worker: source-byte checks, imports, input generation, all model calls and case array writes; excludes launcher and outer archive creation.",
                      finished_at=datetime.now(timezone.utc).isoformat())
        write_json(output / "RESULT.json", result)
        write_json(output / "calls.json", dict(
            instrumentation="Direct invoked source entrypoints only; nested calls are not separately counted.",
            methods=calls, physical_optimizer_step_deltas=physical_deltas))
        write_json(output / "training_ledger.json", ledger)
        members = []
        for path in sorted(output.iterdir()):
            if path.is_file():
                raw = path.read_bytes()
                members.append(dict(path=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        write_json(output / "artifact_manifest.json", dict(files=members, excludes=["artifact_manifest.json"]))
        print(json.dumps(result, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
