"""Read-only derivatives of original K3 parameters; no target decoding or fitting."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
TRAIN = BASE / "observability_train_controlled_v2/results"
ORIGINAL = BASE / "functional_block_K3_TRAIN_v1/results/ALL_PARAMETERS_AND_RESIDUALS.npz"
RECOVERED = BASE / "functional_block_K3_metadata_recovery_v1/results/RECOVERED_RESULTS.json"
PINS = {
    "train_manifest": "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e",
    "original_npz": "3a84c35e67d0441bed3a209701056c4dee833c8462db5de70809fb06f1c569d9",
    "recovered_json": "c743d06679b9032f60f3ca519997b5170ae494d0351f5b10a0a5ba129b5da585",
}


def write(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())


def checked(cost):
    began = time.perf_counter()

    def pin(path, expected):
        raw = path.read_bytes()
        cost["input_sha_bytes"] += len(raw)
        cost["input_sha_checks"] += 1
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("immutable_input_bytes")

    pin(TRAIN / "MANIFEST.json", PINS["train_manifest"])
    manifest = json.loads((TRAIN / "MANIFEST.json").read_text())
    pin(TRAIN / "TRAIN.npz", manifest["TRAIN.npz"])
    pin(ORIGINAL, PINS["original_npz"])
    pin(RECOVERED, PINS["recovered_json"])
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    cost["input_sha_seconds"] += time.perf_counter() - began


def close(actual, expected, name, tolerance=2e-10):
    error = float(np.max(np.abs(actual - expected)))
    bound = tolerance * (1 + float(np.max(np.abs(expected))))
    if not np.isfinite(error) or error > bound:
        raise ArithmeticError(name)
    return {"linf": error, "bound": bound}


def norm(value):
    return {"frobenius": float(np.sqrt(np.sum(value ** 2))), "linf": float(np.max(np.abs(value)))}


def gradients(z, s, dz, ds, lf, ls, b, a, c, residual, mesh, cost):
    began = time.perf_counter()
    terms = {key: [] for key in ("basis", "heads", "slow")}
    for x, slow, error, factor in ((z, s, residual, 2 / 512), (dz, ds, mesh, 20 / 256)):
        xe = np.einsum("npd,no->pdo", x, error)
        terms["basis"].append(factor * np.einsum("pdo,pko->dk", xe, a))
        terms["heads"].append(factor * np.einsum("dk,pdo->pko", b, xe))
        terms["slow"].append(factor * (slow.T @ error))
        cost["residual_fast_slow_contractions"] += 2
        cost["residual_operand_positions_with_repetition"] += 2 * error.size
        cost["residual_contraction_scalar_multiplies"] += x.size * error.shape[1] + slow.size * error.shape[1]
    product = np.einsum("dk,pko->pdo", b, a)
    weighted = lf[..., None] ** 2 * product
    terms["basis"].append(2e-4 * np.einsum("pdo,pko->dk", weighted, a))
    terms["heads"].append(2e-4 * np.einsum("dk,pdo->pko", b, weighted))
    terms["slow"].append(2e-4 * ls[:, None] ** 2 * c)
    cost["parameter_gradient_contractions"] += 6
    cost["parameter_gradient_contraction_scalar_multiplies"] += 6 * 8 * 28 * 3 * 4
    cost["coefficient_products"] += 1
    cost["coefficient_product_scalar_multiplies"] += 8 * 28 * 3 * 4
    cost["gradient_points"] += 1
    cost["gradient_seconds"] += time.perf_counter() - began
    return terms, {key: sum(values) for key, values in terms.items()}, product


def main(args, cost, saved, rows):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    checked(cost)
    recovered = json.loads(RECOVERED.read_text())
    reads = []
    with ExitStack() as stack:
        archives = {"train": stack.enter_context(np.load(TRAIN / "TRAIN.npz", allow_pickle=False)),
            "original": stack.enter_context(np.load(ORIGINAL, allow_pickle=False))}

        def read(archive, key, shape):
            started = time.perf_counter()
            if archive == "train" and not key.endswith("__aligned"):
                raise ValueError("TRAIN_states_only")
            value = archives[archive][key]
            if value.shape != shape or value.dtype != np.dtype("float64") or not np.isfinite(value).all():
                raise ValueError("finite_original_FP64_shape")
            reads.append({"archive": archive, "key": key, "shape": list(shape), "dtype": str(value.dtype),
                "bytes": value.nbytes, "raw_sha256": hashlib.sha256(value.tobytes()).hexdigest(),
                "seconds": time.perf_counter() - started})
            cost["decoded_arrays"] += 1
            cost["decoded_bytes"] += value.nbytes
            return value

        for original_row in recovered["rows"]:
            prefix = f"{original_row['seed']}__{original_row['model']}"
            native = np.asarray([read("train", prefix + f"__{dt}__aligned", (64, 4, 226))
                for dt in ("0.025", "0.0125")])
            channel = read("original", prefix + "__frozen_units__channel", (28,))
            scale = read("original", prefix + "__frozen_units__full_scale", (226,))
            if np.any(channel <= 0) or np.any(scale <= 0):
                raise ValueError("positive_original_units")
            fast = native[..., :224].reshape(2, 256, 8, 28) / channel
            slow = native[..., -2:].reshape(2, 256, 2)
            z, s, dz, ds = fast.reshape(512, 8, 28), slow.reshape(512, 2), fast[0] - fast[1], slow[0] - slow[1]
            lf, ls = scale[:224].reshape(8, 28) / channel, scale[-2:]
            for tag in ("final", "step5_B_proposal"):
                stem = prefix + "__" + tag

                def get(key, shape):
                    return read("original", stem + "__" + key, shape)

                b, a, c = get("basis", (28, 3)), get("heads", (8, 3, 4)), get("slow", (2, 4))
                residual, mesh = get("data_residual_q", (512, 4)), get("mesh_prediction_q", (256, 4))
                cost["decoded_label_derived_residual_positions"] += residual.size + mesh.size
                terms, total, product = gradients(z, s, dz, ds, lf, ls, b, a, c, residual, mesh, cost)
                checks = {"products": close(product, get("coefficients", (8, 28, 4)), "exact_coefficient_product"),
                    "slow": close(c, get("slow_head", (2, 4)), "same_saved_slow")}
                if tag == "final":
                    observed = np.vstack((total["heads"].reshape(24, 4), total["slow"]))
                    reference = 2 * read("original", prefix + "__step6_A_solver__stationarity", (26, 4))
                    checks["final_A_crosscheck"] = close(observed, reference, "final_A_derivative")
                    checks["orthogonality"] = close(b.T @ b, np.eye(3), "final_Q_orthogonality", 2e-12)
                    horizontal = total["basis"] - b @ (b.T @ total["basis"])
                    saved[stem + "__horizontal_basis_gradient"] = horizontal
                    checks["gauge_identity"] = close(b.T @ total["basis"],
                        np.einsum("pko,plo->kl", total["heads"], a), "same_function_gauge")
                else:
                    observed = np.concatenate((total["basis"].ravel(), total["slow"].ravel()))
                    reference = 2 * read("original", prefix + "__step5_B_solver__stationarity", (92,))
                    checks["step5_B_crosscheck"] = close(observed, reference, "step5_B_derivative")
                summaries = {}
                for key, values in terms.items():
                    component_norms = [norm(value) for value in values]
                    denominator = sum(value["frobenius"] for value in component_norms)
                    summaries[key] = {**norm(total[key]), "data_mesh_ridge": component_norms,
                        "relative_cancellation_residual": norm(total[key])["frobenius"] / denominator if denominator else 0.0}
                    for label, value in zip(("data", "mesh", "ridge"), values, strict=True):
                        saved[stem + "__" + key + "__" + label] = value
                    saved[stem + "__" + key + "__total"] = total[key]
                rows.append({"seed": original_row["seed"], "model": original_row["model"], "point": tag,
                    "gradients": summaries, "checks": checks,
                    "horizontal_basis_gradient": norm(horizontal) if tag == "final" else None,
                    "original_J": original_row["final"]["J"] if tag == "final" else original_row["steps"][5]["proposal"]["J"]})
    if len(rows) != 16 or cost["gradient_points"] != 16:
        raise ValueError("complete_fixed_gradient_roster")
    checked(cost)
    np.savez_compressed(args.output / "GRADIENT_ARRAYS.npz", **saved)
    result = {"schema": "hepta.K3-read-only-joint-gradient.v1", "rows": rows, "cost": cost, "array_reads": reads,
        "gradient_array_index": [{"key": key, "shape": list(value.shape), "dtype": str(value.dtype), "bytes": value.nbytes,
            "raw_sha256": hashlib.sha256(value.tobytes()).hexdigest()} for key, value in saved.items()],
        "source_pins": PINS, "source_commit": args.source_commit, "new_fits": 0, "new_svd": 0, "new_qr": 0,
        "new_weights_formed": 0, "target_arrays_decoded": 0, "future_arrays_read": 0, "new_encoder_steps": 0,
        "original_job_state": "FAILED_EXIT_1_METADATA", "original_configuration_timings": "MISSING",
        "authority": "UNANCHORED", "utility": "HOLD", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "pid": os.getpid(), "python": sys.version, "numpy": np.__version__, "seconds": time.perf_counter() - began,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"rows": rows, "cost": cost, "seconds": result["seconds"], "pid": os.getpid(), "maxrss_kib": result["maxrss_kib"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    cost = {key: 0 for key in ("input_sha_bytes", "input_sha_checks", "input_sha_seconds", "decoded_arrays", "decoded_bytes",
        "residual_fast_slow_contractions", "residual_operand_positions_with_repetition", "residual_contraction_scalar_multiplies",
        "parameter_gradient_contractions", "parameter_gradient_contraction_scalar_multiplies", "coefficient_products",
        "coefficient_product_scalar_multiplies", "gradient_points", "gradient_seconds", "decoded_label_derived_residual_positions")}
    saved, rows = {}, []
    try:
        main(args, cost, saved, rows)
    except BaseException as error:
        if args.output.exists():
            np.savez_compressed(args.output / "PARTIAL_GRADIENT_ARRAYS.npz", **saved)
            write(args.output / "FAILURE.json", {"error": repr(error), "cost": cost, "rows": rows,
                "new_fits": 0, "future_arrays_read": 0, "pid": os.getpid()})
        raise
