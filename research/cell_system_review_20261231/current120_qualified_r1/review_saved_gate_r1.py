"""Cross-check saved Current120 build, process and exact-test evidence; no execution."""
import hashlib
import json
from pathlib import Path
import re
import resource
import sys
import xml.etree.ElementTree as ET
import zipfile

resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
archive_path, control_path, output_path = map(Path, sys.argv[1:])
archive_raw = archive_path.read_bytes()
control_raw = control_path.read_bytes()
assert len(archive_raw) == 9494713
assert hashlib.sha256(archive_raw).hexdigest() == "b258465c9e2c4b12af8a38adfc2d003bfb2e77301dcc5fc9f236f35746ce2dc8"
assert hashlib.sha256(control_raw).hexdigest() == "9784948099cd1f1bdc233bc07f9bc86993bc840c096bebc6928834b940485f18"
control = json.loads(control_raw)
assert control["commit"] == "55b05c53f17cdedb61f1c78bfde5c7cd0e12eb15"
assert control["run_id"] == 53257250874 and control["job_id"] == 164927895338
jobs = control["job_observation"]["structuredContent"]["jobs"]
assert len(jobs) == 1 and jobs[0]["id"] == control["job_id"]
assert jobs[0]["status"] == "completed" and jobs[0]["conclusion"] == "success"
assert all(s["conclusion"] == "success" for s in jobs[0]["steps"])
artifacts = control["artifact_listing"]["structuredContent"]["artifacts"]
assert len(artifacts) == 1 and artifacts[0]["id"] == 18451045936
assert artifacts[0]["digest"] == "sha256:" + hashlib.sha256(archive_raw).hexdigest()
assert artifacts[0]["workflow_run"]["head_sha"] == control["commit"]
prefix = "current120-53257250874-1/evidence/"
with zipfile.ZipFile(archive_path) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 117
    assert archive.testzip() is None and not any("FAILURE" in p for p in names)
    def raw(name):
        return archive.read(prefix + name)
    def obj(name):
        return json.loads(raw(name))
    protocol = obj("PROTOCOL.json")
    outer = obj("OUTER_RESULT.json")
    result = obj("gate/RESULT.json")
    assert outer["returncode"] == 0 and outer["failure"] is None
    assert outer["accepted"] and outer["cgroup_closed"] and outer["cgroup_observed_empty"]
    assert outer["unit_properties"]["Result"] == "success"
    assert result["status"] == "passed" and result["test_cases_passed"] == 5
    assert result["full_source_unchanged"] and result["products_unchanged"]
    assert not result["old_2395_reexecuted"]
    calls = obj("gate/CALLS.json")
    assert len(calls) == 13
    assert {c["label"] for c in calls} == set(protocol["commands"])
    for call in calls:
        label = call["label"]
        assert call == obj("gate/" + label + ".receipt.private.json")
        assert call["returncode"] == 0 and call["failure"] is None
        assert call["held_original_leader"] and call["reaped"]
        assert call["complete_original_group_closed"] and call["automatic_retries"] == 0
        assert call["start_new_session"] and call["scans"] >= 2
        child = call["child"]
        for observation in call["group_observations"][-2:]:
            assert len(observation["members"]) == 1
            member = observation["members"][0]
            assert member["state"] == "Z"
            assert all(member[k] == child[k] for k in ("pid", "pgid", "sid", "start_ticks"))
        for suffix in ("stdout", "stderr"):
            data = raw("gate/" + label + "." + suffix)
            assert call[suffix] == {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    build = obj("gate/HIA_BUILD.json")
    assert build["status"] == "built" and build["build_mode"] == "native-selfhost"
    assert build["compiler_fixed_point"] and len(build["modules"]) == 192
    assert set(build["modules"]) == set(build["toolchain"]["modules"])
    assert set(build["platform_components"]) == {"fd_transfer", "fd_sync"}
    assert [g["case"] for g in build["bootstrap_generations"]] == ["B1", "B2", "B3"]
    compiler_sha = "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
    assert build["compiler_sha256"] == compiler_sha
    outputs = obj("gate/NATIVE_OUTPUTS.json")
    output_map = {p["path"]: p for p in outputs}
    assert len(output_map) == len(outputs)
    for generation in build["bootstrap_generations"]:
        assert generation["abi_status"] == 0 and generation["status"] == "returned"
        assert generation["source_unchanged"] and not generation["forbidden_compiler_modules_loaded"]
        assert generation["produced_sha256"] == compiler_sha
        assert output_map[generation["produced_image"]]["sha256"] == compiler_sha
    for name, module in {**build["modules"], **build["platform_components"]}.items():
        compilation = module["compilation"]
        assert compilation["case"] == name and compilation["abi_status"] == 0
        assert compilation["status"] == "returned" and compilation["source_unchanged"]
        assert not compilation["forbidden_compiler_modules_loaded"]
        assert compilation["image_sha256"] == compiler_sha
        saved = output_map[compilation["produced_image"]]
        assert saved["bytes"] == compilation["produced_bytes"]
        assert saved["sha256"] == compilation["produced_sha256"]
    passed = []
    for label, binary, wanted in [
        ("neuron_tests", "codex-hepta-neuron", protocol["required_neuron_tests"]),
        ("physical_tests", protocol["physical_binary_id"], protocol["required_physical_tests"])]:
        xml = raw("gate/" + label + ".junit.xml")
        root = ET.fromstring(xml)
        cases = root.findall(".//testcase")
        assert int(root.attrib["tests"]) == len(cases) == len(wanted)
        assert all(root.attrib[k] == "0" for k in ("skipped", "failures", "errors"))
        identities = [(c.attrib["classname"], c.attrib["name"]) for c in cases]
        assert len(set(identities)) == len(wanted)
        assert set(identities) == {(binary, n) for n in wanted}
        assert all(len(list(c)) == 0 for c in cases)
        stderr = raw("gate/" + label + ".stderr").decode()
        log_cases = re.findall(r"^\s*PASS \[[^\]]+\]\s+\([0-9]+/[0-9]+\)\s+(\S+)\s+(.+)$", stderr, re.M)
        assert set(log_cases) == set(identities) and len(log_cases) == len(identities)
        verification = obj("gate/" + label + ".verification.private.json")
        assert verification["accepted"] and verification["command_exit"] == 0
        assert verification["retry_option"] == 0 and not verification["failures"]
        assert set(map(tuple, verification["actual_case_identities"])) == set(identities)
        assert verification["junit"]["bytes"] == len(xml)
        assert verification["junit"]["sha256"] == hashlib.sha256(xml).hexdigest()
        passed.extend(identities)
    summary = {"schema": "hepta.current120.r1.root-saved-gate-review.v1", "status": "passed",
               "commit": control["commit"], "run_id": control["run_id"], "job_id": control["job_id"],
               "artifact_id": artifacts[0]["id"], "original_job_steps_success": len(jobs[0]["steps"]),
               "original_commands_zero": len(calls), "held_leader_final_scans_each": 2,
               "original_cgroup_closed": True, "original_tests_passed": passed,
               "HIA_modules_built": 192, "platform_components_built": 2,
               "B1_B2_B3_same_compiler_sha256": compiler_sha,
               "original_native_output_identity_records": len(outputs),
               "original_native_output_recorded_bytes": sum(r["bytes"] for r in outputs),
               "original_gate_wall_prepublication_seconds": result["elapsed_before_publication_seconds"],
               "CPUUsageNSec": None, "MemoryPeak": None,
               "build_product_bytes_available_in_artifact": False,
               "saved_hashes_only_for_large_binaries": True,
               "new_compiles": 0, "new_Rust_tests": 0, "new_native_calls": 0,
               "whole_repository_or_all_features_pass_claimed": False}
assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == hashlib.sha256(archive_raw).hexdigest()
assert control_path.read_bytes() == control_raw
with output_path.open("x") as stream:
    json.dump(summary, stream, sort_keys=True, indent=2)
    stream.write("\n")
    stream.flush()
    import os
    os.fsync(stream.fileno())
print(json.dumps(summary, sort_keys=True))
