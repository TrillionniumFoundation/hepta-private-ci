"""One frozen constant-heat candidate on old Pythia hidden captures."""
import os
import time
MODULE_START = time.perf_counter()
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import resource
import sys
import traceback
import warnings
import numpy as np
import threadpoolctl
from threadpoolctl import threadpool_info, threadpool_limits
import constant_heat
import head_io
import replay_metrics
import vendor_root_heat_cell
from constant_heat import construct, file_sha, load_model, save_model
from head_io import load_parent, raw_sha
from replay_metrics import replay


def write_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")
    temporary.replace(path)


def verify_frozen(root):
    manifest = json.loads((root/"FROZEN_MANIFEST.json").read_text())
    for record in manifest["files"]:
        path = root/record["path"]
        if path.stat().st_size != record["bytes"] or file_sha(path) != record["sha256"]:
            raise ValueError("frozen file changed: "+record["path"])
    for module in (constant_heat, head_io, replay_metrics, vendor_root_heat_cell):
        if Path(module.__file__).resolve() != (root/(module.__name__+".py")).resolve():
            raise ValueError("actual imported source path")
    return file_sha(root/"FROZEN_MANIFEST.json")


def input_data(root, protocol):
    for name, expected in protocol["inputs"].items():
        path = root/name
        if path.stat().st_size != expected["bytes"] or file_sha(path) != expected["sha256"]:
            raise ValueError("original captured input identity")
    with np.load(root/"input/NULLSPACE.npz", allow_pickle=False) as z:
        p, e = z["protection_hidden"], z["target_hidden"]
    with np.load(root/"input/FIT_OBSERVATIONS.npz", allow_pickle=False) as z:
        fit = {k: z[k] for k in z.files}
    with np.load(root/"input/OBSERVED_INPUTS.npz", allow_pickle=False) as z:
        diagnostic = {k: z[k] for k in z.files}
    if p.shape != (32, 128) or e.shape != (8, 128):
        raise ValueError("fixed 32/8 anchor shapes")
    if not all(np.array_equal(x, x.astype("<f4").astype("<f8")) for x in (p, e)):
        raise ValueError("anchors differ from captured F32 values")
    if fit["hidden"].shape != (256, 128) or diagnostic["hidden"].shape != (128, 128):
        raise ValueError("fixed old panel sizes")
    if any(x["hidden"].dtype != np.dtype("<f4") or not np.isfinite(x["hidden"]).all() for x in (fit, diagnostic)):
        raise ValueError("captured panel dtype")
    targets = np.asarray(protocol["construction"]["target_tokens"], dtype=np.int64)
    if not np.array_equal(fit["solution"], targets):
        raise ValueError("requested target identity")
    overlap = np.intersect1d(fit["source_article_index"], diagnostic["source_article_index"])
    if len(overlap):
        raise ValueError("old fit/diagnostic source article overlap")
    for data, count in ((fit, 128), (diagnostic, 64)):
        ids, counts = np.unique(data["article_index"], return_counts=True)
        if len(ids) != count or np.any(counts != 2):
            raise ValueError("original two-row article grouping")
    panels = {"target": (e, targets, None), "protection": (p, None, None),
              "old_fit": (fit["hidden"], fit["labels"], fit["article_index"]),
              "old_diagnostic": (diagnostic["hidden"], diagnostic["labels"], diagnostic["article_index"])}
    admission = {"fit_unique_source_articles": len(np.unique(fit["source_article_index"])),
                 "diagnostic_unique_source_articles": len(np.unique(diagnostic["source_article_index"])),
                 "source_article_overlap": overlap.tolist(), "anchors_exact_f32": True,
                 "diagnostic_is_fresh_holdout": False}
    return p, e, targets, panels, admission


def run(root, existing_parent=None):
    wall, cpu = time.perf_counter(), time.process_time()
    source_hash = verify_frozen(root)
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    protocol_hash = file_sha(root/"PROTOCOL.json")
    output = Path.cwd()/"pythia_heat_cell_first_run"
    with (Path.cwd()/"PYTHIA_SCIENCE_STARTED.json").open("x") as f:
        json.dump({"protocol_sha256": protocol_hash, "started_utc": datetime.now(timezone.utc).isoformat()}, f)
    output.mkdir(exist_ok=False)
    report = {"schema": "hepta.pythia-constant-heat.result.v2", "status": "running",
              "protocol_sha256": protocol_hash, "frozen_manifest_sha256": source_hash,
              "started_utc": datetime.now(timezone.utc).isoformat(), "protocol": protocol,
              "candidate_constructions": 0, "backbone_executions": 0, "autoregressive_generations": 0,
              "environment": {"python": sys.version, "numpy": np.__version__, "threadpoolctl": threadpoolctl.__version__,
                              "platform": platform.platform()}, "replays": {}, "warnings": []}
    write_json(output/"checkpoint.json", report)
    exit_code = 1
    try:
        with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
            warnings.simplefilter("always")
            report["environment"]["threadpools"] = threadpool_info()
            if any(p["num_threads"] != 1 for p in report["environment"]["threadpools"]):
                raise RuntimeError("single-CPU thread admission")
            deadline = wall+protocol["runtime"]["science_wall_seconds"]
            p, e, targets, panels, report["input_admission"] = input_data(root, protocol)
            head, report["parent_load"] = load_parent(protocol["parent"], existing_parent)
            parent_hash_before = raw_sha(head)
            write_json(output/"checkpoint.json", report)
            if time.perf_counter() > deadline:
                raise TimeoutError("science deadline after parent admission")
            construction_start = time.perf_counter()
            parent_target_logits = e@head.astype(np.float64).T
            report["candidate_constructions"] = 1
            model, desired, gram, rhs, details = construct(p, e, parent_target_logits, targets,
                                                         protocol["construction"]["maximum_condition_2"])
            report["construction"] = details
            report["construction_wall_seconds"] = time.perf_counter()-construction_start
            np.save(output/"Gram.npy", gram, allow_pickle=False)
            rhs_blocks = []
            for start in range(0, len(model.columns), 1024):
                name = "RHS_%06d.npy" % start
                np.save(output/name, rhs[:, start:start+1024], allow_pickle=False)
                rhs_blocks.append({"file": name, "start": start, "end": min(start+1024, len(model.columns)),
                                   "sha256": file_sha(output/name)})
            report["rhs_blocks"] = rhs_blocks
            binding = {"protocol": protocol_hash, "parent_f32_raw_sha256": parent_hash_before,
                       "source_manifest": source_hash, "head_shape": protocol["parent"]["head_shape"],
                       "denominator": "constant_one"}
            report["saved_binding"] = binding
            saved = {}
            for name, dtype in (("saved_f64", "<f8"), ("saved_f32", "<f4")):
                save_model(model, output/name, dtype, binding)
                loaded, manifest = load_model(output/name, binding)
                if (not np.array_equal(loaded.centers, model.centers.astype(dtype)) or
                        not np.array_equal(loaded.coefficients, model.coefficients.astype(dtype)) or
                        loaded.variance != float(np.asarray(model.variance, dtype=dtype))):
                    raise ValueError("actual saved-byte readback differs")
                saved[name] = loaded
                report[name+"_storage"] = {"manifest_sha256": file_sha(output/name/"MANIFEST.json"),
                                           "bytes": sum(x["bytes"] for x in manifest["files"])+(output/name/"MANIFEST.json").stat().st_size,
                                           "coefficient_max_abs_rounding": float(np.max(np.abs(loaded.coefficients.astype(float)-model.coefficients), initial=0)),
                                           "all_saved_arrays_read_back": True}
            actual, anchor_cost = saved["saved_f64"].evaluate(e, "float64")
            report["saved_f64_target_max_abs_interpolation_residual"] = float(np.max(np.abs(actual-desired), initial=0))
            report["extra_anchor_residual_compute"] = anchor_cost
            write_json(output/"checkpoint.json", report)
            for mode in protocol["replay_modes"]:
                name = mode["name"]
                read_model = saved["saved_f64" if mode["saved_dtype"] == "<f8" else "saved_f32"]
                mode_output = output/name/"metrics" if name in saved else output/name
                mode_output.mkdir(exist_ok=False)
                report["replays"][name] = {}
                for panel, (hidden, labels, articles) in panels.items():
                    result, arrays = replay(hidden, labels, articles, head, read_model, mode["arithmetic"], deadline)
                    path = mode_output/(panel+"_rows.npz")
                    np.savez(path, **arrays)
                    result["per_row_file"] = str(path.relative_to(output))
                    result["per_row_file_sha256"] = file_sha(path)
                    report["replays"][name][panel] = result
                    write_json(output/"checkpoint.json", report)
            limits = protocol["checks"]
            f64, f32 = report["replays"]["saved_f64"], report["replays"]["saved_f32"]
            checks = {"f64_protected_logits": f64["protection"]["max_abs_logit_change"] <= limits["f64_max_protected_logit_change"],
                      "f64_target_interpolation": report["saved_f64_target_max_abs_interpolation_residual"] <= limits["f64_max_target_residual"],
                      "f64_target_margin": f64["target"]["candidate_min_target_margin"] >= limits["f64_min_target_margin"],
                      "f32_protected_logits": f32["protection"]["max_abs_logit_change"] <= limits["f32_max_protected_logit_change"],
                      "f32_target_margin": f32["target"]["candidate_min_target_margin"] >= limits["f32_min_target_margin"],
                      "f64_protected_argmax": f64["protection"]["argmax_changes"] == 0,
                      "f32_protected_argmax": f32["protection"]["argmax_changes"] == 0,
                      "parent_raw_bytes_unchanged": raw_sha(head) == parent_hash_before,
                      "frozen_source_inputs_unchanged": verify_frozen(root) == source_hash}
            if existing_parent is not None:
                checks["existing_parent_file_unchanged"] = file_sha(existing_parent) == report["parent_load"]["file_sha256"]
            report["checks"] = checks
            report["status"] = "completed_one_declared_candidate" if all(checks.values()) else "completed_with_anchor_or_integrity_failures"
            exit_code = 0 if all(checks.values()) else 2
    except Exception as exc:
        report.update(status="failed_preserved", exception={"type": type(exc).__name__, "message": str(exc),
                                                          "traceback": traceback.format_exc()})
        if hasattr(exc, "diagnostics"):
            report["failure_diagnostics"] = exc.diagnostics
    finally:
        if "caught" in locals():
            report["warnings"] = [{"category": type(x.message).__name__, "text": str(x.message)} for x in caught]
        if "head" in locals():
            report["parent_raw_sha256_after"] = raw_sha(head)
            report["parent_raw_bytes_unchanged_finally"] = raw_sha(head) == protocol["parent"]["raw_f32_sha256"]
        report["completed_utc"] = datetime.now(timezone.utc).isoformat()
        report["cost"] = {"wall_after_imports_seconds": time.perf_counter()-wall, "cpu_after_imports_seconds": time.process_time()-cpu,
                          "module_start_through_pre_result_seconds": time.perf_counter()-MODULE_START,
                          "peak_rss_linux_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          "artifact_bytes_before_result": sum(x.stat().st_size for x in output.rglob("*") if x.is_file()),
                          "scope": "admission, pinned head retrieval, single construction, both saves/readbacks, all three declared replays and metrics; excludes cloud router and archive collection"}
        oversized = [str(x.relative_to(output)) for x in output.rglob("*") if x.is_file() and x.stat().st_size > 3*1024*1024]
        report["oversized_artifacts_before_result"] = oversized
        if oversized:
            report["status"] = "artifact_size_failure_preserved"
            exit_code = 3
        write_json(output/"result.json", report)
        artifacts = [{"file": str(x.relative_to(output)), "bytes": x.stat().st_size, "sha256": file_sha(x)}
                     for x in sorted(output.rglob("*")) if x.is_file()]
        write_json(output/"ARTIFACTS.json", {"files": artifacts, "result_excludes_artifact_manifest_hash": True})
        print(json.dumps({"status": report["status"], "result": str(output/"result.json"), "cost": report["cost"]}))
    return exit_code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-head", type=Path, help="explicit existing read-only pinned F32 head; never written")
    arguments = parser.parse_args()
    sys.exit(run(Path(__file__).resolve().parent, arguments.parent_head))
