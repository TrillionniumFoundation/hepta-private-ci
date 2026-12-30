"""One bounded five-obligation refinement of the existing NDU object and ELF.

This consumer imports no producer and never compiles, links, loads or calls the
subject ELF. Z3 is supplied by the separately pinned runner after preflight.
"""
from hashlib import sha256
import json
from pathlib import Path
import time

from hepta.hia_safe_core import (
    ARTIFACT_OBLIGATIONS, ARTIFACT_PROPERTY, ASSUMPTIONS, CLAIMS, LIMITS,
    UNPROVED_OBLIGATIONS, SafeCoreRejected, _checker_source_identity,
    _solver_identity, require,
)
from hepta.hia_safe_core_elf import bind_final_artifact
from checked_mul_core import CheckedMulTheory, admit_subject
from checked_mul_x64 import CheckedMulExecutor


SUBJECT = {
    "core_file_sha256": "fea99d354f9c46a94c1dbb68c55ec58dcf86e65c82fe1801dee147d656f971ea",
    "core_sha256": "a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9",
    "object_sha256": "7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce",
    "final_image_sha256": "8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f",
    "entry_symbol": "ndu_box_monotonicity",
    "foreign_buffer_exports": [],
}
PROFILE = "hepta.ndu-box.checked-u64-mul.supplied-elf.x86_64.v1"


def write_new(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(data)


def validate(core_bytes, object_bytes, final_bytes, z, *, query_directory,
             original_source_identity, expected_solver, event):
    t = CheckedMulTheory(z, 60000)
    reports = []
    machine = None
    reference = observed = None
    binding = checked = None
    query_bytes_total = 0
    final_identity_match = False
    result = {
        "schema": "hepta.ndu-box.machine-refinement.v1", "profile": PROFILE,
        "status": "INCOMPLETE", "ok": False, "complete": False,
        "subject": dict(SUBJECT), "property": ARTIFACT_PROPERTY,
        "validation_mode": "independent_supplied_bytes_with_declared_consumer_extension",
        "original_checker_modified": False, "producer_reemission_used": False,
        "subject_recompiled_or_relinked": False, "subject_native_calls": 0,
        "old_qualification_replayed": False, "model_or_training_calls": 0,
        "numeric_input_domain_assumed": False,
        "abi_argument_count": 5, "unrestricted_argument_bits": 320,
        "core_arithmetic": "exact 64-bit unsigned checked operations; full 128-bit products",
        "obligations": reports, "claims": {},
        "assumptions": list(ASSUMPTIONS),
        "unproved_obligations": [dict(x) for x in UNPROVED_OBLIGATIONS],
        "extra_smt_proof_of_no_abort": False,
        "limits": {**LIMITS, "functions": 1, "blocks": 5, "operations": 37,
                   "abi_argument_words": 5, "borrowed_ranges": 0,
                   "shared_checker_timeout_ms": 60000, "query_count": 5,
                   "single_query_bytes": 16 * 1024 * 1024,
                   "aggregate_query_bytes": 80 * 1024 * 1024},
    }
    query_directory = Path(query_directory)
    try:
        require(not query_directory.exists(), "query directory already exists")
        query_directory.mkdir(parents=False, exist_ok=False)
        for key, data in (("core_file_sha256", core_bytes),
                          ("object_sha256", object_bytes),
                          ("final_image_sha256", final_bytes)):
            require(type(data) is bytes and sha256(data).hexdigest() == SUBJECT[key],
                    "subject bytes differ from the fixed NDU artifact")
        require(_checker_source_identity() == original_source_identity,
                "original checker source identity differs")
        solver_identity = _solver_identity(z)
        require(solver_identity == expected_solver, "loaded solver differs")
        result["checker"] = {
            "name": "ndu_box_machine_proof.validate_ndu.validate",
            "original_source_identity": original_source_identity,
            "solver": solver_identity,
            "extension_source_identity_bound_by_runner": True,
        }
        t.check_time()
        checked, fn, blocks = admit_subject(core_bytes)
        binding = bind_final_artifact(object_bytes, final_bytes, fn["name"])
        t.check_time()
        t.arguments(fn)
        require(len(t.words) == 5 and t.loan is None, "unexpected argument model")
        reference = t.reference(fn, blocks, None)
        machine = CheckedMulExecutor(t, binding, t.words, t.loan)
        require(sum(x.op == "mul_u64_rcx" for x in machine.code.values()) == 12,
                "actual decoded MUL inventory differs")
        observed = machine.run()
        t.check_time()
        # Only the ordinary SysV live-stack contract is assumed. In particular,
        # NO n/b/d/m/delta domain guards are solver assumptions.
        assumptions = [z.UGE(machine.sp, 16384),
                       z.ULE(machine.sp, (1 << 64) - 16),
                       machine.sp & t.bv(15) == 8]
        rc, ra, rv, rm = t.merge(reference)
        mc, ma, mv, mm = t.merge(observed)
        false = z.BoolVal(False, ctx=t.ctx)
        obligations = [
            ("caller_contract_nonvacuous", z.BoolVal(True, ctx=t.ctx), "sat"),
            ("machine_memory_access_bounds", z.Or(*machine.faults, false), "unsat"),
            ("sysv_stack_alignment_and_preservation", z.Or(*machine.abi_faults, false), "unsat"),
            ("all_inputs_reach_a_terminal_model_outcome", z.Or(z.Not(rc), z.Not(mc)), "unsat"),
            ("core_to_final_image_return_abort_and_caller_bytes",
             z.Or(ra != ma, z.And(z.Not(ra), rv != mv), rm != mm), "unsat"),
        ]
        require(tuple((name, expected) for name, _, expected in obligations) == ARTIFACT_OBLIGATIONS,
                "obligation inventory differs from the original five")
        event({"phase": "models_built", "core_paths": len(reference),
               "machine_paths": len(observed), "decoded_instructions": len(machine.code),
               "symbolic_machine_steps": machine.steps})
        for index, (name, violation, expected) in enumerate(obligations):
            t.check_time()
            solver = z.Solver(ctx=t.ctx)
            remaining_ms = max(1, int((t.deadline - time.monotonic()) * 1000))
            solver.set(timeout=remaining_ms)
            solver.add(*assumptions, violation)
            query = (solver.sexpr() + "\n(check-sat)\n").encode()
            require(len(query) <= 16 * 1024 * 1024, "single query byte cap exceeded")
            query_bytes_total += len(query)
            require(query_bytes_total <= 80 * 1024 * 1024, "total query byte cap exceeded")
            filename = f"{index:02d}-{name}.smt2"
            with (query_directory / filename).open("xb") as stream:
                stream.write(query)
            t.check_time()
            remaining_ms = max(1, int((t.deadline - time.monotonic()) * 1000))
            solver.set(timeout=remaining_ms)
            started = time.monotonic()
            answer = str(solver.check())
            row = {"name": name, "result": answer, "expected": expected,
                   "query_file": filename, "query_bytes": len(query),
                   "query_sha256": sha256(query).hexdigest(),
                   "elapsed_seconds": time.monotonic() - started,
                   "solver_timeout_ms": remaining_ms,
                   "reason_unknown": solver.reason_unknown() if answer == "unknown" else None}
            reports.append(row)
            if answer == "sat" and expected != "sat":
                model = solver.model()
                row["counterexample"] = {
                    "abi_words": [model.eval(v, model_completion=True).as_long() for v in t.words],
                    "initial_rsp": model.eval(machine.sp, model_completion=True).as_long(),
                }
            write_new(query_directory / (filename + ".result.json"), row)
            event({"phase": "query_completed", "index": index, **row})
            if answer != expected:
                result["status"] = "UNKNOWN" if answer == "unknown" else "REFUTED"
                break
            t.check_time()
        else:
            require(_checker_source_identity() == original_source_identity and
                    _solver_identity(z) == solver_identity, "checker or solver changed")
            final_identity_match = True
            t.check_time()
            result.update(status="ALL_FIVE_OBLIGATIONS_PASSED", ok=True, complete=True,
                          claims=dict(CLAIMS))
    except BaseException as exc:
        result.update(status="UNKNOWN_OR_REJECTED", ok=False, complete=False,
                      error={"type": type(exc).__name__, "message": str(exc)})
        if isinstance(exc, SafeCoreRejected) and exc.counterexample is not None:
            result["counterexample"] = exc.counterexample
    result["finished_before_shared_deadline"] = time.monotonic() < t.deadline
    if result["complete"] and not result["finished_before_shared_deadline"]:
        result.update(status="DEADLINE_EXHAUSTED", ok=False, complete=False, claims={})
    result["original_checker_and_solver_unchanged_at_success"] = final_identity_match
    result["query_bytes_total"] = query_bytes_total
    result["completed_query_count"] = len(reports)
    result["elapsed_seconds"] = time.monotonic() - t.started
    if binding is not None:
        result["image_binding"] = binding["binding"]
    if checked is not None:
        result["checked_core_sha256"] = checked.sha256
        result["checked_input_sha256"] = checked.input_sha256
    if machine is not None:
        result["model_counts"] = {
            "decoded_instructions": len(machine.code),
            "symbolic_machine_steps": machine.steps,
            "machine_terminal_paths": len(observed) if observed is not None else None,
            "core_terminal_paths": len(reference) if reference is not None else None,
            "maximum_observed_stack_bytes": -machine.minimum_stack_offset,
        }
    return result
