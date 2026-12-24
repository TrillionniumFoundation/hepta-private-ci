"""One finite, single-process qualification. No compiler, Native or model calls."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "qualification_run_v1"
MAX_READ = 256 * 1024 * 1024
MAX_WRITE = 32 * 1024 * 1024
INPUT_ROOT = Path("/home/qian-qi/.cache/ndu-hia-encoder0-affine-source-282018167c22-v2/run_v1")
INPUTS = {
    "source": INPUT_ROOT / "build/modules/affine/affine.hepta",
    "image": INPUT_ROOT / "build/modules/affine/module.image.bin",
    "manifest": INPUT_ROOT / "build/modules/affine/manifest.json",
    "compile_receipt": INPUT_ROOT / "build/modules/affine/module.receipt.json",
    "qualification_result": INPUT_ROOT / "RESULT.json",
    "build": INPUT_ROOT / "build/modules/affine/build.json",
}
ORDER = ("hia_affine_leaf_binding", "hia_affine_leaf_decode",
         "hia_affine_leaf_reference", "hia_affine_leaf_machine",
         "hia_affine_leaf_receipt", "hia_affine_leaf_proof")
COUNTS = {"read_calls": 0, "os_open_attempts": 0, "os_read_calls": 0,
          "os_close_attempts": 0, "read_reserved": 0, "read_returned": 0}
STARTED = time.monotonic()


def check(condition, rule):
    if not condition:
        raise ValueError(rule)


def checkpoint():
    check(time.monotonic()-STARTED < 160, "qualification_160s_deadline")


def read(path, cap, expected=None):
    COUNTS["read_calls"] += 1
    checkpoint()
    path = Path(path).absolute()
    check(path.resolve(strict=True) == path, "regular_unsymlinked_input")
    fd = None
    primary = None
    chunks = []
    try:
        COUNTS["os_open_attempts"] += 1
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        before = os.fstat(fd)
        check(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
              and 0 <= before.st_size <= cap, "regular_single_link_input_bound")
        amount = before.st_size+1
        check(COUNTS["read_reserved"]+amount <= MAX_READ, "qualification_read_cap")
        COUNTS["read_reserved"] += amount
        used = 0
        while True:
            checkpoint()
            COUNTS["os_read_calls"] += 1
            data = os.read(fd, min(65536, amount-used))
            COUNTS["read_returned"] += len(data)
            used += len(data)
            check(used <= before.st_size, "input_extent_changed")
            if not data:
                break
            chunks.append(data)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mode", "st_nlink", "st_mtime_ns", "st_ctime_ns")
        check(all(getattr(before,k) == getattr(after,k) for k in fields),
              "input_changed_during_read")
        raw = b"".join(chunks)
        check(len(raw) == before.st_size, "input_short_eof")
        if expected is not None:
            check(hashlib.sha256(raw).hexdigest() == expected, "input_sha256")
    except BaseException as exc:
        primary = exc
    finally:
        if fd is not None:
            try:
                COUNTS["os_close_attempts"] += 1
                os.close(fd)
            except BaseException as exc:
                if primary is None:
                    primary = exc
                else:
                    primary.add_note("input close also failed: " + repr(exc))
    if primary is not None:
        raise primary
    checkpoint()
    return raw


def write_json(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    check(len(raw) <= 2097152 and "/" not in name, "qualification_metadata_bound")
    stream = None
    primary = None
    try:
        stream = (RUN / name).open("xb")
        check(stream.write(raw) == len(raw), "qualification_metadata_short_write")
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
                if primary is None:
                    primary = exc
                else:
                    primary.add_note("metadata close also failed: " + repr(exc))
    if primary is not None:
        raise primary
    return {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def compiler_snapshot(root, expected):
    check(len(expected) == 1080, "actual_compiler_union_count")
    total, result = 0, {}
    for relative, digest in sorted(expected.items()):
        check(type(relative) is str and not Path(relative).is_absolute()
              and ".." not in Path(relative).parts, "compiler_path")
        raw = read(root / relative, 80*1024*1024-total, digest)
        total += len(raw)
        check(total <= 80*1024*1024, "compiler_snapshot_byte_cap")
        result[relative] = hashlib.sha256(raw).hexdigest()
    return {"files": len(result), "bytes": total, "sha256_by_path": result}


def inventory():
    rows, total = [], 0
    for path in sorted(RUN.rglob("*")):
        check(not path.is_symlink(), "output_symlink")
        if path.is_dir():
            continue
        info = path.stat()
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "output_regular")
        check(len(rows) < 64 and total+info.st_size <= MAX_WRITE, "final_output_cap")
        raw = read(path, min(2097152, MAX_WRITE-total))
        total += len(raw)
        rows.append({"path": path.relative_to(RUN).as_posix(),
                     "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return rows, total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--selection-sha256", required=True)
    args = parser.parse_args()
    RUN.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = {"schema": "ndu.affine-local-leaf-qualification.v1", "passed": False,
              "cases": [], "first_error": None, "cleanup_errors": [],
              "whole_affine_proved": False, "production_adopted": False,
              "HIA_Native_calls_by_entry": 0, "model_calls": 0,
              "old_28_case_result_reused_as_new_proof": False,
              "snapshot_requires_actual_H0_and_complete_EOF": True}
    source_before = None
    compiler_before = None
    payload = None
    proof = None
    freeze = None
    compiler = None

    def start_case(name):
        for row in result["cases"]:
            if row["name"] == name:
                return row
        row = {"name": name, "attempted": True, "passed": False, "status": "incomplete"}
        result["cases"].append(row)
        return row

    def accepted(name, detail):
        start_case(name).update(passed=True, status="passed", detail=detail)

    def refused(name, operation, error_type, fragment):
        start_case(name)
        checkpoint()
        try:
            operation()
        except error_type as exc:
            check(fragment in str(exc), "unexpected_negative_reason:" + name)
            accepted(name, {"error_type": type(exc).__name__, "message": str(exc)})
        else:
            raise ValueError("negative_case_accepted:" + name)

    try:
        check(not any(k.startswith("HEPTA_HIA_") for k in os.environ), "native_selection_present")
        freeze = json.loads(read(ROOT / "SOURCE_FREEZE.json", 32768, args.freeze_sha256))
        source_before = {}
        check(type(freeze["files"]) is list and 1 <= len(freeze["files"]) <= 32,
              "source_freeze_file_cap")
        for row in freeze["files"]:
            check(type(row["bytes"]) is int and 0 <= row["bytes"] <= 65536,
                  "source_freeze_file_size")
            check(type(row["path"]) is str and not Path(row["path"]).is_absolute()
                  and ".." not in Path(row["path"]).parts and row["path"] not in source_before,
                  "source_freeze_path_inventory")
            raw = read(ROOT / row["path"], row["bytes"], row["sha256"])
            source_before[row["path"]] = hashlib.sha256(raw).hexdigest()
        selection = json.loads(read(args.selection, 4096, args.selection_sha256))
        check(set(selection) == {"hepta_root", "z3_site", "solver_identity"},
              "runtime_selection_fields")
        compiler = Path(selection["hepta_root"]).resolve(strict=True)
        check(compiler == Path("/home/qian-qi/.cache/ndu-hia-fixed-compiler-d3-checkout-282018167c22-v1/checkout"),
              "exact_actual_d3_checkout")
        expected_solver = selection["solver_identity"]
        check(type(expected_solver) is dict and expected_solver.get("name") == "Z3"
              and expected_solver.get("version") == "4.15.4", "runtime_solver")
        for key in ("binding_sha256", "library_sha256"):
            check(type(expected_solver.get(key)) is str and len(expected_solver[key]) == 64,
                  "actual_solver_hash_required")
        site = Path(selection["z3_site"]).resolve(strict=True)
        check(site.is_dir(), "retained_solver_site")
        # A fresh empty pycache prefix prevents use of old cached checker bytecode.
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(RUN / "empty_bytecode_cache")
        sys.path[:0] = [str(compiler), str(site)]
        payload = {key: read(path, 131072) for key, path in INPUTS.items()}
        build = json.loads(payload["build"])
        check(hashlib.sha256(payload["build"]).hexdigest() ==
              "ba0524887b2276f4d7ec622f495013d52de9f17f2d3a8accbd601c20536c1f2a",
              "actual_build_identity")
        compiler_before = compiler_snapshot(compiler, build["compiler_dependency"]["files"])
        import hepta
        check(Path(hepta.__file__).resolve(strict=True) == compiler / "hepta/__init__.py",
              "compiler_package_origin")
        modules = {}
        for name in ORDER:
            path = ROOT / "source" / (name + ".py")
            raw = read(path, 32768, source_before["source/" + name + ".py"])
            spec = importlib.util.spec_from_file_location("hepta." + name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            exec(compile(raw, str(path), "exec"), module.__dict__)
            modules[name] = module
        binding, decoder, receipts, checker = (
            modules["hia_affine_leaf_binding"], modules["hia_affine_leaf_decode"],
            modules["hia_affine_leaf_receipt"], modules["hia_affine_leaf_proof"])
        start_case("Q01_actual_binding")
        checked, bound, _pins = binding.bind_retained_affine(payload, checkpoint)
        check(tuple(bound) == ("f4", "f6", "f11"), "fixed_local_bodies")
        accepted("Q01_actual_binding", {"canonical_core_sha256": checked.sha256,
                                       "selected_ranges": {n: v["range"] for n,v in bound.items()}})
        proof_error = None
        try:
            proof = checker.validate_affine_leaf_artifact(
                payload, expected_solver=expected_solver, query_directory=RUN / "queries")
        except BaseException as exc:
            proof_error = exc
            if isinstance(exc, binding.SafeCoreRejected):
                proof = exc.validation
        try:
            if proof is not None:
                for number, leaf in enumerate(proof["leaves"], 2):
                    name = leaf["function"]
                    case = start_case("Q" + str(number).zfill(2) + "_" + name)
                    rows = [r for r in proof["obligations"] if r["function"] == name]
                    matched = ([(r["name"], r["expected"]) for r in rows] ==
                               list(checker.ARTIFACT_OBLIGATIONS)
                               and all(r["started"] is True and r["returned"] is True
                                       and r["result"] == r["expected"] for r in rows)
                               and leaf["completed"] is True)
                    case.update(passed=matched, status="passed" if matched else "incomplete",
                                detail={"reported_queries": len(rows),
                                        "derived_from_actual_local_proof_prefix": True})
            check(proof is not None and proof["complete"] is True,
                  "complete_local_proof_required")
        except BaseException as exc:
            if proof_error is None:
                proof_error = exc
            else:
                proof_error.add_note("local proof prefix accounting: " + repr(exc))
        if proof_error is not None:
            raise proof_error
        query_read = lambda name: read(RUN / "queries" / name, 1048576)
        start_case("Q05_retained_query_custody")
        custody = receipts.check_local_receipt(proof, query_read)
        check(custody["whole_affine_proved"] is False, "scope_not_promoted")
        accepted("Q05_retained_query_custody", custody)
        for number, role in enumerate(binding.PINS, 6):
            bad = dict(payload)
            bad[role] = bytes([bad[role][0] ^ 1]) + bad[role][1:]
            refused("Q" + str(number).zfill(2) + "_changed_" + role,
                    lambda bad=bad: binding.bind_retained_affine(bad, checkpoint),
                    binding.SafeCoreRejected, "retained input identity: " + role)
        for name, raw, reason in (
            ("Q12_CALL", b"\xe8\0\0\0\0\xc3", "unsupported leaf opcode"),
            ("Q13_cycle", b"\xe9\xfb\xff\xff\xff", "leaf cycle or escape"),
            ("Q14_mid_instruction", b"\xe9\xfc\xff\xff\xff\xc3", "leaf branch boundary"),
            ("Q15_truncated", b"\x48\xb8\x01", "truncated leaf instruction"),
        ):
            refused(name, lambda raw=raw: decoder.decode_leaf(raw),
                    decoder.SafeCoreMachineRejected, reason)
        bad = copy.deepcopy(proof)
        bad["whole_affine_lowering_refinement"] = True
        refused("Q16_no_whole_claim", lambda: receipts.check_local_receipt(bad, query_read),
                binding.SafeCoreRejected, "must not promote")
        refused("Q17_changed_query",
                lambda: receipts.check_local_receipt(proof, lambda name: query_read(name)+b" "),
                binding.SafeCoreRejected, "retained local query bytes")
        bad = copy.deepcopy(proof)
        bad["obligations"].pop()
        refused("Q18_incomplete_query_set", lambda: receipts.check_local_receipt(bad, query_read),
                binding.SafeCoreRejected, "complete local evidence")
        check(len(result["cases"]) == 18 and all(r["passed"] for r in result["cases"]),
              "finite_case_count_and_outcomes")
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc),
                                 "notes": list(getattr(exc, "__notes__", []))}
        result["passed"] = False
    finally:
        if proof is not None:
            try:
                write_json("LOCAL_PROOF.json", proof)
            except BaseException as exc:
                result["cleanup_errors"].append({"stage": "proof_save", "error": repr(exc)})
        try:
            if source_before is not None:
                read(ROOT / "SOURCE_FREEZE.json", 32768, args.freeze_sha256)
                source_after = {row["path"]: hashlib.sha256(
                    read(ROOT / row["path"], row["bytes"], row["sha256"])).hexdigest()
                    for row in freeze["files"]}
                result["source_before_after_equal"] = source_before == source_after
                check(result["source_before_after_equal"], "source_after_changed")
            if compiler_before is not None:
                read(args.selection, 4096, args.selection_sha256)
                after = compiler_snapshot(compiler, build["compiler_dependency"]["files"])
                result["compiler_before_after_equal"] = compiler_before == after
                check(result["compiler_before_after_equal"], "compiler_after_changed")
                result["compiler_files"], result["compiler_bytes"] = after["files"], after["bytes"]
            if payload is not None:
                result["retained_inputs_before_after_equal"] = all(
                    read(INPUTS[k], 131072) == v for k,v in payload.items())
                check(result["retained_inputs_before_after_equal"], "retained_input_after_changed")
        except BaseException as exc:
            result["cleanup_errors"].append({"stage": "final_identity", "error": repr(exc)})
        if result["cleanup_errors"]:
            result["passed"] = False
            if result["first_error"] is None:
                result["first_error"] = {"type": "CleanupFailure",
                                         "detail": result["cleanup_errors"][0]}
    result["not_run_case_count"] = 18-len(result["cases"])
    result["attempted_not_passed_case_count"] = sum(not r["passed"] for r in result["cases"])
    result["tracked_io_before_metadata"] = dict(COUNTS)
    result["library_identity_max_data_bytes"] = 276824064 + 13172736
    result["combined_read_reservation_ceiling_bytes"] = 576 * 1024 * 1024
    result["elapsed_before_metadata_seconds"] = time.monotonic()-STARTED
    deadline_failed = False
    try:
        checkpoint()
    except BaseException as exc:
        deadline_failed = True
        result["passed"] = False
        result["cleanup_errors"].append({"stage": "pre_metadata_deadline", "error": repr(exc)})
        if result["first_error"] is None:
            result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    write_json("RESULT.json", result)
    if deadline_failed:
        print(json.dumps({"passed": False, "complete_inventory": False,
                          "reason": "pre_metadata_deadline", "tracked_io_final": dict(COUNTS)}), flush=True)
        return 1
    rows, total = inventory()
    write_json("OUTPUT_MANIFEST.json", {"files": rows, "bytes": total,
                                        "manifest_excludes_itself": True})
    final, final_bytes = inventory()
    check(len(final) <= 64 and final_bytes <= MAX_WRITE, "complete_final_inventory")
    if result["passed"]:
        expected_files = {"LOCAL_PROOF.json", "RESULT.json", "OUTPUT_MANIFEST.json"}
        for row in proof["obligations"]:
            expected_files.update(("queries/" + row["query_file"],
                                   "queries/" + row["query_file"] + ".result.json"))
        check(len(expected_files) == 33 and {r["path"] for r in final} == expected_files,
              "complete_exact_output_members")
    checkpoint()
    print(json.dumps({"passed": result["passed"], "cases": len(result["cases"]),
                      "files": len(final), "bytes": final_bytes,
                      "tracked_io_final": dict(COUNTS),
                      "elapsed_before_stdout_seconds": time.monotonic()-STARTED}), flush=True)
    checkpoint()
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
