"""Isolated synthetic worker qualification; no network, real model, or dataset access."""

import argparse
import base64
from contextlib import redirect_stdout
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import tempfile
import zipfile

import numpy as np


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def contract(blob):
    return {"bytes": len(blob), "sha256": digest(blob)}


def npz(**arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


def zipped(items):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, blob in items.items():
            archive.writestr(name, blob)
    return stream.getvalue()


def pack(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "float": float(value)}


def fixture(protocol, domain_bad=False):
    core = {"src/PROTOCOL.json": json.dumps(protocol).encode(),
            "src/portfolio_method.py": b"# isolated synthetic source\n", "src/run_training_portfolio.py": b"# no scientific execution\n"}
    inputs = {"train.npz": npz(id=np.arange(1078), label=np.zeros(1078, np.int64),
                                x=np.zeros((1078, 128), np.float32), target=np.zeros((1078, 64), np.float32)),
              "numpy_model.py": b"# model deliberately absent from qualification\n"}
    downloads, payloads = {}, {}
    for item in protocol["candidates"]:
        prefix = "collections/r3_seed" + str(item["seed"])
        for name in protocol["frozen_r3_sources"]:
            core[prefix + "/r3/" + name] = b"# isolated R3 fixture; not executable\n"
        inputs[prefix + "/result/CANDIDATE_SEAL.json"] = b"{}\n"
        inputs[prefix + "/result/" + item["model"] + ".npz"] = b"synthetic, not model parameters"
        inputs[prefix + "/result/" + item["model"] + "_training_law.npz"] = npz(
            id=np.arange(1078), moment=np.full(1078, 2.0 if domain_bad else 0.5),
            macs=np.full(1078, 7000.0), mass=np.ones(1078))
    for name, blob in inputs.items():
        if name.startswith("collections/"):
            url = "synthetic://" + name
            downloads[name] = {**contract(blob), "url": url}
            payloads[url] = blob
    original = zipped({"old_bundle/data/train.npz": inputs["train.npz"], "source/numpy_model.py": inputs["numpy_model.py"]})
    payloads["synthetic://original"] = original
    core_archive = zipped(core)
    config = {"core_b85": base64.b85encode(core_archive).decode(), "core_sha256": digest(core_archive),
              "core_members": {name: contract(blob) for name, blob in core.items()},
              "input_manifest": {name: contract(blob) for name, blob in {**core, **inputs}.items()},
              "candidate_downloads": downloads, "restored_parts": [{**contract(original), "url": "synthetic://original"}],
              "restored_sha256": digest(original), "r5_source_commit_declared": "synthetic-qualified-not-published",
              "builder_sha256": "synthetic", "scientific_qualification_sha256": "synthetic",
              "worker_qualification_sha256": "synthetic"}
    assert len(config["input_manifest"]) == 41
    return config, payloads


def create_output(work, config, protocol, fault):
    """Construct an analytic one-policy fixture; do not invoke the scientific solver."""
    output = work / "result"
    output.mkdir()
    def save(name, value):
        (output / name).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")
    coefficients = {item["id"]: {"moment": pack(Fraction(1, 2)), "expected_compute": pack(7000)}
                    for item in protocol["candidates"]}
    save("COEFFICIENTS.json", {"coefficients": coefficients})
    plans, traces = [], []
    names = [item["id"] for item in protocol["candidates"]]
    columns = {key: [] for key in ("input_id", "pool_index", "budget_index", "candidate_index", "token", "macs", "quality", "net", "moment",
                                   "selector_bits", "selector_rejections", "model_choice_calls", "image")}
    image = np.zeros(64, np.float64)
    image_hash = digest(json.dumps({"shape": [64], "dtype": image.dtype.str}, sort_keys=True).encode() + b"\0" + image.tobytes())
    for group, pool in enumerate(protocol["pools"]):
        selected = pool["candidate_ids"][0]
        for bi, budget in enumerate(protocol["budget_grid"]):
            plan = {"pool_index": group, "pool": pool["name"], "budget_index": bi, "budget": pack(budget),
                    "status": "infeasible" if budget < 7000 else "optimal", "weights": [], "support_size": 0}
            if budget >= 7000:
                plan.update(weights=[{"name": selected, "weight": pack(1)}], support_size=1,
                            objective_moment=pack(Fraction(1, 2)), expected_compute=pack(7000),
                            dual_multiplier=pack(0), root_ce=-math.log(.5) / 2, budget_is_active=budget == 7000,
                            CE_gain_vs_budget_feasible_pure=0.0, CE_change_vs_best_unconstrained_pure=0.0,
                            optimality_proof={"primal_dual_gap": pack(0), "complementarity_residual": pack(0),
                                              "reduced_costs": {name: pack(0) for name in pool["candidate_ids"]}})
                for row in range(16):
                    net = 1 - 5e-6 * 5992
                    trace = {"audit_index": len(traces), "pool_index": group, "budget_index": bi, "input_id": row,
                             "selection": {"selected_policy": selected, "whole_policy_selected_before_generation": True,
                                           "candidate_forward_calls": 1, "selector_dense_linear_macs": 0,
                                           "selector_random_bit_requests": 0, "selector_integer_rejections": 0},
                             "selected_policy_weight": pack(1), "targets_used_only_for_offline_score_after_rollout": True,
                             "route": "STOP", "token": 0, "macs": 5992, "quality": 1.0, "net": net,
                             "moment": math.exp(-2 * net), "image_identity": image_hash, "model_choice_calls": 2}
                    traces.append(trace)
                    values = {"input_id": row, "pool_index": group, "budget_index": bi, "candidate_index": names.index(selected),
                              "token": 0, "macs": 5992, "quality": 1.0, "net": net, "moment": trace["moment"],
                              "selector_bits": 0, "selector_rejections": 0, "model_choice_calls": 2, "image": image.copy()}
                    for key, value in values.items():
                        columns[key].append(value)
            plans.append(plan)
    arrays = {key: np.asarray(values, np.float64 if key in ("quality", "net", "moment", "image") else np.int64)
              for key, values in columns.items()}
    if fault == "wrong_ids":
        arrays["input_id"][0] = 1000
    if fault == "missing_budget":
        plans.pop()
    save("SOLUTIONS.json", plans)
    (output / "solutions.progress.jsonl").write_text("".join(json.dumps(plan, sort_keys=True) + "\n" for plan in plans))
    (output / "AUDIT_TRACES.jsonl").write_text("".join(json.dumps(trace, sort_keys=True) + "\n" for trace in traces))
    (output / "AUDIT_OUTPUTS.npz").write_bytes(npz(**arrays))
    (output / "AUDIT_IMAGES.f64le").write_bytes(arrays["image"].astype("<f8").tobytes() + (b"x" if fault == "bad_image_stream" else b""))
    summary = {"source_sha256": {name: config["input_manifest"]["src/" + name]["sha256"]
                                 for name in ("portfolio_method.py", "run_training_portfolio.py", "PROTOCOL.json")},
               "frozen_input_sha256": {str(work / name): item["sha256"] for name, item in config["input_manifest"].items() if not name.startswith("src/")},
               "candidate_count": 9, "pool_count": 4, "budget_count": 39, "completed_solutions": 156,
               "new_evaluation_data_read": fault == "bad_scope", "candidate_weights_changed": False, "frozen_21_family_changed": False,
               "all_finite_coefficient_primal_dual_gaps_zero": True,
               "resident_pool": {"raw_parameter_bytes": 1311840, "all_candidates_preloaded_before_dispatch": True},
               "infeasible_solutions": 24, "two_policy_solutions": 0, "nonbinding_solutions": 128,
               "execution_audit": {"rows": len(traces)}, "selector_and_dispatch_work": {"audit_rows": len(traces)}}
    save("STUDY_SUMMARY.json", summary)
    if fault == "input_mutation":
        (work / "numpy_model.py").write_bytes(b"modified after child\n")
    save("FILE_MANIFEST.json", {path.name: contract(path.read_bytes()) for path in output.iterdir() if path.is_file()})


def run_qualification(output):
    root = Path(__file__).parent
    template = root / "portfolio_worker_template.py"
    spec = importlib.util.spec_from_file_location("isolated_portfolio_worker", template)
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    cases = ("complete", "checksum_rejection", "domain_rejection", "child_failure", "timeout", "wrong_ids", "missing_budget",
             "bad_image_stream", "input_mutation", "bad_scope")
    results = []
    initial_cwd = Path.cwd()
    for case in cases:
        config, payloads = fixture(protocol, case == "domain_rejection")
        worker.CONFIG = config
        child_calls = []
        def fetch_mock(entry):
            data = payloads[entry["url"]]
            if case == "checksum_rejection" and entry["url"].endswith("CANDIDATE_SEAL.json"):
                data += b"changed"
            return worker.checked(data, entry)
        worker.fetch = fetch_mock
        def child_mock(command, log_base, remaining):
            child_calls.append(command)
            work = log_base.parent.parent
            log_base.parent.mkdir(parents=True, exist_ok=True)
            log_base.with_suffix(".stdout.log").write_bytes(b"synthetic child log preserved\n")
            log_base.with_suffix(".stderr.log").write_bytes(b"")
            if case in ("child_failure", "timeout"):
                (work / "result").mkdir()
                (work / "result/partial.txt").write_bytes(b"incomplete scientific result retained\n")
                return {"exit_code": 124 if case == "timeout" else 7, "termination_reason": case}
            create_output(work, config, protocol, case)
            return {"exit_code": 0, "termination_reason": None}
        worker.run_child = child_mock
        with tempfile.TemporaryDirectory(prefix="r5_worker_isolated_") as directory:
            try:
                os.chdir(directory)
                with redirect_stdout(io.StringIO()):
                    status = worker.main()
                receipt = json.loads(Path("portfolio_receipt.json").read_text())
                blob = Path("portfolio_artifacts.zip").read_bytes()
                assert receipt["artifact"] == {"name": "portfolio_artifacts.zip", **contract(blob)}
                assert status == (0 if case == "complete" else 1)
                assert receipt["status"] == ("complete" if case == "complete" else "failed")
                assert receipt["scientific_execution_started"] == bool(child_calls)
                assert bool(child_calls) == (case not in ("checksum_rejection", "domain_rejection"))
                with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                    assert archive.testzip() is None
                    members = archive.namelist()
                    if case in ("child_failure", "timeout"):
                        assert archive.read("result/partial.txt") == b"incomplete scientific result retained\n"
                        assert archive.read("logs/child.stdout.log") == b"synthetic child log preserved\n"
                    if case != "complete":
                        assert "evidence/FAILED_RUN.json" in members
                assert len(blob) + Path("portfolio_receipt.json").stat().st_size < worker.artifact_budget()["total_bound_bytes"]
                results.append({"case": case, "passed": True, "status": receipt["status"],
                                "failed_phase": receipt.get("failed_phase"), "child_calls": len(child_calls),
                                "artifact_bytes": len(blob), "partial_member_count": len(members)})
            finally:
                os.chdir(initial_cwd)
    report = {"schema": "hepta.ndu.portfolio-worker-qualification.v1", "all_passed": True, "groups": results,
              "template_sha256": digest(template.read_bytes()), "qualifier_sha256": digest(Path(__file__).read_bytes()),
              "complete_artifact_budget": worker.artifact_budget(), "network_requests": 0, "real_scientific_executions": 0,
              "real_data_or_parameters_read": False,
              "bounded_run_child": "Copied unchanged from independently qualified R4 v2 helper; synthetic tests replace only this child boundary",
              "scope": "Isolated synthetic integration and failure preservation, not a real portfolio result or performance claim"}
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"all_passed": True, "groups": len(results), "output": str(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    run_qualification(parser.parse_args().output)
