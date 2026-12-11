"""One immutable same-P+ three-method first-order experiment, no model gate.

This owner compiles a small std-only Rust proposer, runs its five fixed controls,
executes six fixed cold runs, and checks all 24 checkpoints independently.
Its known own-child controller is imported only after its full hash is checked.
All successful and failed prefixes remain; no retry or best-point selection.
"""
import sys
import time
ENTRY_WALL = time.monotonic()
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import traceback

HELPER_SHA = "99bb1bd5ca652830da3c80c44a04cdc148cd70f8c3acd518ce6fa81708929326"
ALGORITHMS = ("dual_pgd", "dual_fista", "dual_cyclic_coordinate")
BUDGETS = {"owner_CPU": 180, "owner_wall": 300, "watchdog_wall": 305,
           "build_CPU_each": 20, "build_wall_each": 35,
           "test_CPU": 3, "test_wall": 10,
           "optimizer_CPU_each": 22, "optimizer_wall_each": 40,
           "checker_CPU": 25, "checker_wall": 45}
H = None


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stable(path):
    st = path.lstat()
    need(path.is_file() and not path.is_symlink() and st.st_nlink == 1, "ordinary unique file")
    raw = path.read_bytes()
    end = path.lstat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
         (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns, end.st_ctime_ns)
         and len(raw) == st.st_size, "stable full read")
    return raw


def pin_read(path, pin):
    raw = stable(path)
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "full frozen identity: " + str(path))
    return raw


def watchdog(_signal, _frame):
    raise TimeoutError("entry-based 305 second whole-owner watchdog")


def measure():
    out = H.usage()
    out["owner_wall_seconds"] = time.monotonic() - ENTRY_WALL
    return out


def stage(name, command, root, env, output, wall, cpu, python):
    before = measure()
    need(before["combined_CPU_seconds"] < BUDGETS["owner_CPU"]
         and before["owner_wall_seconds"] < BUDGETS["owner_wall"], "shared owner budget remains")
    # The child CPU limit is a hard per-process bound. H.stage accounts the
    # complete waited subtree; total acceptance still uses the shared owner cap.
    command = [python, "-I", "-B", str(root / "child_limit.py"),
               str(cpu), str(cpu + 1), str(4 * (1 << 30))] + command
    return H.stage(name, command, root, env, output,
                   min(wall, BUDGETS["owner_wall"] - before["owner_wall_seconds"]),
                   min(cpu, BUDGETS["owner_CPU"] - before["combined_CPU_seconds"]))


def main():
    global H
    output = None
    reserve = None
    failure = None
    archive = None
    result = {"schema": "hepta.matched-pplus.first-order.owner.v1",
              "complete": False, "status": "FAILED_RETAINED",
              "new_NN_calls": 0, "new_DP_calls": 0, "new_QR_calls": 0,
              "model_quality_or_acceptance_claim": False,
              "automatic_retries": 0, "fresh_graphs": 0,
              "all_24_predeclared_checkpoints_required": True,
              "whole_owner_acceptance": BUDGETS,
              "escaped_or_unobservable_descendants_proved_absent": False}
    try:
        need(len(sys.argv) == 4, "owner protocol frozen-sha new-output-directory")
        need(sys.flags.optimize == 0 and sys.version_info[:3] == (3, 14, 4), "qualified Python profile")
        pp = Path(sys.argv[1]).resolve()
        root = pp.parent
        protocol_raw = stable(pp)
        need(sha(protocol_raw) == sys.argv[2], "frozen protocol argument")
        helper = root / "owner_helpers.py"
        helper_raw = stable(helper)
        need(len(helper_raw) == 23156 and sha(helper_raw) == HELPER_SHA, "original peer-reviewed own-child controller")
        spec = importlib.util.spec_from_file_location("qualified_owner_helpers", helper)
        H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(H)
        protocol = H.exact_json(protocol_raw)
        need(protocol["status"] == "FROZEN_AFTER_STATIC_REVIEW"
             and protocol["scientific_execution_authorized"] is True, "frozen explicit research authority")
        need(protocol["budgets"] == BUDGETS and protocol["algorithms"] == list(ALGORITHMS)
             and protocol["iterations"] == 16384 and protocol["checkpoints"] == [16, 256, 4096, 16384],
             "fixed full schedule and budgets")
        need(protocol["remote_root"] == str(root) and str(Path(__file__).resolve()) == str(root / "run_once.py"),
             "exact owner path")
        remaining = BUDGETS["watchdog_wall"] - (time.monotonic() - ENTRY_WALL)
        need(remaining > 0, "whole owner starts within deadline")
        signal.signal(signal.SIGALRM, watchdog)
        signal.setitimer(signal.ITIMER_REAL, remaining)
        need(not H.own_children(), "no pre-existing owned children; no foreign cleanup")
        need(ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0, "own child subreaper capability")
        H.ISOLATION_ESTABLISHED = True
        need(not H.own_children(), "initial isolated child family")
        need(root.stat().st_dev == 66306 and shutil.disk_usage(root).free >= 256 * (1 << 20),
             "authorized device and bounded storage reserve")
        candidate = Path(sys.argv[3])
        need(candidate.parent.resolve() == root and not candidate.exists(), "create-only owner output")
        candidate.mkdir()
        output = candidate
        reserve = output / "FAILURE_RECEIPT_RESERVE.bin"
        H.write_bytes(reserve, hashlib.shake_256(b"hepta.fixed-pplus-first-order.failure.v1").digest(1 << 20))
        H.write_bytes(output / "PROTOCOL_FROZEN.json", protocol_raw)
        for name, pin in protocol["sources"].items():
            need(Path(name).name == name and name not in (".", ".."), "fixed flat source path")
            raw = pin_read(root / name, pin)
            H.write_bytes(output / "source" / name, raw)
        for name, pin in protocol["executables"].items():
            pin_read(Path(pin["path"]), pin)
        python = protocol["executables"]["python"]["path"]
        rustc = protocol["executables"]["rustc"]["path"]
        need(Path(sys.executable).resolve() == Path(python).resolve(), "actual Python executable identity")
        cert_pin = protocol["original_certificate"]
        cert_raw = pin_read(Path(cert_pin["path"]), cert_pin)
        cert = H.exact_json(cert_raw)
        need([w["world"] for w in cert["worlds"]] == ["IID_000", "IID_001"], "two original already-consumed worlds")
        for declaration, original in zip(protocol["worlds"], cert["worlds"]):
            need(declaration["name"] == original["world"] and declaration["rows"] == original["rows"], "original row binding")
            materials = {
                "P.wire": bytes.fromhex(original["semantic_P_wire_hex"]),
                "Pplus.wire": bytes.fromhex(original["numerical_Pplus_wire_hex"]),
                "OLD_Q147.f64le": b"".join(struct.pack("<Q", int(w, 16)) for w in original["old_Q147_words"]),
            }
            for name, key in (("P.wire", "P"), ("Pplus.wire", "Pplus"), ("OLD_Q147.f64le", "old_Q147")):
                raw = materials[name]
                need({"bytes": len(raw), "sha256": sha(raw)} == declaration[key], "exact predeclared derived input")
                H.write_bytes(output / "inputs" / declaration["name"] / name, raw)
        H.write_json(output / "INPUT_BINDING.json", {"certificate": cert_pin, "worlds": protocol["worlds"],
                     "QR_points_and_multipliers_passed_to_optimizer": False,
                     "input_derivation": "exact original wire and parent words; no generated rows, seeds, model inference or fitted data"})
        temporary = output / "temporary"
        temporary.mkdir()
        binary_dir = output / "bin"
        binary_dir.mkdir()
        env = {"PATH": str(Path(rustc).parent) + ":/usr/bin:/bin", "LANG": "C.UTF-8",
               "LC_ALL": "C.UTF-8", "TZ": "UTC", "TMPDIR": str(temporary)}
        result["build_environment"] = env
        # Baseline x86-64, FMA disabled, no fast math, LTO, Cargo or dependency fetches.
        flags = ["--edition=2021", "-C", "target-cpu=x86-64", "-C", "target-feature=-fma", "-C", "opt-level=3"]
        source = str(root / "dual_gradient.rs")
        test_binary = binary_dir / "dual_gradient_tests"
        optimizer = binary_dir / "dual_gradient"
        result["stages"] = []
        result["stages"].append(stage("BUILD_TESTS", [rustc, source, "--test", *flags, "-o", str(test_binary)], root, env, output, 35, 20, python))
        test_pin = {"bytes": test_binary.stat().st_size, "sha256": sha(stable(test_binary))}
        result["stages"].append(stage("TESTS", [str(test_binary), "--test-threads=1"], root, env, output, 10, 3, python))
        test_stdout = stable(output / "logs" / "TESTS.stdout").decode()
        need("test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out" in test_stdout,
             "all five frozen meaningful controls passed")
        result["stages"].append(stage("BUILD_OPTIMIZER", [rustc, source, *flags, "-o", str(optimizer)], root, env, output, 35, 20, python))
        elf_pin = {"bytes": optimizer.stat().st_size, "sha256": sha(stable(optimizer))}
        result["executed_optimizer"] = elf_pin
        result["executed_test_binary"] = test_pin
        for world in protocol["worlds"]:
            parent = output / "proposals" / world["name"]
            parent.mkdir(parents=True)
            for algorithm in ALGORITHMS:
                tag = world["name"] + "__" + algorithm
                result["stages"].append(stage(tag, [str(optimizer), str(output / "inputs" / world["name"] / "Pplus.wire"), algorithm, str(parent / algorithm)],
                                              root, env, output, 40, 22, python))
        result["stages"].append(stage("EXACT_CHECKER", [python, "-I", "-B", str(root / "check_exact.py"), str(pp), sys.argv[2], str(output)],
                                      root, env, output, 45, 25, python))
        diagnostics_raw = stable(output / "EXACT_DIAGNOSTICS.private.json")
        diagnostics = H.exact_json(diagnostics_raw)
        need(diagnostics["status"] == "COMPLETE_24_FIXED_PROPOSAL_DIAGNOSTICS_NOT_MODEL_QUALITY_ACCEPTANCE"
             and diagnostics["counts"]["proposals"] == 24 and len(diagnostics["results"]) == 24,
             "all checkpoint diagnostics complete, never best-point selection")
        result["diagnostics"] = {"bytes": len(diagnostics_raw), "sha256": sha(diagnostics_raw), "counts": diagnostics["counts"]}
        result["summary"] = [{"world": d["world"], "algorithm": d["algorithm"], "step": d["step"],
                              "original_R0_pass": d["original_R0_pass"], "squared_norm": d["stored_delta_squared_norm_display"],
                              "P": {k: d["polytopes"]["P"][k] for k in ("stored_primal_feasible", "negative_row_indices", "display_only")},
                              "Pplus": {k: d["polytopes"]["Pplus"][k] for k in ("stored_primal_feasible", "negative_row_indices", "display_only")}}
                             for d in diagnostics["results"]]
        for name, pin in protocol["sources"].items(): pin_read(root / name, pin)
        for pin in protocol["executables"].values(): pin_read(Path(pin["path"]), pin)
        pin_read(optimizer, elf_pin)
        pin_read(test_binary, test_pin)
        need(stable(pp) == protocol_raw and pin_read(Path(cert_pin["path"]), cert_pin) == cert_raw,
             "original protocol and certificate unchanged")
        for world in protocol["worlds"]:
            for name, key in (("P.wire", "P"), ("Pplus.wire", "Pplus"), ("OLD_Q147.f64le", "old_Q147")):
                pin_read(output / "inputs" / world["name"] / name, world[key])
        need(not H.own_children() and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT, "clean complete owned child family")
        result["all_fixed_scientific_and_identity_gates_complete"] = True
    except BaseException:
        failure = traceback.format_exc()
        result["failure"] = failure
        if H is not None:
            try: result["cleanup"] = H.cleanup(time.monotonic() + 5)
            except BaseException: result["cleanup_failure"] = traceback.format_exc()
    if output is not None:
        try:
            if failure is not None:
                H.write_json(output / "FAILURE.json", {"failure": failure, "observed_cost": measure(), "cleanup_events": H.CLEANUP_EVENTS})
            archive = H.finalize_archive(output)
        except BaseException:
            result["archive_failure"] = traceback.format_exc()
            failure = failure or result["archive_failure"]
    if reserve is not None:
        try: reserve.unlink()
        except BaseException:
            result["reserve_release_failure"] = traceback.format_exc()
            failure = failure or result["reserve_release_failure"]
    try:
        final = measure() if H is not None else None
        children = H.own_children() if H is not None and H.ISOLATION_ESTABLISHED else None
        complete = (failure is None and result.get("all_fixed_scientific_and_identity_gates_complete") is True
                    and archive is not None and children == [] and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT
                    and final["combined_CPU_seconds"] <= 180 and final["owner_wall_seconds"] <= 300)
        result.update(complete=complete,
                      status="COMPLETE_FIXED_FIRST_ORDER_AND_EXACT_DIAGNOSTICS_NOT_MODEL_ACCEPTANCE" if complete else "FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED",
                      cost_through_full_hashing_and_archive_readback=final,
                      archive=archive, remaining_owned_children=children,
                      excluded_tail="only final small receipts/readback/stdout/process exit; no scientific work")
        if output is not None:
            rp = H.write_json(output / "OWNER_RESULT.json", result)
            H.write_json(output / "OWNER_COMPLETE_COST.json", {"status": result["status"], "complete": complete,
                         "result": rp, "authoritative_acceptance_snapshot": final,
                         "measured_through_result": measure(),
                         "excluded_tail": "this final cost receipt/readback/stdout/process exit"})
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0 if complete else 1
    except BaseException:
        result.update(complete=False, status="FAILED_FINAL_RECEIPT_RETAINED_OR_STDOUT_ONLY",
                      final_receipt_failure=traceback.format_exc())
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 1


if __name__ == "__main__":
    sys.exit(main())
