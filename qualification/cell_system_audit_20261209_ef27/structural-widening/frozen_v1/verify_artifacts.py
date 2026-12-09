"""Read-only arithmetic/provenance verification; never import or run Hepta models."""

import argparse
import base64
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


SOURCE_REF = "60f4d38498221be8083edd5e7ab19b8c7fcc8de8"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempt", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    root = args.attempt.resolve()
    protocol = json.loads((root / "protocol.json").read_text())
    manifest = json.loads((root / "source_manifest.json").read_text())
    output = root / "output"
    result = json.loads((output / "RESULT.json").read_text())
    ledger = json.loads((output / "training_ledger.json").read_text())
    checks, failures, maxima = [], [], {}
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
        maximum = float(np.max(error))
        category = name.split(":", 1)[0]
        maxima[category] = max(maxima.get(category, 0.0), maximum)
        check(name, np.isfinite(actual).all() and np.isfinite(expected).all() and np.all(error <= threshold),
              maximum_absolute_error=maximum, numeric_exact_equal=bool(np.array_equal(actual, expected)),
              bitwise_equal=bool(actual.dtype == expected.dtype and actual.tobytes(order="C") == expected.tobytes(order="C")))

    def hash_file(path, expected):
        data = path.read_bytes()
        check("sha256:" + str(path.relative_to(root)), hashlib.sha256(data).hexdigest() == expected)
        return data

    def git_oid(kind, data):
        return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()

    check("source_ref", protocol["source_ref"] == manifest["source_ref"] == SOURCE_REF)
    proof = {}
    for oid, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        check("git_object:" + oid, item["type"] in ("tree", "commit") and git_oid(item["type"], data) == oid)
        proof[oid] = (item["type"], data)
    commit_kind, commit = proof[SOURCE_REF]
    tree_oid = commit.split(b"\n", 1)[0][5:].decode()
    check("root_tree", commit_kind == "commit" and commit.startswith(b"tree ") and tree_oid == manifest["repository_tree"])
    for item in manifest["files"]:
        data = hash_file(root / "vendor" / item["path"], item["sha256"])
        check("source_blob:" + item["path"], len(data) == item["bytes"] and git_oid("blob", data) == item["git_blob"])
        oid = tree_oid
        for index, name in enumerate(item["path"].split("/")):
            kind, tree = proof[oid]
            entries, cursor = {}, 0
            while cursor < len(tree):
                space, zero = tree.index(b" ", cursor), tree.index(b"\0", cursor)
                entries[tree[space + 1:zero].decode()] = (tree[cursor:space].decode(), tree[zero + 1:zero + 21].hex())
                cursor = zero + 21
            mode, oid = entries[name]
            check("source_tree:" + item["path"] + ":" + str(index), kind == "tree")
        check("source_membership:" + item["path"], (mode, oid) == (item["mode"], item["git_blob"]))
    for relative in ("ARCHIVE_MEMBERS.json", "output/artifact_manifest.json"):
        path = root / relative
        if not path.exists():
            check("manifest_present:" + relative, False)
            continue
        for item in json.loads(path.read_text())["files"]:
            if Path(item["path"]).is_absolute() or ".." in Path(item["path"]).parts:
                raise ValueError("invalid artifact member path")
            data = hash_file(path.parent / item["path"], item["sha256"])
            check("member_size:" + relative + ":" + item["path"], len(data) == item["bytes"])
    frozen = json.loads((output / "FROZEN.json").read_text())
    for name, path in (("protocol", root / "protocol.json"), ("source_manifest", root / "source_manifest.json"),
                       ("inputs", output / "inputs.npz")):
        hash_file(path, frozen[name + "_sha256"])

    dimensions = protocol["dimensions"]
    h, width = dimensions["narrow_hidden"], dimensions["wide_hidden"]
    d, a, k = dimensions["input"], dimensions["action"], dimensions["output"]
    duplicate = np.asarray(protocol["duplication_indices"], dtype=int)
    counts = np.bincount(duplicate, minlength=h)
    check("duplication_contract", duplicate.shape == (width,) and np.all(counts > 0) and counts.sum() == width)
    count_table = {"gru": (139, 403), "diag_ssm": (63, 155), "cfc": (171, 499)}

    def map_spec(kind, name, shape, raw=False):
        if name == "by":
            return [np.arange(shape[0])], [np.ones(shape[0])]
        if len(shape) == 1:
            return [duplicate], [np.ones(width)]
        if name == "Wh":
            rows = np.concatenate((duplicate, h + np.arange(a)))
            weights = np.concatenate((1.0 / counts[duplicate], np.ones(a)))
            cols = duplicate
        elif name == "Wy":
            rows, weights, cols = duplicate, 1.0 / counts[duplicate], np.arange(k)
        elif kind == "gru" and name.startswith("U"):
            rows, weights, cols = duplicate, 1.0 / counts[duplicate], duplicate
        elif kind == "cfc":
            rows = np.concatenate((np.arange(d), d + duplicate))
            weights = np.concatenate((np.ones(d), 1.0 / counts[duplicate]))
            cols = duplicate
        else:
            rows, weights, cols = np.arange(d), np.ones(d), duplicate
        return [rows, cols], [np.ones_like(weights) if raw else weights, np.ones(len(cols))]

    def mapped(kind, name, value, raw=False):
        index, scale = map_spec(kind, name, value.shape, raw)
        if value.ndim == 1:
            return value[index[0]] * scale[0]
        return value[np.ix_(*index)] * scale[0][:, None] * scale[1][None, :]

    def pulled(kind, name, wide, narrow_shape):
        index, scale = map_spec(kind, name, narrow_shape)
        narrow = np.zeros(narrow_shape)
        if len(narrow_shape) == 1:
            np.add.at(narrow, index[0], wide * scale[0])
        else:
            rows, cols = np.meshgrid(index[0], index[1], indexing="ij")
            np.add.at(narrow, (rows, cols), wide * scale[0][:, None] * scale[1][None, :])
        return narrow

    def collapsed(kind, name, wide, narrow_shape):
        # This left inverse is computed from coordinate multiplicities and T's
        # squared weights, independently of the worker's block matrix formulas.
        index, scale = map_spec(kind, name, narrow_shape)
        multiplier = scale[0] if len(narrow_shape) == 1 else scale[0][:, None] * scale[1][None, :]
        denominator = pulled(kind, name, multiplier, narrow_shape)
        return pulled(kind, name, wide, narrow_shape) / denominator

    def group(arrays, prefix):
        marker = prefix + "__"
        return {name[len(marker):]: value for name, value in arrays.items() if name.startswith(marker)}

    def decimal_adam(arrays, prefix, case_tag):
        before, after = prefix + "__before", prefix + "__after"
        label_prefix = case_tag + ":" + prefix
        p, m, v, g = (group(arrays, marker) for marker in (before + "__p", before + "__m", before + "__v", prefix + "__gradient"))
        step0, step1 = int(arrays[before + "__steps"]), int(arrays[after + "__steps"])
        with localcontext() as context:
            context.prec = 70
            dec = lambda value: Decimal.from_float(float(value))
            gradients = {name: [dec(x) for x in value.flat] for name, value in g.items()}
            norm = sum(x * x for values in gradients.values() for x in values).sqrt()
            if not norm:
                check("adam_step:" + label_prefix, step1 == step0)
                for label, values in (("p", p), ("m", m), ("v", v)):
                    for name, value in values.items():
                        near("decimal_adam:" + label_prefix + ":" + label + ":" + name,
                             arrays[after + "__" + label + "__" + name], value)
                return
            check("adam_step:" + label_prefix, step1 == step0 + 1)
            scale = min(Decimal(1), dec(protocol["gradient_norm_cap"]) / max(norm, dec(1e-12)))
            for name, value in p.items():
                expected_p, expected_m, expected_v = [], [], []
                for oldp, oldm, oldv, grad in zip(value.flat, m[name].flat, v[name].flat, gradients[name]):
                    clipped = grad * scale
                    new_m = dec(0.9) * dec(oldm) + dec(0.1) * clipped
                    new_v = dec(0.999) * dec(oldv) + dec(0.001) * clipped * clipped
                    mhat = new_m / (Decimal(1) - dec(0.9) ** step1)
                    vhat = new_v / (Decimal(1) - dec(0.999) ** step1)
                    new_p = dec(oldp) - dec(protocol["learning_rate"]) * mhat / (vhat.sqrt() + dec(1e-8))
                    expected_p.append(float(new_p))
                    expected_m.append(float(new_m))
                    expected_v.append(float(new_v))
                for label, expected in (("p", expected_p), ("m", expected_m), ("v", expected_v)):
                    near("decimal_adam:" + label_prefix + ":" + label + ":" + name,
                         arrays[after + "__" + label + "__" + name], np.asarray(expected).reshape(value.shape))

    check("worker_status", result["status"] == "passed")
    expected_cases = [(kind, seed) for kind in protocol["kernels"] for seed in protocol["seeds"]]
    check("case_identifiers", [(case["kind"], case["seed"]) for case in result["cases"]] == expected_cases)
    check("physical_step_ledger", len(ledger) == protocol["expected_physical_optimizer_steps"]
          and sum(entry["physical_step_delta"] for entry in ledger) == 60
          and all(entry["physical_step_delta"] == 1 and entry["status"] == "returned" for entry in ledger))
    check("authority_scope", all(result[name] is False for name in ("ci_approval_authority", "merge_authority", "adoption_authority"))
          and all(result[name] == 0 for name in ("independent_scientific_tasks", "product_api_changes", "owner_adoptions", "wrapper_state_rebindings", "software_cell_splits")))
    with np.load(output / "inputs.npz", allow_pickle=False) as saved:
        data = {name: saved[name] for name in saved.files}
    c = np.eye(h)[:, duplicate]
    near("input_map:C", data["C"], c)
    near("input_map:A", data["A"], c.T / counts[None, :])
    negative_observations = {kind: {name: [] for name in protocol["negative_controls"]} for kind in protocol["kernels"]}
    verified_steps = 0
    for kind, seed in expected_cases:
        tag = kind + ":" + str(seed)
        case = json.loads((output / f"case-{kind}-{seed}.json").read_text())
        check("case_json_consistency:" + tag, case == next(item for item in result["cases"] if (item["kind"], item["seed"]) == (kind, seed)))
        with np.load(output / f"case-{kind}-{seed}.npz", allow_pickle=False) as saved:
            arrays = {name: saved[name] for name in saved.files}
        parent = group(arrays, "parent__p")
        wide = group(arrays, "wide_initial__p")
        check("parameter_count:" + tag, (sum(x.size for x in parent.values()), sum(x.size for x in wide.values())) == count_table[kind])
        for label in ("p", "m", "v"):
            for name, value in group(arrays, "parent__" + label).items():
                near("initial_map:" + tag + ":" + label + ":" + name,
                     arrays["wide_initial__" + label + "__" + name], mapped(kind, name, value))
                near("parent_unchanged:" + tag + ":" + label + ":" + name,
                     arrays["parent_final__" + label + "__" + name], value)
                near("parent_warm_link:" + tag + ":" + label + ":" + name,
                     arrays["warm1__after__" + label + "__" + name], value)
        check("parent_step_unchanged:" + tag, int(arrays["parent__steps"]) == int(arrays["parent_final__steps"]) == 2)
        near("initial_state:" + tag, arrays["initial_wide_hidden"], arrays["initial_narrow_hidden"][:, :, duplicate])
        near("initial_logits:" + tag, arrays["initial_wide_logits"], arrays["initial_narrow_logits"])
        cut = protocol["cutover_after_events"]
        near("cutover_state:" + tag, arrays["mapped_cutover_hidden"], arrays["initial_narrow_hidden"][cut][:, duplicate])
        near("midstream_state:" + tag, arrays["midstream_hidden"], arrays["initial_narrow_hidden"][cut:][:, :, duplicate])
        near("midstream_logits:" + tag, arrays["midstream_logits"], arrays["initial_narrow_logits"][cut:])
        check("wrapper_identity_unchanged:" + tag, case["wrapper_state_before"] == case["wrapper_state_after"]
              and case["checks"]["wrapper_old_width_rejected"]["passed"] and bool(case["wrapper_rejection"]))
        observed = dict(
            missing_Wy_average_compensation=float(np.max(np.abs(arrays["wrong_head_logits"] - arrays["initial_narrow_logits"]))),
            zero_extra_hidden_coordinates=float(np.max(np.abs(arrays["wrong_hidden_logits"] - arrays["initial_narrow_logits"][cut:]))))
        for index in range(protocol["continuation_updates_per_arm"]):
            stem = f"continue{index}"
            reference = stem + "__narrow_reference"
            common = stem + "__common_narrow_pullback"
            for name, value in parent.items():
                gradient = arrays[stem + "__wide_BPTT_gradient__" + name]
                expected = pulled(kind, name, gradient, value.shape)
                near("pullback_scatter:" + tag + ":" + stem + ":" + name,
                     arrays[common + "__gradient__" + name], expected)
                near("pullback_reference:" + tag + ":" + stem + ":" + name,
                     arrays[reference + "__gradient__" + name], expected)
                for label in ("p", "m", "v"):
                    near("common_reference:" + tag + ":" + stem + ":" + label + ":" + name,
                         arrays[common + "__after__" + label + "__" + name], arrays[reference + "__after__" + label + "__" + name])
                near("common_wide_map:" + tag + ":" + stem + ":" + name,
                     arrays[stem + "__common_wide_parameter__" + name], mapped(kind, name, arrays[common + "__after__p__" + name]))
            near("fresh_replay_logits:" + tag + ":" + stem, arrays[stem + "__common_logits"], arrays[stem + "__reference_logits"])
            for arm, short in (("wide_raw_copied_moments", "raw"), ("wide_same_T_moments", "T")):
                logits = arrays[stem + "__" + short + "_moments_logits"]
                difference = float(np.max(np.abs(logits - arrays[stem + "__reference_logits"])))
                observed[arm] = max(observed.get(arm, 0.0), difference)
                near("negative_difference_record:" + tag + ":" + stem + ":" + arm,
                     difference, case["continuation"][index][short + "_moments_logit_difference"])
                residuals = []
                for name, value in parent.items():
                    wide_value = arrays[stem + "__" + arm + "__after__p__" + name]
                    reduced = collapsed(kind, name, wide_value, value.shape)
                    residuals.append(float(np.max(np.abs(wide_value - mapped(kind, name, reduced)))))
                near("clone_symmetry_record:" + tag + ":" + stem + ":" + arm,
                     max(residuals), case["continuation"][index][short + "_moments_image_residual"])
                if index == 0:
                    for label in ("m", "v"):
                        for name, value in group(arrays, "parent__" + label).items():
                            near("initial_moment_arm:" + tag + ":" + arm + ":" + label + ":" + name,
                                 arrays[stem + "__" + arm + "__before__" + label + "__" + name], mapped(kind, name, value, raw=short == "raw"))
        for name, difference in observed.items():
            near("negative_max_record:" + tag + ":" + name, difference, case["negative_controls"][name])
            negative_observations[kind][name].append(difference)
        case_entries = [entry for entry in ledger if entry["case"] == tag]
        expected_prefixes = ["warm0", "warm1"] + [f"continue{i}__{arm}" for i in range(2) for arm in protocol["optimizer_arms"]]
        check("case_step_order:" + tag, [entry["arm"] for entry in case_entries] == expected_prefixes)
        for entry in case_entries:
            prefix = entry["arm"]
            before = int(arrays[prefix + "__before__steps"])
            after = int(arrays[prefix + "__after__steps"])
            check("ledger_step:" + tag + ":" + prefix, before == entry["before_steps"] and after == entry["after_steps"] and after - before == 1)
            check("ledger_loss:" + tag + ":" + prefix, entry["saved_loss_matches_fit"] and entry["loss_before"] == entry["returned_loss"])
            decimal_adam(arrays, prefix, tag)
            verified_steps += 1
    gates = {kind: {name: max(values) > protocol["negative_control_minimum_absolute_difference"]
                    for name, values in arms.items()} for kind, arms in negative_observations.items()}
    check("negative_gates", gates == result["negative_control_gates"] and all(all(arms.values()) for arms in gates.values()))
    check("decimal_verified_step_count", verified_steps == 60)
    report = dict(
        schema="hepta.structural-widening-readonly-verification.v1", status="passed" if not failures else "failed",
        source_ref=SOURCE_REF, python=sys.version, numpy=np.__version__, check_count=len(checks),
        failure_count=len(failures), failures=failures, maximum_absolute_errors=maxima,
        decimal_precision=70, decimal_adam_steps_verified=verified_steps,
        local_model_imports=0, local_model_calls=0, local_optimizer_executions=0,
        scope="Archived source/provenance, per-block maps via independent gather/scatter, saved trajectory comparisons, and high-precision reconstruction of original clipping/Adam equations from recorded raw gradients. No independent forward/BPTT derivation and no new model execution.",
        independent_scientific_tasks=0, ci_approval_authority=False, merge_authority=False, adoption_authority=False,
        negative_control_gates=gates, checks=checks)
    if args.report:
        if args.report.exists() or args.report.resolve().is_relative_to(root):
            parser.error("report must be new and outside the immutable attempt")
        args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({name: value for name, value in report.items() if name != "checks"}, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
