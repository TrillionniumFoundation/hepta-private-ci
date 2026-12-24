"""One ordinary-worker 12+4 regression. No installed provider or slot operations."""
import time
STARTED = time.monotonic_ns()
DEADLINE = time.monotonic() + 600
from hashlib import sha256
from pathlib import Path
import base64
import json
import os
import re
import shutil
import sys

SOURCE = Path(__file__).resolve().parent
EXPECTED_SOURCE = {"FLOW.template.json", "entry_common.py", "flowlib.py", "run_once.py",
                   "runtime_probe.py", "store_observation.py", "worker_entry.py"}
if {p.name for p in SOURCE.iterdir()} != EXPECTED_SOURCE or any(p.is_symlink() for p in SOURCE.iterdir()):
    raise SystemExit("unexpected isolated workflow source/cache member")
sys.path.insert(0, str(SOURCE))
from entry_common import (ROOT, TREE, PYTHON, REPAIR, need, start, parent_gate,
                          fixed_json, source_after, dependency_files)
from flowlib import (wire, envelope, report, arguments, step_result, positive_measurements)

OUTPUT = ROOT / "run_v1"
MAX_OUTPUT = 256 * 1024 ** 2


class Driver:
    def __init__(self, binding_sha, dependency_sha, profile_sha):
        self.binding_sha, self.dependency_sha, self.profile_sha = binding_sha, dependency_sha, profile_sha
        self.installation = None
        self.installation_file_sha = None
        self.ordinal = self.read_calls = 0
        self.retained_bytes = 0
        self.artifacts = {}
        self.previous = {}
        self.commands = []
        self.env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "TMPDIR": str(OUTPUT / "tmp")}

    def child(self, mode, sent=None):
        from owned_command import run
        from byte_inputs import check_time
        check_time(DEADLINE)
        self.ordinal += 1
        need(self.ordinal <= 2086, "finite_worker_request_count")
        name = f"{self.ordinal:04d}-" + ("manifest" if sent is None else sent["tool"])
        args = [str(PYTHON), "-I", "-S", "-B", str(ROOT / "source_v1/worker_entry.py"),
                self.binding_sha, self.dependency_sha, mode]
        if sent is not None:
            args.append(self.installation_file_sha)
        value = run(args, TREE, self.env, OUTPUT / "commands", name,
                    min(DEADLINE, time.monotonic() + 180), 2 * 1024 ** 2,
                    stdin=b"" if sent is None else wire(sent),
                    stderr_limit=1024 ** 2, disk_root=OUTPUT, disk_limit=MAX_OUTPUT)
        self.commands.append(value["receipt"])
        return value["stdout"]

    def call(self, tool, args):
        sent = envelope(tool, args, self.installation, self.profile_sha)
        return report(self.child("request", sent), sent, self.installation)

    def read_bytes(self, ref):
        from byte_inputs import write_new, check_time
        need(type(ref) is dict and set(ref) == {"id", "sha256", "uri"}
             and re.fullmatch("[0-9a-f]{64}", ref["sha256"]) is not None, "artifact_reference")
        key = ref["id"]
        if key in self.artifacts:
            old, path = self.artifacts[key]
            need(old == ref, "immutable_artifact_reference")
            return path.read_bytes()
        need(len(self.artifacts) < 256, "artifact_inventory_bound")
        cursor, chunks, size, seen = None, [], 0, set()
        while True:
            check_time(DEADLINE)
            self.read_calls += 1
            need(self.read_calls <= 2048, "artifact_page_count_bound")
            args = {"catalog_sha256": self.installation["catalog_sha256"], "artifact": ref,
                    "max_bytes": 65536}
            if cursor is not None:
                need(cursor not in seen, "artifact_cursor_cycle")
                seen.add(cursor)
                args["cursor"] = cursor
            response = self.call("hia_read", args)
            need(response["status"] == "completed", "artifact_read_completed")
            row = response["result"]
            need(row["artifact"] == ref, "artifact_page_identity")
            if row["encoding"] == "utf8":
                data = row["content"].encode("utf-8")
            else:
                need(row["encoding"] == "base64", "artifact_encoding")
                data = base64.b64decode(row["content"], validate=True)
            chunks.append(data)
            size += len(data)
            need(size <= 32 * 1024 ** 2 and self.retained_bytes + size <= 128 * 1024 ** 2,
                 "artifact_byte_bound")
            cursor = row["next_cursor"]
            if cursor is None:
                break
        raw = b"".join(chunks)
        need(sha256(raw).hexdigest() == ref["sha256"], "complete_artifact_SHA256")
        path = OUTPUT / "artifacts" / (ref["sha256"] + ".bin")
        if path.exists():
            need(path.read_bytes() == raw, "shared_artifact_bytes")
        else:
            write_new(path, raw)
        self.retained_bytes += size
        self.artifacts[key] = (dict(ref), path)
        return raw

    def read_json(self, ref):
        return json.loads(self.read_bytes(ref))


def actual_machine(driver, machine_response, deps):
    checks = machine_response["result"]["checks"]
    evidence = {x["claim"]: driver.read_json(x["evidence_artifact"]) for x in checks}
    encoding = evidence["encoding_check"]
    need(encoding["method"] == "complete_native_rederivation" and encoding["bytes_equal"] is True
         and encoding["object_identity_equal"] is True, "actual_complete_encoding_rederivation")
    lowering = evidence["lowering_refinement"]
    validation = lowering["validation"]
    solver = validation["solver"]
    need(lowering["outcome"] == "proved" and lowering["deadline_met"] is True
         and validation["status"] == "smt_validated" and validation["complete"] is True,
         "actual_supplied_native_proof")
    need(solver["version"] == "4.15.4"
         and solver["binding_sha256"] == deps["solver_binding_sha256"]
         and solver["library_sha256"] == deps["solver_library_sha256"],
         "actual_selected_solver_identity")
    obligations = validation["obligations"]
    need(len(obligations) == len(lowering["queries"]) == 5
         and all(x["result"] == x["expected"] for x in obligations), "five_actual_solver_queries")
    for saved, outcome in zip(lowering["queries"], obligations):
        data = driver.read_bytes(saved["artifact"])
        need(sha256(data).hexdigest() == saved["sha256"] == outcome["query_sha256"],
             "full_actual_solver_query")
    return encoding["native_build"]


def build_identity(build, deps):
    tool = build["toolchain"]
    need(tool["mode"] == "gnu-ld" and tool["path"] == deps["linker_path"]
         and tool["sha256"] == deps["files"][deps["linker_path"]]["sha256"],
         "actual_linker_identity")
    need(len(build["commands"]) == 2 and build["parent_death_guarded_linker"] is True,
         "two_recorded_linker_commands")
    return {"toolchain": tool, "commands": build["commands"], "artifact_sha256": build["artifact_sha256"]}


def main():
    need(len(sys.argv) == 3, "expected_source_binding_and_actual_admission_SHA256")
    binding, parent_binding = start(sys.argv[1], DEADLINE)
    from byte_inputs import (write_json, file_identity, tree_identities, check_time)
    from owned_command import owned_bytes
    OUTPUT.mkdir(mode=0o700)
    result = {"schema": "ndu.hia.repaired-isolated-word-result.v1", "passed": False,
              "first_error": None, "original_negative_u64_unchanged": True,
              "installed_runtime_changed": False, "adopted": False,
              "floating_continuation_evaluated": False, "hardware_atomic_CAS": False,
              "Linear_MAC_applicable": False, "model_calls": 0, "native_policy_qualified": False,
              "global_NDU_qualified": False, "steps": [],
              "source_binding_sha256": sys.argv[1], "admission_sha256": sys.argv[2]}
    admission = parent = deps = driver = admission_pin = None
    try:
        need(shutil.disk_usage(ROOT).free >= 1024 ** 3, "starting_free_space_1GiB")
        admission_path = ROOT / "ADMISSION.json"
        admission_pin = file_identity(admission_path, DEADLINE)
        need(admission_pin["sha256"] == sys.argv[2], "root_bound_actual_admission")
        admission = fixed_json(admission_path, admission_pin, DEADLINE)
        parent = parent_gate(admission, DEADLINE)
        result["whole_tree_before_sha256"] = sha256(wire(parent["before"])).hexdigest()
        deps = fixed_json(ROOT / "dependency_probe_v1/RESULT.json", admission["dependencies"], DEADLINE)
        dependency_files(deps, DEADLINE)
        control = admission["dependency_control"]
        need(control["exit_code"] == 0 and control["output_complete"] is True
             and control["durable"] is True and control["terminal_confirmed"] is True
             and control["stdout_eof"] is True and control["stderr_eof"] is True,
             "root_bound_actual_dependency_H")
        for name in ("commands", "tmp", "artifacts"):
            (OUTPUT / name).mkdir(mode=0o700)
        profile = {"schema": "ndu.hia.isolated-administrator-profile.v1",
            "transport": "normal fixed worker stdio under existing H process owner; no MCP provider switch",
            "tree": str(TREE), "state_root": str(OUTPUT / "state"), "artifact_roots": [],
            "source_binding_sha256": sys.argv[1], "admission_sha256": sys.argv[2],
            "dependencies_sha256": admission["dependencies"]["sha256"],
            "ordinary_direct_backend_only": True}
        write_json(OUTPUT / "LOCAL_PROFILE.json", profile)
        profile_sha = file_identity(OUTPUT / "LOCAL_PROFILE.json", DEADLINE)["sha256"]
        driver = Driver(sys.argv[1], admission["dependencies"]["sha256"], profile_sha)
        raw_installation = driver.child("manifest")
        need(len(raw_installation.splitlines()) == 1, "one_actual_installation_manifest")
        installation = json.loads(raw_installation)
        driver.installation = installation
        write_json(OUTPUT / "INSTALLATION.json", installation)
        driver.installation_file_sha = file_identity(OUTPUT / "INSTALLATION.json", DEADLINE)["sha256"]
        describe = driver.call("hia_describe", {"section": "manifest", "language_schema": "hepta.hia.program.v8",
            "observation_key": "ndu-hia-repaired-word-isolated-282018167c22-v1/discover"})
        need(describe["status"] == "completed", "ordinary_discovery_completed")
        manifest = driver.read_json(describe["result"]["manifest"])
        need(manifest["installation"] == installation and manifest["catalog_sha256"]
             == installation["catalog_sha256"], "actual_source_bound_profiles")
        backend = driver.read_json(manifest["profile_manifests"]["backend"])
        need(backend["profile"] == "hepta.hia.program.direct-linux-x86_64.v1"
             and backend["target"] == "x86_64-unknown-linux-gnu"
             and backend["self_hosted"] is False
             and "hepta.hia.program.v8" in backend["core_schemas"],
             "ordinary_direct_profile")
        flow = json.loads((ROOT / "source_v1/FLOW.template.json").read_bytes())
        need(len(flow["steps"]) == 35, "fixed_35_effect_steps")
        for name in ("positive_12", "negative_u64", "above_u64_max", "floating_number", "boolean_as_integer"):
            step = next(row for row in flow["steps"] if row["id"] == name + ".workload")
            original = REPAIR / "tests_v1/fixtures" / ("workload_" + name + ".json")
            need(original.read_bytes().decode("utf-8") == step["arguments"]["source"]["text"],
                 "unchanged_original_workload:" + name)
        builds = []
        for step in flow["steps"]:
            response = driver.call(step["tool"], arguments(step, manifest, driver.previous))
            driver.previous[step["id"]] = response
            result["steps"].append({"id": step["id"], "response": response})
            write_json(OUTPUT / (step["id"] + ".json"), response)
            step_result(step, response)
            if step["tool"] == "hia_emit":
                built = driver.read_json(response["result"]["build_receipt"])
                builds.append(build_identity(built["native_build"], deps))
            if step["id"] == "positive_12.machine":
                builds.append(build_identity(actual_machine(driver, response, deps), deps))
            if step["id"] == "positive_12.evaluate":
                measurements = driver.read_json(response["result"]["measurements"])
                cases = json.loads(flow["steps"][4]["arguments"]["source"]["text"])["cases"]
                result["actual_word_validation"] = positive_measurements(
                    measurements, cases, driver.read_json, driver.read_bytes)
                evaluation = driver.read_json(response["result"]["evaluation_receipt"])
                need(evaluation["planned_workload_complete"] is True and evaluation["termination_confirmed"] is True
                     and evaluation["adopted"] is False and evaluation["net_optimization_benefit_proved"] is False,
                     "ordinary_evaluation_receipt")
                ledger = driver.read_json(response["result"]["full_cost_ledger"])
                need(ledger["entries_truncated"] is False and ledger["net_optimization_benefit_proved"] is False,
                     "complete_prefix_cost_ledger")
                result["cost_ledger"] = response["result"]["full_cost_ledger"]
            need(owned_bytes(OUTPUT) <= MAX_OUTPUT, "actual_owned_output_bytes")
        need(len(builds) == 6 and len(result["steps"]) == 35, "all_fixed_effects_accounted")
        from store_observation import observe
        observed_store = observe(OUTPUT / "state", driver.previous, driver.ordinal, DEADLINE)
        write_json(OUTPUT / "STORE_OBSERVATION.json", observed_store)
        result["complete_store_observation"] = file_identity(OUTPUT / "STORE_OBSERVATION.json", DEADLINE)
        result.update(passed=True, abi_refusals=4, build_receipts=builds,
            registered_reference_cases=24, registered_native_measured_calls=24,
            expected_solver_queries=5, planned_linear_MACs=None,
            byte_proposal_scope="finite u64 conditional word replacement; no shared memory or batch atomicity",
            costs_scope="actual link/query/reference/native/outer work retained; no net benefit claim")
    except BaseException as exc:
        result["passed"] = False
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        try:
            source_after(binding, parent_binding, DEADLINE)
            need(parent is not None and admission is not None and deps is not None,
                 "preconditions_complete_for_final_identity")
            rechecked = parent_gate(admission, DEADLINE)
            after = rechecked["before"]
            need(after == parent["before"], "whole_fixed_tree_unchanged")
            result["whole_tree_after_sha256"] = sha256(wire(after)).hexdigest()
            need(file_identity(ROOT / "ADMISSION.json", DEADLINE) == admission_pin
                 and file_identity(ROOT / "dependency_probe_v1/RESULT.json", DEADLINE)
                 == admission["dependencies"], "actual_bound_metadata_unchanged")
            dependency_files(deps, DEADLINE)
            result["all_source_and_runtime_pins_unchanged"] = True
            need(owned_bytes(OUTPUT) <= MAX_OUTPUT, "final_owned_output_bytes")
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
            result["first_error"] = result["first_error"] or error
            result["final_identity_error"] = error
            result["passed"] = False
        if driver is not None:
            result["actual_worker_commands"] = driver.ordinal
            result["actual_artifact_read_calls"] = driver.read_calls
            result["actual_read_artifacts"] = len(driver.artifacts)
            result["worker_terminal_receipts"] = driver.commands
    result["elapsed_ns_before_result"] = time.monotonic_ns() - STARTED
    result["output_bytes_before_result"] = owned_bytes(OUTPUT)
    write_json(OUTPUT / "RESULT.json", result)
    files = {}
    for directory, dirs, names in os.walk(OUTPUT, followlinks=False):
        need(not any((Path(directory) / n).is_symlink() for n in dirs), "output_directory_symlink")
        for name in sorted(names):
            path = Path(directory) / name
            files[path.relative_to(OUTPUT).as_posix()] = file_identity(path, DEADLINE, MAX_OUTPUT)
    write_json(OUTPUT / "OUTPUT_MANIFEST.json", {"files": files, "excludes_this_manifest": True})
    need(owned_bytes(OUTPUT) <= MAX_OUTPUT, "all_final_output_bytes")
    print(json.dumps({"passed": result["passed"], "completed_effect_steps": len(result["steps"]),
        "word_cases": result.get("actual_word_validation", {}).get("word_cases"),
        "abi_refusals": result.get("abi_refusals"), "result": str(OUTPUT / "RESULT.json")}), flush=True)
    check_time(DEADLINE)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
