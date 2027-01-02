"""Constant-denominator Gaussian logits, sparse by output column."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from vendor_root_heat_cell import gaussian, margin_projection


@dataclass(frozen=True)
class Residual:
    centers: np.ndarray
    variance: float
    columns: np.ndarray
    coefficients: np.ndarray

    def evaluate(self, x, dtype="float64"):
        dt = np.dtype(dtype).type
        if dt not in (np.float32, np.float64):
            raise ValueError("only explicit F32/F64 replay")
        x = np.asarray(x, dtype=dt)
        centers = np.asarray(self.centers, dtype=dt)
        if x.ndim != 2 or centers.ndim != 2 or x.shape[1] != centers.shape[1]:
            raise ValueError("Gaussian input dimensions")
        start = time.perf_counter()
        diff = x[:, None, :] - centers[None, :, :]
        squared = np.sum(diff*diff, axis=2, dtype=dt)
        kernel = np.exp(-squared/(dt(2)*dt(self.variance)))
        kernel_wall = time.perf_counter()-start
        start = time.perf_counter()
        result = kernel @ np.asarray(self.coefficients, dtype=dt)
        matmul_wall = time.perf_counter()-start
        if kernel.dtype != np.dtype(dt) or result.dtype != np.dtype(dt) or not np.isfinite(result).all():
            raise ValueError("finite declared-dtype Gaussian replay")
        return result, {"kernel_wall_seconds": kernel_wall, "residual_matmul_wall_seconds": matmul_wall,
                        "kernel_dtype": str(kernel.dtype), "residual_dtype": str(result.dtype)}


class GeometryError(ValueError):
    def __init__(self, message, diagnostics):
        super().__init__(message)
        self.diagnostics = diagnostics


def geometry(protected, edits, max_condition):
    p, e = np.asarray(protected, dtype=np.float64), np.asarray(edits, dtype=np.float64)
    if (p.ndim != 2 or e.ndim != 2 or p.shape[1] != e.shape[1] or len(e) < 1 or
            not np.isfinite(p).all() or not np.isfinite(e).all()):
        raise ValueError("finite compatible anchor matrices")
    centers = np.concatenate([p, e])
    if len(centers) < 2 or len(np.unique(centers, axis=0)) != len(centers):
        raise ValueError("distinct combined anchors required")
    differences = centers[:, None, :]-centers[None, :, :]
    squared = np.einsum("ijd,ijd->ij", differences, differences)
    pairs = squared[np.triu_indices(len(centers), 1)]
    variance = float(np.median(pairs)/2)
    if not np.isfinite(variance) or variance <= 0:
        raise ValueError("positive finite geometry-only variance")
    gram = gaussian(centers, centers, variance)
    gram = (gram+gram.T)*0.5
    values = np.linalg.eigvalsh(gram)
    condition = float(values[-1]/values[0]) if values[0] > 0 else None
    diagnostics = {"variance": variance, "unordered_pairs": len(pairs),
                   "minimum_pair_squared_distance": float(np.min(pairs)),
                   "maximum_pair_squared_distance": float(np.max(pairs)),
                   "minimum_eigenvalue": float(values[0]), "maximum_eigenvalue": float(values[-1]),
                   "condition_2": condition, "condition_limit": max_condition}
    if condition is None or not np.isfinite(condition) or condition > max_condition:
        raise GeometryError("Gram condition admission failed", diagnostics)
    return centers, variance, gram, diagnostics


def construct(protected, edits, parent_logits, target_ids, max_condition=1e12):
    centers, variance, gram, diagnostics = geometry(protected, edits, max_condition)
    parent_logits = np.asarray(parent_logits, dtype=np.float64)
    target_ids = np.asarray(target_ids)
    if parent_logits.ndim != 2 or len(parent_logits) != len(edits) or target_ids.shape != (len(edits),):
        raise ValueError("target logits and labels")
    projected = np.stack([margin_projection(row, int(y), 1.0) for row, y in zip(parent_logits, target_ids)])
    desired = projected-parent_logits
    columns = np.flatnonzero(np.any(desired != 0, axis=0)).astype("<i8")
    sparse_desired = desired[:, columns]
    rhs = np.zeros((len(centers), len(columns)), dtype=np.float64)
    rhs[len(protected):] = sparse_desired
    factor = np.linalg.cholesky(gram)
    coefficients = np.linalg.solve(factor.T, np.linalg.solve(factor, rhs))
    if not np.isfinite(coefficients).all():
        raise ValueError("nonfinite interpolation coefficients")
    residual = gram@coefficients-rhs
    diagnostics.update(active_columns=len(columns), stored_coefficient_scalars=int(coefficients.size),
                       max_abs_solve_residual=float(np.max(np.abs(residual), initial=0)),
                       coefficient_frobenius_norm=float(np.linalg.norm(coefficients)),
                       rkhs_column_norm_squared=np.sum(coefficients*(gram@coefficients), axis=0).tolist(),
                       projected_change_norm_per_target=np.linalg.norm(desired, axis=1).tolist(),
                       cholesky_calls=1, numpy_solve_calls=2)
    return Residual(centers, variance, columns, coefficients), sparse_desired, gram, rhs, diagnostics


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_model(model, directory, dtype, binding, block_columns=1024):
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    dtype = np.dtype(dtype)
    if dtype not in (np.dtype("<f4"), np.dtype("<f8")) or not 1 <= block_columns <= 1024:
        raise ValueError("saved dtype or block profile")
    manifest = {"schema": "hepta.constant-heat.sparse-residual.v1", "dtype": dtype.str,
                "anchors": len(model.centers), "dimension": model.centers.shape[1],
                "columns": len(model.columns), "binding": binding, "files": [], "blocks": []}
    def save(name, value):
        path = directory/name
        np.save(path, value, allow_pickle=False)
        if path.stat().st_size > 3*1024*1024:
            raise ValueError("saved file exceeds declared 3 MiB cap")
        manifest["files"].append({"file": name, "bytes": path.stat().st_size,
                                  "sha256": file_sha(path), "shape": list(value.shape), "dtype": value.dtype.str})
    save("centers.npy", np.asarray(model.centers, dtype=dtype))
    save("variance.npy", np.asarray([model.variance], dtype=dtype))
    save("columns.npy", np.asarray(model.columns, dtype="<i8"))
    for start in range(0, len(model.columns), block_columns):
        end = min(start+block_columns, len(model.columns))
        name = "coefficients_%06d.npy" % start
        save(name, np.asarray(model.coefficients[:, start:end], dtype=dtype))
        manifest["blocks"].append({"file": name, "start": start, "end": end})
    (directory/"MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    return manifest


def load_model(directory, binding):
    directory = Path(directory)
    manifest = json.loads((directory/"MANIFEST.json").read_text())
    if manifest.get("schema") != "hepta.constant-heat.sparse-residual.v1" or manifest.get("binding") != binding:
        raise ValueError("saved model identity binding")
    dtype = np.dtype(manifest["dtype"])
    if dtype not in (np.dtype("<f4"), np.dtype("<f8")):
        raise ValueError("saved floating dtype")
    arrays = {}
    for record in manifest["files"]:
        name = record["file"]
        if Path(name).name != name or name in arrays:
            raise ValueError("saved file name")
        path = directory/name
        if path.stat().st_size != record["bytes"] or file_sha(path) != record["sha256"]:
            raise ValueError("saved file identity")
        value = np.load(path, allow_pickle=False)
        if list(value.shape) != record["shape"] or value.dtype.str != record["dtype"] or not np.isfinite(value).all():
            raise ValueError("saved shape, dtype or finiteness")
        arrays[name] = value
    centers, variance, columns = arrays["centers.npy"], arrays["variance.npy"], arrays["columns.npy"]
    n, d, s = manifest["anchors"], manifest["dimension"], manifest["columns"]
    if (centers.shape != (n, d) or centers.dtype != dtype or variance.shape != (1,) or variance.dtype != dtype or
            variance[0] <= 0 or columns.shape != (s,) or columns.dtype != np.dtype("<i8") or
            np.any(columns < 0) or np.any(columns >= binding["head_shape"][0]) or np.any(np.diff(columns) <= 0)):
        raise ValueError("saved model domain")
    position, blocks = 0, []
    expected_files = {"centers.npy", "variance.npy", "columns.npy"}
    for record in manifest["blocks"]:
        if record["start"] != position or not position < record["end"] <= s:
            raise ValueError("saved block coverage")
        value = arrays[record["file"]]
        if value.shape != (n, record["end"]-position) or value.dtype != dtype:
            raise ValueError("saved coefficient block")
        position = record["end"]
        expected_files.add(record["file"])
        blocks.append(value)
    if position != s or set(arrays) != expected_files:
        raise ValueError("exact saved block coverage")
    coefficients = np.concatenate(blocks, axis=1) if blocks else np.empty((n, 0), dtype=dtype)
    for value in (centers, columns, coefficients):
        value.flags.writeable = False
    return Residual(centers, float(variance[0]), columns, coefficients), manifest
