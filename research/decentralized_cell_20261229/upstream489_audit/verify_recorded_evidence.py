"""Read-only source/receipt and aggregate checks; never runs scientific solvers."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
PORTFOLIO = "experiments/multimodal_output_portfolio/"


def read(path):
    return json.loads((SOURCE / path).read_text())


def digest(path):
    return hashlib.sha256((SOURCE / path).read_bytes()).hexdigest()


def main():
    checks, unavailable = [], []

    def check(name, observed, expected):
        checks.append(dict(name=name, observed=observed, expected=expected,
                           passed=observed == expected))

    def binding(label, path, expected):
        if not (SOURCE / path).exists():
            unavailable.append(dict(label=label, path=path, reason="not retrieved in this read-only audit"))
            return
        check(label + ":" + path, digest(path), expected)

    for directory, section in (("general_ndu_control_20261229", "frozen_scientific_sources"),
                               ("finite_ndu_hcsn_bridge_20261229", "files"),
                               ("moment_ndu_risk_20261229", "files")):
        prefix = PORTFOLIO + directory + "/"
        freeze = read(prefix + "SOURCE_FREEZE.json")
        for name, info in freeze[section].items():
            binding("frozen-scientific-source", prefix + name, info["sha256"])
    gp = PORTFOLIO + "general_ndu_control_20261229/"
    general = read(gp + "results_rog_v2/QUALIFICATION.json")
    general_summary = read(gp + "SUMMARY_ROG_V2.json")
    general_receipt = read(gp + "ROG_RUN_RECEIPT.json")
    for name, info in read(gp + "SOURCE_FREEZE.json")["verified_rog_artifacts"].items():
        binding("general-archived-artifact", gp + name, info["sha256"])
    for name, value in general["source_sha256"].items():
        binding("general-executed-source", gp + name, value)
    check("general-successful-original-execution", general_receipt["status"]["exit_code"], 0)
    check("general-original-state", general_receipt["status"]["state"], "succeeded")
    for key in ("independent_roots", "independent_tree", "monotonicity", "noise_projection",
                "fixed_policy_replay_error", "constant_policy_comparisons"):
        raw = general.get(key, general["nonlinear_unknown_solution"].get(key))
        check("general-summary-from-original:" + key, raw, general_summary[key])
    check("general-original-reported-pass", general["all_passed"], True)
    check("general-linear-configuration-count", general["known_linear_refinement"]["configurations"], 9)
    check("general-linear-solve-count", general["known_linear_refinement"]["solves"], 36)

    fp = PORTFOLIO + "finite_ndu_hcsn_bridge_20261229/"
    finite_local = read(fp + "results_local_v1/QUALIFICATION.json")
    finite_torch = read(fp + "results_colab_v1/TORCH_QUALIFICATION.json")
    finite_receipt = read(fp + "results_colab_v1/RUN_RECEIPT.json")
    finite_review = read(fp + "results_colab_v1/INDEPENDENT_REVIEW.json")
    for source in (finite_local, finite_torch, read(fp + "results_basis_local_v1/BASIS_QUALIFICATION.json")):
        for name, expected in source["source_sha256"].items():
            binding("finite-executed-source", fp + name, expected)
    for path, expected in read(fp + "results_colab_v1/SOURCE_VERIFICATION.json")["files"].items():
        binding("finite-recorded-cloud-source", path.removeprefix("source/science_repo/"), expected)
    for path, info in finite_receipt["source_identities"].items():
        binding("finite-transport-source", path.removeprefix("science_repo/"), info["sha256"])
    for path, info in finite_review["copied_artifacts"].items():
        binding("finite-independent-review-copy", fp + "results_colab_v1/" + path, info["sha256"])
    for path, info in read(fp + "SUPPLEMENTAL_FREEZE.json")["entries"].items():
        binding("finite-basis-supplement", fp + path, info["sha256"])
    check("finite-local-reported-pass", finite_local["all_passed"], True)
    check("finite-local-did-not-run-torch", finite_local["torch_flow_executed_in_this_run"], False)
    check("finite-torch-reported-pass", finite_torch["all_passed"], True)
    check("finite-torch-original-exit", finite_receipt["exit_code"], 0)
    check("finite-torch-five-profiles", len(finite_torch["cases"]), 5)
    check("finite-torch-no-trained-parameters", finite_torch["trained_parameters"], 0)
    check("finite-separate-replay-five-profiles", len(finite_review["cases"]), 5)
    finite_grids = finite_local["control"]["grids"]
    zeros = [row["profile"]["units"] for row in finite_grids if row["gain_over_wait"] == 0.0]
    check("finite-coarse-zero-gains-retained", zeros, [2, 3, 4, 6, 8])

    mp = PORTFOLIO + "moment_ndu_risk_20261229/"
    moment = read(mp + "results_rog_v1/QUALIFICATION.json")
    moment_summary = read(mp + "SUMMARY.json")
    moment_receipt = read(mp + "RUN_RECEIPT.json")
    binding("moment-receipt-freeze", mp + "SOURCE_FREEZE.json", moment_receipt["source_freeze_sha256"])
    binding("moment-receipt-full-result", mp + "results_rog_v1/QUALIFICATION.json", moment_receipt["qualification_sha256"])
    for name, expected in moment["source_sha256"].items():
        binding("moment-executed-source", mp + name, expected)
    for name, expected in moment_summary["maxima"].items():
        check("moment-original-max:" + name, max(row[name] for row in moment["cases"]), expected)
    check("moment-original-budget-slack", min(row["moment_error_budget"] - row["moment_estimate_value_error"]
          for row in moment["cases"]), moment_summary["minimum_moment_bound_slack"])
    check("moment-128-original-cases", len(moment["cases"]), 128)
    check("moment-all-original-case-predicates", all(row["passed"] for row in moment["cases"]), True)
    check("moment-original-counterexample", moment["unrestricted_monotonicity_counterexample"],
          moment_summary["unrestricted_monotonicity_counterexample"])
    check("moment-original-exit", moment_receipt["runtime_status"]["exit_code"], 0)

    ap = "tools/hcsn/analytic_target_20261229/"
    analytic = read(ap + "RESULTS.portable_v2.json")
    analytic_manifest = read(ap + "SOURCE_MANIFEST.portable_v2.json")
    for name, expected in analytic_manifest["source_sha256"].items():
        binding("analytic-portable-source", ap + name, expected)
    binding("analytic-portable-result", ap + analytic_manifest["result_path"], analytic_manifest["result_sha256"])
    check("analytic-exact-41-checks", [analytic["checked"], analytic["passed"], len(analytic["checks"])], [41, 41, 41])
    check("analytic-all-original-case-predicates", all(row["passed"] for row in analytic["checks"]), True)
    check("analytic-recorded-old-files-unchanged", analytic["old_files_before_sha256"], analytic["old_files_after_sha256"])
    sp = "tools/hcsn/stochastic_renewal_20261229/"
    stochastic = read(sp + "RESULTS.local.v1.json")
    binding("stochastic-qualifier-source", sp + "qualify.py", stochastic["qualifier_sha256"])
    for name, expected in stochastic["source_sha256"].items():
        binding("stochastic-model-source", name, expected)
    check("stochastic-1195-recorded-comparisons", [stochastic["checked"], stochastic["passed"]], [1195, 1195])
    check("stochastic-original-empty-failure-list", stochastic["failures"], [])
    result = dict(
        schema="ce99.upstream489.recorded-evidence-audit.v1",
        source_commit="489409ae14c07c2c8cded4b9ecb9719625cb45ad",
        activity="Read-only file identity, original receipt and saved numeric aggregate verification",
        scientific_experiments_rerun=False, recorded_npz_arrays_downloaded_or_replayed=False,
        checks=checks, checked=len(checks), passed=sum(row["passed"] for row in checks),
        unavailable_for_independent_rehash=unavailable,
        original_reports={
            "general": dict(elapsed_seconds=general["elapsed_seconds"], environment=general["environment"]),
            "finite_torch": dict(elapsed_seconds=finite_torch["elapsed_seconds"], torch=finite_torch["torch"], profiles=5),
            "finite_zero_wait_gains": zeros,
            "moment": moment_summary,
            "analytic": dict(checked=41, passed=41, environment=analytic["environment"], elapsed_seconds=analytic["elapsed_seconds"]),
            "stochastic": dict(checked=1195, passed=1195, elapsed_seconds=stochastic["elapsed_seconds"]),
        },
    )
    destination = HERE / "RECORDED_EVIDENCE_CHECKS.json"
    destination.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps({"checked": result["checked"], "passed": result["passed"],
                      "unretrieved_artifacts": len(unavailable),
                      "failed": [row["name"] for row in checks if not row["passed"]],
                      "scientific_experiments_rerun": False}))
    if result["checked"] != result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
