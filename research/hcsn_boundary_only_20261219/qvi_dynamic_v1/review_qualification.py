"""Read-only audit and frozen replay of the three original Colab training seeds.

No optimizer is invoked and no random data are generated. Every recorded history
point and both final attempts are replayed. Raw-array loss arithmetic is separate
from model replay; model replay is an interoperability check, not an independent
implementation of the model. Original artifacts and frozen sources are immutable.
"""

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import time

import numpy as np


EXPECTED_ARCHIVE = "42640e87a252f8d85e824ee86a5d94e95e6fac1e554b581b8fc1563073698817"
EXPECTED_COMMIT = "f2ef71ca4165c48b849d7467278a10f083e54e0b"
EXPECTED_CONTROLLER_COMMIT = "dcae361b27e6f23b86b6ab4107f5f8ab7ed667d1"
PREFIX = "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/"
COUNT_KEYS = ("forward_trajectories", "reverse_trajectories", "scalar_qvi_solves",
              "scalar_root_iterations", "finite_cell_steps", "local_adjoint_steps")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(serial(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def file_records(directory):
    return [{"path": str(p.relative_to(directory)), "bytes": p.stat().st_size,
             "sha256": digest(p)} for p in sorted(directory.rglob("*")) if p.is_file()]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def with_parameters(template, values):
    result = copy.deepcopy(template)
    result["W"][1, 0], result["W"][2, 1], result["H"][0, 0] = map(float, values[:3])
    result["cells"][2]["weight_call"], result["cells"][2]["weight_risk"] = map(float, values[3:])
    return result


def empty_counts():
    return dict.fromkeys(COUNT_KEYS, 0)


def add_counts(total, counts):
    for key in total:
        total[key] += int(counts.get(key, 0))


def audit(args):
    started = time.perf_counter()
    out, original = args.output.resolve(), args.original_directory.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "review_source.py").write_bytes(Path(__file__).read_bytes())
    checks, root_counts, seeds, replay_arrays = [], [], [], {}

    def check(name, condition, **details):
        checks.append({"name": name, "passed": bool(condition), **serial(details)})
        return bool(condition)

    def close(name, observed, expected, rtol=2e-11, atol=3e-13):
        left, right = np.asarray(observed), np.asarray(expected)
        valid = left.shape == right.shape and np.isfinite(left).all() and np.isfinite(right).all()
        error = float(np.max(np.abs(left - right))) if valid and left.size else None
        return check(name, valid and np.allclose(left, right, rtol=rtol, atol=atol),
                     maximum_absolute_error=error, relative_tolerance=rtol, absolute_tolerance=atol)

    def compare_counts(name, observed, expected):
        check(name + ":structural_counts", all(observed[k] == expected[k]
              for k in COUNT_KEYS if k != "scalar_root_iterations"), observed=observed, expected=expected)
        root_counts.append({"name": name, "observed": observed["scalar_root_iterations"],
                            "recorded": expected["scalar_root_iterations"],
                            "equal": observed["scalar_root_iterations"] == expected["scalar_root_iterations"]})

    originals_before = file_records(original)
    archive_hash = digest(args.archive)
    check("original_archive_expected_sha256", archive_hash == EXPECTED_ARCHIVE, observed=archive_hash)
    with tarfile.open(args.archive, "r:gz") as archive:
        members = archive.getmembers()
        check("archive_regular_files_only", all(m.isfile() for m in members))
        check("archive_unique_members", len({m.name for m in members}) == len(members))
        check("archive_membership", sorted(m.name for m in members) == sorted(x["path"] for x in originals_before))
        for member in members:
            source = original / member.name
            check("archive_bytes:" + member.name, source.is_file() and
                  archive.extractfile(member).read() == source.read_bytes())
    inventory = json.loads((original / "FILES.json").read_text())["files"]
    check("original_file_manifest", sorted(inventory, key=lambda x: x["path"]) ==
          sorted([x for x in originals_before if x["path"] != "FILES.json"], key=lambda x: x["path"]))
    published = json.loads((original / "published_source_manifest.json").read_text())
    controller = json.loads((original / "QUALIFICATION_SUMMARY.json").read_text())
    start = json.loads((original / "controller_start.json").read_text())
    check("published_commit_identity", published["source_commit"] == EXPECTED_COMMIT)
    check("published_source_count", len(published["files"]) == 8)
    for path, expected in published["files"].items():
        committed = subprocess.run(["git", "show", EXPECTED_COMMIT + ":" + path],
                                   cwd=args.repo, capture_output=True, check=True).stdout
        check("git_source:" + path, hashlib.sha256(committed).hexdigest() == expected)
        for seed in (3301, 3302, 3303):
            snapshot = original / ("seed_" + str(seed)) / "source_snapshot" / path
            check("snapshot:" + str(seed) + ":" + path, snapshot.read_bytes() == committed)
    controller_code = subprocess.run(["git", "show", EXPECTED_CONTROLLER_COMMIT + ":" + PREFIX + "run_qualification.py"],
                                     cwd=args.repo, capture_output=True, check=True).stdout
    check("controller_source", controller_code == (original / "controller_source.py").read_bytes())
    check("controller_source_hash", digest(original / "controller_source.py") == start["controller_sha256"])
    check("controller_commit", controller["source_commit"] == start["source_commit"] == EXPECTED_COMMIT)
    check("execution_route_record", controller["execution_route"] == start["execution_route"] == "google_colab_via_hepta_runtime")
    if not all(x["passed"] for x in checks):
        write_json(out / "IDENTITY_FAILURE.json", {"checks": checks})
        raise ValueError("Original identity checks failed; no replay performed")
    snapshots = out / "replay_source"
    shutil.copytree(original / "seed_3301" / "source_snapshot", snapshots)
    sys.dont_write_bytecode = True
    model = load_module("qvi_dynamic", snapshots / PREFIX / "qvi_dynamic.py")
    fixture_module = load_module("_review_dynamic_fixture", snapshots / PREFIX / "test_qvi_dynamic.py")
    protocol = json.loads((snapshots / PREFIX / "PROTOCOL.json").read_text())
    check("seed_list", protocol["qualification_seeds"] == [3301, 3302, 3303]
          == [x["seed"] for x in controller["seeds"]])
    check("controller_protocol", start["protocol"] == protocol)
    layer, _ = model.modules()
    reference = layer.reference()
    original_boundary = reference.boundary
    setup_counts = {"inverse_calls": 3, "scalar_forward_roundtrips": 0, "scalar_root_iterations": 0}

    def counted_boundary(*positional, **keyword):
        value = original_boundary(*positional, **keyword)
        setup_counts["scalar_forward_roundtrips"] += 1
        setup_counts["scalar_root_iterations"] += value["iterations"]
        return value

    reference.boundary = counted_boundary
    try:
        template, _, _, _ = fixture_module.fixture()
    finally:
        reference.boundary = original_boundary
    template["Z"][:] = 0.
    template = with_parameters(template, protocol["initial_parameters"][0])
    check("setup_three_roundtrips", setup_counts["scalar_forward_roundtrips"] == 3)
    teacher = with_parameters(template, protocol["teacher_parameters"])
    scale = float(protocol["loss_scale"])

    def raw_loss(prediction, target):
        residual = np.asarray(prediction) - np.asarray(target)
        return float(np.mean(np.square(residual)) / (2 * scale * scale))

    def replay(config, arrays, split, gradient=False, feedback=True):
        count, steps = arrays[split + "_u"].shape[:2]
        denominator = scale * scale * count * steps * 2
        counts, values = empty_counts(), {k: [] for k in ("prediction", "boundary", "mass", "x", "e")}
        grad = np.zeros(5)
        for i in range(count):
            trace = model.forward(config, arrays[split + "_u"][i],
                                  arrays[split + "_x0"][i], arrays[split + "_b0"][i])
            counts["forward_trajectories"] += 1
            add_counts(counts, trace["counts"])
            for key, trace_key in (("prediction", "e"), ("boundary", "b"), ("mass", "mass"), ("x", "x"), ("e", "e")):
                values[key].append(trace[trace_key][:, 1:] if key == "prediction" else trace[trace_key])
            if gradient:
                ebar = np.zeros_like(trace["e"])
                ebar[:, 1:] = (trace["e"][:, 1:] - arrays[split + "_target"][i]) / denominator
                reverse = model.reverse(trace, np.zeros(trace["x"].shape[1]), np.zeros(3), ebar, include_feedback=feedback)
                counts["reverse_trajectories"] += 1
                add_counts(counts, reverse["counts"])
                grad += np.array([reverse["W"][1, 0], reverse["W"][2, 1], reverse["H"][0, 0],
                                  reverse["channels"][2, 0], reverse["channels"][2, 1]])
        values = {k: np.stack(v) for k, v in values.items()}
        return {**values, "loss": raw_loss(values["prediction"], arrays[split + "_target"]), "gradient": grad, "counts": counts}

    for seed in protocol["qualification_seeds"]:
        clock, tag = time.perf_counter(), "seed_" + str(seed)
        directory = original / tag
        summary = json.loads((directory / "summary.json").read_text())
        record = json.loads((original / (tag + ".execution.json")).read_text())
        manifest = json.loads((directory / "source_manifest.json").read_text())
        with np.load(directory / "arrays.npz", allow_pickle=False) as loaded:
            arrays = {k: loaded[k].copy() for k in loaded.files}
        check(tag + ":manifest", manifest == {"mode": "qualification", "files": published["files"], "published_manifest": published})
        check(tag + ":protocol", summary["protocol"] == protocol and summary["seed"] == seed and summary["mode"] == "qualification")
        check(tag + ":template_config", serial(template) == summary["template_config"])
        check(tag + ":teacher_config", serial(teacher) == summary["teacher_config"])
        check(tag + ":learner_keys", summary["learner_observation_keys"] == ["u", "x0", "b0", "target"])
        check(tag + ":finite_float64_arrays", all(a.dtype == np.float64 and np.isfinite(a).all() for a in arrays.values()))
        check(tag + ":execution_record", record == next(x for x in controller["seeds"] if x["seed"] == seed) and record["exit_code"] == 0)
        check(tag + ":two_attempts", len(summary["attempts"]) == 2)
        for split in ("train", "heldout"):
            n, steps = protocol[split + "_trajectories"], protocol[split + "_steps"]
            check(tag + ":target_shape:" + split, arrays[split + "_target"].shape == (n, steps, 2))
            check(tag + ":target_is_event_readout:" + split,
                  np.array_equal(arrays[split + "_target"], arrays[split + "_teacher_e"][:, :, 1:]))
            states = arrays[split + "_teacher_x"]
            teacher_mass = np.stack([states[:, :, a:b].sum(axis=2) for a, b in ((0, 6), (6, 13), (13, 21))], axis=2)
            check(tag + ":teacher_positive_mass:" + split, states.min() >= 0 and
                  np.max(np.abs(teacher_mass - 1)) <= protocol["mass_tolerance"])
            computed = replay(teacher, arrays, split)
            for key in ("x", "e", "boundary"):
                original_key = "b" if key == "boundary" else key
                close(tag + ":teacher_replay:" + split + ":" + key, computed[key], arrays[split + "_teacher_" + original_key])
            compare_counts(tag + ":generation:" + split, computed["counts"], summary["generation_counts"][split])
        baseline, gradient_counts = {}, empty_counts()
        for split in ("train", "heldout"):
            raw = raw_loss(arrays["baseline_" + split + "_prediction"], arrays[split + "_target"])
            close(tag + ":raw_baseline_loss:" + split, raw, summary["baseline_" + split + "_loss"], rtol=32*np.finfo(float).eps, atol=1e-40)
            baseline[split] = replay(template, arrays, split, gradient=(split == "train"))
            close(tag + ":baseline_prediction:" + split, baseline[split]["prediction"], arrays["baseline_" + split + "_prediction"])
            add_counts(gradient_counts, baseline[split]["counts"])
        difference_step = protocol["gradient_difference_step"]
        finite_difference, finite_difference_values = [], []
        initial = np.asarray(protocol["initial_parameters"][0])
        for j in range(5):
            shift = np.zeros(5)
            shift[j] = difference_step
            pair = [replay(with_parameters(template, initial + sign*shift), arrays, "train") for sign in (1, -1)]
            finite_difference.append((pair[0]["loss"] - pair[1]["loss"]) / (2*difference_step))
            finite_difference_values.append([p["loss"] for p in pair])
            for p in pair:
                add_counts(gradient_counts, p["counts"])
        detached = replay(template, arrays, "train", gradient=True, feedback=False)
        add_counts(gradient_counts, detached["counts"])
        reported_grad = summary["gradient_check"]
        close(tag + ":analytic_gradient", baseline["train"]["gradient"], reported_grad["analytic"])
        close(tag + ":finite_difference", finite_difference, reported_grad["finite_difference"], rtol=2e-8, atol=3e-11)
        close(tag + ":detached_gradient", detached["gradient"], reported_grad["detached_feedback_negative_control"])
        original_grad_error = float(np.max(np.abs(np.asarray(reported_grad["analytic"]) - reported_grad["finite_difference"])))
        close(tag + ":reported_gradient_error", original_grad_error, reported_grad["max_absolute_error"], rtol=0., atol=0.)
        replay_grad_error = float(np.max(np.abs(baseline["train"]["gradient"] - finite_difference)))
        check(tag + ":replayed_gradient_gate", replay_grad_error <= protocol["gradient_absolute_tolerance"], observed=replay_grad_error)
        compare_counts(tag + ":gradient_check", gradient_counts, reported_grad["counts"])
        heldout_counts, before, attempted = empty_counts(), [], []
        lower, upper = np.asarray(protocol["bounds"]).T
        for index, attempt in enumerate(summary["attempts"]):
            label = tag + ":attempt_" + str(index)
            pre = json.loads((directory / ("attempt_" + str(index) + "_before_heldout.json")).read_text())
            additions = {"heldout_loss", "train_reduction", "heldout_reduction", "heldout_mass_error"}
            check(label + ":before_heldout_record", pre == {k: v for k, v in attempt.items() if k not in additions})
            before.append(pre)
            check(label + ":initial_parameters", attempt["index"] == index and attempt["initial_parameters"] == protocol["initial_parameters"][index])
            check(label + ":history_evaluation_count", len(attempt["history"]) == attempt["optimizer_function_evaluations"])
            check(label + ":history_time_monotonic", all(0 <= x["elapsed_seconds"] <= attempt["seconds"] for x in attempt["history"]) and
                  all(x["elapsed_seconds"] <= y["elapsed_seconds"] for x, y in zip(attempt["history"], attempt["history"][1:])))
            counts, history = empty_counts(), []
            for j, item in enumerate(attempt["history"]):
                parameters = np.asarray(item["parameters"])
                check(label + ":history_bounds:" + str(j), np.isfinite(parameters).all() and np.all(parameters >= lower) and np.all(parameters <= upper))
                result = replay(with_parameters(template, parameters), arrays, "train", gradient=True)
                add_counts(counts, result["counts"])
                close(label + ":history_loss:" + str(j), result["loss"], item["loss"], rtol=2e-9, atol=1e-18)
                close(label + ":history_gradient:" + str(j), result["gradient"], item["gradient"])
                history.append({"parameters": parameters, "loss": result["loss"], "gradient": result["gradient"], "counts": result["counts"]})
            final_parameters = np.asarray(attempt["parameters"])
            check(label + ":final_bounds", np.isfinite(final_parameters).all() and np.all(final_parameters >= lower) and np.all(final_parameters <= upper))
            losses = {}
            for split in ("train", "heldout"):
                array_prefix = "attempt_" + str(index) + "_" + split
                losses[split] = raw_loss(arrays[array_prefix + "_prediction"], arrays[split + "_target"])
                close(label + ":raw_final_loss:" + split, losses[split], attempt[split + "_loss"], rtol=32*np.finfo(float).eps, atol=1e-40)
                result = replay(with_parameters(template, final_parameters), arrays, split, gradient=(split == "train"))
                add_counts(counts if split == "train" else heldout_counts, result["counts"])
                for key in ("prediction", "boundary", "mass"):
                    close(label + ":final_replay:" + split + ":" + key, result[key], arrays[array_prefix + "_" + key])
                    replay_arrays[tag + "_" + array_prefix + "_" + key] = result[key]
                if split == "train":
                    close(label + ":final_train_gradient", result["gradient"], attempt["final_train_gradient"])
            compare_counts(label + ":training", counts, attempt["counts"])
            mass_error = float(np.max(np.abs(arrays["attempt_" + str(index) + "_heldout_mass"] - 1)))
            close(label + ":heldout_mass_error", mass_error, attempt["heldout_mass_error"], rtol=0., atol=0.)
            reductions = {split: summary["baseline_" + split + "_loss"] / max(losses[split], np.finfo(float).tiny) for split in losses}
            for split, reduction in reductions.items():
                close(label + ":loss_reduction:" + split, reduction, attempt[split + "_reduction"], rtol=32*np.finfo(float).eps, atol=0.)
            write_json(out / (tag + "_attempt_" + str(index) + "_history_replay.json"), history)
            attempted.append({"index": index, "losses": losses, "reductions": reductions,
                              "heldout_mass_error": mass_error, "counts": counts, "seconds_recorded": attempt["seconds"]})
        compare_counts(tag + ":verification", heldout_counts, summary["verification_counts"])
        selected = min(range(len(before)), key=lambda i: before[i]["train_loss"])
        check(tag + ":training_only_selection", selected == summary["selected_attempt"] == record["selected_attempt"])
        winner = attempted[selected]
        scientific_pass = (original_grad_error <= protocol["gradient_absolute_tolerance"] and
                           winner["reductions"]["train"] >= protocol["minimum_train_loss_reduction"] and
                           winner["reductions"]["heldout"] >= protocol["minimum_heldout_loss_reduction"] and
                           winner["heldout_mass_error"] <= protocol["mass_tolerance"])
        check(tag + ":scientific_pass", scientific_pass == summary["passed"] == record["scientific_pass"] and scientific_pass)
        charged_seconds = summary["generation_seconds"] + reported_grad["seconds"] + sum(a["seconds"] for a in summary["attempts"]) + summary["verification_seconds"]
        check(tag + ":charged_timings", 0 <= charged_seconds <= summary["science_and_persistence_seconds"] <= record["process_wall_seconds"])
        charged_counts = empty_counts()
        for counts in [*summary["generation_counts"].values(), reported_grad["counts"], summary["verification_counts"],
                       *[a["counts"] for a in summary["attempts"]]]:
            add_counts(charged_counts, counts)
        seeds.append({"seed": seed, "selected_attempt": selected, "attempts": attempted,
                      "original_gradient_error": original_grad_error, "replayed_gradient_error": replay_grad_error,
                      "finite_difference_replayed_loss_pairs": finite_difference_values,
                      "detached_gradient_difference_from_correct": float(np.max(np.abs(detached["gradient"] - baseline["train"]["gradient"]))),
                      "charged_trajectory_counts": charged_counts, "setup_counts_additionally_required": setup_counts,
                      "science_and_persistence_seconds_recorded": summary["science_and_persistence_seconds"],
                      "process_wall_seconds_recorded": record["process_wall_seconds"],
                      "component_seconds_recorded": charged_seconds, "review_seconds": time.perf_counter() - clock})
        print(json.dumps({"seed_reviewed": seed, "selected_attempt": selected, "scientific_pass": scientific_pass}), flush=True)
    check("controller_all_passed", controller["all_passed"] is True)
    check("controller_full_process_time", sum(s["process_wall_seconds_recorded"] for s in seeds) <= controller["controller_science_seconds"])
    check("originals_unchanged", originals_before == file_records(original) and digest(args.archive) == archive_hash)
    np.savez_compressed(out / "REPLAY_ARRAYS.npz", **replay_arrays)
    report = {"schema": "hcsn.qvi-dynamic.original-qualification-review.v1",
              "passed": all(c["passed"] for c in checks), "check_count": len(checks), "checks": checks,
              "source_commit": EXPECTED_COMMIT, "controller_source_commit": EXPECTED_CONTROLLER_COMMIT,
              "original_archive_sha256": archive_hash,
              "original_archive_bytes": args.archive.stat().st_size,
              "review_source_sha256": digest(out / "review_source.py"), "seeds": seeds,
              "scalar_root_iteration_replays": root_counts,
              "all_root_iteration_counts_equal": all(c["equal"] for c in root_counts),
              "controller_science_seconds_recorded": controller["controller_science_seconds"],
              "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
              "scope": "Three predeclared seeds, six retained attempts, noiseless model-matched event supervision of five parameters. No optimizer or RNG invoked by review.",
              "selection_note": "Only final training losses select between attempts. Frozen run_training.py computes baseline heldout loss before optimization; therefore this is not a claim of no heldout access before selection.",
              "numerical_note": "Raw loss arithmetic is independent; frozen model replay checks stored arrays and every history point within explicit binary64 interoperability tolerances. Scalar iteration-count equality is reported separately, not hidden by tolerances.",
              "cost_note": "All attempts and diagnostics are charged. Per original seed add three fixture inverses and their three scalar forward roundtrips to trajectory counters; times already include setup. Replay cost is additional and separately measured.",
              "review_wall_seconds_before_report": time.perf_counter() - started}
    write_json(out / "ROOT_QUALIFICATION_REVIEW.json", report)
    write_json(out / "REVIEW_FILES.json", {"files": file_records(out)})
    print(json.dumps({"passed": report["passed"], "checks": len(checks),
                      "root_iteration_counts_equal": report["all_root_iteration_counts_equal"],
                      "review_wall_seconds": time.perf_counter() - started}), flush=True)
    return 0 if report["passed"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-directory", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return audit(args)


if __name__ == "__main__":
    raise SystemExit(main())
