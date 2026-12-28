"""Read collected ROG compact-ELF bytes and receipts; execute no binary/driver."""
import hashlib
import json
import lzma
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
ROOT = WORK / "runtime-audit/native-sdd-compact-elf-20261214"
ROG = ROOT / "rog"
OLD = WORK / "runtime-audit/native-sdd-conformance-20261214/attempt1/extracted"
SCIENCE = WORK / "hepta-private-ci/research/pft_boundary_solver_20261214/stats_only_import"


def ident(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    checks = {}

    def check(name, condition):
        checks[name] = bool(condition)
        if not condition:
            raise AssertionError(name)

    manifest = json.loads((ROG/"sdd_compact_package_manifest.json").read_bytes())
    archive = ROG/manifest["archive"]["name"]
    check("archive_original_identity", ident(archive.read_bytes())
          == {k: manifest["archive"][k] for k in ["bytes", "sha256"]})
    expected = {entry["path"]: {k: entry[k] for k in ["bytes", "sha256"]} for entry in manifest["files"]}
    with zipfile.ZipFile(archive) as z:
        check("exact_40_members_no_duplicate", len(expected) == len(z.namelist()) == 40
              and set(z.namelist()) == set(expected))
        for name, identity in expected.items():
            raw = z.read(name)
            check("zip_member:"+name, ident(raw) == identity)
            check("extracted_member:"+name, (ROG/"extracted"/name).read_bytes() == raw)
    base = ROG/"extracted/sdd_compact"
    frozen = base/"frozen-inputs"
    execution = json.loads((base/"execution.json").read_bytes())
    qualification = json.loads((base/"conformance-results/results.json").read_bytes())
    summary = json.loads((ROG/"sdd_compact_summary.json").read_bytes())
    controller = json.loads((ROG/"controller.observation.json").read_bytes())
    scientific_inputs = {
        "stats_conformance.py": SCIENCE/"stats_conformance.py",
        "STATS_PROTOCOL.zh-CN.md": SCIENCE/"STATS_PROTOCOL.zh-CN.md",
        **{name: SCIENCE/"fixture"/name for name in ["native_input.json", "bad_asymmetric_input.json",
                                                    "bad_sdd_input.json", "expected.json", "preparation.json"]}
    }
    for name, original in scientific_inputs.items():
        check("unchanged_scientific_input:"+name, (frozen/name).read_bytes() == original.read_bytes())
    check("transport_source_original_bytes", (base/"transport_source.py").read_bytes()
          == (ROOT/"compact_cloud_task.py").read_bytes())
    elf = lzma.decompress((frozen/"head_sdd_compile.xz").read_bytes())
    binary = ident(elf)
    check("new_elf_materialized_identity", binary == {"bytes": 2081896,
          "sha256": "20f59dfcb902c08fb38bf7e319f4a14cc62103225dc932cd547f0fa223329cb1"})
    check("binary_identity_across_receipts", all(item["binary_sha256"] == binary["sha256"]
          for item in [execution, qualification, summary]))
    check("new_identity_not_original", execution["original_binary_sha256"]
          == "3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399"
          and execution["original_binary_sha256"] != binary["sha256"])
    check("new_qualification_passed", qualification["passed"] is True and qualification["failure"] is None
          and summary["passed"] is True and execution["passed"] is True and controller["returncode"] == 0)
    check("same_27_checks", len(qualification["validation"]["checks"]) == 27
          and all(v is True for v in qualification["validation"]["checks"].values())
          and qualification["validation"]["checks"] == summary["checks"])
    check("three_exit_codes", {name: run["returncode"] for name, run in qualification["runs"].items()}
          == {"baseline": 0, "bad_asymmetric": 1, "bad_sdd": 1} == summary["fixture_returncodes"])
    check("original_driver_identity", qualification["source_sha256"]
          == ident((frozen/"stats_conformance.py").read_bytes())["sha256"])
    for name, run in qualification["runs"].items():
        input_name = "native_input.json" if name == "baseline" else name+"_input.json"
        check("run_input:"+name, run["input_sha256"] == ident((base/"fixture"/input_name).read_bytes())["sha256"])
        for stream, suffix in [("stdout", ".stdout.json"), ("stderr", ".stderr.txt")]:
            raw = (base/"conformance-results"/(name+suffix)).read_bytes()
            check("run_"+stream+":"+name, ident(raw)["sha256"] == run[stream+"_sha256"])
            check("old_"+stream+"_same:"+name, raw == (OLD/"conformance-results"/(name+suffix)).read_bytes())
    old_result = json.loads((OLD/"conformance-results/results.json").read_bytes())
    check("same_complete_validation", qualification["validation"] == old_result["validation"])
    check("no_new_prepare_compile_consumer", all(execution[k] is False for k in [
        "prepare_executed", "compiler_executed", "consumer_rerun", "model_adopted", "thresholds_changed", "gpu_used"])
          and qualification["validation"]["consumer_executed_in_this_run"] is False)
    loader = json.loads((frozen/"LOADER_INPUT_READBACK.json").read_bytes())
    strip = json.loads((frozen/"STRIP_AND_SIZE.json").read_bytes())
    check("strict_metadata_failure_preserved", loader["original_strict_metadata_gate"] is False
          and execution["original_strict_metadata_gate"] is False and strip["allocated_sections_identical"] is False)
    check("declared_init_array_exception", loader["specific_metadata_difference"]["field"] == "sh_entsize"
          and loader["specific_metadata_difference"]["old"] == 0
          and loader["specific_metadata_difference"]["new"] == 8
          and loader["dt_init_arraysz"] == 16 and loader["dt_init_array"] == 1413976
          and loader["init_array_old"]["content_sha256"] == loader["init_array_new"]["content_sha256"])
    for stream in ["stdout", "stderr"]:
        check("controller_"+stream, controller[stream+"_sha256"]
              == ident((ROG/("controller."+stream+".txt")).read_bytes())["sha256"])

    # Raw official inspect/resume observations are two JSON records in stdout.
    cloud_path = ROOT/"cloud/PROVIDER_ORIGINAL_OBSERVATION.json"
    cloud = json.loads(cloud_path.read_bytes())
    outer = json.loads(cloud["read"]["value"]["content"][0]["text"])
    cloud_records = [json.loads(line) for line in outer["stdout"]["text"].splitlines() if line.strip()]
    observations = {item["observation"]["stage"]: item for item in cloud_records}
    inspect = observations["inspect"]["result"]["result"]
    refusal = observations["resume"]["result"]["error"]
    check("cloud_original_submit_unknown_preserved", inspect["remote_submission_state"] == "MAY_HAVE_BEEN_SENT"
          and inspect["remote_effect_unknown"] is True and inspect["last_error"]["code"] == "TRANSPORT_ERROR")
    check("cloud_official_resume_permission_denied", refusal["code"] == "HTTP_ERROR"
          and refusal["details"]["http_status"] == 403
          and refusal["details"]["denied_permission"] == "kernels.get"
          and refusal["details"]["remote_effect_unknown"] is False)
    output = {
        "schema": "hepta.compact-elf.independent-collected-readback.v1", "passed": all(checks.values()),
        "checks": checks, "scientific_execution_by_reviewer": False,
        "archive": ident(archive.read_bytes()), "archive_member_count": 40, "binary": binary,
        "transport_source": ident((base/"transport_source.py").read_bytes()),
        "candidate_head_digest": qualification["validation"]["candidate_head_digest"],
        "complete_validation_equal_to_original": True, "all_three_stdout_stderr_equal_to_original": True,
        "rog_qualification_checks": 27, "original_strict_metadata_gate": False,
        "timings_seconds": {"driver_recorded": qualification["elapsed_s"],
            "qualification_subprocess": next(x["elapsed_seconds"] for x in execution["stages"] if x["stage"] == "qualification"),
            "worker_before_packaging": execution["elapsed_seconds"], "controller_process": controller["elapsed_seconds"]},
        "cloud_state": {"submit_effect_unknown": True, "submit_error": "TRANSPORT_ERROR",
            "official_resume_http": 403, "denied_permission": "kernels.get", "cloud_success_established": False,
            "new_request_or_account_retry_by_reviewer": False,
            "note": "The permission-denied read operation's remote_effect_unknown=false does not negate the original submit's unknown remote effect."},
        "source_evidence": {"package_manifest": ident((ROG/"sdd_compact_package_manifest.json").read_bytes()),
            "cloud_original_observation": ident(cloud_path.read_bytes()), "readback_source": ident(Path(__file__).read_bytes())},
        "limits": "This independently verifies collected ROG bytes and reported fixed qualification; it does not execute ELF, repeat qualification, claim full behavioral equivalence, rerun full-crate tests, or establish cloud execution."
    }
    with (HERE/"ROG_ACTUAL_READBACK.json").open("x", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"passed": output["passed"], "readback_checks": len(checks), "members": 40,
                      "binary": binary, "cloud_success_established": False}, indent=2))


if __name__ == "__main__":
    main()
