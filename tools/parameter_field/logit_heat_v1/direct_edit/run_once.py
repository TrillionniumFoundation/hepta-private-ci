"""One frozen direct-edit experiment, with retained outcomes and saved readback."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np
from threadpoolctl import threadpool_limits
from heat_cell import HeatEdit, base_logits, gaussian, margin_projection, solve_edit


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def probabilities(logits):
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def metrics(logits, labels):
    shifted = logits - logits.max(axis=1, keepdims=True)
    nll = np.log(np.exp(shifted).sum(axis=1)) - shifted[np.arange(len(labels)), labels]
    return {"rows": len(labels), "correct": int(np.sum(logits.argmax(axis=1) == labels)),
            "accuracy": float(np.mean(logits.argmax(axis=1) == labels)), "mean_nll": float(np.mean(nll))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=Path(__file__).resolve().parent / "input")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.pft.append-heat-cell.result.v1", "status": "started", "stages": {},
              "python": sys.version, "platform": platform.platform(), "numpy": np.__version__}
    try:
        freeze = json.loads((here / "FREEZE.json").read_text())
        for relative, expected in freeze["files"].items():
            target = args.input_dir / relative[6:] if relative.startswith("input/") else here / relative
            if digest(target) != expected:
                raise RuntimeError("frozen input/source mismatch: " + relative)
        report["freeze_sha256"] = digest(here / "FREEZE.json")
        report["protocol"] = json.loads((here / "PROTOCOL.json").read_text())
        report["protocol_sha256"] = digest(here / "PROTOCOL.json")
        with np.load(args.input_dir / "frozen_data.npz", allow_pickle=False) as f:
            frozen = {key: f[key].copy() for key in f.files}
        with np.load(args.input_dir / "pixels.npz", allow_pickle=False) as f:
            train, test = f["train"].copy(), f["test"].copy()
        with np.load(args.input_dir / "same_gates_softmax.npz", allow_pickle=False) as f:
            coefficients = f["coefficients"].T.copy()
            if np.max(np.abs(f["intercept"])) != 0 or not np.array_equal(f["classes"], np.arange(10)):
                raise RuntimeError("parent parameter contract")
        centers, labels = frozen["centers"], frozen["train_labels"]
        with threadpool_limits(limits=1):
            tick = time.perf_counter()
            old_train = base_logits(train, centers, coefficients, 2.0)
            old_test = base_logits(test, centers, coefficients, 2.0)
            old_rounded_train = (frozen["train_gates"] / 2**24) @ coefficients
            old_rounded_test = (frozen["test_gates"] / 2**24) @ coefficients
            report["stages"]["parent_evaluation_seconds"] = time.perf_counter() - tick
            edits = np.flatnonzero(old_train.argmax(axis=1) != labels)[:20]
            if not len(edits):
                raise RuntimeError("no eligible edit anchors")
            edit_set = set(map(int, edits))
            protected = np.array([int(i) for label in range(10) for i in
                                  [i for i in np.flatnonzero(labels == label) if int(i) not in edit_set][:16]], dtype=np.int64)
            target_logits = np.array([margin_projection(old_train[i], int(labels[i]), 1.0) for i in edits])
            change = target_logits - old_train[edits]
            tick = time.perf_counter()
            cell = solve_edit(centers, train[protected], train[edits], change, width=2.0)
            report["stages"]["batch_solve_seconds"] = time.perf_counter() - tick
            report["batch_diagnostics"] = cell.diagnostics
            tick = time.perf_counter()
            middle = max(1, len(edits) // 2)
            first = solve_edit(centers, train[protected], train[edits[:middle]], change[:middle], width=2.0)
            if middle < len(edits):
                second = solve_edit(centers, train[np.concatenate([protected, edits[:middle]])], train[edits[middle:]],
                                    change[middle:] - first.evaluate(train[edits[middle:]]), width=2.0)
                sequential_train = first.evaluate(train) + second.evaluate(train)
                sequential_test = first.evaluate(test) + second.evaluate(test)
            else:
                sequential_train, sequential_test = first.evaluate(train), first.evaluate(test)
            report["stages"]["sequential_solve_and_evaluation_seconds"] = time.perf_counter() - tick
            results = {}
            for precision in ("float64", "float32"):
                dtype = np.dtype(precision)
                path = args.output_dir / ("candidate_" + precision + ".npz")
                np.savez(path, base_centers=centers.astype(dtype), base_coefficients=coefficients.astype(dtype),
                         numerator_centers=cell.numerator_centers.astype(dtype),
                         numerator_coefficients=cell.numerator_coefficients.astype(dtype), width=np.array(2.0, dtype=dtype))
                with np.load(path, allow_pickle=False) as saved:
                    saved_base_centers = saved["base_centers"].astype(np.float64)
                    saved_coefficients = saved["base_coefficients"].astype(np.float64)
                    readback = HeatEdit(saved_base_centers, saved["numerator_centers"].astype(np.float64),
                                        saved["numerator_coefficients"].astype(np.float64), float(saved["width"]), {})
                parent_train = base_logits(train, saved_base_centers, saved_coefficients, 2.0)
                parent_test = base_logits(test, saved_base_centers, saved_coefficients, 2.0)
                delta_train, delta_test = readback.evaluate(train), readback.evaluate(test)
                candidate_train, candidate_test = parent_train + delta_train, parent_test + delta_test
                masks = np.ones_like(candidate_train[edits], dtype=bool)
                masks[np.arange(len(edits)), labels[edits]] = False
                rivals = np.where(masks, candidate_train[edits], -np.inf).max(axis=1)
                old_correct = old_test.argmax(axis=1) == frozen["test_labels"]
                new_correct = candidate_test.argmax(axis=1) == frozen["test_labels"]
                results[precision] = {
                    "train": metrics(candidate_train, labels), "test": metrics(candidate_test, frozen["test_labels"]),
                    "edits_correct": int(np.sum(candidate_train[edits].argmax(axis=1) == labels[edits])),
                    "minimum_edit_margin": float(np.min(candidate_train[edits, labels[edits]] - rivals)),
                    "max_abs_target_logit_residual": float(np.max(np.abs(candidate_train[edits] - target_logits))),
                    "max_abs_protected_delta_logit_vs_same_precision_parent": float(np.max(np.abs(delta_train[protected]))),
                    "max_abs_protected_logit_change_vs_f64_parent": float(np.max(np.abs(candidate_train[protected] - old_train[protected]))),
                    "max_abs_protected_probability_change": float(np.max(np.abs(probabilities(candidate_train[protected]) - probabilities(old_train[protected])))),
                    "test_previously_wrong_now_correct": int(np.sum(new_correct & ~old_correct)),
                    "test_previously_correct_now_wrong": int(np.sum(old_correct & ~new_correct)),
                    "payload_bytes": path.stat().st_size, "payload_sha256": digest(path),
                    "accumulation": "float64 after loading the declared storage dtype"}
                if precision == "float64":
                    report["max_abs_sequential_batch_delta_difference"] = float(max(np.max(np.abs(delta_train - sequential_train)),
                                                                                       np.max(np.abs(delta_test - sequential_test))))
                    np.savez_compressed(args.output_dir / "observations.npz", edit_train_rows=edits, protected_train_rows=protected,
                                        target_logits=target_logits, old_train_logits=old_train, old_test_logits=old_test,
                                        candidate_train_logits=candidate_train, candidate_test_logits=candidate_test,
                                        train_labels=labels, test_labels=frozen["test_labels"], train_ids=frozen["train_ids"], test_ids=frozen["test_ids"])
            report.update({"continuous_parent": {"train": metrics(old_train, labels), "test": metrics(old_test, frozen["test_labels"])},
                           "rounded_parent": {"train": metrics(old_rounded_train, labels), "test": metrics(old_rounded_test, frozen["test_labels"])},
                           "continuous_vs_rounded_max_abs_logit_difference": float(max(np.max(np.abs(old_train - old_rounded_train)), np.max(np.abs(old_test - old_rounded_test)))),
                           "edits": len(edits), "protected": len(protected), "results": results})
        for relative, expected in freeze["files"].items():
            target = args.input_dir / relative[6:] if relative.startswith("input/") else here / relative
            if digest(target) != expected:
                raise RuntimeError("source/input changed during execution: " + relative)
        report["status"] = "completed"
    except Exception as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        report["cpu_seconds"] = time.process_time() - cpu_started
        (args.output_dir / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
