#!/usr/bin/env python3
"""Preparation only: syntax parsing, runtime metadata, static shape arithmetic.

It does not import the experiment, read numerical row contents, create features,
group rows, fit, factor, evaluate any objective, or launch a scientific process.
"""
from pathlib import Path
import ast
import contextlib
import hashlib
import io
import json
import math
import platform
import shutil
import sys
import time

import numpy as np
import numpy._core._multiarray_umath as numpy_core
import numpy.linalg._umath_linalg as numpy_linalg


HERE = Path(__file__).resolve().parent
THEORY = Path("/tmp/hepta-feature-augmentation-theory-d01ae8c518bc-v1")
N = 2560


def pin(path):
    path = Path(path).resolve()
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def save(name, value):
    with (HERE/name).open("x") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def array(shape, dtype, dynamic=None):
    size = {"<f8": 8, "<u8": 8, "<i4": 4, "|i1": 1, "|b1": 1}[dtype]
    count = math.prod(shape)
    result = {"shape_upper": shape, "dtype": dtype, "elements_upper": count,
              "raw_bytes_upper": count*size}
    if dynamic:
        result["dynamic"] = dynamic
    return result


def main():
    wall = time.perf_counter()
    cpu = time.process_time()
    assert not (HERE/"execution-v1").exists()
    parsed = []
    for name in ("p15_saved_collocation_v1.py", "run_once_v1.py",
                 "prepare_implementation_metadata_v1.py"):
        path = HERE/name
        tree = ast.parse(path.read_text(), filename=str(path))
        parsed.append({"file": name, "ast_nodes": sum(1 for _ in ast.walk(tree)),
                       "top_level_functions": sum(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))
                                                  for x in tree.body),
                       "code_executed": False})
    feature = {
        "X": array([N, 8], "<f8"), "y": array([N], "<f8"),
        "input_words_u64": array([N, 8], "<u8"),
        "clipped_boundaries": array([N, 5], "<f8"),
        "clip_flags": array([N, 5], "|i1"), "Z": array([N, 15], "<f8"),
        "pair_order": array([15, 2], "|i1"), "alias_group_id": array([N], "<i4"),
        "alias_key_sorted_row_order": array([N], "<i4"),
    }
    projection = {
        "Q": array([N, 8], "<f8"), "R": array([8, 8], "<f8"),
        "Qt_y": array([8], "<f8"), "Qt_Z": array([8, 15], "<f8"),
        "old_projection_residual": array([N], "<f8"),
        "Z_perp": array([N, 15], "<f8"), "U": array([N, 15], "<f8"),
        "singular_values": array([15], "<f8"), "Vt": array([15, 15], "<f8"),
        "rank_mask": array([15], "|b1"),
        "svd_rhs_alpha": array([15], "<f8", "actual shape [rank], 0<=rank<=15"),
        "svd_divided_alpha": array([15], "<f8", "actual shape [rank], 0<=rank<=15"),
        "coefficients": array([23], "<f8"), "innovation": array([N], "<f8"),
        "prediction": array([N], "<f8"), "residual": array([N], "<f8"),
    }
    ridge = {
        "target_mean_square": array([], "<f8"), "data_gram": array([23, 23], "<f8"),
        "data_rhs": array([23], "<f8"), "Q_full": array([23, 23], "<f8"),
        "target_full": array([23], "<f8"), "fixed_anchor": array([8], "<f8"),
        "fixed_old_scales": array([8], "<f8"),
        "base_coefficients": array([4, 8], "<f8"),
        "augmented_coefficients": array([4, 23], "<f8"),
        "base_prediction": array([4, N], "<f8"), "base_residual": array([4, N], "<f8"),
        "augmented_prediction": array([4, N], "<f8"),
        "augmented_residual": array([4, N], "<f8"),
        "base_success": array([4], "|b1"), "augmented_success": array([4], "|b1"),
        "anchor_prediction": array([N], "<f8"), "anchor_residual": array([N], "<f8"),
    }
    for mask, m in enumerate((8, 7, 7, 6)):
        prefix = f"mask_{mask}_"
        ridge.update({
            prefix+"active": array([8-m], "|i1"), prefix+"free": array([m], "|i1"),
            prefix+"H_free": array([m, m], "<f8"), prefix+"K_free": array([m, 15], "<f8"),
            prefix+"reduced_b": array([m], "<f8"), prefix+"reduced_d": array([15], "<f8"),
            prefix+"L_old": array([m, m], "<f8"),
            prefix+"solved_old_rhs_and_K": array([m, 16], "<f8"),
            prefix+"Schur": array([15, 15], "<f8"), prefix+"Schur_rhs": array([15], "<f8"),
            prefix+"L_schur": array([15, 15], "<f8"),
        })
    per_cell = {"FEATURES.npz": feature, "PROJECTION.npz": projection, "RIDGE.npz": ridge}
    by_file = {key: sum(e["raw_bytes_upper"] for e in entries.values())
               for key, entries in per_cell.items()}
    save("OUTPUT_SHAPES.json", {
        "schema": "hepta.p15.output-shape-budget.v1", "scientific_arrays_created": False,
        "cell_ids": [4, 5, 6, 7], "per_cell_npz_arrays": per_cell,
        "per_cell_npz_raw_bytes_upper": by_file,
        "all_four_cells_npz_raw_bytes_upper": 4*sum(by_file.values()),
        "array_count_full_execution": 4*sum(len(x) for x in per_cell.values()),
        "npz_archive_count": 12, "npz_compressed": False,
        "per_cell_json": ["ALIAS_GROUPS.json", "PROJECTION.json",
                          "CANDIDATES.json", "EXACT_OBJECTIVES.json"],
        "nominal_files_including_launcher_and_both_manifests": 44,
        "variable_json": {
            "alias_groups": "all G groups, G<=10240 total; exact numerator/denominator text",
            "candidate_records": "32 base/augmented faces plus four selections, no extra lambda",
            "exact_objectives": "four vectors per cell; operands retained, residual stream digest",
            "progress_and_accounting": "actual operation records and phase snapshots",
        },
        "total_directory_postcheck_bytes": 32*1024**2,
        "startup_minimum_free_bytes": 256*1024**2,
        "failure_policy": "preserve all actual/partial arrays; no output deletion or retries",
        "shape_scope": "upper bound for two rank-dependent arrays; missing failed phases stay missing",
    })
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        np.show_config()
    runtime_files = {
        Path(sys.executable).resolve(), Path(np.__file__).resolve(),
        Path(numpy_core.__file__).resolve(), Path(numpy_linalg.__file__).resolve(),
    }
    library_dir = Path(np.__file__).resolve().parent.parent/"numpy.libs"
    if library_dir.is_dir():
        runtime_files.update(p.resolve() for p in library_dir.iterdir() if p.is_file())
    runtime = [pin(path) for path in sorted(runtime_files)]
    save("ENVIRONMENT_SNAPSHOT.json", {
        "schema": "hepta.p15.environment-preparation.v1",
        "python_version": platform.python_version(), "numpy_version": np.__version__,
        "scipy_used": False, "machine": platform.machine(), "byteorder": sys.byteorder,
        "python_executable_realpath": str(Path(sys.executable).resolve()),
        "platform": platform.platform(), "numpy_show_config": captured.getvalue(),
        "runtime_files": runtime,
        "metadata_only": True, "numpy_arrays_created_by_this_script": 0,
        "linear_algebra_calls": 0, "scientific_execution_started": False,
    })
    theory_freeze = json.loads((THEORY/"FREEZE.json").read_text())
    external = [pin(THEORY/"FREEZE.json")]
    for entry in theory_freeze["files"]:
        current = pin(THEORY/entry["path"])
        assert current["bytes"] == entry["bytes"] and current["sha256"] == entry["sha256"]
        external.append(current)
    external.extend(runtime)
    save("EXTERNAL_INPUT_BINDINGS.json", {
        "schema": "hepta.p15.external-bindings.v1",
        "files": external, "theory_files": 27, "runtime_files": len(runtime),
        "row_data_operation": "hash and identity only; values not parsed by preparation",
    })
    save("STATIC_PREPARATION_RECEIPT.json", {
        "schema": "hepta.p15.static-preparation-receipt.v1", "exit_code": 0,
        "source_syntax_only": parsed, "scientific_execution_started": False,
        "feature_generation_calls": 0, "grouping_calls": 0, "qr_svd_cholesky_calls": 0,
        "model_calls": 0, "objective_evaluations": 0,
        "execution_directory_exists": (HERE/"execution-v1").exists(),
        "wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu,
        "free_tmp_bytes_at_preparation": shutil.disk_usage(HERE).free,
        "free_workspace_bytes_at_preparation": shutil.disk_usage("/workspace").free,
    })
    print(json.dumps({"prepared": True, "science_runs": 0, "external_files": len(external),
                      "npz_raw_bytes_upper": 4*sum(by_file.values())}))


if __name__ == "__main__":
    main()
