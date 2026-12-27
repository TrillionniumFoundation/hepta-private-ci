"""Independent immutable cloud-artifact readback; no scientific imports/run."""

import copy
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path("/workspace/scratch/27970ba03330")
RUNTIME = ROOT / "runtime-audit/cloud-finite-control-20261214"
SCIENTIFIC = ROOT / "hepta-private-ci/research/pft_boundary_solver_20261214/finite_boundary_control"
OUTPUT = Path(__file__).resolve().parent


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    checks = {}
    receipt_bytes = (RUNTIME / "controller/collect.stdout.json").read_bytes()
    receipt = json.loads(receipt_bytes)
    job = receipt["result"]
    checks["official_collected"] = receipt["ok"] is True and job["state"] == "COLLECTED"
    checks["official_compute_succeeded"] = job["outcome"]["compute_succeeded"] is True \
        and job["outcome"]["provider_terminal_state"] == "succeeded"
    checks["official_resources_released"] = job["effects"]["release"]["status"] == "confirmed"
    provider_checks = {}
    for name, metadata in job["artifact_manifest"].items():
        path = RUNTIME / ("outputs/logs/" + name + ".log" if name in ["stdout", "stderr"]
                          else "outputs/artifacts/" + name)
        provider_checks[name] = identity(path.read_bytes()) == \
            {"bytes": metadata["size"], "sha256": metadata["sha256"]}
    checks["all_provider_artifact_bytes"] = all(provider_checks.values())
    manifest = json.loads((RUNTIME / "outputs/artifacts/finite_control_package_manifest.json").read_bytes())
    archive = (RUNTIME / "outputs/artifacts" / manifest["archive"]["name"]).read_bytes()
    checks["package_zip_identity"] = identity(archive) == \
        {k: manifest["archive"][k] for k in ["bytes", "sha256"]}
    members = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        expected_paths = [item["path"] for item in manifest["files"]]
        checks["exact_18_member_set"] = len(zipped.namelist()) == 18 \
            and len(set(zipped.namelist())) == 18 and set(zipped.namelist()) == set(expected_paths)
        for metadata in manifest["files"]:
            path = metadata["path"]
            data = zipped.read(path)
            members[path] = identity(data) == {k: metadata[k] for k in ["bytes", "sha256"]} \
                and data == (RUNTIME / "extracted" / path).read_bytes()
    checks["all_zip_members_equal_extracted_bytes"] = all(members.values())
    source_names = ["finite_control.py", "qualify_finite_control.py", "fixed_inputs.json",
                    "THEORY.zh-CN.md", "PROTOCOL.zh-CN.md", "SOURCE_MANIFEST.json"]
    cloud = RUNTIME / "extracted/finite_control"
    sources = {name: (cloud / "finite_control_frozen_sources" / name).read_bytes()
               == (SCIENTIFIC / name).read_bytes() for name in source_names}
    checks["all_six_frozen_sources_exact"] = all(sources.values())
    with zipfile.ZipFile(cloud / "finite_control_frozen_sources.zip") as zipped:
        by_name = {Path(name).name: name for name in zipped.namelist()}
        checks["nested_six_source_archive_exact"] = len(by_name) == len(zipped.namelist()) == 6 \
            and set(by_name) == set(source_names) \
            and all(zipped.read(by_name[name]) == (SCIENTIFIC / name).read_bytes() for name in source_names)
    checks["inner_worker_exact"] = (cloud / "finite_control_cloud_task.py").read_bytes() \
        == (SCIENTIFIC / "finite_control_cloud_task.py").read_bytes()
    checks["outer_worker_exact"] = (cloud / "transport_source.py").read_bytes() \
        == (RUNTIME / "finite_control_package_task.py").read_bytes()
    checks["official_source_bound"] = job["intent"]["source_sha256"] == \
        hashlib.sha256((cloud / "transport_source.py").read_bytes()).hexdigest()
    local_bytes = (SCIENTIFIC / "results.first.json").read_bytes()
    cloud_bytes = (cloud / "finite_control_results.cloud.json").read_bytes()
    local_result, cloud_result = json.loads(local_bytes), json.loads(cloud_bytes)
    prior_dir = ROOT / "theory-audit/finite_control_actual_review_20261214"
    prior_bytes = (prior_dir / "READBACK.first.json").read_bytes()
    prior = json.loads(prior_bytes)
    prior_manifest = json.loads((prior_dir / "DELIVERY_MANIFEST.json").read_bytes())
    checks["previous_independent_readback_identity"] = identity(prior_bytes) == \
        prior_manifest["files"]["READBACK.first.json"]
    checks["previous_independent_readback_binds_local_result"] = prior["passed"] is True \
        and prior["results_sha256"] == hashlib.sha256(local_bytes).hexdigest()
    scientific_copies = [copy.deepcopy(value) for value in [local_result, cloud_result]]
    for data in scientific_copies:
        data.pop("execution")
        for case in data["cases"]:
            case.pop("elapsed_seconds")
    checks["all_scientific_fields_exactly_equal"] = scientific_copies[0] == scientific_copies[1]
    cases = cloud_result["cases"]
    checks["six_original_cases_passed"] = len(cases) == 6 and cloud_result["passed"] is True \
        and cloud_result["failure"] is None and all(case["passed"] for case in cases)
    expected_normalizers = list(map(F, ["17/32", "19/64", "97/128", "23/128", "57/64", "31/256"]))
    checks["prederived_normalizers_exact"] = [F(case["normalizer"]) for case in cases] == expected_normalizers
    totals = {key: sum(case[key] for case in cases) for key in [
        "enumerated_paths", "message_packets_checked", "instantaneous_edges_checked", "zero_factor_packets"]}
    checks["all_four_expected_totals"] = list(totals.values()) == [27810, 1677, 2236, 175]
    checks["all_ten_original_rejections_preserved"] = len(cloud_result["rejections"]) == 10 \
        and all(item["rejected"] for item in cloud_result["rejections"]) \
        and cloud_result["rejections"] == local_result["rejections"]
    checks["original_non_machine_entropy_scope"] = all(
        case["entropy"]["strict_machine_bound_claimed"] is False for case in cases)
    result = {"schema": "hepta.finite-control.independent-cloud-readback.v1",
              "passed": all(checks.values()), "checks": checks,
              "provider_artifacts": provider_checks, "zip_members": members, "frozen_sources": sources,
              "cloud_result": identity(cloud_bytes), "local_result": identity(local_bytes),
              "prior_independent_readback": identity(prior_bytes), "collected_receipt": identity(receipt_bytes),
              "adapter_job_id": job["adapter_job_id"], "counts": totals,
              "cloud_execution": cloud_result["execution"], "local_execution": local_result["execution"],
              "comparison_exclusions": ["execution", "cases[*].elapsed_seconds"],
              "scientific_reexecution": False, "scientific_modules_imported": False,
              "scope": "Cloud artifact identity and exact scientific-field readback, linked to prior independent endpoint/entropy review. No repeat path enumeration or solver."}
    with (OUTPUT / "READBACK.first.json").open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"passed": result["passed"], "check_count": len(checks),
                      "failed": [k for k, v in checks.items() if not v],
                      "cloud_result": result["cloud_result"], "cloud_execution": result["cloud_execution"]}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
