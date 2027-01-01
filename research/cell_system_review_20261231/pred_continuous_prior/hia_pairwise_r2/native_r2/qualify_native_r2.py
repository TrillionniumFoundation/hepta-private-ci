"""One frozen R2 finite kernel qualification; does not invoke the old cloud driver."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import runpy
import signal
import struct
import sys
import time
import traceback
import zipfile


def main():
    manifest_path, output = map(Path, sys.argv[1:])
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    task = manifest_path.parent
    output.mkdir(exist_ok=False)
    sys.path.insert(0, str(task))
    from r2_qualification_support import (
        ARTIFACT_SHA, CORE_SHA, ENTRIES, EXPORTS, FRAME_BYTES, GENERATION, PAIRS, SHAPES,
        NativeCalls, change_word, control, exact_error, marker_output, require, sha,
        validate_frame, write_new,
    )
    started = time.monotonic()
    counts = {"native_positive": 0, "native_core_refusals": 0, "native_abi_refusals": 0,
              "vm_positive": 0, "vm_refusals": 0, "host_initial": 0, "host_step": 0,
              "exact_scalar_comparisons": 0, "derived_next_comparisons": 0,
              "host_state_comparisons": 0, "model_constructions": 0}
    native = None
    phase = "guards"
    vm_rows, native_rows, comparisons, refusals, host_diffs = [], [], [], [], []
    max_mass_error = max_metadata_error = 0.0
    (output / "frames").mkdir()
    (output / "host_masses").mkdir()
    (output / "controls").mkdir()

    def deadline(signum=None, frame=None):
        if signum is not None or time.monotonic() - started >= 540:
            raise TimeoutError("frozen 540 second qualification deadline")

    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 540)
    resource.setrlimit(resource.RLIMIT_CPU, (480, 500))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        require(manifest["protocol"] == json.loads((task / "NATIVE_PROTOCOL_R2.json").read_bytes())
                and manifest["protocol"]["schema"] == "hepta.gaussian-r2.native-vm.protocol.v1",
                "frozen protocol copies differ")
        require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
                and sys.flags.optimize == 0, "frozen interpreter flags differ")
        require(not [key for key, value in os.environ.items()
                     if key.startswith("HEPTA_") and value and key != "HEPTA_RUNTIME_JOB_ID"],
                "external HEPTA implementation selector is present")
        inventory = runpy.run_path(manifest["compiler_runner"], run_name="inventory_only")["inventory"]
        compiler_manifest = json.loads(Path(manifest["compiler_manifest"]).read_bytes())
        candidate = Path(compiler_manifest["candidate"])

        def guards():
            require(inventory(Path(compiler_manifest["base"])) == compiler_manifest["base_files"],
                    "fixed compiler base namespace changed")
            require(inventory(candidate) == compiler_manifest["candidate_files"],
                    "fixed R2 compiler candidate namespace changed")
            require(sha(Path(sys.executable).resolve().read_bytes()) == manifest["python_sha256"],
                    "interpreter executable changed")
            require(sha(Path(manifest["artifact"]).read_bytes()) == ARTIFACT_SHA, "compiled ELF changed")
            for row in manifest["inputs"]:
                raw = (task / row["path"]).read_bytes()
                require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                        "frozen numerical input changed: " + row["path"])

        guards()
        write_new(output / "RUN_INTENT.json", {
            "schema": "hepta.gaussian-r2.native-vm.intent.v1", "manifest_sha256": sha(manifest_raw),
            "runtime_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "original_unknown_cloud_job_repeated": False, "new_rule_constructions": 0,
            "owner": 0, "adopt": 0, "new_random_observations": 0,
        })
        sys.path.insert(0, str(candidate))
        from hepta.hia_program import verify_program
        from hepta.hia_agent_buffers import reference_observation
        checked = verify_program(Path(manifest["core"]).read_bytes())
        require(checked.sha256 == CORE_SHA, "canonical Core differs from compiled artifact")
        spec = importlib.util.spec_from_file_location("frozen_gaussian_host", task / "gaussian_node_filter.py")
        host = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = host
        spec.loader.exec_module(host)
        reference = json.loads((task / "REFERENCE_WITH_NEXT_R0.json").read_bytes())
        expected = {(tuple(row["shapes"]), row["pattern"], row["first"], row["cursor"]):
                    row["exact_scalars"] for row in reference["rows"]}
        future = {(tuple(row["shapes"]), row["pattern"], row["first"]): row["next_forecast_plus"]
                  for row in reference["next_after_64"]}
        require(len(expected) == 84 and len(future) == 12, "fixed exact-reference panel differs")
        native = NativeCalls(manifest["artifact"])
        phase = "kernel_execution"

        def vm_compare(label, function, snapshots, native_buffers, status, positive):
            case = {"function": function, "arguments": [{"bytes_hex": raw.hex()} for raw in snapshots]}
            row = reference_observation(checked, case, EXPORTS, steps=10_000_000, heap=65536)
            vm_rows.append({"case": label, "function": function, "observed": row,
                            "native_buffer_sha256": [sha(raw) for raw in native_buffers]})
            write_new(output / ("VM_" + label + ".json"), vm_rows[-1])
            require(row["status"] == "returned" and row["values"] == [status],
                    "VM ordinary return differs from native: " + label)
            require(len(row["buffers"]) == len(native_buffers), "VM buffer count differs")
            for index, observed in enumerate(row["buffers"]):
                raw = native_buffers[index]
                require(observed["argument"] == index and observed["byte_length"] == len(raw)
                        and observed["sha256"] == sha(raw), "complete VM/native buffer digest differs")
            ledger = row["ledger"]
            resources = ledger["resources"]
            require(ledger["program_sha256"] == CORE_SHA
                    and ledger["steps"] <= (2_606_801 if function == "gp_seed" else 7_328_998),
                    "VM exceeds the pre-existing static tick bound")
            require(resources["live_owners"] == resources["live_bytes"]
                    == resources["live_local_loans"] == 0
                    and resources["allocations"] == resources["frees"]
                    and resources["peak_bytes"] <= 43560, "VM resource lifecycle differs")
            if positive:
                require(resources["allocations"] == 1 and resources["peak_bytes"] == 43560,
                        "positive call scratch allocation differs")
            counts["vm_positive" if positive else "vm_refusals"] += 1
            deadline()
            return ledger

        def call(label, function, snapshots, expected_status, *, vm=False, positive=False):
            abi, code, buffers = native.invoke(function, snapshots)
            native_rows.append({"case": label, "function": function, "abi": abi, "core": code,
                                "input_sha256": [sha(raw) for raw in snapshots],
                                "observed_sha256": [sha(raw) for raw in buffers]})
            require(abi == 0 and code == expected_status, "native ordinary status differs: " + label)
            if not positive:
                require(buffers[-1] == snapshots[-1], "ordinary refusal changed complete output")
                counts["native_core_refusals"] += 1
            else:
                counts["native_positive"] += 1
            if vm:
                vm_compare(label, function, snapshots, buffers, code, positive)
            return buffers[-1]

        retained = []
        for shape_index, (shapes, pair) in enumerate(zip(SHAPES, PAIRS)):
            model = (task / "models" / (str(shape_index) + ".bin")).read_bytes()
            host_model = host.GaussianNodeBayes(*[(task / "rules" / name).read_bytes() for name in pair])
            counts["model_constructions"] += 1
            kept_first = kept_final = None
            for local_flow, (pattern, first) in enumerate((p, f) for p in ("constant", "alternating") for f in (0, 1)):
                flow = 4 * shape_index + local_flow
                label = f"f{flow:02d}_t00"
                command = control(model)
                snapshots = (model, command, marker_output())
                state = call(label, "gp_seed", snapshots, 0, vm=local_flow == 0, positive=True)
                values, evidence, forecast = validate_frame(state, model, None, 0, 0)
                host_state = host_model.initial()
                counts["host_initial"] += 1
                cumulative, history = 1.0, 0

                def save_and_compare(tag, state, values, command, host_state, host_evidence, host_forecast):
                    nonlocal max_mass_error, max_metadata_error
                    write_new(output / "frames" / (tag + ".bin"), state)
                    write_new(output / "host_masses" / (tag + ".bin"), struct.pack("<2178d", *host_state.masses))
                    write_new(output / "controls" / (tag + ".bin"), command)
                    mass_error = max(abs(a - b) for a, b in zip(values, host_state.masses))
                    observed_evidence, observed_forecast = struct.unpack_from("<2d", state, 128)
                    metadata_error = max(abs(observed_evidence - host_evidence), abs(observed_forecast - host_forecast))
                    host_diffs.append({"case": tag, "max_mass_absolute_error": mass_error,
                                       "metadata_absolute_error": metadata_error})
                    require(mass_error <= 2e-12 and metadata_error <= 2e-12,
                            "frozen host comparison tolerance failed")
                    max_mass_error = max(max_mass_error, mass_error)
                    max_metadata_error = max(max_metadata_error, metadata_error)
                    counts["host_state_comparisons"] += 1

                save_and_compare(label, state, values, command, host_state, 1.0, 0.5)
                for cursor in range(1, 65):
                    observation = first if pattern == "constant" else first ^ ((cursor - 1) & 1)
                    previous = state
                    command = control(model, previous, observation)
                    label = f"f{flow:02d}_t{cursor:02d}"
                    use_vm = local_flow == 0 and cursor in (1, 2) or local_flow == 3 and cursor == 64
                    snapshots = (model, previous, command, marker_output())
                    state = call(label, "gp_step", snapshots, 0, vm=use_vm, positive=True)
                    history |= observation << (cursor - 1)
                    values, evidence, forecast = validate_frame(state, model, previous, cursor, history)
                    host_result = host_model.step(2 * observation - 1, host_state)
                    counts["host_step"] += 1
                    host_state = host_result.state
                    cumulative *= evidence
                    save_and_compare(label, state, values, command, host_state,
                                     host_result.evidence, host_result.forecast_plus)
                    if local_flow == 0 and cursor == 1:
                        kept_first = state
                    key = (shapes, pattern, first, cursor)
                    if key in expected:
                        # This summary is a host-derived operator on native masses, not a native export.
                        summary = host_model.summary(host.State(host_model.identity, cursor, tuple(values)))
                        actual = {name: summary[name] for name in expected[key] if name in summary}
                        actual.update(evidence=cumulative, step_evidence=evidence, step_forecast_plus=forecast)
                        for name, pair_value in expected[key].items():
                            error, accepted = exact_error(actual[name], pair_value, relative=name == "evidence")
                            comparisons.append({"flow": flow, "cursor": cursor, "field": name,
                                                "actual_hex": actual[name].hex(), "error": error,
                                                "relative": name == "evidence", "accepted": accepted})
                            require(accepted, "frozen exact-reference tolerance failed: " + label + ":" + name)
                            counts["exact_scalar_comparisons"] += 1
                derived_next = host_model.forecast_plus(host.State(host_model.identity, 64, tuple(values)))
                error, accepted = exact_error(derived_next, future[(shapes, pattern, first)])
                comparisons.append({"flow": flow, "cursor": 64, "field": "host_derived_next_forecast",
                                    "actual_hex": derived_next.hex(), "error": error, "relative": False,
                                    "accepted": accepted})
                require(accepted, "frozen derived-next reference tolerance failed")
                counts["derived_next_comparisons"] += 1
                if local_flow == 3:
                    kept_final = state
                print(json.dumps({"completed_flow": flow, "native_calls": native.calls,
                                  "vm_calls": len(vm_rows), "elapsed_seconds": time.monotonic() - started}), flush=True)
                deadline()
            retained.append((model, kept_first, kept_final))

        phase = "rejection_controls"
        for index, (model, first_state, final_state) in enumerate(retained):
            cases = (
                (f"reject_seed_cursor_{index}", "gp_seed",
                 (model, change_word(control(model), 16, 1), marker_output())),
                (f"reject_horizon_{index}", "gp_step",
                 (model, final_state, control(model, final_state, 0), marker_output())),
                (f"reject_generation_{index}", "gp_step",
                 (model, first_state, change_word(control(model, first_state, 1), 32, GENERATION + 1), marker_output())),
            )
            for label, function, snapshots in cases:
                call(label, function, snapshots, 10, vm=True)
                refusals.append({"case": label, "core_status": 10, "complete_output_preserved": True})
        model, first_state, _ = retained[0]
        bad_marker_state = change_word(first_state, 120, 0)
        for label, function, snapshots in (
            ("reject_marker", "gp_step", (model, bad_marker_state,
                                           control(model, bad_marker_state, 1), marker_output())),
            ("reject_nan_model", "gp_seed", (change_word(model, 128, 0x7FF8000000000001),
                                               control(model), marker_output())),
        ):
            call(label, function, snapshots, 10, vm=True)
            refusals.append({"case": label, "core_status": 10, "complete_output_preserved": True})
        for label, snapshots, alias, expected_abi in (
            ("abi_extent", (model, control(model), marker_output() + b"x"), False, 1),
            ("abi_alias", (model + bytes(FRAME_BYTES - len(model)), control(model), marker_output()), True, 4),
        ):
            abi, code, buffers = native.invoke("gp_seed", snapshots, alias_output=alias)
            require(abi == expected_abi and code == 0 and buffers == snapshots,
                    "native ABI refusal status or preservation differs")
            counts["native_abi_refusals"] += 1
            refusals.append({"case": label, "abi_status": abi, "core_entered": False,
                             "complete_buffers_preserved": True, "vm_counterpart": False})

        phase = "acceptance_and_custody"
        require(counts == {"native_positive": 780, "native_core_refusals": 11, "native_abi_refusals": 2,
                           "vm_positive": 12, "vm_refusals": 11, "host_initial": 12, "host_step": 768,
                           "exact_scalar_comparisons": 756, "derived_next_comparisons": 12,
                           "host_state_comparisons": 780, "model_constructions": 3}, "frozen counts differ")
        require(native.calls == 793 and len(vm_rows) == 23, "actual call totals differ")
        require(native.by_function == {"gp_seed": 18, "gp_step": 775}, "native entry totals differ")
        guards()
        write_new(output / "NATIVE_CALLS.json", native_rows)
        write_new(output / "VM_CALLS.json", vm_rows)
        write_new(output / "COMPARISONS.json", comparisons)
        write_new(output / "HOST_STATE_COMPARISONS.json", host_diffs)
        write_new(output / "REFUSALS.json", refusals)
        result = {
            "schema": "hepta.gaussian-r2.native-vm.actual.v1", "checks_passed": True,
            "counts": counts, "native_calls": native.calls, "native_by_function": native.by_function,
            "vm_calls": len(vm_rows), "source_before_after_equal": True,
            "vm_total_steps": sum(row["observed"]["ledger"]["steps"] for row in vm_rows),
            "max_host_mass_absolute_error": max_mass_error,
            "max_host_metadata_absolute_error": max_metadata_error,
            "vm_native_comparison": "actual complete-buffer SHA256 equality using the unmodified official borrowed snapshot adapter",
            "vm_raw_buffers_exposed_by_adapter": False,
            "native_raw_frames": 780, "host_raw_mass_arrays": 780,
            "generation_u64_hex": format(GENERATION, "016x"),
            "original_unknown_cloud_job_repeated": False, "new_random_observations": 0,
            "new_rule_constructions": 0, "training": 0, "adopt": 0, "owner": 0,
            "universal_refinement_proved": False, "service_or_daemon_qualified": False,
            "wall_through_checks_seconds": time.monotonic() - started,
            "acceptance": "requires durable outer exit0, exact archive readback and no FAILURE",
        }
        write_new(output / "NUMERICAL_RESULT.json", result)
        files = [{"path": str(p.relative_to(output)), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                 for p in sorted(output.rglob("*")) if p.is_file()]
        require(sum(row["bytes"] for row in files) <= 64 << 20, "frozen raw output budget exceeded")
        write_new(output / "ARCHIVE_MANIFEST.json", {"files": files})
        archive = output / "NATIVE_VM_R2_RAW.zip"
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            for row in files:
                target.write(output / row["path"], "output/" + row["path"])
            target.write(output / "ARCHIVE_MANIFEST.json", "output/ARCHIVE_MANIFEST.json")
            target.write(manifest_path, "NATIVE_MANIFEST.json")
            for row in manifest["inputs"]:
                target.write(task / row["path"], "inputs/" + row["path"])
        require(archive.stat().st_size <= 32 << 20, "frozen compressed archive budget exceeded")
        with zipfile.ZipFile(archive) as saved:
            require(saved.testzip() is None, "archive CRC failed")
            require(len(saved.namelist()) == len(set(saved.namelist())), "duplicate archive member")
            for row in files:
                raw = saved.read("output/" + row["path"])
                require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "archive full-output readback failed")
            for row in manifest["inputs"]:
                raw = saved.read("inputs/" + row["path"])
                require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "archive frozen-input readback failed")
        final = {"checks_passed": True, "archive_bytes": archive.stat().st_size,
                 "archive_sha256": sha(archive.read_bytes()), "outputs": len(files),
                 "counts": counts, "native_calls": native.calls, "vm_calls": len(vm_rows)}
        write_new(output / "RESULT.json", final)
        descriptor = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        deadline()
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps(final, sort_keys=True), flush=True)
        return 0
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        failure = {"schema": "hepta.gaussian-r2.native-vm.failure.v1", "accepted": False,
                   "phase": phase, "type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "counts": counts,
                   "native_calls": 0 if native is None else native.calls,
                   "vm_returns_retained": len(vm_rows), "owner": 0, "adopt": 0,
                   "original_unknown_cloud_job_repeated": False,
                   "elapsed_at_failure_handler_seconds": time.monotonic() - started}
        for name, data in (("NATIVE_CALLS.json", native_rows), ("VM_CALLS.json", vm_rows),
                           ("COMPARISONS.json", comparisons), ("REFUSALS.json", refusals),
                           ("HOST_STATE_COMPARISONS.json", host_diffs),
                           ("FAILURE.json", failure)):
            if not (output / name).exists():
                write_new(output / name, data)
        if native is not None and native.last_observation is not None:
            last = native.last_observation
            diagnostic = output / "last_native_call"
            diagnostic.mkdir(exist_ok=False)
            for kind in ("inputs", "guarded_allocations"):
                for index, raw in enumerate(last[kind]):
                    write_new(diagnostic / (kind + "_" + str(index) + ".bin"), raw)
            write_new(diagnostic / "STATUS.json", {key: last[key] for key in ("function", "abi", "core")})
        print(json.dumps(failure, sort_keys=True), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
