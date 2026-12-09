"""Run the frozen five-update head-clone experiment on exact original sources."""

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
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    result = dict(schema="hepta.head-symmetry-release-result.v1", status="running",
                  started_at=datetime.now(timezone.utc).isoformat(), independent_scientific_tasks=0,
                  product_source_changes=0, owner_adoptions=0, wrapper_state_rebindings=0,
                  software_cell_splits=0, ci_approval_authority=False, merge_authority=False,
                  adoption_authority=False, efficacy_or_RSI_claim=False, checks={}, arms=[])
    ledger, calls, deltas, raw = [], {}, [], {}
    np, exit_code = None, 2
    write_json(output / "RESULT.json", result)
    try:
        protocol = json.loads((root / "protocol.json").read_text())
        manifest = json.loads((root / "source_manifest.json").read_text())
        result.update(source_ref=protocol["source_ref"],
                      protocol_sha256=hashlib.sha256((root / "protocol.json").read_bytes()).hexdigest(),
                      source_manifest_sha256=hashlib.sha256((root / "source_manifest.json").read_bytes()).hexdigest())
        for item in manifest["files"]:
            data = (root / "vendor" / item["path"]).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if (len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]
                    or blob != item["git_blob"]):
                raise ValueError("source bytes changed: " + item["path"])
        import numpy as np
        result.update(python=sys.version, python_executable=sys.executable, numpy=np.__version__,
                      numpy_file=np.__file__, platform=platform.platform(), repository_numpy_pin="2.3.5",
                      repository_numpy_pin_satisfied=np.__version__ == "2.3.5",
                      environment_scope="Numerical research observation; no repository CI qualification.")
        sys.path.insert(0, str(root / "vendor/scripts"))
        from hepta_pred1.models import Model

        dims = protocol["dimensions"]
        h, width, d, a, k = (dims["narrow_hidden"], dims["wide_hidden"], dims["input"],
                             dims["action"], dims["output"])
        c = np.eye(h)[:, protocol["duplication_indices"]]
        average = c.T / c.sum(axis=1)[None, :]
        ca, aa = np.zeros((h + a, width + a)), np.zeros((width + a, h + a))
        ca[:h, :width], aa[:width, :h] = c, average
        ca[h:, width:], aa[width:, h:] = np.eye(a), np.eye(a)
        gamma = protocol["perturbation"]["gamma"]
        e = {"zero": np.zeros((width, k))}
        for name in ("effective", "public"):
            rows = np.tile(gamma * np.asarray(protocol["perturbation"][name + "_row_direction"]), (h, 1))
            e[name] = np.concatenate((rows, -rows), axis=0)
        episode = np.asarray(protocol["episode"], dtype=np.float64)
        x = np.repeat(episode[None], 2, axis=0)
        action = np.repeat(np.asarray(protocol["candidate_action"], dtype=np.float64)[None], 2, axis=0)
        masks = {name: np.eye(k, dtype=bool)[protocol[name + "_labels"]] for name in ("active", "balanced")}
        inputs = dict(C=c, A=average, Ca=ca, Aa=aa, episode=episode, batch_x=x, batch_action=action,
                      active_allowed=masks["active"], balanced_allowed=masks["balanced"],
                      effective_E=e["effective"], public_E=e["public"])
        np.savez_compressed(output / "inputs.npz", **inputs)
        write_json(output / "FROZEN.json", dict(protocol_sha256=result["protocol_sha256"],
                   source_manifest_sha256=result["source_manifest_sha256"],
                   inputs_sha256=hashlib.sha256((output / "inputs.npz").read_bytes()).hexdigest(),
                   generated_before_model_construction=True))

        def invoke(function, *args, **kwargs):
            count = calls.setdefault(function.__qualname__, dict(attempted=0, returned=0, unwound=0))
            count["attempted"] += 1
            try:
                value = function(*args, **kwargs)
            except BaseException:
                count["unwound"] += 1
                raise
            count["returned"] += 1
            return value

        def check(name, passed, **details):
            result["checks"][name] = dict(passed=bool(passed), **details)

        def near(name, actual, expected):
            actual, expected = np.asarray(actual), np.asarray(expected)
            if actual.shape != expected.shape:
                check(name, False, shapes=[list(actual.shape), list(expected.shape)])
                return
            difference = np.abs(actual - expected)
            tolerance = protocol["absolute_tolerance"] + protocol["relative_tolerance"] * np.maximum(np.abs(actual), np.abs(expected))
            check(name, np.isfinite(actual).all() and np.isfinite(expected).all() and np.all(difference <= tolerance),
                  maximum_absolute_error=float(difference.max()),
                  numeric_exact_equal=bool(np.array_equal(actual, expected)),
                  bitwise_equal=bool(actual.dtype == expected.dtype and actual.tobytes() == expected.tobytes()))

        def transform(values, collapse=False):
            converted = {}
            for name, value in values.items():
                if name == "by":
                    converted[name] = value.copy()
                elif value.ndim == 1:
                    converted[name] = value @ (average if collapse else c)
                elif name == "Wh":
                    converted[name] = (ca if collapse else aa) @ value @ (average if collapse else c)
                elif name == "Wy":
                    converted[name] = (c if collapse else average) @ value
                elif name.startswith("U"):
                    converted[name] = (c if collapse else average) @ value @ (average if collapse else c)
                else:
                    converted[name] = value @ (average if collapse else c)
            return converted

        def residual(values):
            restored = transform(transform(values, collapse=True))
            return max(float(np.abs(value - restored[name]).max()) for name, value in values.items())

        def archive(prefix, model):
            raw[prefix + "__steps"] = np.asarray(model.steps, dtype=np.int64)
            for label, values in (("p", model.params), ("m", model.m), ("v", model.v)):
                for name, value in values.items():
                    raw[prefix + "__" + label + "__" + name] = value.copy()

        def probes(model, prefix):
            states, features, activations, logits = [], [], [], []
            for count in protocol["probe_histories"]:
                state = model.initial_state()
                for observation in episode[:count]:
                    state = invoke(model.observe, observation[None], state)
                states.append(state["fast"].copy())
                fs, vs, ys = [], [], []
                for candidate in protocol["probe_actions"]:
                    y, (f, v) = invoke(model._head, state, np.asarray(candidate)[None])
                    fs.append(f.copy()); vs.append(v.copy()); ys.append(y.copy())
                features.append(fs); activations.append(vs); logits.append(ys)
            for label, values in (("state", states), ("features", features), ("activation", activations), ("logits", logits)):
                raw[prefix + "__probe_" + label] = np.asarray(values)

        parent = invoke(Model, protocol["kernel"], d, a, k, h, protocol["seed"])
        archive("constructor_parent", parent)
        parent.params["Wy"][:, :2] = protocol["fixture_readout"]["narrow_Wy_columns_0_and_1"]
        parent.params["Wy"][:, 2] = protocol["fixture_readout"]["narrow_Wy_column_2"]
        parent.params["by"][:] = protocol["fixture_readout"]["narrow_by"]
        archive("parent", parent)
        probes(parent, "parent")
        wide = invoke(Model, protocol["kernel"], d, a, k, width, protocol["seed"])
        wide.params, wide.m, wide.v = transform(parent.params), transform(parent.m), transform(parent.v)
        wide.steps = parent.steps
        archive("wide_base", wide)
        check("parameter_counts", parent.parameter_count == 139 and wide.parameter_count == 403)
        pi = np.eye(k) - np.ones((k, k)) / k
        for label in ("effective", "public"):
            near(label + ":JE", c @ e[label], np.zeros((h, k)))
        near("effective:softmax_public_projection", e["effective"] @ np.ones(k), np.zeros(width))
        near("public:softmax_effective_projection", e["public"] @ pi, np.zeros((width, k)))
        models = {}
        for arm in protocol["arms"]:
            name, perturbation = arm["name"], e[arm["perturbation"]]
            model = copy.deepcopy(wide)
            model.params["Wy"] += perturbation
            models[name] = model
            allowed = masks[arm["labels"].removesuffix("_labels")]
            row = dict(name=name, status="running", perturbation=arm["perturbation"])
            result["arms"].append(row)
            archive(name + "__before", model)
            probes(model, name + "__before")
            near(name + ":initial_logits", raw[name + "__before__probe_logits"], raw["parent__probe_logits"])
            base_removed = {key: value.copy() for key, value in model.params.items()}
            base_removed["Wy"] -= perturbation
            row.update(initial_image_T_residual=residual(model.params),
                       initial_after_E_removal_residual=residual(base_removed))
            near(name + ":initial_after_E_removal_residual", row["initial_after_E_removal_residual"], 0.0)
            loss, gradients = invoke(model.loss_and_grads, x, action, allowed)
            _, (features, activation) = model._cache
            logits, cached = invoke(model._head, {"fast": features[:, :width].copy()}, action)
            delta_loss, delta = invoke(Model._coarsened_loss_and_gradient, logits, allowed)
            raw.update({name + "__batch_features": features.copy(), name + "__batch_activation": activation.copy(),
                        name + "__batch_logits": logits.copy(), name + "__batch_delta": delta.copy()})
            near(name + ":cached_head_features", cached[0], features)
            near(name + ":cached_head_activation", cached[1], activation)
            near(name + ":cached_head_loss", delta_loss, loss)
            minimum_derivative = float(np.min(1 - activation**2))
            eligible = (minimum_derivative >= protocol["eligibility"]["minimum_actual_one_minus_head_activation_squared"]
                        and np.isfinite(logits).all() and all(np.isfinite(g).all() for g in gradients.values())
                        and all(np.isfinite(value).all() for value in inputs.values())
                        and all(np.isfinite(value).all() for group in (model.params, model.m, model.v) for value in group.values())
                        and gradients["by"][2] > 0)
            check(name + ":eligibility", eligible, minimum_one_minus_activation_squared=minimum_derivative,
                  third_class_bias_gradient=float(gradients["by"][2]))
            if not eligible:
                raise ValueError("frozen fixture eligibility failed; no replacement is selected")
            for key, value in gradients.items():
                raw[name + "__gradient__" + key] = value.copy()
            dq = (1 - activation[:, :h]**2) * (delta @ (perturbation[:h] - perturbation[h:]).T)
            raw[name + "__analytic_clone_delta"] = dq
            near(name + ":analytic_bh_contrast", gradients["bh"][:h] - gradients["bh"][h:], dq.sum(axis=0))
            near(name + ":analytic_Wh_contrast", gradients["Wh"][:, :h] - gradients["Wh"][:, h:], features.T @ dq)
            if name == "active_public":
                near("public:individual_contrasts_zero", dq, np.zeros_like(dq))
            if name == "active_effective":
                p2 = float(delta[:, 2].sum())
                derivative = 1 - activation[0, :h]**2
                kappa = protocol["fixture_readout"]["narrow_Wy_column_2"]
                near("active:analytic_first_bh", gradients["bh"][:h], derivative * (kappa * p2 / 2 - gamma))
                near("active:analytic_second_bh", gradients["bh"][h:], derivative * (kappa * p2 / 2 + gamma))
                check("active:opposite_bh_gradient_signs", np.all(gradients["bh"][:h] < 0) and np.all(gradients["bh"][h:] > 0))
            if name == "balanced_effective":
                singles = []
                for index in range(2):
                    single_loss, single = invoke(model.loss_and_grads, x[index:index + 1], action[index:index + 1], allowed[index:index + 1])
                    raw[f"{name}__single{index}__loss"] = np.asarray(single_loss)
                    for key, value in single.items():
                        raw[f"{name}__single{index}__gradient__{key}"] = value.copy()
                    singles.append(single)
                for key in gradients:
                    near("balanced:single_mean:" + key, (singles[0][key] + singles[1][key]) / 2, gradients[key])
                contrasts = [single["bh"][:h] - single["bh"][h:] for single in singles]
                near("balanced:opposite_single_contrasts", contrasts[0], -contrasts[1])
                check("balanced:single_contrasts_nonzero", all(np.all(np.abs(value) > protocol["positive_differentiation_minimum"]) for value in contrasts))
                near("balanced:batch_bh_cancels", gradients["bh"][:h] - gradients["bh"][h:], np.zeros(h))
                near("balanced:batch_Wh_cancels", gradients["Wh"][:, :h] - gradients["Wh"][:, h:], np.zeros((width + a, h)))
            before = model.steps
            norm = float(np.sqrt(sum(np.sum(value**2) for value in gradients.values())))
            clip = min(1.0, protocol["optimizer"]["gradient_norm_cap"] / max(norm, 1e-12))
            entry = dict(arm=name, status="attempted", before_steps=before, loss_before=float(loss),
                         saved_raw_gradient_norm=norm, clip_scale=clip)
            ledger.append(entry)
            try:
                returned = invoke(Model.fit_step, model, x, action, allowed,
                                  lr=protocol["optimizer"]["learning_rate"], clip=protocol["optimizer"]["gradient_norm_cap"])
                entry.update(status="returned", returned_loss=float(returned), saved_loss_matches_fit=bool(returned == loss))
            except BaseException as error:
                entry.update(status="unwound", error=f"{type(error).__name__}: {error}")
                raise
            finally:
                difference = model.steps - before
                deltas.append(difference)
                entry.update(after_steps=model.steps, physical_step_delta=difference)
                archive(name + "__after", model)
                write_json(output / "training_ledger.json", ledger)
            check(name + ":one_physical_adam_step", before == 0 and model.steps == 1 and difference == 1)
            check(name + ":saved_loss_matches_fit", entry["saved_loss_matches_fit"])
            probes(model, name + "__after")
            removed = {key: value.copy() for key, value in model.params.items()}
            removed["Wy"] -= perturbation
            row.update(after_image_T_residual=residual(model.params), after_E_removal_residual=residual(removed),
                       bh_clone_difference=float(np.max(np.abs(model.params["bh"][:h] - model.params["bh"][h:]))),
                       Wh_clone_difference=float(np.max(np.abs(model.params["Wh"][:, :h] - model.params["Wh"][:, h:]))))
            probe_activation = raw[name + "__after__probe_activation"]
            row["empty_history_zero_action_head_clone_difference"] = float(np.max(np.abs(probe_activation[0, 0, 0, :h] - probe_activation[0, 0, 0, h:])))
            state = raw[name + "__after__probe_state"]
            near(name + ":recurrent_hidden_clones", state[:, :, :h], state[:, :, h:])
            if name == "active_effective":
                for field in ("after_E_removal_residual", "bh_clone_difference", "empty_history_zero_action_head_clone_difference"):
                    check("active:positive:" + field, row[field] > protocol["positive_differentiation_minimum"], observed=row[field])
            else:
                near(name + ":bh_clones", model.params["bh"][:h], model.params["bh"][h:])
                near(name + ":Wh_clones", model.params["Wh"][:, :h], model.params["Wh"][:, h:])
                near(name + ":activation_clones", probe_activation[..., :h], probe_activation[..., h:])
                near(name + ":after_E_removal_residual", row["after_E_removal_residual"], 0.0)
            row["status"] = "completed"
            np.savez_compressed(output / "arrays.npz", **raw)
            write_json(output / "RESULT.json", result)
        for name, baseline in (("active_public", "active_zero"), ("balanced_effective", "balanced_zero")):
            perturbation = e["public" if name == "active_public" else "effective"]
            for label in ("p", "m", "v"):
                for key, reference in getattr(models[baseline], "params" if label == "p" else label).items():
                    actual = getattr(models[name], "params" if label == "p" else label)[key]
                    if label == "p" and key == "Wy":
                        actual = actual - perturbation
                    near(name + ":zero_control:" + label + ":" + key, actual, reference)

        def norm1(value):
            return float(np.max(np.sum(np.abs(value), axis=0)))

        def infnorm(value):
            return float(np.max(np.abs(value)))

        def state_bounds(left, right):
            difference = {key: left[key] - right[key] for key in left}
            bounds = [0.0]
            for observation in episode:
                xmax, previous = infnorm(observation), bounds[-1]
                eps = {gate: xmax * norm1(difference["W" + gate]) + norm1(difference["U" + gate])
                       + infnorm(difference["b" + gate]) for gate in ("z", "r", "n")}
                dz = min(1.0, (eps["z"] + norm1(left["Uz"]) * previous) / 4)
                dr = min(1.0, (eps["r"] + norm1(left["Ur"]) * previous) / 4)
                dn = min(2.0, eps["n"] + norm1(left["Un"]) * (previous + dr))
                bounds.append(min(2.0, max(previous, dn) + 2 * dz))
            return bounds

        result["drift"] = []
        left = models["active_effective"].params
        for baseline, right, probe_prefix, uniform in (
                ("zero_E_learned", models["active_zero"].params, "active_zero__after", 2.102),
                ("frozen_parent", wide.params, "parent", 2.027)):
            bounds = state_bounds(left, right)
            dw, db = left["Wh"] - right["Wh"], left["bh"] - right["bh"]
            ry = left["Wy"] - right["Wy"] - e["effective"]
            for index, count in enumerate(protocol["probe_histories"]):
                for j, candidate in enumerate(protocol["probe_actions"]):
                    fbound = max(1.0, infnorm(candidate))
                    nu = min(2.0, bounds[count] * norm1(right["Wh"][:width]) + fbound * norm1(dw) + infnorm(db))
                    bound = nu * norm1(right["Wy"] + e["effective"]) + norm1(ry) + infnorm(left["by"] - right["by"])
                    observed = infnorm(raw["active_effective__after__probe_logits"][index, j] - raw[probe_prefix + "__probe_logits"][index, j])
                    row = dict(baseline=baseline, history=count, action_index=j, state_bound=bounds[count],
                               activation_bound=nu, parameter_logit_bound=bound, uniform_logit_bound=uniform,
                               observed_logit_difference=observed)
                    result["drift"].append(row)
                    check(f"drift:{baseline}:{count}:{j}", np.isfinite(bound) and observed <= bound + protocol["drift_bound_numeric_margin"]
                          and observed <= uniform + protocol["drift_bound_numeric_margin"], **row)
        archive("parent_final", parent)
        for label in ("p", "m", "v"):
            for key in parent.params:
                near("parent_unchanged:" + label + ":" + key, raw["parent_final__" + label + "__" + key], raw["parent__" + label + "__" + key])
        check("parent_step_unchanged", parent.steps == 0)
        expected = {"Model": 2, "Model.fit_step": 5, "Model.loss_and_grads": 7,
                    "Model._head": 71, "Model.observe": 99, "Model._coarsened_loss_and_gradient": 5}
        check("direct_call_budget", set(calls) == set(expected) and all(calls[key] == dict(attempted=value, returned=value, unwound=0) for key, value in expected.items()))
        check("optimizer_budget", deltas == [1] * protocol["expected_actual_adam_updates"])
        result.update(physical_optimizer_steps=sum(deltas), physical_optimizer_step_deltas=deltas,
                      total_source_BPTT_calls=12, direct_source_BPTT_calls=7, nested_source_BPTT_calls=5,
                      total_head_calls=83, total_coarsened_loss_calls=17, total_recurrence_step_calls=171,
                      BPTT_accounting="Five archived batch BPTT + five nested fit_step recomputations + two archived single-example BPTT; all wide.")
        passed = all(item["passed"] for item in result["checks"].values()) and len(result["arms"]) == 5
        result["status"], exit_code = ("passed", 0) if passed else ("failed", 1)
    except BaseException as error:
        result.update(status="failed", error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
    finally:
        if np is not None and raw:
            np.savez_compressed(output / "arrays.npz", **raw)
        result.update(exit_code=exit_code, physical_optimizer_steps=sum(deltas), physical_optimizer_step_deltas=deltas,
                      wall_seconds=time.perf_counter() - started_wall, process_cpu_seconds=time.process_time() - started_cpu,
                      measurement_scope="Worker source verification, imports, inputs, all model calls and array writes; excludes launcher and outer tar.",
                      finished_at=datetime.now(timezone.utc).isoformat())
        write_json(output / "RESULT.json", result)
        write_json(output / "training_ledger.json", ledger)
        write_json(output / "calls.json", dict(instrumentation="Direct invoked source entrypoints; fit_step also makes one nested BPTT per attempted fit.",
                   methods=calls, physical_optimizer_step_deltas=deltas))
        members = []
        for path in sorted(output.iterdir()):
            if path.is_file():
                data = path.read_bytes()
                members.append(dict(path=path.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
        write_json(output / "artifact_manifest.json", dict(files=members, excludes=["artifact_manifest.json"]))
        print(json.dumps(result, sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
