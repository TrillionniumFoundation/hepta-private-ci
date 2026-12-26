"""One frozen sequence of real HIA/CJ04 episodes; no automatic science retry."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

from artifact_checks import load, require
from check_episode import check


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if type(value) is bytes else (json.dumps(value, indent=2, sort_keys=True)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def command(argv, prefix, timeout):
    artifact = lambda suffix: Path(str(prefix)+suffix)
    started = time.monotonic_ns()
    receipt = {"argv": list(map(str, argv)), "timed_out": False, "returncode": None,
               "automatic_retry": False, "started_unix_ns": time.time_ns()}
    save(artifact(".intent.json"), receipt)
    try:
        with artifact(".stdout").open("xb") as out, artifact(".stderr").open("xb") as err:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
            receipt["pid"] = process.pid
            try:
                receipt["returncode"] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
                # This is the ordinary task-owned example, never a Rust build/test.
                os.killpg(process.pid, signal.SIGKILL)
                receipt["returncode"] = process.wait(timeout=5)
                receipt["descendant_termination_not_inferred"] = True
    finally:
        receipt["wall_ns"] = time.monotonic_ns()-started
        save(artifact(".json"), receipt)
    require(not receipt["timed_out"], "outer episode timed out; preserve all original children/results, stop roster")
    return receipt


def main():
    if not __debug__:
        raise RuntimeError("qualification rejects Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project-root", "reference-root", "compiler-root", "source-manifest", "driver", "driver-build-receipt",
                 "mem-library", "mem-bridge", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    args = parser.parse_args()
    here, output = Path(__file__).resolve().parent, args.output.absolute()
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"status": "FAIL", "new_D": 0, "new_E": 0, "new_training": 0, "automatic_retry": False}
    before, guard = None, None
    save(output / "START.json", {"argv": sys.argv, "started_unix_ns": time.time_ns(), "python": sys.version,
         "python_optimize": sys.flags.optimize, "executable": sys.executable, "platform": platform.platform()})
    try:
        require(digest(args.source_manifest) == args.expected_manifest_sha256, "frozen manifest")
        manifest, protocol, pins = load(args.source_manifest), load(here / "PROTOCOL.json"), load(here / "REFERENCE_PINS.json")
        project, reference, compiler = (path.resolve(strict=True) for path in
                                         (args.project_root, args.reference_root, args.compiler_root))
        require(output.resolve().is_relative_to(Path(protocol["task_root"]).resolve()), "task-owned output root")
        require(str(compiler) == protocol["candidate_source_root"]
                and str(Path(sys.prefix).resolve()) == protocol["candidate_venv_root"], "fixed direct installation")
        require(platform.system() == "Linux" and platform.machine() == "x86_64" and sys.byteorder == "little", "frozen target")
        require(not any(key.startswith("HEPTA_HIA_") and value for key, value in os.environ.items()),
                "do not replace an existing default or selected HIA owner")
        build = load(args.driver_build_receipt)
        require(build["source_manifest_sha256"] == args.expected_manifest_sha256
                and build["base_ref"] == protocol["rust_base"] and build["rustc_release"] == "1.96.0"
                and build["binary_sha256"] == digest(args.driver) and build["unit_tests_passed"] == 4,
                "actual frozen Rust build/test receipt")
        require(build["source_files"] == {path: value for path, value in manifest["files"].items() if path.endswith(".rs")},
                "actually built Rust source bytes differ from the frozen candidate")

        def guard():
            seen = {}
            for category, directory, entries in (("candidate", project, manifest["files"]),
                                                  ("reference", reference, pins["project_files"]),
                                                  ("compiler", compiler, pins["compiler_files"])):
                for name, expected in entries.items():
                    path = directory / name
                    require(path.is_file() and not path.is_symlink() and digest(path) == expected, category+" changed: "+name)
                    seen[category+"/"+name] = expected
            for name, path, expected in (("MEM_library", args.mem_library, pins["MEM_library_sha256"]),
                                         ("MEM_bridge", args.mem_bridge, pins["MEM_bridge_sha256"]),
                                         ("Rust_binary", args.driver, build["binary_sha256"])):
                require(path.is_file() and not path.is_symlink() and digest(path) == expected, name+" changed")
                seen[name] = expected
            expected_modules = {name for name in pins["compiler_files"] if name.startswith("hepta/") and name.endswith(".py")}
            require({str(path.relative_to(compiler)) for path in (compiler/"hepta").rglob("*.py")} == expected_modules,
                    "compiler module inventory changed")
            return seen

        before = guard()
        save(output / "SOURCE_AT_START.json", before)
        save(output / "SOURCE_MANIFEST_AT_START.json", args.source_manifest.read_bytes())
        save(output / "PROTOCOL_AT_START.json", (here / "PROTOCOL.json").read_bytes())
        save(output / "DRIVER_BUILD_RECEIPT.json", args.driver_build_receipt.read_bytes())
        import hepta
        require(Path(hepta.__file__).resolve() == compiler / "hepta/__init__.py", "compiler module source")
        distribution = importlib.metadata.distribution("hia-core")
        direct_url = json.loads(distribution.read_text("direct_url.json"))
        require(direct_url.get("dir_info", {}).get("editable") is True and direct_url.get("url") == compiler.as_uri(),
                "fixed ordinary editable installation")
        save(output / "INSTALLATION.json", {"module": hepta.__file__, "version": distribution.version,
             "direct_url": direct_url, "source_ref": pins["compiler_ref"], "default_changed": False})
        old = reference / "research/cell_system_audit_20261223/moment_horizon_hia_consumer_v1"
        sys.path[:0] = [str(reference), str(old)]
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_agent_service import HIAAgentService
        from service_workflow import RecordedService, Workflow
        from qualification_checks import verify_measurements
        activation = output / "activation"
        (activation / "inputs").mkdir(parents=True)
        state = activation / "service-state"
        service = HIAAgentService(state, artifact_roots=(activation / "inputs",))
        try:
            recorded = RecordedService(service, activation)
            workflow = Workflow(recorded, activation, protocol["public_service"])
            representative = next(row for row in load(old / "REPRESENTATIVES_V1.json")["cases"]
                                  if row["role"] == protocol["activation_representative"])
            source = (old.parent / "moment_horizon_dyadic_v1/cell_moment_horizon_dyadic.hepta").read_bytes()
            binding, measured = workflow.activate([representative], source, assemble_program(source).canonical_bytes)
            measured_counts = verify_measurements(measured, [representative])
            require(measured_counts == {"evaluation_native_calls": 2, "evaluation_vm_cases": 2}, "activation actual counts")
            save(activation / "EVALUATION_CHECK.json", measured_counts)
            save(activation / "BINDING.json", asdict(binding))
            save(activation / "ARTIFACT_INDEX.json", workflow.artifacts)
        finally:
            service.close()
        (output / "episodes").mkdir()
        (output / "commands").mkdir()
        for case in protocol["roster"]:
            name = case["name"]
            config = {"root": str(output / "episodes" / name), "mode": name, "python": sys.executable,
                      "bridge": str(project / "scripts/hepta_cells/hia_mem_horizon_bridge.py"),
                      "episode": str(here / "PUBLIC_EPISODE.json"), "episode_budget_ns": case["budget_ns"],
                      "library": str(args.mem_library.resolve()), "mem_bridge": str(args.mem_bridge.resolve()),
                      "reference_root": str(reference), "venv_root": protocol["candidate_venv_root"],
                      "protocol_path": str(here / "PROTOCOL.json"), "service_state": str(state),
                      "activation_root": str(activation), "binding_path": str(activation / "BINDING.json")}
            config_path = output / (name+".config.json")
            save(config_path, config)
            receipt = command([str(args.driver), "live", str(config_path)], output / "commands" / (name+".live"),
                              protocol["per_episode_supervisor_timeout_seconds"])
            require(receipt["returncode"] == case["expected_exit"], "unexpected live exit; no retry")
            for request in (output/"episodes"/name).rglob("REQUEST.json"):
                terminated = load(request.parent / "TERMINATION.json")
                require(terminated["leader_waited"] is True and terminated["active_group_members"] == [],
                        "unconfirmed original task group; stop before next case")
            run = output/"episodes"/name
            observations = list(run.glob("stage-*/planner/H12_OBSERVATION.json"))
            require(len(observations) == case["H12"], "failure occurred before the predeclared fault phase; stop")
            for observation in observations:
                state_row = load(observation.parent / "CONSUMER_STATE.json")["state"]
                require(state_row["termination_confirmed"] is True and state_row["release_confirmed"] is True,
                        "original public lease remains unresolved; stop")
            if name == "timeout_mem":
                require((run/"stage-0/mem-00/DELAY_AFTER_NATIVE.json").is_file(), "native timeout preceded declared withholding phase")
            if name == "timeout_planner":
                require((run/"stage-0/planner/DELAY_AFTER_RESULT.json").is_file(), "planner timeout preceded declared withholding phase")
            cold_config = {**config, "python": "/absent/closed-loop-python", "bridge": "/absent/closed-loop-bridge",
                           "library": "/absent/MEM-library", "mem_bridge": "/absent/MEM-bridge"}
            cold_path = output / (name+".cold.config.json")
            save(cold_path, cold_config)
            receipt = command([str(args.driver), "cold", str(cold_path)], output / "commands" / (name+".cold"), 30)
            require(receipt["returncode"] == 0, "cold replay failed; no retry")
        service = HIAAgentService(state, artifact_roots=(activation / "inputs",))
        try:
            final_slot = service.inspect_slot(binding.slot)
            save(output / "FINAL_SLOT.json", final_slot)
            require(final_slot["in_flight_leases"] == 0, "original slot has unresolved leases")
        finally:
            service.close()
        checked = check(output, protocol, here / "PRIVATE_EVALUATION.json")
        save(output / "INDEPENDENT_CHECK.json", checked)
        native_total = measured_counts["evaluation_native_calls"] + checked["actual_counts"]["H12"] + checked["actual_counts"]["MEM_raw"]
        result.update(status="PASS", actual_native_calls=native_total, Core_VM_calls=measured_counts["evaluation_vm_cases"], independent_check=checked,
                      scientific_scope="one fixed finite episode plus declared transport faults; no policy advantage or RSI")
    except BaseException as error:
        result.update(status="FAIL", error_type=type(error).__name__, error=str(error),
                      partial_count_policy="original raw artifacts only; missing or unknown outcomes are never imputed")
        save(output / "ERROR.txt", traceback.format_exc().encode())
    finally:
        if before is not None:
            try:
                after = guard()
                save(output / "SOURCE_AT_END.json", after)
                require(before == after, "source identity changed")
            except BaseException as error:
                result.update(status="FAIL", final_source_error=str(error))
        end_children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_ns=time.monotonic_ns()-started, parent_cpu_ns=time.process_time_ns()-cpu,
                      child_user_seconds=end_children.ru_utime-children.ru_utime,
                      child_system_seconds=end_children.ru_stime-children.ru_stime,
                      source_manifest_sha256=args.expected_manifest_sha256)
        save(output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
