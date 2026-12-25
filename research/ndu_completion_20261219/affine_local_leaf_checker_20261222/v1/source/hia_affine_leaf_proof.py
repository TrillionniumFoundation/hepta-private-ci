"""Local supplied-image validation using the existing Safe Core/Z3 proof interfaces."""
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import sys
import stat
import time

from .hia_safe_core import (ARTIFACT_OBLIGATIONS, SafeCoreRejected, require,
                            CHECKER_SOURCE_FILES, PINNED_Z3_VERSION)
from .hia_affine_leaf_binding import (SCHEMA, PROFILE, LIMITS, PINS, LEAVES,
                                      bind_retained_affine, reference_only_environment)
from .hia_affine_leaf_reference import LeafTheory
from .hia_affine_leaf_machine import LeafExecutor

NEW_SOURCES = (
    "hia_affine_leaf_binding.py", "hia_affine_leaf_decode.py",
    "hia_affine_leaf_reference.py", "hia_affine_leaf_machine.py",
    "hia_affine_leaf_proof.py", "hia_affine_leaf_receipt.py",
)


def bounded_read(path, cap):
    path = Path(path).resolve(strict=True)
    require(type(cap) is int and cap >= 0, "checker identity remaining cap")
    fd, primary, chunks = None, None, []
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        initial = os.fstat(fd)
        require(stat.S_ISREG(initial.st_mode) and initial.st_nlink == 1
                and 0 <= initial.st_size <= cap, "checker identity file cap")
        used = 0
        while True:
            data = os.read(fd, min(65536, initial.st_size + 1 - used))
            used += len(data)
            require(used <= initial.st_size, "checker identity grew")
            if not data:
                break
            chunks.append(data)
        final = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_nlink", "st_mode", "st_mtime_ns", "st_ctime_ns")
        require(all(getattr(initial, k) == getattr(final, k) for k in fields),
                "checker identity changed during read")
        raw = b"".join(chunks)
        require(len(raw) == initial.st_size, "checker identity short EOF")
    except BaseException as exc:
        primary = exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                if primary is None:
                    primary = exc
                else:
                    primary.add_note("identity close also failed: " + repr(exc))
    if primary is not None:
        raise primary
    return raw

def source_identity(compiler_pins=None):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    paths = {"hepta/" + name: root / "hepta" / name for name in CHECKER_SOURCE_FILES}
    for name, module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf = name.rsplit(".", 1)[-1] + ".py"
        if leaf in NEW_SOURCES:
            require(Path(module.__file__).resolve(strict=True) ==
                    Path(__file__).with_name(leaf).resolve(strict=True),
                    "local checker module origin")
            continue
        path = Path(module.__file__).resolve(strict=True)
        relative = path.relative_to(root).as_posix()
        require(relative.startswith("hepta/") and path.suffix == ".py",
                "existing checker module origin")
        paths[relative] = path
    require(len(paths) <= 128, "loaded checker module count")
    rows, total = {}, 0
    for relative, path in sorted(paths.items()):
        raw = bounded_read(path, min(1048576, 4194304-total))
        total += len(raw)
        observed = sha256(raw).hexdigest()
        if compiler_pins is not None:
            require(compiler_pins.get(relative) == observed,
                    "existing module differs from actual d3 dependency: " + relative)
        rows["existing/" + relative] = observed
    for name in NEW_SOURCES:
        rows["local/" + name] = sha256(
            bounded_read(Path(__file__).with_name(name), 32768)).hexdigest()
    return rows


def solver_identity(z):
    # Same ordered binding/library identity wire as hia_safe_core._solver_identity,
    # with explicit byte/count bounds before every read.
    require(z.get_version_string() == PINNED_Z3_VERSION, "pinned solver version")
    function = z.z3core.Z3_get_version.__defaults__[0].f
    libraries = [item for item in function._objects.values() if hasattr(item, "_name")]
    require(len(libraries) == 1, "solver library ambiguity")
    files = []
    for path in Path(z.__file__).parent.glob("*.py"):
        files.append(path)
        require(len(files) <= 64, "solver binding file count")
    require(files, "empty solver binding inventory")
    digest, total = sha256(), 0
    for path in sorted(files):
        raw = bounded_read(path, min(1048576, 4194304-total))
        total += len(raw)
        digest.update(path.name.encode() + b"\0" + raw + b"\0")
    library = Path(libraries[0]._name).resolve(strict=True)
    library_hash = sha256(bounded_read(library, 134217728)).hexdigest()
    return {"name": "Z3", "version": z.get_version_string(),
            "binding_sha256": digest.hexdigest(), "library_sha256": library_hash}


class QueryFiles:
    """Finite file writes only; no process, task, lease or owner lifecycle."""
    def __init__(self, directory):
        self.root = Path(directory).absolute()
        self.root.mkdir(parents=False, exist_ok=False, mode=0o700)
        self.reserved = self.returned = self.completed = self.attempted = 0
        self.failures = []

    def put(self, name, raw):
        require(type(raw) is bytes and "/" not in name and "\\" not in name
                and len(raw) <= 1048576, "retained local query file bound")
        require(self.attempted < 40 and self.reserved + len(raw) <= 18874368,
                "retained local query total bound")
        self.attempted += 1
        self.reserved += len(raw)
        stream, primary = None, None
        try:
            stream = (self.root / name).open("xb")
            offset = 0
            while offset < len(raw):
                n = stream.write(raw[offset:])
                require(type(n) is int and 0 < n <= len(raw)-offset, "query short-write progress")
                offset += n
                self.returned += n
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
                        primary.add_note("query close also failed: " + repr(exc))
        if primary is not None:
            self.failures.append({"name": name, "type": type(primary).__name__,
                                  "message": str(primary)})
            raise primary
        self.completed += 1
        return {"file": name, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}

    def state(self):
        return {"attempted_files": self.attempted, "completed_files": self.completed,
                "reserved_bytes": self.reserved, "returned_write_bytes": self.returned,
                "failures": list(self.failures)}


def validate_affine_leaf_artifact(payload, *, expected_solver, query_directory,
                                  timeout_ms=60000):
    """No Native execution. This result cannot satisfy whole lowering_refinement."""
    require(type(timeout_ms) is int and 100 <= timeout_ms <= 60000, "local total time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name", "version", "binding_sha256", "library_sha256"},
            "actual pinned solver identity required")
    started = time.monotonic()
    deadline = started + timeout_ms / 1000
    files = QueryFiles(query_directory)
    identity, actual_solver, checked = None, None, None
    leaves, reports, first = [], [], None
    status = "unknown"
    phase = "source_and_actual_artifact_binding"

    def checkpoint():
        require(time.monotonic() < deadline, "local proof total deadline")

    def report():
        return {
            "schema": SCHEMA, "profile": PROFILE, "status": status,
            "local_ok": status == "smt_validated_local",
            "complete": status == "smt_validated_local",
            "whole_affine_lowering_refinement": False,
            "machine_checked_hardware_ISA_refinement": False,
            "production_adoption_authority": False,
            "serialized_receipt_authorizes_execution": False,
            "subject": {
                "full_source_sha256": PINS["source"][1],
                "full_flat_image_sha256": PINS["image"][1],
                "canonical_core_sha256": None if checked is None else checked.sha256,
                "local_functions": list(LEAVES),
                "provenance": {k: {"bytes": n, "sha256": h} for k, (n,h) in PINS.items()},
            },
            "source_identity": identity, "solver": actual_solver,
            "obligations": list(reports), "leaves": list(leaves),
            "phase": phase, "first_error": first, "io": files.state(),
            "limits": dict(LIMITS), "elapsed_seconds": time.monotonic()-started,
            "identity_read_actual_bytes_measured": False,
            "assumptions": [
                "Sequential private selfhost ABI: initialized argument words and an exclusive result word.",
                "Live nonwrapping disjoint argument/result ranges, separate from 4 KiB of active stack and return slot.",
                "Exact inspected bytes are executed at the stated local offset; caller-to-offset correspondence is not proved.",
                "The original Python Core verifier, independent Python word/x86 models and identified Z3 are trusted.",
                "UD2 denotes nonreturning abort with prior result bytes; signals, hardware faults and concurrency are excluded.",
            ],
            "unproved": [
                "affine entry/caller-to-leaf ABI and call-site correspondence",
                "remaining twelve declared function bodies and whole-affine termination",
                "three-buffer effects, source/compiler-to-complete-image refinement",
                "hardware ISA and checker implementation soundness",
                "public service ingestion of this flat NativeBuild artifact",
            ],
        }

    try:
        reference_only_environment()
        initial_identity = source_identity()
        checked, selected, compiler_pins = bind_retained_affine(payload, checkpoint)
        identity = source_identity(compiler_pins)
        require(all(identity.get(k) == v for k, v in initial_identity.items()),
                "source changed while binding retained Core")
        phase = "solver_identity"
        z = importlib.import_module("z3")
        actual_solver = solver_identity(z)
        require(actual_solver == expected_solver, "loaded solver differs from selected actual identity")
        checkpoint()
        for name in ("f4", "f6", "f11"):
            phase = name + ":models"
            item = selected[name]
            row = {"function": name, "range": item["range"], "text_sha256": item["text_sha256"],
                   "frame_bytes": item["frame_bytes"], "completed": False,
                   "decode": {}, "core": None, "machine_steps": None, "machine_paths": None,
                   "decoded_instructions": None, "maximum_stack_bytes": None,
                   "symbolic_result_stores": None}
            leaves.append(row)
            t, machine = None, None
            before_models = time.monotonic()
            try:
                remaining = max(1, int((deadline-time.monotonic())*1000))
                t = LeafTheory(z, remaining)
                t.deadline = deadline
                t.arguments(item["function"])
                reference = t.reference(item["function"], item["blocks"])
                machine = LeafExecutor(t, item["text"], t.words, row["decode"])
                observed = machine.run()
            finally:
                row["model_elapsed_seconds"] = time.monotonic()-before_models
                row["core"] = None if t is None else getattr(t, "core_counts", None)
                if machine is not None:
                    row.update(machine_steps=machine.steps, machine_paths=machine.states,
                               decoded_instructions=len(machine.code),
                               maximum_stack_bytes=-machine.minimum_stack_offset,
                               symbolic_result_stores=machine.result_stores)
            rc, ra, rv, rm = t.merge(reference)
            mc, ma, mv, mm = t.merge(observed)
            false = z.BoolVal(False, ctx=t.ctx)
            obligations = (
                ("caller_contract_nonvacuous", z.BoolVal(True, ctx=t.ctx), "sat"),
                ("machine_memory_access_bounds", z.Or(*machine.faults, false), "unsat"),
                ("sysv_stack_alignment_and_preservation", z.Or(*machine.abi_faults, false), "unsat"),
                ("all_inputs_reach_a_terminal_model_outcome", z.Or(z.Not(rc), z.Not(mc)), "unsat"),
                ("core_to_final_image_return_abort_and_caller_bytes",
                 z.Or(ra != ma, z.And(z.Not(ra), rv != mv), rm != mm), "unsat"),
            )
            require(tuple((n,e) for n,_,e in obligations) == ARTIFACT_OBLIGATIONS,
                    "original five-obligation inventory")
            for index, (obligation, violation, expected) in enumerate(obligations):
                phase = name + ":" + obligation
                checkpoint()
                solver = z.Solver(ctx=t.ctx)
                requested_ms = max(1, int((deadline-time.monotonic())*1000))
                solver.set(timeout=requested_ms)
                solver.add(*machine.assumptions(), violation)
                raw = (solver.sexpr()+"\n(check-sat)\n").encode()
                filename = name + "-" + str(index).zfill(2) + "-" + obligation + ".smt2"
                query = files.put(filename, raw)
                record = {"function": name, "name": obligation, "expected": expected,
                          "query_file": query["file"], "query_bytes": query["bytes"],
                          "query_sha256": query["sha256"], "timeout_ms_requested": requested_ms, "started": False,
                          "returned": False, "result": None}
                reports.append(record)
                checkpoint()
                before = time.monotonic()
                record["started"] = True
                try:
                    result = str(solver.check())
                    record.update(returned=True, result=result)
                    if result == "unknown":
                        record["reason_unknown"] = solver.reason_unknown()
                    elif result == "sat" and expected == "unsat":
                        model = solver.model()
                        record["counterexample_u64_hex"] = [
                            format(model.eval(v, model_completion=True).as_long(), "016x") for v in t.words]
                finally:
                    record["solver_elapsed_seconds"] = time.monotonic()-before
                files.put(filename+".result.json",
                          (json.dumps(record, sort_keys=True, indent=2)+"\n").encode())
                checkpoint()
                if result != expected:
                    status = "refuted_local" if result == "sat" and expected == "unsat" else "unknown"
                    raise SafeCoreRejected("local obligation: " + name + ":" + obligation + ":" + result)
            row["completed"] = True
        phase = "final_identity"
        require(len(reports) == 15 and all(x["completed"] for x in leaves), "local complete inventory")
        require(identity == source_identity(compiler_pins) and actual_solver == solver_identity(z),
                "checker or solver changed during local validation")
        checkpoint()
        status, phase = "smt_validated_local", "complete"
    except BaseException as exc:
        first = {"type": type(exc).__name__, "message": str(exc), "phase": phase,
                 "notes": list(getattr(exc, "__notes__", []))}
        validation = report()
        raise SafeCoreRejected("local validation incomplete: " + str(exc),
                               validation=validation) from exc
    return report()
