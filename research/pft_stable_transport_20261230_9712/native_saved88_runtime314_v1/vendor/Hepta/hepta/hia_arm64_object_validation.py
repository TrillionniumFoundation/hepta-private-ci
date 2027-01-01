"""Independent semantics of supplied scalar A64 objects; no emission or execution.

This identified Python/Z3 model is not an Arm ISA theorem, final-image check,
complete ABI proof, or execution authorization.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
import time

from .hia_arm64_object_format import Arm64ObjectUnsupported, bind_arm64_scalar_object, require
from .hia_arm64_object_machine import execute_arm64_scalar
from .hia_core_admission_sources import CORE_ADMISSION_SOURCE_FILES
from .hia_native_helpers import native_helpers_identity
from .hia_program import HIAProgramRejected, verify_program

PROFILE = "hepta.hia.arm64-scalar-supplied-object-semantics.v1"
SCHEMA = "hepta.hia.arm64-scalar-object-validation.v1"
PINNED_Z3_VERSION = "4.15.4"
MAX_CORE_BYTES = 128 * 1024
MAX_QUERY_BYTES = 16 * 1024 * 1024
CHECKER_SOURCE_FILES = (
    "hia_arm64_object_format.py", "hia_arm64_object_machine.py",
    "hia_arm64_object_validation.py", *CORE_ADMISSION_SOURCE_FILES,
)
WIDTHS = {"u8": 8, "u32": 32, "u64": 64}
OPERATIONS = frozenset({"const", "int.add.wrap", "int.sub.wrap", "int.mul.wrap"})
_RESERVED_EXPORTS = frozenset({
    "main", "start", "_start", "_init", "_fini", "__gmon_start__",
    "__cxa_finalize", "__dso_handle",
})
ASSUMPTIONS = (
    "The caller provides a live, private, nonwrapping 576-byte stack range below an aligned SP.",
    "The caller's LR is a valid aligned return address and the complete inspected text is mapped unchanged at an aligned code address.",
    "Entry x0-x29 have arbitrary 64-bit values; only each Core argument's declared low bits determine its logical value. LR also obeys the stated return-address precondition.",
    "The independent Python object/decoder/integer/stack/Core models, canonical Core admission, CPython and identified Z3 are trusted.",
    "File snapshots identify source and solver files, not the correspondence of loaded Python/native memory to those files.",
    "No concurrency, signals, faults, stack exhaustion, timing, side-channel, FP/SIMD, pointer authentication or platform process-safety claim is made.",
)


class ValidationDeadline(TimeoutError):
    pass


class Budget:
    """One monotonic deadline; internal owners may share an earlier deadline."""

    def __init__(self, timeout_ms=15000, *, deadline=None):
        if type(timeout_ms) is not int or not 100 <= timeout_ms <= 60000:
            raise ValueError("timeout_ms must be an integer between 100 and 60000")
        self.started = time.monotonic()
        self.timeout_ms = timeout_ms
        self.deadline = self.started + timeout_ms / 1000
        if deadline is not None:
            if type(deadline) not in (float, int) or not self.started < deadline <= self.deadline:
                raise ValidationDeadline("shared validation deadline is invalid or exhausted")
            self.deadline = deadline

    def check(self):
        if time.monotonic() >= self.deadline:
            raise ValidationDeadline("total capture/validation/publication deadline exhausted")

    def remaining_ms(self):
        self.check()
        remaining = int((self.deadline - time.monotonic()) * 1000)
        if remaining < 1:
            raise ValidationDeadline("less than one millisecond remains")
        return remaining


def capture_regular(path, limit, budget, *, retain=False):
    """Bounded opened-inode capture; the CLI's owner also bounds the process."""
    budget.check()
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
                         | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_BINARY", 0))
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= limit:
            raise ValueError("a nonempty regular file within the declared byte limit is required")
        chunks, digest, length = [], sha256(), 0
        while True:
            budget.check()
            data = os.read(descriptor, min(1024 * 1024, limit + 1 - length))
            if not data:
                break
            length += len(data)
            if length > limit:
                raise ValueError("file exceeded its capture limit")
            digest.update(data)
            if retain:
                chunks.append(data)
        after = os.fstat(descriptor)
    finally:
        os.close(descriptor)
    identity = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_size,
                            row.st_mtime_ns, row.st_ctime_ns)
    if identity(before) != identity(after) or length != before.st_size:
        raise RuntimeError("opened file changed during immutable capture")
    budget.check()
    record = {"bytes": length, "sha256": digest.hexdigest()}
    return (b"".join(chunks), record) if retain else record


def _selection():
    selected = sorted(key for key, value in os.environ.items()
                      if key.startswith("HEPTA_HIA_") and key.endswith("_MANIFEST") and value)
    require(not selected and not native_helpers_identity(),
            "this independent hosted validator does not accept selected native helpers")


def _checker_identity(budget):
    _selection()
    root = Path(__file__).resolve().parent
    files = {}
    for name in CHECKER_SOURCE_FILES:
        path = root / name
        if path.is_symlink():
            raise RuntimeError("checker source must be an ordinary installed file")
        files[name] = capture_regular(path, 8 * 1024 * 1024, budget)
    return {"files": files, "sha256": sha256(json.dumps(
        files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}


def _solver_identity(z, budget):
    if z.get_version_string() != PINNED_Z3_VERSION:
        raise RuntimeError("the pinned Z3 4.15.4 implementation is required")
    function = z.z3core.Z3_get_version.__defaults__[0].f
    libraries = [item for item in function._objects.values() if hasattr(item, "_name")]
    if len(libraries) != 1:
        raise RuntimeError("ambiguous loaded solver library")
    library = Path(libraries[0]._name).resolve(strict=True)
    bindings = {}
    for path in sorted(Path(z.__file__).resolve().parent.glob("*.py")):
        bindings[path.name] = capture_regular(path, 8 * 1024 * 1024, budget)
    if not bindings:
        raise RuntimeError("solver binding source is unavailable")
    return {"name": "Z3", "version": z.get_version_string(),
            "binding_files": bindings, "library": capture_regular(library, 128 * 1024 * 1024, budget),
            "python": {"version": sys.version,
                       "executable": capture_regular(Path(sys.executable).resolve(strict=True),
                                                     128 * 1024 * 1024, budget)}}


def _core(source, budget):
    require(type(source) is bytes and 0 < len(source) <= MAX_CORE_BYTES,
            "primitive Core must be immutable bytes of at most 128 KiB")
    budget.check()
    checked = verify_program(source)
    document = checked.as_dict()
    require(checked.structured_bytes is None and document["schema"] == "hepta.hia.program.v8"
            and len(document["functions"]) == 1, "exact primitive v8 with one function is required")
    function = document["functions"][0]
    name = function["name"]
    require(name not in _RESERVED_EXPORTS and not name.startswith("__")
            and checked.scalar_entrypoints == frozenset({name}), "one ordinary scalar export is required")
    require(not function["effects"] and len(function["params"]) <= 6
            and all(p["type"] in WIDTHS for p in function["params"])
            and len(function["returns"]) == 1 and function["returns"][0] in WIDTHS,
            "only up to six unsigned scalar arguments and one unsigned result are supported")
    require(len(function["blocks"]) == 1, "only one straight-line Core block is supported")
    block = function["blocks"][0]
    require(block["id"] == function["entry"] and block["params"] == function["params"]
            and block["term"]["op"] == "ret" and len(block["term"]["values"]) == 1
            and len(block["ops"]) <= 64, "bounded single-return scalar Core is required")
    require(all(op["op"] in OPERATIONS and len(op["out"]) == 1
                and op["out"][0]["type"] in WIDTHS for op in block["ops"]),
            "Core operation is outside unsigned const/add/sub/mul wrapping arithmetic")
    budget.check()
    return checked, function, block


def _core_result(z, context, function, block, initial, budget):
    def normalize(value, typ):
        width = WIDTHS[typ]
        return value if width == 64 else z.ZeroExt(64 - width, z.Extract(width - 1, 0, value))

    values = {param["name"]: normalize(initial[index], param["type"])
              for index, param in enumerate(function["params"])}
    for operation in block["ops"]:
        budget.check()
        name = operation["op"]
        if name == "const":
            value = z.BitVecVal(operation["attrs"]["value"], 64, ctx=context)
        else:
            left, right = (values[n] for n in operation["args"])
            value = left + right if name == "int.add.wrap" else left - right if name == "int.sub.wrap" else left * right
        output = operation["out"][0]
        values[output["name"]] = z.simplify(normalize(value, output["type"]))
    return z.simplify(normalize(values[block["term"]["values"][0]], function["returns"][0]))


def _save(path, record):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _validate(source, object_bytes, target, budget, query_directory):
    result = {"schema": SCHEMA, "profile": PROFILE, "ok": False, "status": "unknown",
              "target": target, "timeout_ms": budget.timeout_ms, "obligations": [],
              "assumptions": list(ASSUMPTIONS), "claims": {},
              "scope": {"supplied_object_only": True, "re_emission_used": False,
                        "final_image_checked": False, "loaded_image_checked": False,
                        "native_execution_observed": False, "adopted": False,
                        "whole_isa_proved": False, "whole_abi_proved": False,
                        "fp_simd_proved": False, "lean_kernel_proved": False,
                        "loaded_python_correspondence_proved": False,
                        "mcp_arm_proof_enabled": False},
              "input_sha256": sha256(source).hexdigest() if type(source) is bytes and len(source) <= MAX_CORE_BYTES else None,
              "object_sha256": sha256(object_bytes).hexdigest() if type(object_bytes) is bytes and len(object_bytes) <= 65536 else None}
    directory = None

    def progress():
        if directory is not None:
            # A crash may preserve this file at any instruction. It is always
            # a diagnostic, never the terminal approval of a supervised owner.
            diagnostic = dict(result, ok=False, status="partial_diagnostic", claims={},
                computed_status=result["status"], computed_ok=result["ok"],
                finality={"terminal": False, "requires_successful_owner_terminal": True})
            _save(directory / "validation.json", diagnostic)

    try:
        budget.check()
        if query_directory is not None:
            candidate = Path(query_directory)
            candidate.mkdir(parents=False, exist_ok=False)
            directory = candidate
            progress()
        result["checker_before"] = _checker_identity(budget)
        checked, function, block = _core(source, budget)
        result["core_sha256"] = sha256(checked.canonical_bytes).hexdigest()
        bound = bind_arm64_scalar_object(object_bytes, function["name"], target)
        result["object_binding"] = bound.binding
        import z3 as z
        budget.check()
        result["solver_before"] = _solver_identity(z, budget)
        context = z.Context()
        initial = tuple(z.BitVec("entry_x" + str(i), 64, ctx=context) for i in range(31))
        sp = z.BitVec("entry_sp", 64, ctx=context)
        bv = lambda value: z.BitVecVal(value, 64, ctx=context)
        assumptions = z.And(z.UGE(sp, bv(576)), z.ULE(sp, bv((1 << 64) - 16)),
                            sp & bv(15) == bv(0), initial[30] & bv(3) == bv(0),
                            initial[30] != bv(0))
        machine = execute_arm64_scalar(bound.text, z, context, initial, sp, budget.check)
        expected = _core_result(z, context, function, block, initial, budget)
        result["machine"] = {"instructions": [
            {"offset": row.offset, "word": f"{row.word:08x}", "operation": row.operation,
             "arguments": list(row.arguments)} for row in machine["decoded"]],
            "instructions_executed": machine["instructions_executed"],
            "frame_bytes": machine["frame_bytes"], "stack_bytes": machine["stack_bytes"],
            "memory_accesses": machine["memory_accesses"],
            "stack_fault_normalization": {
                "schema": "hepta.hia.arm64-stack-word-normalization.v1",
                "actual_decoded_accesses_checked": len(machine["memory_accesses"]),
                "word_bytes": 8, "distance_min": 8, "distance_max": 576,
                "equivalence_counterexample_in_memory_obligation": True,
                "equivalence_uses_caller_preconditions": False},
            "modeled_integer_contract": ["x0 full zero-extended result", "x18", "x19-x29", "SP", "restored LR"],
            "body_frame_record_access_forbidden": True, "full_text_consumed": True,
            "entry_argument_high_bits_arbitrary": True}
        obligations = (
            ("caller_precondition_is_satisfiable", assumptions, "sat"),
            ("stack_accesses_within_owned_initialized_frame", z.Or(
                machine["memory_fault_normalization_counterexample"],
                z.And(assumptions, machine["normalized_memory_fault"])), "unsat"),
            ("integer_callee_state_and_sp_preserved", z.And(assumptions, machine["abi_fault"]), "unsat"),
            ("complete_straight_line_returns_to_restored_lr", z.And(assumptions, machine["termination_fault"]), "unsat"),
            ("full_x0_equals_zero_extended_core_result", z.And(assumptions, machine["result"] != expected), "unsat"),
        )
        total_query_bytes = 0
        for index, (name, proposition, wanted) in enumerate(obligations):
            budget.check()
            solver = z.Solver(ctx=context)
            solver.add(proposition)
            query = solver.to_smt2()
            raw = query.encode("utf-8")
            total_query_bytes += len(raw)
            if total_query_bytes > MAX_QUERY_BYTES:
                raise RuntimeError("total retained SMT query bytes exceed the 16 MiB bound")
            row = {"name": name, "expected": wanted, "result": "pending",
                   "smt2_sha256": sha256(raw).hexdigest(), "bytes": len(raw),
                   "smt2": query, "timeout_ms": budget.remaining_ms()}
            result["obligations"].append(row)
            if directory is not None:
                filename = f"{index + 1:02d}-{name}.smt2"
                (directory / filename).write_bytes(raw)
                row["query_file"] = filename
            progress()
            # File capture/retention consumed the same deadline: recompute,
            # rather than granting a new per-obligation budget.
            row["timeout_ms"] = budget.remaining_ms()
            solver.set(timeout=row["timeout_ms"])
            query_started = time.monotonic()
            outcome = solver.check()
            row.update(result=str(outcome), elapsed_seconds=time.monotonic() - query_started)
            if outcome == z.unknown:
                row["reason_unknown"] = solver.reason_unknown()
            elif outcome == z.sat:
                model = solver.model()
                row["witness"] = {"x" + str(i): model.eval(initial[i], model_completion=True).as_long()
                                  for i in range(31)}
                row["witness"]["sp"] = model.eval(sp, model_completion=True).as_long()
                if wanted == "unsat":
                    row["witness"].update(expected_x0=model.eval(expected, model_completion=True).as_long(),
                                          actual_x0=model.eval(machine["result"], model_completion=True).as_long())
                    if name == "stack_accesses_within_owned_initialized_frame":
                        row["stack_normalization_witness"] = {
                            "distance": model.eval(machine["stack_word_distance"], model_completion=True).as_long(),
                            "identity_counterexample": z.is_true(model.eval(
                                machine["memory_fault_normalization_counterexample"], model_completion=True)),
                            "normalized_memory_fault": z.is_true(model.eval(
                                machine["normalized_memory_fault"], model_completion=True))}
            progress()
            budget.check()
            if str(outcome) != wanted:
                normalization_failed = row.get("stack_normalization_witness", {}).get("identity_counterexample") is True
                result.update(status=("refuted" if outcome == z.sat and wanted == "unsat"
                                      and not normalization_failed else "unknown"),
                              error={"type": ("StackFaultNormalizationNotEstablished" if normalization_failed
                                               else "ObligationNotEstablished"), "message": name})
                break
        result["solver_after"] = _solver_identity(z, budget)
        result["checker_after"] = _checker_identity(budget)
        if result["solver_before"] != result["solver_after"] or result["checker_before"] != result["checker_after"]:
            raise RuntimeError("checker or solver file identity changed during validation")
        budget.check()
        if len(result["obligations"]) == 5 and all(row["result"] == row["expected"] for row in result["obligations"]):
            result.update(ok=True, status="smt_validated_not_executed", claims={
                "core_result_equivalent": True, "bounded_private_stack_only": True,
                "integer_callee_state_preserved": True, "finite_normal_return": True,
                "nonvacuous_caller_precondition": True})
        progress()
        budget.check()
    except Exception as exc:
        result.update(ok=False, claims={}, status=("unsupported" if isinstance(exc, Arm64ObjectUnsupported)
                      else "rejected" if isinstance(exc, HIAProgramRejected) else "unknown"),
                      error={"type": type(exc).__name__, "message": str(exc)})
    result["elapsed_seconds"] = time.monotonic() - budget.started
    try:
        progress()
        budget.check()
    except Exception as exc:
        result.update(ok=False, status="unknown", claims={},
                      publication_error={"type": type(exc).__name__, "message": str(exc)})
        # Diagnostics never carry terminal approval, even if this best-effort
        # final write fails or the owner dies before returning.
        try:
            progress()
        except OSError:
            pass
    return result


def validate_arm64_scalar_object(source, object_bytes, *, target, timeout_ms=15000,
                                query_directory=None):
    """Validate immutable supplied Core/object bytes without compiling/executing.

    Unsupported, refuted, unavailable, late and inconclusive attempts return
    ok=False with retained partial obligations. The CLI additionally supervises
    capture, this validator and publication with one bounded child lifecycle.
    """
    return _validate(source, object_bytes, target, Budget(timeout_ms), query_directory)
