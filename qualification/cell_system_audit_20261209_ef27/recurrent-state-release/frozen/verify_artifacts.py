"""Read-only provenance, source-call and high-precision archived-equation checks.

No product module is imported, and no source forward/BPTT/optimizer is executed.
The arithmetic below checks saved operands/results; it is not a new experiment.
"""

import argparse
import base64
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import numpy as np


SOURCE_REF = "60f4d38498221be8083edd5e7ab19b8c7fcc8de8"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify(root, registration_path):
    report = dict(schema="hepta.recurrent-release-readonly-verification.v1", status="running",
                  checks=[], failures=[], source_model_imports=0, source_model_calls=0,
                  source_BPTT_calls=0, source_optimizer_steps=0,
                  independent_scientific_confirmation_samples=0,
                  ci_approval_authority=False, merge_authority=False, adoption_authority=False)
    maxima = {}

    def check(name, passed, **details):
        row = dict(name=name, passed=bool(passed), **details)
        report["checks"].append(row)
        if not row["passed"]: report["failures"].append(row)

    def near(name, observed, expected, tolerance):
        observed, expected = np.asarray(observed), np.asarray(expected)
        finite = observed.shape == expected.shape and np.isfinite(observed).all() and np.isfinite(expected).all()
        error = float(np.max(np.abs(observed - expected))) if finite else None
        check(name, finite and error <= float(tolerance), maximum_absolute_error=error, absolute_budget=float(tolerance))
        if finite:
            category = name.split(":", 1)[0]
            maxima[category] = max(maxima.get(category, 0.0), error)

    def byte_equal(name, first, second):
        check(name, first.dtype == second.dtype and first.shape == second.shape
              and first.tobytes(order="C") == second.tobytes(order="C"))

    registration_data = registration_path.read_bytes()
    registration = json.loads(registration_data)
    report["external_preexecution_registration_sha256"] = sha(registration_data)
    check("external_registration_not_archive", registration_path.resolve() != (root / "REGISTRATION.json").resolve())
    for item in registration["payload_files"]:
        data = (root / item["path"]).read_bytes()
        check("frozen_file:" + item["path"], len(data) == item["bytes"] and sha(data) == item["sha256"])
    check("frozen_launcher", sha((root / "launcher_source.py").read_bytes()) == registration["launcher_sha256"])
    if (root / "ARCHIVE_MEMBERS.json").exists():
        index = json.loads((root / "ARCHIVE_MEMBERS.json").read_text())
        actual_files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        check("archive_index_complete", {item["path"] for item in index["files"]} == actual_files - {"ARCHIVE_MEMBERS.json"})
        for item in index["files"]:
            data = (root / item["path"]).read_bytes()
            check("archive_file:" + item["path"], len(data) == item["bytes"] and sha(data) == item["sha256"])
    protocol = json.loads((root / "protocol.json").read_text())
    manifest = json.loads((root / "source_manifest.json").read_text())
    result = json.loads((root / "output/RESULT.json").read_text())
    launch = json.loads((root / "LAUNCH.json").read_text())
    ledger = json.loads((root / "output/training_ledger.json").read_text())
    events = json.loads((root / "output/source_call_events.json").read_text())
    phases = json.loads((root / "output/source_call_phases.json").read_text())
    check("source_ref", manifest["source_ref"] == protocol["source_ref"] == result["source_ref"] == SOURCE_REF)
    check("worker_frozen_bindings", result["protocol_sha256"] == sha((root / "protocol.json").read_bytes())
          and result["source_manifest_sha256"] == sha((root / "source_manifest.json").read_bytes()))
    expected_imports = {"hepta_pred1": "scripts/hepta_pred1/__init__.py", "hepta_pred1.models": "scripts/hepta_pred1/models.py",
                        "hepta_cells": "scripts/hepta_cells/__init__.py", "hepta_cells.cfc": "scripts/hepta_cells/cfc.py"}
    check("imported_source_set", set(result["imported_source_files"]) == set(expected_imports))
    for module, relative in expected_imports.items():
        observed = result["imported_source_files"][module]
        check("import_binding:" + module, observed["relative_path"] == relative and observed["path"].endswith("/vendor/" + relative)
              and observed["sha256"] == sha((root / "vendor" / relative).read_bytes()))
    objects = {}
    for oid, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        check("git_object:" + oid, item["type"] in ("commit", "tree") and git_oid(item["type"], data) == oid)
        objects[oid] = (item["type"], data)
    kind, commit = objects[SOURCE_REF]
    tree = commit.split(b"\n", 1)[0][5:].decode()
    check("commit_root_tree", kind == "commit" and commit.startswith(b"tree ") and tree == manifest["repository_tree"])
    for item in manifest["files"]:
        data = (root / "vendor" / item["path"]).read_bytes()
        check("source_blob:" + item["path"], len(data) == item["bytes"] and sha(data) == item["sha256"]
              and git_oid("blob", data) == item["git_blob"])
        oid = tree
        parts = item["path"].split("/")
        for index, part in enumerate(parts):
            kind, data = objects[oid]
            if kind != "tree": raise ValueError("non-tree source ancestor")
            cursor, entries = 0, {}
            while cursor < len(data):
                space, end = data.index(b" ", cursor), data.index(b"\0", cursor)
                entries[data[space + 1:end].decode()] = (data[cursor:space].decode(), data[end + 1:end + 21].hex())
                cursor = end + 21
            entry = entries[part]
            if index == len(parts) - 1:
                check("source_membership:" + item["path"], entry == (item["mode"], item["git_blob"]))
            else:
                if entry[0] != "40000": raise ValueError("non-directory source path")
                oid = entry[1]
    with np.load(root / "output/arrays.npz", allow_pickle=False) as archive:
        arrays = {name: archive[name].copy() for name in archive.files}
    for name, array in arrays.items():
        check("finite_array:" + name, array.dtype.kind in "fbiu" and np.isfinite(array).all())

    def group(prefix):
        return {name[len(prefix) + 2:]: value for name, value in arrays.items() if name.startswith(prefix + "__")}

    def d(value): return Decimal.from_float(float(value))
    def fd(value):
        value = Fraction(value)
        return Decimal(value.numerator) / Decimal(value.denominator)
    def fraction(value): return Fraction.from_float(float(value))
    def sig(value): return Decimal(1) / (Decimal(1) + (-value).exp())
    def tanh(value):
        if value < 0: return -tanh(-value)
        e = (-2 * value).exp()
        return (1 - e) / (1 + e)
    def dot(row, matrix, column):
        return sum(d(x) * d(matrix[index, column]) for index, x in enumerate(row))
    def float_array(values): return np.asarray(values, dtype=np.float64)
    u = Fraction(1, 2**53)
    gamma = lambda n: fd(n * u / (1 - n * u))
    eta, eps = d(protocol["optimizer"]["learning_rate"]), d(protocol["optimizer"]["epsilon"])
    rm = d(0.1) / d(1 - 0.9)
    rv = d(0.001) / d(1 - 0.999)
    elementary = fd(64 * u)
    duplicate = [0, 1, 2, 3, 0, 1, 2, 3]
    C = np.asarray([[int(i == j) for j in duplicate] for i in range(4)], dtype=np.float64)
    A = C.T * 0.5
    byte_equal("input_C", arrays["C"], C)
    byte_equal("input_A", arrays["A"], A)
    for name, field, batch_axis in (("training_x", "training_episode", True), ("training_action", "training_action", True),
                                    ("probe_x", "probe_episode", True), ("probe_action", "probe_action", True),
                                    ("arbitrary_state", "arbitrary_embedded_state", True), ("arbitrary_action", "arbitrary_embedded_action", True)):
        expected = np.asarray(protocol[field], dtype=np.float64)
        if batch_axis: expected = expected[None]
        byte_equal("input:" + name, arrays[name], expected)
    for arm in protocol["arms"]:
        byte_equal("labels:" + arm["name"], arrays["allowed__" + arm["name"]], np.eye(3, dtype=bool)[arm["labels"]])

    def shapes(kernel, width):
        answer = {"Wh": (width + 2, width), "bh": (width,), "Wy": (width, 3), "by": (3,)}
        if kernel == "gru":
            for gate in ("z", "r", "n"):
                answer.update({"W" + gate: (3, width), "U" + gate: (width, width), "b" + gate: (width,)})
        elif kernel == "diag_ssm":
            answer.update(Wx=(3, width), bx=(width,), decay=(width,))
        else:
            for gate in ("f1", "f2", "ta", "tb"):
                answer.update({"W" + gate: (3 + width, width), "b" + gate: (width,)})
        return answer

    def mapped(kernel, name, value):
        if name == "by": return value.copy()
        if value.ndim == 1: return value[duplicate].copy()
        if name == "Wy": return value[duplicate, :] * 0.5
        rows = list(range(value.shape[0]))
        scales = [1.0] * len(rows)
        if name == "Wh": rows, scales = duplicate + [4, 5], [0.5] * 8 + [1.0, 1.0]
        elif name.startswith("U"): rows, scales = duplicate, [0.5] * 8
        elif kernel == "cfc": rows, scales = [0, 1, 2] + [3 + i for i in duplicate], [1.0] * 3 + [0.5] * 8
        return value[np.ix_(rows, duplicate)] * np.asarray(scales)[:, None]

    def budgets(parameters, batch):
        maximum = max(abs(d(x)) for value in parameters.values() for x in value.flat)
        row = max(sum(abs(d(x)) for x in line) for line in parameters["Wh"][:8])
        col = max(sum(abs(d(x)) for x in value[:, j]) for value in parameters.values() if value.ndim == 2 for j in range(value.shape[1]))
        grad = gamma(512) * (1 + batch) * Decimal(9) / 8 * (1 + row)
        adam = gamma(256) * (1 + eta + maximum)
        scale = 1 + maximum + sum(abs(d(x)) for x in arrays["probe_x"].flat) + sum(abs(d(x)) for x in arrays["probe_action"].flat)
        probe = gamma(4096) * scale * (1 + col)**4
        return dict(gradient=grad, adam=adam, probe=probe, maximum=maximum, row=row, col=col)

    def check_step(tag, kernel, parameters, caches, expected_x, expected_previous, output_state):
        width = expected_previous.shape[1]
        local_scale = (1 + max(abs(d(x)) for value in parameters.values() for x in value.flat)
                       + sum(abs(d(x)) for x in expected_x.flat) + sum(abs(d(x)) for x in expected_previous.flat))
        col = max(sum(abs(d(x)) for x in value[:, j]) for value in parameters.values() if value.ndim == 2 for j in range(value.shape[1]))
        local_tolerance = gamma(256) * local_scale * (1 + col)**2
        if kernel == "cfc":
            z, dt, f1, f2, gate = caches
            byte_equal("step_binding:z:" + tag, z, np.concatenate((expected_x, expected_previous), axis=1))
            byte_equal("step_binding:dt:" + tag, dt, expected_x[:, -1:])
            check("step_time:" + tag, np.all(dt >= 0))
            expected_f1, expected_f2, expected_gate, state = [], [], [], []
            for row, elapsed, of1, of2, og in zip(z, dt[:, 0], f1, f2, gate):
                e1, e2, eg, out = [], [], [], []
                for j in range(width):
                    v1 = dot(row, parameters["Wf1"], j) + d(parameters["bf1"][j])
                    v2 = dot(row, parameters["Wf2"], j) + d(parameters["bf2"][j])
                    ta = dot(row, parameters["Wta"], j) + d(parameters["bta"][j])
                    tb = dot(row, parameters["Wtb"], j) + d(parameters["btb"][j])
                    e1.append(float(tanh(v1))); e2.append(float(tanh(v2))); eg.append(float(sig(ta * d(elapsed) + tb)))
                    out.append(float((1 - d(og[j])) * d(of1[j]) + d(og[j]) * d(of2[j])))
                expected_f1.append(e1); expected_f2.append(e2); expected_gate.append(eg); state.append(out)
            near("step_equation:f1:" + tag, f1, expected_f1, local_tolerance)
            near("step_equation:f2:" + tag, f2, expected_f2, local_tolerance)
            near("step_equation:gate:" + tag, gate, expected_gate, local_tolerance)
        elif kernel == "gru":
            x, previous, z, r, n = caches
            byte_equal("step_binding:x:" + tag, x, expected_x)
            byte_equal("step_binding:previous:" + tag, previous, expected_previous)
            ez, er, en, state = [], [], [], []
            for xr, pr, zr, rr, nr in zip(x, previous, z, r, n):
                zz, rr_expected, nn, out = [], [], [], []
                for j in range(width):
                    zp = dot(xr, parameters["Wz"], j) + dot(pr, parameters["Uz"], j) + d(parameters["bz"][j])
                    rp = dot(xr, parameters["Wr"], j) + dot(pr, parameters["Ur"], j) + d(parameters["br"][j])
                    npred = dot(xr, parameters["Wn"], j) + sum(d(rr[i]) * d(pr[i]) * d(parameters["Un"][i, j]) for i in range(width)) + d(parameters["bn"][j])
                    zz.append(float(sig(zp))); rr_expected.append(float(sig(rp))); nn.append(float(tanh(npred)))
                    out.append(float((1 - d(zr[j])) * d(pr[j]) + d(zr[j]) * d(nr[j])))
                ez.append(zz); er.append(rr_expected); en.append(nn); state.append(out)
            near("step_equation:z:" + tag, z, ez, local_tolerance)
            near("step_equation:r:" + tag, r, er, local_tolerance)
            near("step_equation:n:" + tag, n, en, local_tolerance)
        else:
            x, previous, n, alpha = caches
            byte_equal("step_binding:x:" + tag, x, expected_x)
            byte_equal("step_binding:previous:" + tag, previous, expected_previous)
            near("step_equation:alpha:" + tag, alpha, [float(sig(d(v))) for v in parameters["decay"]], local_tolerance)
            en, state = [], []
            for xr, pr, nr in zip(x, previous, n):
                en.append([float(tanh(dot(xr, parameters["Wx"], j) + d(parameters["bx"][j]))) for j in range(width)])
                state.append([float(d(alpha[j]) * d(pr[j]) + (1 - d(alpha[j])) * d(nr[j])) for j in range(width)])
            near("step_equation:n:" + tag, n, en, local_tolerance)
        near("step_equation:state:" + tag, output_state, state, gamma(64) * (1 + local_scale))

    def check_head(tag, parameters, features, activation, logits, expected_features):
        byte_equal("head_features:" + tag, features, expected_features)
        width = parameters["bh"].size
        scale = 1 + max(abs(d(x)) for x in parameters["Wh"].flat) + sum(abs(d(x)) for x in features.flat)
        expected_activation = [[float(tanh(dot(row, parameters["Wh"], j) + d(parameters["bh"][j]))) for j in range(width)] for row in features]
        near("head_activation:" + tag, activation, expected_activation, gamma(256) * scale * (1 + width))
        expected_logits = [[float(dot(row, parameters["Wy"], j) + d(parameters["by"][j])) for j in range(3)] for row in activation]
        near("head_logits:" + tag, logits, expected_logits, gamma(256) * scale * (1 + width))

    def probe(prefix, kernel, parameters):
        states = arrays[prefix + "__probe_states"]
        width = parameters["bh"].size
        check("probe_state_shape:" + prefix, states.shape == (3, 1, width))
        previous = np.zeros((1, width))
        for index in range(3):
            length = 5 if kernel in ("gru", "cfc") else 4
            caches = [arrays[f"{prefix}__probe_cache{index}_{j}"] for j in range(length)]
            check_step(prefix + ":" + str(index), kernel, parameters, caches, arrays["probe_x"][:, index], previous, states[index])
            previous = states[index]
        check_head(prefix, parameters, arrays[prefix + "__probe_features"], arrays[prefix + "__probe_activation"], arrays[prefix + "__probe_logits"], np.concatenate((states[-1], arrays["probe_action"]), axis=1))

    metrics = []
    with localcontext() as context:
        context.prec = 80
        rm, rv, elementary = d(0.1) / d(1 - 0.9), d(0.001) / d(1 - 0.999), fd(64 * u)
        for kernel in protocol["kernels"]:
            parent, wide = group(kernel + "__parent__p"), group(kernel + "__wide_base__p")
            for name, parameters, width in (("parent", parent, 4), ("wide", wide, 8)):
                expected_shapes = shapes(kernel, width)
                check("shapes:" + kernel + ":" + name, set(parameters) == set(expected_shapes)
                      and all(value.shape == expected_shapes[key] and value.dtype == np.dtype("float64") for key, value in parameters.items()))
            for label in ("p", "m", "v"):
                for key, value in group(kernel + "__parent__" + label).items():
                    byte_equal("mapping:" + kernel + ":" + label + ":" + key, arrays[kernel + "__wide_base__" + label + "__" + key], mapped(kernel, key, value))
                    byte_equal("parent_unchanged:" + kernel + ":" + label + ":" + key, arrays[kernel + "__parent_final__" + label + "__" + key], value)
                    original = arrays[kernel + "__constructor_parent__" + label + "__" + key]
                    if label == "p" and key == "Wy":
                        expected = np.zeros_like(value); expected[:, 2] = 0.125
                        byte_equal("fixture_Wy:" + kernel, value, expected)
                    elif label == "p" and key == "by": byte_equal("fixture_by:" + kernel, value, np.zeros(3))
                    else: byte_equal("fixture_unchanged:" + kernel + ":" + label + ":" + key, value, original)
                    if label in ("m", "v"): near("cold_moments:" + kernel + ":" + label + ":" + key, value, np.zeros_like(value), 0)
            check("parent_steps:" + kernel, all(int(arrays[kernel + "__" + prefix + "__steps"]) == 0
                  for prefix in ("constructor_parent", "parent", "wide_base", "parent_final")))
            probe(kernel + "__parent", kernel, parent)
            parent_tag = kernel + "__parent"
            byte_equal("embedded_parent_state:" + kernel, arrays[parent_tag + "__embedded_state"], arrays["arbitrary_state"])
            check_head(parent_tag + ":embedded", parent, arrays[parent_tag + "__embedded_features"],
                       arrays[parent_tag + "__embedded_activation"], arrays[parent_tag + "__embedded_logits"],
                       np.concatenate((arrays["arbitrary_state"], arrays["arbitrary_action"]), axis=1))
            rho_expected = 1 + max(abs(d(x)) for x in wide["Wh"][:8].flat)
            rho = arrays[kernel + "__rho"].item()
            near("rho:" + kernel, rho, float(rho_expected), float(gamma(4) * rho_expected))
            maximum_U = max(fraction(abs(x)) for x in wide["Wh"][:8].flat)
            rho_gap = fraction(rho) - maximum_U
            rho_margin = fd(rho_gap) - gamma(4) * (1 + d(rho) + fd(maximum_U))
            check("positive_exact_dyadic_rho_margin:" + kernel, rho_gap > 0 and rho_margin > 0,
                  exact_gap_numerator=rho_gap.numerator, exact_gap_denominator=rho_gap.denominator)
            near("recorded_rho_margin:" + kernel, arrays[kernel + "__rho_margin"], float(rho_margin), gamma(8))
            D_values = {name: arrays[kernel + "__D__" + name] for name in ("zero", "active", "null")}
            signs = [1] * 4 + [-1] * 4
            for name, value in D_values.items():
                exact = np.asarray([[0.0 if name == "zero" else rho * signs[i] * (signs[j] if name == "null" else 1)
                                     for j in range(8)] for i in range(8)], dtype=np.float64)
                byte_equal("D_specification:" + kernel + ":" + name, value, exact)
                check("D_exact_CD:" + kernel + ":" + name, all(fraction(value[i, j]) + fraction(value[i + 4, j]) == 0 for i in range(4) for j in range(8)))
            check("D_null_nonzero_and_null:" + kernel, np.any(D_values["null"] != 0) and all(
                fraction(D_values["null"][i, j]) + fraction(D_values["null"][i, j + 4]) == 0 for i in range(8) for j in range(4)))
            if kernel == "gru": nu_by_bias = {"bn": [sig(d(v)) for v in parent["bz"]]}
            elif kernel == "diag_ssm": nu_by_bias = {"bx": [1 - sig(d(v)) for v in parent["decay"]]}
            else: nu_by_bias = {"bf1": [Decimal("0.5")] * 4, "bf2": [Decimal("0.5")] * 4}
            for arm in protocol["arms"]:
                name = kernel + "__" + arm["name"]
                before, after = group(name + "__before__p"), group(name + "__after__p")
                g = group(name + "__gradient__g")
                fitg = group(name + "__fit__g")
                entries = [entry for entry in ledger if entry["name"] == name]
                check("unique_ledger:" + name, len(entries) == 1)
                entry = entries[0]
                check("physical_step:" + name, entry["status"] == "returned" and entry["before_steps"] == int(arrays[name + "__before__steps"]) == 0
                      and entry["after_steps"] == int(arrays[name + "__after__steps"]) == 1 and entry["physical_step_delta"] == 1)
                check("loss_binding:" + name, entry["loss_equal"] and entry["loss_before"] == entry["returned_loss"]
                      == float(arrays[name + "__gradient__loss"]) == float(arrays[name + "__fit__loss"]))
                for prefix in ("__before__p", "__before__m", "__before__v", "__after__p", "__after__m", "__after__v", "__gradient__g", "__fit__g"):
                    values = group(name + prefix)
                    check("case_shapes:" + name + prefix, set(values) == set(wide) and all(value.shape == wide[key].shape
                          and value.dtype == np.dtype("float64") for key, value in values.items()))
                for key, value in before.items():
                    expected = wide[key].copy()
                    if key == "Wh": expected[:8] += D_values[arm["perturbation"]]
                    byte_equal("arm_initial:" + name + ":" + key, value, expected)
                    byte_equal("fit_gradient_bytes:" + name + ":" + key, g[key], fitg[key])
                    for label in ("m", "v"): near("arm_cold:" + name + ":" + label + ":" + key, arrays[name + "__before__" + label + "__" + key], np.zeros_like(value), 0)
                batch = len(arm["labels"])
                b = budgets(before, batch)
                raw_delta = [[Fraction(1, 3 * batch) - Fraction(int(j == label), batch) for j in range(3)] for label in arm["labels"]]
                exact_q = [[sum(row[j] * fraction(before["Wy"][i, j]) for j in range(3)) for i in range(8)] for row in raw_delta]
                exact_lambda = [[sum(row[j] * fraction(before["Wh"][i, j]) for j in range(8)) for i in range(8)] for row in exact_q]
                expected_grad = {key: np.zeros_like(value) for key, value in before.items()}
                expected_grad["by"][:] = [float(sum(row[j] for row in raw_delta)) for j in range(3)]
                expected_grad["bh"][:] = [float(sum(row[j] for row in exact_q)) for j in range(8)]
                for key, nu in nu_by_bias.items():
                    expected_grad[key][:] = [float(fd(sum(row[j] for row in exact_lambda)) * nu[j % 4]) for j in range(8)]
                for key, value in g.items():
                    near("analytical_gradient:" + name + ":" + key, value, expected_grad[key], b["gradient"])
                    if key not in set(nu_by_bias) | {"bh", "by"}:
                        near("zero_unused_gradient:" + name + ":" + key, value, np.zeros_like(value), 0)
                        byte_equal("unchanged_parameter:" + name + ":" + key, after[key], before[key])
                if arm["name"] != "active":
                    for key in nu_by_bias:
                        near("ideal_control_gradient_clones:" + name + ":" + key,
                             expected_grad[key][:4], expected_grad[key][4:], 0)
                for stage in ("gradient", "fit"):
                    near("zero_training_logits:" + name + ":" + stage, arrays[name + "__" + stage + "__logits"], np.zeros((batch, 3)), 0)
                    near("analytical_delta:" + name + ":" + stage, arrays[name + "__" + stage + "__delta"], float_array([[float(x) for x in row] for row in raw_delta]), gamma(128))
                    near("loss_log3:" + name + ":" + stage, arrays[name + "__" + stage + "__loss"], float(Decimal(3).ln()), gamma(512) * (1 + Decimal(3).ln()))
                    length = 5 if kernel in ("gru", "cfc") else 4
                    cache = [arrays[f"{name}__{stage}__cache{j}"] for j in range(length)]
                    features = arrays[name + "__" + stage + "__features"]
                    check_step(name + ":" + stage, kernel, before, cache, np.zeros((batch, 3)), np.zeros((batch, 8)), features[:, :8])
                    check_head(name + ":" + stage, before, features, arrays[name + "__" + stage + "__activation"], arrays[name + "__" + stage + "__logits"], np.zeros((batch, 10)))
                norm = sum(d(x) * d(x) for value in fitg.values() for x in value.flat).sqrt()
                near("adam_norm:" + name, entry["actual_gradient_norm"], float(norm), gamma(4096) * (1 + norm))
                c_expected = min(Decimal(1), d(protocol["optimizer"]["clip"]) / max(d(entry["actual_gradient_norm"]), d(1e-12)))
                near("adam_clip:" + name, entry["actual_clip"], float(c_expected), gamma(8))
                c = d(entry["actual_clip"])
                check("nonzero_original_update:" + name, norm > 0 and c > 0 and d(entry["loss_before"]) > 0)
                for key, values in before.items():
                    newp, newm, newv = [], [], []
                    for oldp, gradient in zip(values.flat, fitg[key].flat):
                        clipped = d(gradient) * c
                        first, second = d(0.1) * clipped, d(0.001) * clipped * clipped
                        mhat, vhat = first / d(1 - 0.9), second / d(1 - 0.999)
                        updated = d(oldp) - eta * mhat / (vhat.sqrt() + eps)
                        newp.append(float(updated)); newm.append(float(first)); newv.append(float(second))
                    for label, expected in (("p", newp), ("m", newm), ("v", newv)):
                        near("decimal_adam:" + name + ":" + label + ":" + key, arrays[name + "__after__" + label + "__" + key], np.asarray(expected).reshape(values.shape), b["adam"])
                probe(name + "__before", kernel, before)
                probe(name + "__after", kernel, after)
                near("initial_logits:" + name, arrays[name + "__before__probe_logits"], arrays[kernel + "__parent__probe_logits"], b["probe"])
                near("initial_states:" + name, arrays[name + "__before__probe_states"], arrays[kernel + "__parent__probe_states"][:, :, duplicate], b["probe"])
                near("initial_embedded_logits:" + name, arrays[name + "__before__embedded_logits"], arrays[kernel + "__parent__embedded_logits"], b["probe"])
                byte_equal("embedded_wide_state:" + name, arrays[name + "__before__embedded_state"], arrays["arbitrary_state"][:, duplicate])
                check_head(name + ":embedded", before, arrays[name + "__before__embedded_features"],
                           arrays[name + "__before__embedded_activation"], arrays[name + "__before__embedded_logits"],
                           np.concatenate((arrays["arbitrary_state"][:, duplicate], arrays["arbitrary_action"]), axis=1))
                fresh = arrays[name + "__fresh_zero_state"]
                length = 5 if kernel in ("gru", "cfc") else 4
                check_step(name + ":fresh_zero", kernel, after, [arrays[f"{name}__fresh_cache{j}"] for j in range(length)], np.zeros((1, 3)), np.zeros((1, 8)), fresh)
                negative_bias = 2 * eta * rm * c * b["gradient"] / eps + 2 * b["adam"]
                negative_state = negative_bias + 4 * elementary * (1 + eta)
                row = dict(name=name, negative_bias_budget=float(negative_bias), negative_state_budget=float(negative_state), bias_gaps={})
                for key, nu in nu_by_bias.items():
                    observed = after[key]
                    gaps = np.abs(observed[:4] - observed[4:])
                    row["bias_gaps"][key] = [float(x) for x in gaps]
                    if arm["name"] == "active":
                        lower_g = [(v - elementary) * rho_margin / 6 - b["gradient"] for v in nu]
                        lower_b = [eta * rm * c * v / (rv.sqrt() * c * v + eps) - b["adam"] for v in lower_g]
                        near("recorded_lower_g:" + name + ":" + key, arrays[name + "__gradient_lower__" + key], [float(v) for v in lower_g], gamma(64))
                        near("recorded_lower_b:" + name + ":" + key, arrays[name + "__bias_lower__" + key], [float(v) for v in lower_b], gamma(64))
                        check("active_gradient_signs:" + name + ":" + key, all(v > 0 and d(g[key][i]) >= v and d(g[key][i + 4]) <= -v for i, v in enumerate(lower_g)))
                        check("active_bias_lower:" + name + ":" + key, all(v > 0 and d(observed[i]) < 0 < d(observed[i + 4])
                              and d(gaps[i]) >= 2 * v for i, v in enumerate(lower_b)))
                    else:
                        near("negative_bias_gap:" + name + ":" + key, observed[:4], observed[4:], negative_bias)
                state_gap = np.abs(fresh[0, :4] - fresh[0, 4:])
                row["fresh_state_gaps"] = [float(x) for x in state_gap]
                if arm["name"] == "active":
                    first = next(iter(nu_by_bias))
                    nu = nu_by_bias[first]
                    gl = [(v - elementary) * rho_margin / 6 - b["gradient"] for v in nu]
                    bl = [eta * rm * c * v / (rv.sqrt() * c * v + eps) - b["adam"] for v in gl]
                    factors = [Decimal(1)] * 4 if kernel == "cfc" else nu
                    lower_s = [2 * (factor - elementary) * tanh(value) - 4 * elementary * (1 + eta) for factor, value in zip(factors, bl)]
                    worst_row = max(sum(abs(d(wide["Wh"][i, j]) + d(D_values[name_][i, j])) for j in range(8))
                                    for name_ in D_values for i in range(8))
                    worst_g = gamma(512) * 4 * Decimal(9) / 8 * (1 + worst_row)
                    worst_control = 2 * eta * rm * worst_g / eps + 2 * b["adam"] + 4 * elementary * (1 + eta)
                    near("recorded_lower_state:" + name, arrays[name + "__state_lower"], [float(v) for v in lower_s], gamma(128))
                    check("active_state_lower:" + name, all(v > 0 and d(state_gap[i]) >= v for i, v in enumerate(lower_s)))
                    check("active_separation:" + name, min(lower_s) > worst_control)
                    row.update(state_lower=[float(v) for v in lower_s], worst_control_state_budget=float(worst_control))
                else:
                    near("negative_state_gap:" + name, fresh[0, :4], fresh[0, 4:], negative_state)
                metrics.append(row)

    expected_phases = {}
    def planned(phase, counts):
        expected_phases[phase] = {name: dict(calls=count, exits=count, examples=examples) for name, (count, examples) in counts.items()}
    for kernel in protocol["kernels"]:
        cls = "CfCModel" if kernel == "cfc" else "Model"
        step, grads = cls + "._step", cls + ".loss_and_grads"
        for suffix in ("parent", "wide"):
            planned(kernel + "." + suffix + ".constructor", {cls + ".__init__": (1, 0)})
        for prefix in [kernel + "__parent"] + [kernel + "__" + arm["name"] + "__" + stage for arm in protocol["arms"] for stage in ("before", "after")]:
            planned(prefix + ".probe", {"Model.forward": (1, 1), "Model.initial_state": (1, 0), step: (3, 3), "Model._head": (1, 1)})
        for prefix in [kernel + "__parent"] + [kernel + "__" + arm["name"] + "__before" for arm in protocol["arms"]]:
            planned(prefix + ".arbitrary", {"Model.predict_from_state": (1, 0), "Model._head": (1, 1)})
        for arm in protocol["arms"]:
            name, batch = kernel + "__" + arm["name"], len(arm["labels"])
            for stage in ("gradient", "fit"):
                counts = {grads: (1, batch), "Model.forward": (1, batch), "Model.initial_state": (1, 0), step: (1, batch), "Model._head": (1, batch), "Model._coarsened_loss_and_gradient": (1, batch)}
                if stage == "fit": counts["Model.fit_step"] = (1, 0)
                planned(name + "." + stage, counts)
            planned(name + ".fresh_zero", {"Model.initial_state": (2, 0), "Model.observe": (1, 0), step: (1, 1)})
    check("complete_phase_plan", phases == expected_phases)
    reconstructed, stack = {}, []
    for event in events:
        phase, function, action = event["phase"], event["function"], event["event"]
        row = reconstructed.setdefault(phase, {}).setdefault(function, dict(calls=0, exits=0, examples=0))
        if action == "call":
            stack.append((phase, function)); row["calls"] += 1; row["examples"] += event["batch_size"] or 0
        elif action == "return":
            check("trace_stack:" + str(sum(v["calls"] for p in reconstructed.values() for v in p.values())), bool(stack) and stack[-1] == (phase, function))
            if stack: stack.pop()
            row["exits"] += 1
        else: raise ValueError("unexpected source trace event")
    check("trace_complete_and_bound", not stack and reconstructed == phases)
    totals = {}
    for rows in reconstructed.values():
        for function, counts in rows.items():
            key = function.split(".")[-1]
            total = totals.setdefault(key, dict(calls=0, exits=0, examples=0))
            for field, value in counts.items(): total[field] += value
    check("recorded_source_totals", totals == result["source_call_totals"])
    check("physical_example_work", totals["_head"]["examples"] == 78 and totals["_step"]["examples"] == 129
          and totals["loss_and_grads"]["examples"] == 36)
    expected_order = [kernel + "__" + arm["name"] for kernel in protocol["kernels"] for arm in protocol["arms"]]
    check("all_12_prespecified_arms", [row["name"] for row in result["arms"]] == [row["name"] for row in ledger] == expected_order)
    check("all_12_physical_steps", result["physical_optimizer_steps"] == sum(row["physical_step_delta"] for row in ledger) == 12)
    check("worker_all_checks_pass", result["status"] == "passed" and result["exit_code"] == 0 and result["failed_checks"] == 0
          and all(row["passed"] for row in result["checks"]) and all(row["status"] == "completed" for row in result["arms"]))
    check("launcher_completed_and_reaped", launch["status"] == "passed" and launch["exit_code"] == 0
          and launch["execution"]["returncode"] == 0 and not launch["execution"]["timed_out"] and not launch["execution"]["output_limit_exceeded"])
    check("scope", result["independent_scientific_confirmation_samples"] == 0 and not result["ci_approval_authority"]
          and not result["merge_authority"] and not result["adoption_authority"] and not result["efficacy_or_RSI_claim"])
    passed = not report["failures"]
    report.update(status="passed" if passed else "failed", check_count=len(report["checks"]),
                  failure_count=len(report["failures"]), maxima=maxima, arm_metrics=metrics,
                  checked_archive_Adam_rows=len(metrics), verified_Adam_steps=12 if passed else None,
                  actual_source_forward_calls=51 if passed else None, actual_source_BPTT_calls=24 if passed else None,
                  actual_source_head_calls=66 if passed else None, actual_source_step_calls=117 if passed else None,
                  numerical_scope="Conditional finite-precision qualification on the archived operands. 80-digit read-only equation replay is not a new source/model execution or a platform-wide libm theorem.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists() or args.report.resolve().is_relative_to(args.root.resolve()):
        parser.error("keep original evidence and previous reports unchanged; choose a fresh external report")
    try:
        report = verify(args.root, args.registration)
    except BaseException as error:
        report = dict(status="verifier_failed", error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(),
                      source_model_imports=0, source_model_calls=0, source_optimizer_steps=0)
    args.report.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: report[key] for key in ("status", "check_count", "failure_count") if key in report}, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
