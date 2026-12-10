"""Verify archived arithmetic and provenance without importing/running Hepta models."""

import argparse
import base64
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import numpy as np


SOURCE_REF = "60f4d38498221be8083edd5e7ab19b8c7fcc8de8"
PROTOCOL_SHA256 = "37749921b59faabeb2e461954fb8815058053b1de48e7068245dc0603408deae"
DERIVATION_SHA256 = "0894d8bd625ba2a5e80daa5968b62b6f5df529774f264de2ae3521574ec9bf7c"


def verify(root):
    checks, failures, maxima = [], [], {}
    protocol = json.loads((root / "protocol.json").read_text())
    manifest = json.loads((root / "source_manifest.json").read_text())
    result = json.loads((root / "output/RESULT.json").read_text())
    launch = json.loads((root / "LAUNCH.json").read_text())
    ledger = json.loads((root / "output/training_ledger.json").read_text())
    calls = json.loads((root / "output/calls.json").read_text())
    atol, rtol = protocol["absolute_tolerance"], protocol["relative_tolerance"]

    def check(name, passed, **details):
        row = dict(name=name, passed=bool(passed), **details)
        checks.append(row)
        if not row["passed"]:
            failures.append(row)

    def near(name, actual, expected):
        actual, expected = np.asarray(actual), np.asarray(expected)
        if actual.shape != expected.shape:
            check(name, False, shapes=[list(actual.shape), list(expected.shape)])
            return
        error = np.abs(actual - expected)
        threshold = atol + rtol * np.maximum(np.abs(actual), np.abs(expected))
        maximum = float(error.max())
        category = name.split(":", 1)[0]
        maxima[category] = max(maxima.get(category, 0.0), maximum)
        check(name, np.isfinite(actual).all() and np.isfinite(expected).all() and np.all(error <= threshold),
              maximum_absolute_error=maximum, numeric_exact_equal=bool(np.array_equal(actual, expected)),
              bitwise_equal=bool(actual.dtype == expected.dtype and actual.tobytes() == expected.tobytes()))

    def hashed(path, digest):
        data = path.read_bytes()
        check("sha256:" + str(path.relative_to(root)), hashlib.sha256(data).hexdigest() == digest)
        return data

    def oid(kind, data):
        return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()

    hashed(root / "protocol.json", PROTOCOL_SHA256)
    hashed(root / "DERIVATION.zh-CN.md", DERIVATION_SHA256)
    check("source_ref", protocol["source_ref"] == manifest["source_ref"] == result["source_ref"] == SOURCE_REF)
    proof = {}
    for identity, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        check("git_object:" + identity, item["type"] in ("commit", "tree") and oid(item["type"], data) == identity)
        proof[identity] = item["type"], data
    commit_kind, commit = proof[SOURCE_REF]
    tree_id = commit.split(b"\n", 1)[0][5:].decode()
    check("root_tree", commit_kind == "commit" and commit.startswith(b"tree ") and tree_id == manifest["repository_tree"])
    expected_paths = {"scripts/hepta_pred1/__init__.py", "scripts/hepta_pred1/models.py", "scripts/hepta_ci_exec.py",
                      "scripts/pyproject.toml", "scripts/hepta_cells/requirements.txt"}
    check("source_projection_paths", {item["path"] for item in manifest["files"]} == expected_paths and len(manifest["files"]) == 5)
    for item in manifest["files"]:
        data = hashed(root / "vendor" / item["path"], item["sha256"])
        check("source_blob:" + item["path"], len(data) == item["bytes"] and oid("blob", data) == item["git_blob"])
        identity = tree_id
        for index, name in enumerate(item["path"].split("/")):
            kind, tree = proof[identity]
            entries, cursor = {}, 0
            while cursor < len(tree):
                space, zero = tree.index(b" ", cursor), tree.index(b"\0", cursor)
                entries[tree[space + 1:zero].decode()] = tree[cursor:space].decode(), tree[zero + 1:zero + 21].hex()
                cursor = zero + 21
            mode, identity = entries[name]
            check("source_tree:" + item["path"] + ":" + str(index), kind == "tree")
        check("source_membership:" + item["path"], (mode, identity) == (item["mode"], item["git_blob"]))
    for filename in ("ARCHIVE_MEMBERS.json", "output/artifact_manifest.json"):
        path = root / filename
        for item in json.loads(path.read_text())["files"]:
            if Path(item["path"]).is_absolute() or ".." in Path(item["path"]).parts:
                raise ValueError("invalid artifact member path")
            data = hashed(path.parent / item["path"], item["sha256"])
            check("member_size:" + filename + ":" + item["path"], len(data) == item["bytes"])
    frozen = json.loads((root / "output/FROZEN.json").read_text())
    for name, path in (("protocol", root / "protocol.json"), ("source_manifest", root / "source_manifest.json"),
                       ("inputs", root / "output/inputs.npz")):
        hashed(path, frozen[name + "_sha256"])
    for field, path in (("launcher_sha256", "launcher_source.py"), ("runner_sha256", "run_job.py"),
                        ("protocol_sha256", "protocol.json"), ("source_manifest_sha256", "source_manifest.json")):
        hashed(root / path, launch[field])
    check("worker_launch_status", result["status"] == launch["status"] == launch["worker_status"] == "passed"
          and result["exit_code"] == launch["exit_code"] == 0)
    check("worker_checks", bool(result["checks"]) and all(item["passed"] for item in result["checks"].values()))
    check("authority_scope", all(result[key] is False for key in ("ci_approval_authority", "merge_authority", "adoption_authority", "efficacy_or_RSI_claim"))
          and all(result[key] == 0 for key in ("independent_scientific_tasks", "product_source_changes", "owner_adoptions", "wrapper_state_rebindings", "software_cell_splits")))
    with np.load(root / "output/inputs.npz", allow_pickle=False) as saved:
        inputs = {name: saved[name] for name in saved.files}
    with np.load(root / "output/arrays.npz", allow_pickle=False) as saved:
        arrays = {name: saved[name] for name in saved.files}
    check("all_archived_arrays_finite", all(np.isfinite(value).all() for value in arrays.values()))
    check("all_input_arrays_finite", all(np.isfinite(value).all() for value in inputs.values()))
    h, width, d, a, k = 4, 8, 3, 2, 3
    duplicate = np.asarray(protocol["duplication_indices"], dtype=int)
    counts = np.bincount(duplicate, minlength=h)
    near("input:episode", inputs["episode"], np.asarray(protocol["episode"]))
    near("input:batch_x", inputs["batch_x"], np.repeat(np.asarray(protocol["episode"])[None], 2, axis=0))
    near("input:batch_action", inputs["batch_action"], np.repeat(np.asarray(protocol["candidate_action"])[None], 2, axis=0))
    for labels in ("active", "balanced"):
        check("input:labels:" + labels, np.array_equal(inputs[labels + "_allowed"], np.eye(k, dtype=bool)[protocol[labels + "_labels"]]))
    c = np.eye(h)[:, duplicate]
    near("input:C", inputs["C"], c)
    near("input:A", inputs["A"], c.T / counts[None, :])
    ca, aa = np.zeros((h + a, width + a)), np.zeros((width + a, h + a))
    ca[:h, :width], aa[:width, :h] = c, c.T / counts[None, :]
    ca[h:, width:], aa[width:, h:] = np.eye(a), np.eye(a)
    near("input:Ca", inputs["Ca"], ca)
    near("input:Aa", inputs["Aa"], aa)
    perturbations = {"zero": np.zeros((width, k))}
    for label in ("effective", "public"):
        row = protocol["perturbation"]["gamma"] * np.asarray(protocol["perturbation"][label + "_row_direction"])
        perturbations[label] = np.asarray([row] * h + [-row] * h)
        near("input:E:" + label, inputs[label + "_E"], perturbations[label])
        near("JE:" + label, perturbations[label][:h] + perturbations[label][h:], np.zeros((h, k)))
    near("effective:public_direction", perturbations["effective"].sum(axis=1), np.zeros(width))
    near("public:effective_direction", perturbations["public"] - perturbations["public"].mean(axis=1)[:, None], np.zeros((width, k)))

    def group(prefix):
        return {name[len(prefix) + 2:]: value for name, value in arrays.items() if name.startswith(prefix + "__")}

    def spec(name, shape):
        if name == "by":
            return [np.arange(k)], [np.ones(k)]
        if len(shape) == 1:
            return [duplicate], [np.ones(width)]
        rows, weights = np.arange(shape[0]), np.ones(shape[0])
        if name in ("Wh", "Wy") or name.startswith("U"):
            rows, weights = duplicate, 1 / counts[duplicate]
        if name == "Wh":
            rows, weights = np.concatenate((rows, h + np.arange(a))), np.concatenate((weights, np.ones(a)))
        cols = np.arange(k) if name == "Wy" else duplicate
        return [rows, cols], [weights, np.ones(len(cols))]

    def mapped(name, narrow):
        index, scales = spec(name, narrow.shape)
        if narrow.ndim == 1:
            return narrow[index[0]] * scales[0]
        return narrow[np.ix_(*index)] * scales[0][:, None] * scales[1][None, :]

    def collapsed(name, value, shape):
        index, scales = spec(name, shape)
        numerator, denominator = np.zeros(shape), np.zeros(shape)
        for position in np.ndindex(value.shape):
            target = tuple(index[axis][coordinate] for axis, coordinate in enumerate(position))
            factor = math.prod(scales[axis][coordinate] for axis, coordinate in enumerate(position))
            numerator[target] += factor * value[position]
            denominator[target] += factor * factor
        return numerator / denominator

    parent = group("parent__p")
    base = group("wide_base__p")
    def expected_shapes(hidden):
        shapes = {"Wh": (hidden + a, hidden), "bh": (hidden,), "Wy": (hidden, k), "by": (k,)}
        for gate in ("z", "r", "n"):
            shapes.update({"W" + gate: (d, hidden), "U" + gate: (hidden, hidden), "b" + gate: (hidden,)})
        return shapes

    for label, values, hidden in (("parent", parent, h), ("wide", base, width)):
        shapes = expected_shapes(hidden)
        check("actual_parameter_shapes:" + label, set(values) == set(shapes)
              and all(value.shape == shapes[name] and value.dtype == np.dtype("float64") for name, value in values.items()))

    def image_residual(values):
        return max(float(np.abs(value - mapped(name, collapsed(name, value, parent[name].shape))).max())
                   for name, value in values.items())

    check("parameter_counts", sum(x.size for x in parent.values()) == 139 and sum(x.size for x in base.values()) == 403)
    for label in ("p", "m", "v"):
        for name, value in group("parent__" + label).items():
            near("initial_map:" + label + ":" + name, arrays["wide_base__" + label + "__" + name], mapped(name, value))
            near("parent_unchanged:" + label + ":" + name, arrays["parent_final__" + label + "__" + name], value)
            original = arrays["constructor_parent__" + label + "__" + name]
            if label == "p" and name == "Wy":
                expected = np.zeros_like(value)
                expected[:, 2] = protocol["fixture_readout"]["narrow_Wy_column_2"]
                near("fixture:Wy", value, expected)
            elif label == "p" and name == "by":
                near("fixture:by", value, np.asarray(protocol["fixture_readout"]["narrow_by"]))
            else:
                near("fixture:unchanged:" + label + ":" + name, value, original)
            if label in ("m", "v"):
                near("cold_moments:" + label + ":" + name, value, np.zeros_like(value))
    check("parent_steps_zero", all(int(arrays[name + "__steps"]) == 0 for name in ("constructor_parent", "parent", "parent_final", "wide_base")))

    def verify_probe_head(prefix, parameters):
        states = arrays[prefix + "__probe_state"]
        for index, count in enumerate(protocol["probe_histories"]):
            for j, candidate in enumerate(protocol["probe_actions"]):
                features = np.concatenate((states[index], np.asarray(candidate)[None]), axis=1)
                activation = np.tanh(features @ parameters["Wh"] + parameters["bh"])
                tag = prefix + ":" + str(count) + ":" + str(j)
                near("probe_features_binding:" + tag, arrays[prefix + "__probe_features"][index, j], features)
                near("probe_activation_binding:" + tag, arrays[prefix + "__probe_activation"][index, j], activation)
                near("probe_logits_binding:" + tag, arrays[prefix + "__probe_logits"][index, j], activation @ parameters["Wy"] + parameters["by"])

    verify_probe_head("parent", parent)

    def decimal_adam(name, entry):
        p, m, v, g = (group(name + suffix) for suffix in ("__before__p", "__before__m", "__before__v", "__gradient"))
        with localcontext() as context:
            context.prec = 70
            dec = lambda value: Decimal.from_float(float(value))
            norm = sum(dec(x) * dec(x) for value in g.values() for x in value.flat).sqrt()
            check("adam:nonzero_norm:" + name, norm > 0)
            scale = min(Decimal(1), dec(protocol["optimizer"]["gradient_norm_cap"]) / max(norm, dec(1e-12)))
            near("adam:norm:" + name, entry["saved_raw_gradient_norm"], float(norm))
            near("adam:clip:" + name, entry["clip_scale"], float(scale))
            for key in p:
                updated = {label: [] for label in ("p", "m", "v")}
                for oldp, oldm, oldv, gradient in zip(p[key].flat, m[key].flat, v[key].flat, g[key].flat):
                    clipped = dec(gradient) * scale
                    first = dec(0.9) * dec(oldm) + dec(0.1) * clipped
                    second = dec(0.999) * dec(oldv) + dec(0.001) * clipped * clipped
                    mhat, vhat = first / (Decimal(1) - dec(0.9)), second / (Decimal(1) - dec(0.999))
                    updated["p"].append(float(dec(oldp) - dec(protocol["optimizer"]["learning_rate"]) * mhat / (vhat.sqrt() + dec(1e-8))))
                    updated["m"].append(float(first)); updated["v"].append(float(second))
                for label in updated:
                    near("decimal_adam:" + name + ":" + label + ":" + key, arrays[name + "__after__" + label + "__" + key],
                         np.asarray(updated[label]).reshape(p[key].shape))

    expected_arms = [arm["name"] for arm in protocol["arms"]]
    check("arm_order", [arm["name"] for arm in result["arms"]] == expected_arms)
    check("ledger_order", [entry["arm"] for entry in ledger] == expected_arms)
    check("physical_steps", result["physical_optimizer_steps"] == 5 and result["physical_optimizer_step_deltas"] == [1] * 5)
    metrics, verified_steps = [], 0
    for arm, entry, recorded in zip(protocol["arms"], ledger, result["arms"]):
        name, perturbation = arm["name"], perturbations[arm["perturbation"]]
        before, after, g = (group(name + suffix) for suffix in ("__before__p", "__after__p", "__gradient"))
        check("archived_update_shapes:" + name, all(set(group(name + suffix)) == set(base)
              and all(value.shape == base[key].shape and value.dtype == np.dtype("float64") for key, value in group(name + suffix).items())
              for suffix in ("__before__p", "__before__m", "__before__v", "__after__p", "__after__m", "__after__v", "__gradient")))
        check("integer_steps:" + name, all(arrays[name + suffix].shape == () and arrays[name + suffix].dtype == np.dtype("int64")
              for suffix in ("__before__steps", "__after__steps")))
        check("ledger:step:" + name, entry["status"] == "returned" and entry["physical_step_delta"] == 1
              and entry["before_steps"] == int(arrays[name + "__before__steps"]) == 0
              and entry["after_steps"] == int(arrays[name + "__after__steps"]) == 1)
        check("ledger:loss:" + name, entry["saved_loss_matches_fit"] is True and entry["loss_before"] == entry["returned_loss"])
        for key in base:
            expected = base[key] + perturbation if key == "Wy" else base[key]
            near("arm_initial:" + name + ":" + key, before[key], expected)
            for label in ("m", "v"):
                near("arm_cold:" + name + ":" + label + ":" + key, arrays[name + "__before__" + label + "__" + key], np.zeros_like(expected))
        near("initial_logits:" + name, arrays[name + "__before__probe_logits"], arrays["parent__probe_logits"])
        near("initial_activations:" + name, arrays[name + "__before__probe_activation"], arrays["parent__probe_activation"][..., duplicate])
        near("initial_states:" + name, arrays[name + "__before__probe_state"], arrays["parent__probe_state"][..., duplicate])
        verify_probe_head(name + "__before", before)
        verify_probe_head(name + "__after", after)
        features, activation, logits, delta = (arrays[name + "__batch_" + suffix] for suffix in ("features", "activation", "logits", "delta"))
        full_history_index = protocol["probe_histories"].index(len(protocol["episode"]))
        near("batch_features_state_binding:" + name, features[:, :width],
             np.repeat(arrays[name + "__before__probe_state"][full_history_index], 2, axis=0))
        near("batch_features_action_binding:" + name, features[:, width:], inputs["batch_action"])
        near("batch_activation_binding:" + name, activation, np.tanh(features @ before["Wh"] + before["bh"]))
        weights = np.exp(logits - logits.max(axis=1, keepdims=True))
        probability = weights / weights.sum(axis=1, keepdims=True)
        labels = protocol[arm["labels"]]
        expected_delta = (probability - np.eye(k)[labels]) / 2
        near("categorical_delta:" + name, delta, expected_delta)
        near("categorical_loss:" + name, entry["loss_before"], float(-np.log(probability[np.arange(2), labels]).mean()))
        near("cached_logits:" + name, logits, activation @ before["Wy"] + before["by"])
        derivative = 1 - activation**2
        check("eligibility:" + name, float(derivative.min()) >= protocol["eligibility"]["minimum_actual_one_minus_head_activation_squared"] and g["by"][2] > 0)
        dh = (expected_delta @ before["Wy"].T) * derivative
        near("head_gradient:" + name + ":bh", g["bh"], dh.sum(axis=0))
        near("head_gradient:" + name + ":Wh", g["Wh"], sum(np.outer(f, q) for f, q in zip(features, dh)))
        near("head_gradient:" + name + ":Wy", g["Wy"], sum(np.outer(vv, dd) for vv, dd in zip(activation, expected_delta)))
        near("head_gradient:" + name + ":by", g["by"], expected_delta.sum(axis=0))
        dq = derivative[:, :h] * (expected_delta @ (perturbation[:h] - perturbation[h:]).T)
        near("analytic_delta:" + name, arrays[name + "__analytic_clone_delta"], dq)
        near("analytic_bh_contrast:" + name, g["bh"][:h] - g["bh"][h:], dq.sum(axis=0))
        near("analytic_Wh_contrast:" + name, g["Wh"][:, :h] - g["Wh"][:, h:], sum(np.outer(f, q) for f, q in zip(features, dq)))
        if name == "active_effective":
            check("active_opposite_signs", np.all(g["bh"][:h] < 0) and np.all(g["bh"][h:] > 0))
            kappa, gamma = protocol["fixture_readout"]["narrow_Wy_column_2"], protocol["perturbation"]["gamma"]
            near("active_explicit_first", g["bh"][:h], derivative[0, :h] * (kappa * probability[0, 2] / 2 - gamma))
            near("active_explicit_second", g["bh"][h:], derivative[0, :h] * (kappa * probability[0, 2] / 2 + gamma))
        if name == "active_public":
            near("public_individual_zero", dq, np.zeros_like(dq))
        if name == "balanced_effective":
            singles = [group(name + f"__single{index}__gradient") for index in range(2)]
            near("balanced_single_loss_mean", (arrays[name + "__single0__loss"] + arrays[name + "__single1__loss"]) / 2, entry["loss_before"])
            for key in g:
                near("balanced_single_mean:" + key, (singles[0][key] + singles[1][key]) / 2, g[key])
            contrast = [single["bh"][:h] - single["bh"][h:] for single in singles]
            near("balanced_single_opposite", contrast[0], -contrast[1])
            check("balanced_single_nonzero", all(np.all(np.abs(value) > protocol["positive_differentiation_minimum"]) for value in contrast))
            near("balanced_batch_zero:bh", g["bh"][:h] - g["bh"][h:], np.zeros(h))
            near("balanced_batch_zero:Wh", g["Wh"][:, :h] - g["Wh"][:, h:], np.zeros((width + a, h)))
        decimal_adam(name, entry)
        verified_steps += 1
        removed_before, removed_after = dict(before), dict(after)
        removed_before["Wy"], removed_after["Wy"] = before["Wy"] - perturbation, after["Wy"] - perturbation
        observed = dict(initial_image_T_residual=image_residual(before), initial_after_E_removal_residual=image_residual(removed_before),
                        after_image_T_residual=image_residual(after), after_E_removal_residual=image_residual(removed_after),
                        bh_clone_difference=float(np.abs(after["bh"][:h] - after["bh"][h:]).max()),
                        Wh_clone_difference=float(np.abs(after["Wh"][:, :h] - after["Wh"][:, h:]).max()))
        head = arrays[name + "__after__probe_activation"]
        observed["empty_history_zero_action_head_clone_difference"] = float(np.abs(head[0, 0, 0, :h] - head[0, 0, 0, h:]).max())
        for key, value in observed.items():
            near("metric_record:" + name + ":" + key, recorded[key], value)
        near("initial_removed_residual:" + name, observed["initial_after_E_removal_residual"], 0.0)
        if name == "active_effective":
            for key in ("after_E_removal_residual", "bh_clone_difference", "empty_history_zero_action_head_clone_difference"):
                check("positive:" + key, observed[key] > protocol["positive_differentiation_minimum"], observed=observed[key])
        else:
            near("control_clones:" + name + ":bh", after["bh"][:h], after["bh"][h:])
            near("control_clones:" + name + ":Wh", after["Wh"][:, :h], after["Wh"][:, h:])
            near("control_clones:" + name + ":activation", head[..., :h], head[..., h:])
            near("control_removed_residual:" + name, observed["after_E_removal_residual"], 0.0)
        states = arrays[name + "__after__probe_state"]
        near("recurrent_clones:" + name, states[..., :h], states[..., h:])
        metrics.append(dict(name=name, **observed))
    for name, baseline, perturbation in (("active_public", "active_zero", perturbations["public"]),
                                          ("balanced_effective", "balanced_zero", perturbations["effective"])):
        for label in ("p", "m", "v"):
            for key, expected in group(baseline + "__after__" + label).items():
                actual = arrays[name + "__after__" + label + "__" + key]
                if label == "p" and key == "Wy":
                    actual = actual - perturbation
                near("zero_control:" + name + ":" + label + ":" + key, actual, expected)

    infnorm = lambda value: max(abs(float(x)) for x in np.asarray(value).flat)
    norm1 = lambda matrix: max(math.fsum(abs(float(x)) for x in column) for column in np.asarray(matrix).T)
    left = group("active_effective__after__p")
    drift_records = []
    for label, right, prefix, uniform in (("zero_E_learned", group("active_zero__after__p"), "active_zero__after", 2.102),
                                          ("frozen_parent", base, "parent", 2.027)):
        changes = {key: left[key] - right[key] for key in left}
        bounds = [0.0]
        for xrow in inputs["episode"]:
            eps = {gate: infnorm(xrow) * norm1(changes["W" + gate]) + norm1(changes["U" + gate]) + infnorm(changes["b" + gate]) for gate in ("z", "r", "n")}
            dz = min(1.0, (eps["z"] + norm1(left["Uz"]) * bounds[-1]) / 4)
            dr = min(1.0, (eps["r"] + norm1(left["Ur"]) * bounds[-1]) / 4)
            dn = min(2.0, eps["n"] + norm1(left["Un"]) * (bounds[-1] + dr))
            bounds.append(min(2.0, max(bounds[-1], dn) + 2 * dz))
        for index, count in enumerate(protocol["probe_histories"]):
            for j, action in enumerate(protocol["probe_actions"]):
                nu = min(2.0, bounds[count] * norm1(right["Wh"][:width]) + max(1, infnorm(action)) * norm1(changes["Wh"]) + infnorm(changes["bh"]))
                limit = nu * norm1(right["Wy"] + perturbations["effective"]) + norm1(changes["Wy"] - perturbations["effective"]) + infnorm(changes["by"])
                actual = infnorm(arrays["active_effective__after__probe_logits"][index, j] - arrays[prefix + "__probe_logits"][index, j])
                baseline_state = arrays[prefix + "__probe_state"][index]
                baseline_activation = arrays[prefix + "__probe_activation"][index, j]
                if prefix == "parent":
                    baseline_state, baseline_activation = baseline_state[..., duplicate], baseline_activation[..., duplicate]
                actual_state = infnorm(arrays["active_effective__after__probe_state"][index] - baseline_state)
                actual_activation = infnorm(arrays["active_effective__after__probe_activation"][index, j] - baseline_activation)
                record = next(row for row in result["drift"] if (row["baseline"], row["history"], row["action_index"]) == (label, count, j))
                for key, value in (("state_bound", bounds[count]), ("activation_bound", nu), ("parameter_logit_bound", limit), ("observed_logit_difference", actual), ("uniform_logit_bound", uniform)):
                    near("drift_record:" + label + ":" + str(count) + ":" + str(j) + ":" + key, record[key], value)
                check("drift_gate:" + label + ":" + str(count) + ":" + str(j), actual <= min(limit, uniform) + protocol["drift_bound_numeric_margin"])
                check("state_bound_gate:" + label + ":" + str(count) + ":" + str(j), actual_state <= bounds[count] + protocol["drift_bound_numeric_margin"])
                check("activation_bound_gate:" + label + ":" + str(count) + ":" + str(j), actual_activation <= nu + protocol["drift_bound_numeric_margin"])
                drift_records.append(dict(baseline=label, history=count, action_index=j, observed=actual, bound=limit,
                                          observed_state_difference=actual_state, observed_activation_difference=actual_activation))
    expected_calls = {"Model": 2, "Model.fit_step": 5, "Model.loss_and_grads": 7, "Model._head": 71, "Model.observe": 99, "Model._coarsened_loss_and_gradient": 5}
    check("direct_call_counts", set(calls["methods"]) == set(expected_calls) and all(calls["methods"][key] == dict(attempted=value, returned=value, unwound=0) for key, value in expected_calls.items()))
    check("full_BPTT_counts", (result["total_source_BPTT_calls"], result["direct_source_BPTT_calls"], result["nested_source_BPTT_calls"]) == (12, 7, 5))
    check("full_nested_head_loss_recurrence_counts", (result["total_head_calls"], result["total_coarsened_loss_calls"], result["total_recurrence_step_calls"]) == (83, 17, 171))
    check("decimal_verified_step_count", verified_steps == 5)
    return dict(schema="hepta.head-symmetry-release-readonly-verification.v1", status="passed" if not failures else "failed",
                source_ref=SOURCE_REF, check_count=len(checks), failure_count=len(failures), failures=failures,
                maximum_absolute_errors=maxima, decimal_precision=70, decimal_adam_steps_verified=verified_steps,
                local_model_imports=0, local_model_calls=0, local_optimizer_executions=0,
                independent_scientific_tasks=0, ci_approval_authority=False, merge_authority=False, adoption_authority=False,
                python=sys.version, numpy=np.__version__, metrics=metrics, drift=drift_records, checks=checks,
                scope="Original-byte/Git membership checks; independent gather/scatter T residuals, categorical-loss/head-gradient arithmetic on archived cache, Decimal clip/Adam reconstruction and finite-horizon bounds. No source model execution, independent recurrent BPTT derivation, function-class identifiability or utility claim.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempt", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    root = args.attempt.resolve()
    if args.report and (args.report.exists() or args.report.resolve().is_relative_to(root)):
        parser.error("report must be new and outside immutable originals")
    try:
        report = verify(root)
    except BaseException as error:
        report = dict(schema="hepta.head-symmetry-release-readonly-verification.v1", status="failed",
                      error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(),
                      checks_not_completed=True, local_model_imports=0, local_model_calls=0, local_optimizer_executions=0,
                      ci_approval_authority=False, merge_authority=False, adoption_authority=False)
    if args.report:
        args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
