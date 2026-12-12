"""One fixed all24 external-point native/value qualification; no optimizer.

The whole original first-order matrix is consumed in its frozen order. Every
native request is a new isolated private transaction from the original parent.
There is no candidate selection, repeated solve or production state change.
"""
import sys
import time
ENTRY = time.monotonic()
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import traceback

HELPER_SHA = "99bb1bd5ca652830da3c80c44a04cdc148cd70f8c3acd518ce6fa81708929326"
BUDGETS = {"owner_CPU": 90, "owner_wall": 180, "watchdog_wall": 185,
           "native_CPU_each": 4, "native_wall_each": 10,
           "checker_CPU": 35, "checker_wall": 60}
H = None


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stable(path):
    first = path.lstat()
    need(path.is_file() and not path.is_symlink() and first.st_nlink == 1, "regular unique file")
    raw = path.read_bytes()
    after = path.lstat()
    need((first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
         and len(raw) == first.st_size, "stable complete file")
    return raw


def pin_read(path, pin):
    raw = stable(path)
    need({"bytes": len(raw), "sha256": sha(raw)} == {k: pin[k] for k in ("bytes", "sha256")}, "full pinned bytes: " + str(path))
    return raw


def measure():
    value = H.usage()
    value["owner_wall_seconds"] = time.monotonic() - ENTRY
    return value


def alarm(_signum, _frame):
    raise TimeoutError("whole 185 second owner watchdog")


def phase(name, command, root, output, env, python, cpu, wall):
    cost = measure()
    need(cost["combined_CPU_seconds"] < 90 and cost["owner_wall_seconds"] < 180, "shared budget remains")
    command = [python, "-I", "-B", str(root / "child_limit.py"), str(cpu), str(cpu + 1), str(4 * (1 << 30))] + command
    return H.stage(name, command, root, env, output, min(wall, 180 - cost["owner_wall_seconds"]),
                   min(cpu, 90 - cost["combined_CPU_seconds"]))


def main():
    global H
    output = reserve = archive = None
    failure = None
    result = {"schema": "hepta.all24.first-order.native-quality.owner.v1", "complete": False,
              "status": "FAILED_RETAINED", "new_optimizer_calls": 0, "new_QR_calls": 0,
              "new_graphs": 0, "production_changes": 0, "automatic_retries": 0,
              "candidate_selection_after_outcomes": False, "shared_model_claim": False,
              "whole_owner_acceptance": BUDGETS, "escaped_descendants_proved_absent": False}
    try:
        need(len(sys.argv) == 4 and sys.flags.optimize == 0 and sys.version_info[:3] == (3, 14, 4), "fixed launch profile")
        pp = Path(sys.argv[1]).resolve()
        root = pp.parent
        raw = stable(pp)
        need(sha(raw) == sys.argv[2], "frozen protocol")
        helper = root / "owner_helpers.py"
        hb = stable(helper)
        need(len(hb) == 23156 and sha(hb) == HELPER_SHA, "qualified fixed own-child controller")
        spec = importlib.util.spec_from_file_location("fixed_owner_helpers", helper)
        H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(H)
        p = H.exact_json(raw)
        need(p["status"] == "FROZEN_AFTER_STATIC_REVIEW" and p["scientific_execution_authorized"] is True
             and p["budgets"] == BUDGETS and p["remote_root"] == str(root), "fixed authorized study")
        need(Path(__file__).resolve() == root / "run_once.py", "exact current owner")
        remaining = 185 - (time.monotonic() - ENTRY)
        need(remaining > 0, "entry-based deadline")
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, remaining)
        need(not H.own_children(), "no prior children; no cleanup authority over foreign work")
        need(ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0, "own-family subreaper")
        H.ISOLATION_ESTABLISHED = True
        need(not H.own_children(), "initial isolated family")
        need(root.stat().st_dev == 66306 and shutil.disk_usage(root).free >= 256 * (1 << 20), "authorized storage and capacity")
        candidate = Path(sys.argv[3])
        need(candidate.parent.resolve() == root and not candidate.exists(), "create-only research output")
        candidate.mkdir()
        output = candidate
        reserve = output / "FAILURE_RECEIPT_RESERVE.bin"
        H.write_bytes(reserve, hashlib.shake_256(b"hepta.all24-native-quality.failure.v1").digest(1 << 20))
        H.write_bytes(output / "PROTOCOL_FROZEN.json", raw)
        for name, pin in p["sources"].items():
            need(Path(name).name == name and name not in (".", ".."), "flat fixed source name")
            H.write_bytes(output / "source" / name, pin_read(root / name, pin))
        for pin in p["executables"].values(): pin_read(Path(pin["path"]), pin)
        python = p["executables"]["python"]["path"]
        native = p["executables"]["native"]["path"]
        need(Path(sys.executable).resolve() == Path(python).resolve(), "actual Python executable")
        for name, pin in p["previous_gradient_evidence"].items():
            evidence = pin_read(Path(pin["path"]), pin)
            H.write_bytes(output / name, evidence)
        prior = H.exact_json(stable(output / "GRADIENT_OWNER_RESULT.json"))
        diagnostics = H.exact_json(stable(output / "GRADIENT_EXACT_DIAGNOSTICS.private.json"))
        need(prior["complete"] is True and prior["status"] == "COMPLETE_FIXED_FIRST_ORDER_AND_EXACT_DIAGNOSTICS_NOT_MODEL_ACCEPTANCE"
             and diagnostics["status"] == "COMPLETE_24_FIXED_PROPOSAL_DIAGNOSTICS_NOT_MODEL_QUALITY_ACCEPTANCE", "full prior diagnostics authority")
        expected_order = [(w["name"], a, k) for w in p["worlds"] for a in p["algorithms"] for k in p["checkpoints"]]
        need(expected_order == [(d["world"], d["algorithm"], d["step"]) for d in diagnostics["results"]]
             and len(expected_order) == 24 and p["algorithms"] == ["dual_pgd", "dual_fista", "dual_cyclic_coordinate"]
             and p["checkpoints"] == [16, 256, 4096, 16384], "all original predeclared candidates; no new subset")
        inputs = Path(p["original_inputs_root"])
        for name, pin in p["original_inputs"].items():
            part = Path(name)
            need(not part.is_absolute() and ".." not in part.parts, "fixed relative original input")
            # Complete original evidence is copied into this retained run archive.
            H.write_bytes(output / "original_inputs" / part, pin_read(inputs / part, pin))
        parent_raw = stable(inputs / "ORIGINAL.MODEL.json")
        anchor = {"sha256": sha(parent_raw), "bytes_hex": parent_raw.hex()}
        originals = {w["name"]: H.exact_json(stable(inputs / w["name"] / "REQUEST.private.json")) for w in p["worlds"]}
        requests = []
        for d in diagnostics["results"]:
            old = originals[d["world"]]
            need(old["anchor"] == anchor, "same parent and anchor for every independent transaction")
            request = {"operation": "transact_neuron_charge244", "parent": anchor, "anchor": anchor,
                       "program": [{"target": "readout", "rect": [0, 3, 0, 49],
                                    "operation": {"opcode": "add", "alpha_word": "3ff0000000000000", "delta_words": d["point_words"]}}],
                       "gate": old["gate"]}
            request_bytes = (json.dumps(request, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
            tag = d["world"] + "__" + d["algorithm"] + "__" + str(d["step"])
            reqpath = output / "requests" / (tag + ".json")
            rp = H.write_bytes(reqpath, request_bytes)
            requests.append({"tag": tag, "request": {"bytes": rp["bytes"], "sha256": rp["sha256"]}})
        H.write_json(output / "NATIVE_REQUEST_MANIFEST.json", {"requests": requests, "selection": False, "new_optimizer_calls": 0})
        temporary = output / "temporary"
        temporary.mkdir()
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC", "TMPDIR": str(temporary)}
        result["stages"] = []
        for item in requests:
            request_path = output / "requests" / (item["tag"] + ".json")
            result["stages"].append(phase(item["tag"], [python, "-I", "-B", str(root / "native_stdin.py"), native, str(request_path), item["request"]["sha256"]],
                                          root, output, env, python, 4, 10))
        result["stages"].append(phase("QUALITY_CHECKER", [python, "-I", "-B", str(root / "check_quality.py"), str(pp), sys.argv[2], str(output)],
                                      root, output, env, python, 35, 60))
        qr = stable(output / "QUALITY_RESULT.json")
        quality = H.exact_json(qr)
        need(quality["status"] == "COMPLETE_ALL24_ACTUAL_NATIVE_ISA_VALUE_AND_ROLLBACK_CHECKS"
             and len(quality["results"]) == 24 and quality["new_native_transactions"] == 24, "all exact actual quality checks complete")
        result["quality"] = {"bytes": len(qr), "sha256": sha(qr),
                             "native_value_accepts": quality["native_value_accepts"],
                             "strict_original_family_accepts": quality["strict_original_family_accepts"],
                             "native_rejections_with_complete_rollback": quality["native_rejections_with_complete_rollback"],
                             "work": quality["work"]}
        for name, pin in p["sources"].items(): pin_read(root / name, pin)
        for pin in p["executables"].values(): pin_read(Path(pin["path"]), pin)
        for pin in p["previous_gradient_evidence"].values(): pin_read(Path(pin["path"]), pin)
        for name, pin in p["original_inputs"].items():
            pin_read(inputs / name, pin)
            pin_read(output / "original_inputs" / name, pin)
        for item in requests: pin_read(output / "requests" / (item["tag"] + ".json"), item["request"])
        need(stable(pp) == raw and not H.own_children() and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT, "full identity and clean family")
        result["all_fixed_quality_and_identity_gates_complete"] = True
    except BaseException:
        failure = traceback.format_exc()
        result["failure"] = failure
        if H is not None:
            try: result["cleanup"] = H.cleanup(time.monotonic() + 5)
            except BaseException: result["cleanup_failure"] = traceback.format_exc()
    if output is not None:
        try:
            if failure is not None: H.write_json(output / "FAILURE.json", {"failure": failure, "observed_cost": measure(), "cleanup_events": H.CLEANUP_EVENTS})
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
        children = H.own_children() if H is not None and H.ISOLATION_ESTABLISHED else None
        no_failure_file = output is not None and not (output / "FAILURE.json").exists()
        final = measure() if H is not None else None
        complete = (failure is None and result.get("all_fixed_quality_and_identity_gates_complete") is True and archive is not None
                    and no_failure_file and children == [] and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT
                    and final["combined_CPU_seconds"] <= 90 and final["owner_wall_seconds"] <= 180)
        result.update(complete=complete, status="COMPLETE_ALL24_NATIVE_QUALITY_QUALIFICATION" if complete else "FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED",
                      cost_through_full_hashing_and_archive_readback=final, archive=archive,
                      remaining_owned_children=children,
                      excluded_tail="only final small owner receipts/readback/stdout/exit; all scientific work and bulk persistence included")
        if output is not None:
            rp = H.write_json(output / "OWNER_RESULT.json", result)
            H.write_json(output / "OWNER_COMPLETE_COST.json", {"status": result["status"], "complete": complete,
                         "result": rp, "authoritative_acceptance_snapshot": final,
                         "measured_through_result_receipt": measure(), "excluded_tail": "this small cost receipt/readback/stdout/exit"})
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0 if complete else 1
    except BaseException:
        result.update(status="FAILED_FINAL_RECEIPT_RETAINED_OR_STDOUT_ONLY", complete=False,
                      final_receipt_failure=traceback.format_exc())
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 1


if __name__ == "__main__":
    sys.exit(main())
