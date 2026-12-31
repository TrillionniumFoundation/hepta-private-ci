"""Reconcile preserved JSON results; no model/primitive imports or scientific replay."""
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UP = ROOT / "upstream"
HEAD = "ec32807cbe5e5410f1e1dade0e5117c2612612c4"
SCIENCE_COMMIT = "d2c678e6e66b398bc44331cd86955f18296f04b5"

def read(name):
    return json.loads((UP / name).read_text())

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def frac(entry):
    return Fraction(entry["exact"])

def same(condition, label):
    if not condition:
        raise AssertionError(label)

def main():
    s = read("results/SCIENCE_RESULTS.json")
    receipt = read("results/EXECUTION_RECEIPT.json")
    wrapper = read("results/CLOUD_WRAPPER.json")
    cloud = read("results/CLOUD_RECEIPT.json")
    provenance = read("results/PROVENANCE.json")
    published = read("results/PUBLICATION_MANIFEST.json")
    previous_review = read("results/SAVED_ARITHMETIC_REVIEW.json")
    sources = read("SOURCE_MANIFEST.json")
    observed_sources = {}
    for entry in sources["files"]:
        rel = Path(entry["path"])
        local = UP / ("dependency" if "hia_gaussian_fixed_20261230_r2" in rel.parts else "") / rel.name
        raw = local.read_bytes()
        digest = sha(raw)
        same(digest == entry["sha256"] and len(raw) == entry["bytes"], "source bytes " + entry["path"])
        same(s["source_sha256"][entry["path"]] == digest, "scientific source " + entry["path"])
        observed_sources[entry["path"]] = digest
    for name, digest in s["source_sha256"].items():
        same(wrapper["source_sha256"][name] == digest, "wrapper/source identity " + name)
    source_manifest_sha = sha((UP / "SOURCE_MANIFEST.json").read_bytes())
    same(s["source_sha256"]["tools/hcsn/state_projection_20261230_r3/SOURCE_MANIFEST.json"] == source_manifest_sha, "source manifest")
    preserved_publication_files = []
    prefix = "tools/hcsn/state_projection_20261230_r3/"
    for path, entry in published["files"].items():
        local = UP / path.removeprefix(prefix)
        if local.is_file():
            raw = local.read_bytes()
            git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            same(sha(raw) == entry["sha256"] and len(raw) == entry["bytes"] and git_blob == entry["git_blob_sha1"], "published bytes " + path)
            preserved_publication_files.append(path)
    same(s["source_commit"] == receipt["source_commit"] == wrapper["source_commit"] == SCIENCE_COMMIT, "source commit")
    same(s["execution_id"] == receipt["execution_id"] == previous_review["execution_id"], "science execution identity")
    same(wrapper["final_receipt"] == receipt and cloud["wrapper"] == wrapper, "receipt nesting")
    same(s["status"] == "completed" and s["acceptance"] is True and all(s["checks"].values()), "science acceptance")
    same(receipt["acceptance"] is True and wrapper["accepted"] is True, "final acceptance")
    same(receipt["archive_error"] is None and receipt["total_seconds"] <= 240 and receipt["peak_rss_bytes"] <= 1 << 30, "final budget")
    same(s["science_seconds"] <= 180 and s["peak_rss_bytes"] <= 1 << 30, "science budget")
    same(wrapper["child_attempts"] == 1 and wrapper["child_returncode"] == 0 and wrapper["hard_timeout_triggered"] is False, "single successful child")
    same(wrapper["child_timeout_seconds"] == 240 and wrapper["scientific_budget_seconds"] == 180, "clock contract")
    limits = wrapper["resource_limits"]
    same(len(limits["affinity_actual"]) == 1 and limits["rlimit_as_actual"] == [1 << 30, 1 << 30], "resource limits")
    same(limits["set_before_numpy_import"] is True and limits["numpy_already_loaded"] is False, "resource installation order")
    execute, collect = provenance["execute"]["result"], provenance["collect"]["result"]
    same(execute["state"] == "REMOTE_TERMINAL" and collect["state"] == "COLLECTED", "owner terminal and collection")
    same(collect["effects"]["release"]["status"] == "confirmed" and collect["receipts"]["release"]["phase"] == "released", "owner release")
    same(collect["receipts"]["run"]["submit_attempts"] == 1, "single provider submit")
    same(collect["artifact_manifest"]["STATE_PROJECTION_CLOUD_RESULTS.zip"]["sha256"] == cloud["archive_sha256"], "collected archive identity")
    same(provenance["additional_scientific_runs"] == 0, "no repair replay")
    rows, trace_steps = [], 0
    expected_cases = []
    for mu in range(3):
        for grid in ("coarse", "fine"):
            model_name = f"mu{mu}_{grid}"
            m = s["models"][model_name]
            dims = (36, 4, 41, 24, Fraction(1, 20), Fraction(1, 50)) if grid == "coarse" else (68, 8, 77, 48, Fraction(1, 40), Fraction(1, 100))
            same((m["A"], m["L"], m["dimension"], m["N"], Fraction(m["dt"]), Fraction(m["tolerance"])) == dims, "fixed grid " + model_name)
            same(Fraction(m["mu"]) == Fraction(mu - 1, 5) and m["matrix_integer_denominator"] == 1 << 48, "fixed drift/storage")
            for initial in ("fresh", "mixed"):
                name = model_name + "_" + initial
                expected_cases.append(name)
                case = s["cases"][name]
                same(case["status"] == "completed" and case["accepted"] is True, "case completion")
                same(case["initial"] == initial and case["steps_completed"] == m["N"] and len(case["trace"]) == m["N"], "case steps")
                same(case["initial_quantization_error"] == 0 and case["initial_storage_error"] == 0, "node supported initial law")
                for n, step in enumerate(case["trace"], 1):
                    same(step["n"] == n and step["status"] == "completed", "trace identity")
                    exact = Fraction(step["exact_count"])
                    actual = abs(Fraction.from_float(step["float_count"]) - exact)
                    backward = abs(Fraction.from_float(step["backward_count"]) - exact)
                    diff = abs(Fraction.from_float(step["float_count"]) - Fraction.from_float(step["backward_count"]))
                    same(actual == frac(step["actual_count_error"]) <= frac(step["analytic_count_error_bound"]), "count arithmetic")
                    same(backward == frac(step["backward_error"]) <= frac(step["backward_error_bound"]), "backward arithmetic")
                    same(diff == frac(step["forward_backward_difference"]) <= frac(step["forward_backward_difference_bound"]), "forward/backward arithmetic")
                    same(frac(step["actual_state_l1_error"]) <= frac(step["analytic_state_error_bound"]), "stored state error bound")
                    trace_steps += 1
                same([Fraction(cp["time"]) for cp in case["checkpoints"]] == [Fraction(1,5), Fraction(3,5), Fraction(6,5)], "checkpoint clocks")
                for cp in case["checkpoints"]:
                    q = Fraction.from_float(cp["floating_count"])
                    ref_lo, ref_hi = map(Fraction, cp["reference_interval"])
                    arithmetic = abs(q - Fraction(cp["stored_chain_exact_count"]))
                    defect_lo, defect_hi = map(Fraction, cp["total_defect_interval"])
                    defect = max(abs(defect_lo), abs(defect_hi)) + arithmetic
                    split = frac(cp["cell_bound"]) + frac(cp["tail_bound"]) + frac(cp["matrix_reward_bound"]) + arithmetic
                    observed = max(abs(ref_lo - q), abs(ref_hi - q))
                    chosen = min(defect, split)
                    same(arithmetic == frac(cp["actual_arithmetic_error"]), "checkpoint arithmetic")
                    same(defect == frac(cp["total_defect_bound"]) and split == frac(cp["split_bound"]) and chosen == frac(cp["selected_bound"]), "predeclared routes")
                    same(observed == frac(cp["reference_error_upper"]) <= chosen <= Fraction(cp["tolerance"]) == dims[5], "exact acceptance")
                    same(cp["accepted"] is True and cp["strict_bound_pass"] is True and cp["reference_enclosed"] is True, "checkpoint flags")
                    rows.append({"case":name, "grid":grid, "time":cp["time"], "selected_bound":cp["selected_bound"]["upper"], "split_bound":cp["split_bound"]["upper"], "gate":cp["tolerance"], "selected_route":"total_defect" if defect < split else "split", "split_alone_passes":split <= dims[5]})
    same(list(s["cases"]) == expected_cases and len(s["models"]) == 6 and len(rows) == 36 and trace_steps == 432, "panel coverage")
    counts = s["budget"]["counts"]
    same(counts["gaussian"] == 209088 and s["budget"]["gaussian_limit"] == 400000 and s["budget"]["blocked_before_work"] == 0, "Gaussian budget")
    same(sum(counts.values()) == s["request_status_counts"]["completed"] == 322410, "request accounting")
    same(all(s["request_status_counts"][k] == 0 for k in ("started", "failed", "rejected_before_work")), "terminal request states")
    same(s["gaussian"]["pinned_cdf_point_evaluations"] + s["gaussian"]["mills_evaluations"] + s["gaussian"]["point_cache_hits"] == counts["gaussian"], "Gaussian components")
    same(counts["chain_step"] == trace_steps and counts["backward_step"] == 216 and counts["checkpoint"] == len(rows), "operation counts")
    result = {"schema":"hepta.wsp.state-projection-upstream-followthrough.bd719729.v1", "observed_at_utc":datetime.now(timezone.utc).isoformat(), "read_main_commit":HEAD, "science_source_commit":SCIENCE_COMMIT, "science_execution_id":s["execution_id"], "status":"UPSTREAM_ALREADY_EXECUTED_ALL_FIXED_GATES_RECONCILED", "independent_saved_json_arithmetic_reconciliation":True, "new_scientific_runs":0, "new_model_imports":0, "new_primitive_calls":0, "new_cloud_submissions":0, "original_case_count":12, "checkpoint_count":len(rows), "trace_steps_checked":trace_steps, "all_36_original_gates_pass":True, "selected_total_defect_count":sum(r["selected_route"] == "total_defect" for r in rows), "split_bound_alone_pass_count":sum(r["split_alone_passes"] for r in rows), "maximum_bound_by_grid":{g:max(r["selected_bound"] for r in rows if r["grid"] == g) for g in ("coarse","fine")}, "source_files_verified":len(observed_sources), "preserved_publication_files_verified":preserved_publication_files, "science_result_sha256":sha((UP / "results/SCIENCE_RESULTS.json").read_bytes()), "original_cost":{"science_seconds":s["science_seconds"], "child_total_seconds":receipt["total_seconds"], "cloud_total_seconds":cloud["external_total_seconds"], "peak_rss_final_bytes":receipt["peak_rss_bytes"], "gaussian_requests":counts["gaussian"]}, "owner":{"execute_state":execute["state"], "collect_state":collect["state"], "release_confirmed":True, "original_submit_attempts":1}, "limitations":["No continuous primitive or matrix recomputation was performed in this followthrough.","Saved JSON arithmetic does not independently validate the continuous-process oracle or archived arrays.","All passes use the predeclared total-defect reference route; the conservative split bound fails all 36 gates.","Qualification covers only the fixed parameters, grids, initial laws, horizons and cumulative-count observable.","Instantaneous flux, parameter sensitivity, changing laws/boundaries, general initial quantization and online cost remain open."], "checkpoints":rows}
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    target = ROOT / "AUDIT_RESULT.json"
    with target.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"status":result["status"], "checkpoints":len(rows), "trace_steps":trace_steps, "source_files":len(observed_sources), "result_sha256":sha(raw), "new_scientific_runs":0}))

if __name__ == "__main__":
    main()
