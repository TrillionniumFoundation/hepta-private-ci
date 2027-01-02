"""Replay one saved risk candidate in original desktop arithmetic; never refit."""
import os
import time
MODULE_START = time.perf_counter()
for _name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import sys
import traceback
sys.dont_write_bytecode = True
import numpy as np
from threadpoolctl import threadpool_limits, threadpool_info
import cache_io
import constant_heat
import head_io
import replay_metrics
import vendor_root_heat_cell
import gate_logic

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary.replace(path)


def verify_source():
    manifest = json.loads((ROOT / "FROZEN_MANIFEST.json").read_text())
    for item in manifest["files"]:
        path = ROOT / item["path"]
        if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise ValueError("frozen gate source mismatch: " + item["path"])
    for module in (cache_io, constant_heat, head_io, replay_metrics,
                   vendor_root_heat_cell, gate_logic):
        if Path(module.__file__).resolve() != ROOT / (module.__name__ + ".py"):
            raise ValueError("actual imported module identity")
    original = json.loads((ROOT / "ORIGINAL_SOURCE_MANIFEST.json").read_text())
    expected = {r["path"]: r["sha256"] for r in original["files"]}
    for name in ("constant_heat.py", "head_io.py", "replay_metrics.py", "vendor_root_heat_cell.py"):
        if sha(ROOT / name) != expected[name]:
            raise ValueError("original exact source changed")
    return sha(ROOT / "FROZEN_MANIFEST.json")


def upstream_admission(request, identities):
    result_file, request_file = request / "result.json", request / "REQUEST.json"
    result, binding = json.loads(result_file.read_text()), json.loads(request_file.read_text())
    record = {"request_sha256": sha(request_file), "result_sha256": sha(result_file),
              "coefficients_sha256": None, "accepted": False}
    if result.get("request_sha256") != record["request_sha256"]:
        raise ValueError("upstream result/request binding")
    expected = identities["upstream_source_manifest_sha256"]
    frozen = request / "source/FROZEN_MANIFEST.json"
    if sha(frozen) != expected or result.get("source_manifest_sha256") != expected:
        raise ValueError("upstream source freeze identity")
    if (binding.get("source_manifest_sha256") != expected or
            binding.get("cache_sha256") != identities["cache_npz_sha256"] or
            binding.get("cache_metadata_sha256") != identities["cache_metadata_sha256"]):
        raise ValueError("upstream frozen cache binding")
    for item in json.loads(frozen.read_text())["files"]:
        path = request / "source" / item["path"]
        if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise ValueError("upstream copied source changed")
    accepted = (result.get("status") == "numerical_candidate_accepted" and
                result.get("numerical_candidate_accepted") is True and
                result.get("optimizer", {}).get("success") is True and
                result.get("solver_calls") == 1)
    if not accepted:
        return record, None
    path = request / "COEFFICIENTS.npy"
    if sha(path) != result["output_array_sha256"]["COEFFICIENTS.npy"]:
        raise ValueError("unique upstream coefficient identity")
    coefficients = np.load(path, allow_pickle=False)
    if coefficients.shape != (40, 16) or coefficients.dtype != np.dtype("<f8") or not np.isfinite(coefficients).all():
        raise ValueError("upstream coefficient shape/dtype/finite")
    coefficients.flags.writeable = False
    record.update(accepted=True, coefficients_sha256=sha(path),
                  source_manifest_sha256=expected)
    return record, coefficients


def diagnostic_data(path, original, fit):
    expected = original["inputs"]["input/OBSERVED_INPUTS.npz"]
    if path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
        raise ValueError("fixed old diagnostic bytes")
    with np.load(path, allow_pickle=False) as archive:
        data = {k: archive[k].copy() for k in
                ("hidden", "labels", "article_index", "source_article_index")}
    if data["hidden"].shape != (128, 128) or data["hidden"].dtype != np.dtype("<f4"):
        raise ValueError("old diagnostic hidden profile")
    ids, counts = np.unique(data["article_index"], return_counts=True)
    if len(ids) != 64 or np.any(counts != 2) or data["source_article_index"].shape != (64,):
        raise ValueError("old diagnostic article map")
    if np.intersect1d(data["source_article_index"], fit["fit_source_article_index"]).size:
        raise ValueError("old diagnostic/fit source overlap")
    return data

def run(args):
    start, cpu = time.perf_counter(), time.process_time()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with (output / "STARTED.json").open("x") as handle:
        json.dump({"started_utc": datetime.now(timezone.utc).isoformat()}, handle)
    protocol = json.loads((ROOT / "GATE_PROTOCOL.json").read_text())
    identities = json.loads((ROOT / "PARENT_STREAMS.json").read_text())
    original = json.loads((ROOT / "ORIGINAL_PROTOCOL.json").read_text())
    report = {"schema": "hepta.fit-risk-saved-gate.result.v1", "status": "running",
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "selection_basis": "target+protection+fit",
              "old_diagnostic_used_for_eligibility": False,
              "coefficient_solves": 0, "projections": 0, "optimizations": 0,
              "backbone_calls": 0, "replays": {}, "saved": {},
              "diagnostic_status": "not_started", "head_calls_completed": 0}
    qualification, loaded, coefficients, head = None, {}, None, None
    source_hash, binding = None, None
    upstream = {"accepted": False}
    before = {}
    final_integrity = False
    exit_code = 1
    try:
        source_hash = verify_source()
        report["source_manifest_sha256"] = source_hash
        report["protocol_sha256"] = sha(ROOT / "GATE_PROTOCOL.json")
        if np.__version__ != identities["expected_numpy"]:
            raise ValueError("original desktop NumPy version required")
        upstream, coefficients = upstream_admission(args.optimizer_request.resolve(), identities)
        report["upstream"] = upstream
        if not upstream["accepted"]:
            report["status"] = "upstream_rejected_without_replay"
        else:
            cache = args.cache_dir.resolve()
            if (sha(cache / "CACHE_ARRAYS.npz") != identities["cache_npz_sha256"] or
                    sha(cache / "CACHE_METADATA.json") != identities["cache_metadata_sha256"]):
                raise ValueError("exact same optimizer cache bytes")
            arrays, metadata = cache_io.load_cache(cache, ROOT)
            before = {str(p): sha(p) for p in (
                cache / "CACHE_ARRAYS.npz", cache / "CACHE_METADATA.json",
                args.optimizer_request / "REQUEST.json",
                args.optimizer_request / "result.json",
                args.optimizer_request / "COEFFICIENTS.npy")}
            with threadpool_limits(limits=1):
                pools = threadpool_info()
                if any(pool["num_threads"] != 1 for pool in pools):
                    raise ValueError("single-thread replay")
                report["environment"] = {"python": sys.version, "numpy": np.__version__,
                                         "threadpools": pools}
                deadline = start + protocol["runtime"]["soft_wall_seconds"]
                head, receipt = head_io.load_parent(original["parent"], existing=args.parent_head)
                if receipt["file_sha256"] != identities["parent_npy_file_sha256"]:
                    raise ValueError("original parent NPY bytes")
                report["parent_load"] = receipt
                centers = np.concatenate([arrays["protected_hidden"], arrays["edit_hidden"]])
                model = constant_heat.Residual(centers, float(arrays["variance"][0]),
                                                arrays["active_columns"], coefficients)
                report["residual_assemblies"] = 1
                binding = {"protocol": report["protocol_sha256"],
                           "parent_f32_raw_sha256": metadata["parent_f32_raw_sha256"],
                           "source_manifest": source_hash, "head_shape": [50304, 128],
                           "denominator": "constant_one",
                           "upstream_result_sha256": upstream["result_sha256"],
                           "upstream_coefficients_sha256": upstream["coefficients_sha256"],
                           "cache_sha256": identities["cache_npz_sha256"]}
                report["saved_binding"] = binding
                for mode in protocol["modes"]:
                    name, dtype = mode["name"], mode["saved_dtype"]
                    constant_heat.save_model(model, output / name, dtype, binding)
                    saved, manifest = constant_heat.load_model(output / name, binding)
                    if (not np.array_equal(saved.centers, centers.astype(dtype)) or
                            not np.array_equal(saved.columns, arrays["active_columns"]) or
                            not np.array_equal(saved.coefficients, coefficients.astype(dtype)) or
                            saved.variance != float(np.asarray(model.variance, dtype=dtype))):
                        raise ValueError("saved-byte readback differs")
                    loaded[name] = saved
                    report["saved"][name] = {
                        "manifest_sha256": sha(output / name / "MANIFEST.json"),
                        "dtype": dtype, "all_saved_arrays_read_back": True,
                        "coefficient_max_abs_rounding": float(np.max(np.abs(
                            saved.coefficients.astype(float) - coefficients))),
                        "files": manifest["files"]}
                    (output / name / "metrics").mkdir()
                panels = {
                    "target": (arrays["edit_hidden"], arrays["edit_target_ids"], None),
                    "protection": (arrays["protected_hidden"], None, None),
                    "fit": (arrays["fit_hidden"], arrays["fit_labels"], arrays["fit_article_index"])}
                def one_replay(mode, panel, data):
                    report["active_replay"] = {"mode": mode["name"], "panel": panel}
                    values, rows = replay_metrics.replay(
                        *data, head, loaded[mode["name"]], mode["arithmetic"], deadline)
                    path = output / mode["name"] / "metrics" / (panel + "_rows.npz")
                    np.savez(path, **rows)
                    values["per_row_file"] = str(path.relative_to(output))
                    values["per_row_file_sha256"] = sha(path)
                    report["replays"].setdefault(mode["name"], {})[panel] = values
                    report["head_calls_completed"] += values["cost"]["head_calls"]
                    report["active_replay"] = None
                    write(output / "checkpoint.json", report)
                    return values
                for mode in protocol["modes"]:
                    for panel, data in panels.items():
                        one_replay(mode, panel, data)
                streams_ok = all(
                    report["replays"][m["name"]][p]["streamed_logit_hashes"]["parent_logits"] ==
                    identities["expected_parent_streams"][m["name"]]["old_fit" if p == "fit" else p]
                    for m in protocol["modes"] for p in panels)
                integrity = {
                    "parent_raw_bytes_unchanged": head_io.raw_sha(head) == original["parent"]["raw_f32_sha256"],
                    "parent_file_unchanged": sha(args.parent_head) == receipt["file_sha256"],
                    "frozen_source_unchanged": verify_source() == source_hash,
                    "cache_bytes_unchanged": all(sha(cache / n) == before[str(cache / n)]
                                                for n in ("CACHE_ARRAYS.npz", "CACHE_METADATA.json")),
                    "upstream_bytes_unchanged": all(sha(p) == h for p, h in before.items()),
                    "saved_bytes_readback": len(loaded) == 2,
                    "parent_streams_match": streams_ok,
                    "upstream_numerical_accepted": upstream["accepted"]}
                qualification = gate_logic.qualify(report["replays"], protocol, integrity)
                qualification["decided_utc"] = datetime.now(timezone.utc).isoformat()
                qualification["upstream"] = upstream
                qualification["saved_manifest_sha256"] = {
                    k: v["manifest_sha256"] for k, v in report["saved"].items()}
                write(output / "QUALIFICATION.json", qualification)
                report["qualification"] = qualification
                report["qualification_sha256"] = sha(output / "QUALIFICATION.json")
                report["diagnostic_status"] = "opening_after_qualification"
                write(output / "checkpoint.json", report)
                try:
                    diagnostic = diagnostic_data(args.old_diagnostic, original, arrays)
                    report["diagnostic_opened_after_qualification_sha256"] = report["qualification_sha256"]
                    for mode in protocol["modes"]:
                        values = one_replay(mode, "old_diagnostic",
                                            (diagnostic["hidden"], diagnostic["labels"], diagnostic["article_index"]))
                        expected = identities["expected_parent_streams"][mode["name"]]["old_diagnostic"]
                        if values["streamed_logit_hashes"]["parent_logits"] != expected:
                            raise ValueError("fixed old diagnostic parent stream mismatch")
                    report["diagnostic_status"] = "completed_not_used_for_eligibility"
                except Exception as exc:
                    report["diagnostic_status"] = "failed_preserved_not_used_for_eligibility"
                    report["diagnostic_exception"] = {"type": type(exc).__name__, "message": str(exc),
                                                      "traceback": traceback.format_exc()}
                final_integrity = (
                    head_io.raw_sha(head) == original["parent"]["raw_f32_sha256"] and
                    sha(args.parent_head) == receipt["file_sha256"] and
                    verify_source() == source_hash and
                    all(sha(p) == h for p, h in before.items()))
                for name, saved in report["saved"].items():
                    if sha(output / name / "MANIFEST.json") != saved["manifest_sha256"]:
                        final_integrity = False
                    for item in saved["files"]:
                        if sha(output / name / item["file"]) != item["sha256"]:
                            final_integrity = False
                report["final_integrity"] = final_integrity
                report["status"] = ("completed_gate_eligible" if qualification["eligible"] and final_integrity
                                    else "completed_gate_ineligible")
                if qualification["eligible"] and final_integrity and report["diagnostic_status"].startswith("failed"):
                    report["status"] = "gate_eligible_diagnostic_failure_preserved"
                exit_code = 0 if qualification["eligible"] and final_integrity else 2
    except Exception as exc:
        report.update(status="failed_preserved", exception={
            "type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()})

    finally:
        if head is not None:
            report["parent_raw_sha256_final"] = head_io.raw_sha(head)
            report["parent_raw_unchanged_final"] = (
                report["parent_raw_sha256_final"] == original["parent"]["raw_f32_sha256"])
        oversized = [str(p.relative_to(output)) for p in output.rglob("*")
                     if p.is_file() and p.stat().st_size > protocol["output_limits"]["max_artifact_bytes"]]
        if oversized:
            report["status"], exit_code = "artifact_size_failure_preserved", 3
        eligible = bool(qualification and qualification["eligible"] and final_integrity and not oversized)
        report.update(completed_utc=datetime.now(timezone.utc).isoformat(),
                      eligible=eligible, oversized_artifacts=oversized,
                      wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu,
                      module_wall_seconds=time.perf_counter()-MODULE_START,
                      peak_rss_linux_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      scope="one direct coefficient assembly, two saves/readbacks and two actual-dtype replays; old128 is post-qualification diagnostic only")
        write(output / "result.json", report)
        receipt = {
            "schema": "hepta.fit-risk-saved-gate.receipt.v1",
            "eligible": eligible,
            "terminal_status": "eligible" if eligible else "ineligible",
            "execution_status": report["status"],
            "selection_basis": "target+protection+fit",
            "old_diagnostic_used_for_eligibility": False,
            "diagnostic_status": report["diagnostic_status"],
            "upstream": upstream, "source_manifest_sha256": source_hash,
            "protocol_sha256": sha(ROOT / "GATE_PROTOCOL.json"),
            "cache_npz_sha256": identities["cache_npz_sha256"],
            "cache_metadata_sha256": identities["cache_metadata_sha256"],
            "result_sha256": sha(output / "result.json"),
            "qualification_sha256": report.get("qualification_sha256"),
            "gates": {} if qualification is None else qualification["gates"],
            "integrity": {} if qualification is None else qualification["integrity"],
            "final_integrity": bool(final_integrity),
            "saved_manifests": {
                k: {"path": k + "/MANIFEST.json", "sha256": v["manifest_sha256"],
                    "dtype": v["dtype"]} for k, v in report["saved"].items()},
            "f32_manifest_sha256": report["saved"].get("saved_f32", {}).get("manifest_sha256"),
            "saved_binding": binding,
            "fresh_candidate_rule": "Only eligible=true plus full F32 gates and this exact manifest may enter the fixed fresh comparison; no replacement or reselection."
        }
        write(output / "gate_receipt.json", receipt)
        write(output / "ARTIFACTS.json", {
            "files": [{"file": str(p.relative_to(output)), "bytes": p.stat().st_size, "sha256": sha(p)}
                      for p in sorted(output.rglob("*")) if p.is_file()]})
        print(json.dumps({"status": report["status"], "eligible": eligible,
                          "receipt": str(output / "gate_receipt.json"),
                          "head_calls_completed": report["head_calls_completed"]}))
    return exit_code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("optimizer-request", "cache-dir", "parent-head", "old-diagnostic", "output-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
