"""Conditional same-image buffer-word proof using the existing proof/byte IO interfaces."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time
from .hia_safe_core import ARTIFACT_OBLIGATIONS, CHECKER_SOURCE_FILES, SafeCoreRejected, require
from .hia_affine_leaf_binding import PINS, reference_only_environment
from .hia_affine_leaf_proof import bounded_read, solver_identity, QueryFiles
from .hia_affine_buffer_binding import PROFILE, SCHEMA, LIMITS, SUBJECTS, bind_buffer_words
from .hia_affine_buffer_reference import BufferTheory
from .hia_affine_buffer_machine import BufferExecutor
from .hia_affine_buffer_bounds import METHOD, REDUCTION_LIMITS, reduce_memory_bounds
from .hia_affine_buffer_coverage import COVERAGE_METHOD, COVERAGE_LIMITS, reduce_coverage

LEAF_ROOT = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/source")
LEAF_HASHES = {
    "hia_affine_leaf_binding.py":"8d9d6be23ba93db4b5ba9250625dd8d3bada667ee93ad9acf3ead6a26e8831f3",
    "hia_affine_leaf_decode.py":"87275eac0777d68d09b572ce901506bd72b17c7b4f78212b34f3b72e2afea987",
    "hia_affine_leaf_reference.py":"6d9d877102ccc6f7f36e6957acb90c491f512a85257ddc122689a01e4ff23f9a",
    "hia_affine_leaf_machine.py":"c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
    "hia_affine_leaf_proof.py":"c19c5c8fbcfdfec282a779f0dbc8323b1b4fbc730ab087db095e38557d4c7fcf",
    "hia_affine_leaf_receipt.py":"ded5974e8fa233dff47ed26236868e4ddce6dadbc5746fddaa5796f9e5f1b768",
}
NEW_NAMES = tuple("hia_affine_buffer_"+name for name in
                  ("binding", "decode", "reference", "memory", "machine", "bounds", "coverage", "proof", "receipt"))
OBLIGATIONS = ARTIFACT_OBLIGATIONS+(
    ("both_models_eight_backedge_cutoffs_and_index_invariants", "unsat"),
    ("original_core_independent_eight_byte_prefix_specification", "unsat"),
)
PROOF_LIMITS = {"main_queries": 14, "query_bytes_each": 1048576,
                "main_query_files": 40, "main_query_bytes": 18874368, "timeout_ms": 60000}

def source_identity(compiler_pins):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    allowed = {name[:-3]:LEAF_ROOT/name for name in LEAF_HASHES}
    allowed.update({name:Path(__file__).with_name(name+".py") for name in NEW_NAMES})
    paths = {"existing/hepta/"+name:root/"hepta"/name for name in CHECKER_SOURCE_FILES}
    for name,module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf,path = name.rsplit(".",1)[-1],Path(module.__file__).resolve(strict=True)
        if leaf in allowed:
            require(path == allowed[leaf].resolve(strict=True), "buffer extension module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py", "buffer compiler module origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "buffer compiler loaded-source count")
    for name,path in allowed.items():
        paths["extension/"+name+".py"] = path
    rows,total = {},0
    for key,path in sorted(paths.items()):
        raw = bounded_read(path,min(1048576,5242880-total))
        total += len(raw)
        digest = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[9:]) == digest, "buffer actual compiler source identity")
        elif key[10:] in LEAF_HASHES:
            require(LEAF_HASHES[key[10:]] == digest, "buffer inherited leaf source identity")
        rows[key] = digest
    return rows



def query_once(z, theory, files, record, violation, assumptions, deadline):
    theory.check_time()
    original = list(assumptions)+[violation]
    record.update(started=False, returned=False, result=None, serialization_complete=False)
    solver = z.Solver(ctx=theory.ctx)
    solver.add(*original)
    admitted = solver.assertions()
    require(len(admitted) == len(original) and all(a.eq(b) for a,b in zip(admitted,original)),
            "buffer checked solver assertions equal original")
    record["assertion_count"] = len(original)
    record["solver_assertions_equal"] = True
    before = time.monotonic()
    try:
        raw = (solver.sexpr()+"\n(check-sat)\n").encode()
        record["serialization_complete"] = True
        record["serialized_bytes"] = len(raw)
    finally:
        record["serialization_elapsed_seconds"] = time.monotonic()-before
    require(len(raw) <= PROOF_LIMITS["query_bytes_each"], "buffer query byte cap")
    saved = files.put(record["query_file"], raw)
    record.update(query_bytes=saved["bytes"], query_sha256=saved["sha256"])
    theory.check_time()
    requested = max(1, int((deadline-time.monotonic())*1000))
    solver.set(timeout=requested)
    record["timeout_ms_requested"] = requested
    record["started"] = True
    before = time.monotonic()
    try:
        answer = solver.check()
        record.update(returned=True, result=str(answer))
        if record["result"] == "unknown":
            record["reason_unknown"] = solver.reason_unknown()
        elif record["result"] == "sat":
            model = solver.model()
            record["u64_witness_hex"] = [
                format(model.eval(w,model_completion=True).as_long(),"016x") for w in theory.words]
            printed = str(model)
            record["diagnostic_model_text"] = printed[:16384]
            record["manual_16384_character_truncation"] = len(printed) > 16384
            record["diagnostic_text_is_complete_valuation"] = False
    finally:
        record["solver_elapsed_seconds"] = time.monotonic()-before
    files.put(record["query_file"]+".result.json",
              (json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    theory.check_time()
    require(record["result"] == record["expected"],
            "buffer obligation:"+record["name"]+":"+str(record["result"]))


def differences(z, left, right):
    lc, la, lv, lm = left
    rc, ra, rv, rm = right
    return z.Or(la != ra, z.And(z.Not(la), lv != rv), lm != rm)


def machine_counts(machine):
    if machine is None:
        return None
    return {"complete": getattr(machine,"run_complete",False),
        "steps": machine.steps, "states": machine.states,
        "decoded_instructions": len(machine.code),
        "terminal_outcomes": len(machine.outcomes),
        "maximum_stack_bytes": -machine.minimum_stack_offset,
        "result_stores": machine.result_stores, "byte_loads": machine.byte_loads,
        "byte_stores": machine.byte_stores, "imul_steps": machine.imul_steps,
        "header_observations": machine.header_observations,
        "maximum_backedges": machine.maximum_backedges,
        "cutoff_paths": len(machine.cutoff_paths),
        "invariant_checks": len(machine.invariant_faults),
        "memory_access_checks": len(machine.faults), "abi_checks": len(machine.abi_faults)}

ASSUMPTIONS = (
    "The supplied complete flat-image text is immutable for the entire call.",
    "The actual f1/f3 entry offsets and initialized 16-byte Core argument slots are selected by the caller.",
    "The nonempty buffer, argument table, exclusive result word, code and 4 KiB stack are live nonwrapping disjoint ranges.",
    "An empty buffer may have any pointer; every attempted byte access then aborts before accessing that byte.",
    "Stack, argument and code storage are ownership-separated from the shared observable caller-byte Array.",
    "UD2 is a nonreturning abort; all earlier mutable-buffer writes remain visible, without implicit rollback.",
    "Execution is sequential; asynchronous faults, concurrent mutation and allocation/lifetime changes are excluded.",
    "The fixed Core verifier, independent Python models and identified Z3 implement their stated semantics.",
)
UNPROVED = (
    "f0 caller-to-helper argument layout and all 32-by-128 affine loop invariants",
    "f0 three-buffer borrowing, copy_range and atomic publication",
    "actual executable mapping, permission enforcement, hardware ISA and checker soundness",
    "public lowering_refinement admission and whole-affine compiler refinement",
)

def validate_buffer_words(payload, *, expected_solver, query_directory, timeout_ms=60000):
    require(type(timeout_ms) is int and 100 <= timeout_ms <= PROOF_LIMITS["timeout_ms"],
            "buffer total proof deadline")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name", "version", "binding_sha256", "library_sha256"},
            "actual pinned solver identity required")
    started = time.monotonic()
    deadline = started+timeout_ms/1000
    files = QueryFiles(query_directory)
    checked = identity = identity_after = actual_solver = solver_after = None
    bodies, queries, first = [], [], None
    status, phase = "unknown", "retained_source_and_image"

    def checkpoint():
        require(time.monotonic() < deadline, "buffer total proof deadline")

    def report():
        complete = status == "smt_validated_local"
        return {"schema": SCHEMA, "profile": PROFILE, "status": status,
            "local_ok": complete, "complete": complete,
            "whole_affine_lowering_refinement": False,
            "machine_checked_hardware_ISA_refinement": False,
            "production_adoption_authority": False,
            "serialized_receipt_authorizes_execution": False,
            "subject": {"full_source_sha256": PINS["source"][1],
                "full_flat_image_sha256": PINS["image"][1],
                "canonical_core_sha256": None if checked is None else checked.sha256,
                "local_functions": list(SUBJECTS),
                "provenance": {k: {"bytes": n, "sha256": h} for k,(n,h) in PINS.items()}},
            "bodies": list(bodies), "obligations": list(queries),
            "source_identity": identity, "source_identity_after": identity_after,
            "solver": actual_solver, "solver_after": solver_after,
            "limits": dict(LIMITS), "proof_limits": dict(PROOF_LIMITS),
            "memory_bounds_method": METHOD, "memory_bounds_limits": dict(REDUCTION_LIMITS),
            "memory_bounds_functions": ["f1","f3"],
            "coverage_method": COVERAGE_METHOD, "coverage_limits": dict(COVERAGE_LIMITS),
            "coverage_functions": ["f1","f3"],
            "assumptions": list(ASSUMPTIONS), "unproved": list(UNPROVED),
            "phase": phase, "first_error": first, "io": files.state(),
            "actual_queries": {"attempted": len(queries),
                "solver_checks_started": sum(q.get("started") is True for q in queries),
                "solver_checks_returned": sum(q.get("returned") is True for q in queries)},
            "identity_read_actual_bytes_measured": False,
            "elapsed_seconds": time.monotonic()-started}

    try:
        reference_only_environment()
        checked, selected, compiler_pins = bind_buffer_words(payload, checkpoint)
        identity = source_identity(compiler_pins)
        phase = "solver_identity"
        z = importlib.import_module("z3")
        actual_solver = solver_identity(z)
        require(actual_solver == expected_solver, "buffer actual solver identity")
        checkpoint()
        for name in SUBJECTS:
            phase, item = name+":models", selected[name]
            row = {"function": name, "subject": dict(SUBJECTS[name]), "completed": False,
                "decode": {}, "core": None, "machine": None, "specification": None,
                "caller_assumptions_count": None}
            bodies.append(row)
            t = machine = None
            before = time.monotonic()
            try:
                t = BufferTheory(z, max(1,int((deadline-time.monotonic())*1000)))
                t.deadline = deadline
                t.arguments(item["function"])
                reference = t.reference(item["function"], item["blocks"])
                machine = BufferExecutor(t, item["text"], name, row["decode"])
                observed = machine.run()
                independent = t.word_specification()
            finally:
                row["model_elapsed_seconds"] = time.monotonic()-before
                row["core"] = None if t is None else getattr(t,"core_counts",None)
                row["specification"] = None if t is None else getattr(t,"specification_counts",None)
                row["machine"] = machine_counts(machine)
            reference_merge, machine_merge = t.merge(reference), t.merge(observed)
            spec_merge = t.merge(independent)
            false = z.BoolVal(False, ctx=t.ctx)
            obligations = (
                ("caller_contract_nonvacuous", z.BoolVal(True,ctx=t.ctx), "sat"),
                ("machine_memory_access_bounds", z.Or(*machine.faults,false), "unsat"),
                ("sysv_stack_alignment_and_preservation", z.Or(*machine.abi_faults,false), "unsat"),
                ("all_inputs_reach_a_terminal_model_outcome",
                    z.Or(z.Not(reference_merge[0]),z.Not(machine_merge[0])), "unsat"),
                ("core_to_final_image_return_abort_and_caller_bytes",
                    differences(z,reference_merge,machine_merge), "unsat"),
                ("both_models_eight_backedge_cutoffs_and_index_invariants",
                    z.Or(*t.cutoff_paths,*machine.cutoff_paths,*t.invariant_faults,
                         *machine.invariant_faults,false), "unsat"),
                ("original_core_independent_eight_byte_prefix_specification",
                    z.Or(z.Not(spec_merge[0]),differences(z,reference_merge,spec_merge)), "unsat"),
            )
            require(tuple((n,e) for n,_,e in obligations) == OBLIGATIONS,
                    "buffer exact seven-obligation inventory")
            assumptions = machine.assumptions()
            row["caller_assumptions_count"] = len(assumptions)
            require(len(assumptions) == 20, "buffer explicit caller assumption inventory")
            fault_context = None
            for index, (label, violation, expected) in enumerate(obligations):
                phase = name+":"+label
                checkpoint()
                require(len(queries) < PROOF_LIMITS["main_queries"], "buffer query count cap")
                record = {"function": name, "name": label, "expected": expected,
                    "query_file": name+"-"+str(index).zfill(2)+"-"+label+".smt2"}
                queries.append(record)
                if name in ("f1","f3") and index == 1:
                    row["memory_bounds_reduction"] = {}
                    original_fault = violation
                    violation = reduce_memory_bounds(t, machine, assumptions, violation,
                                                     row["memory_bounds_reduction"])
                    record["memory_bounds_reduction"] = dict(
                        row["memory_bounds_reduction"]["query_join"])
                    fault_context = (tuple(assumptions),original_fault,violation,
                                     row["memory_bounds_reduction"])
                if name in ("f1","f3") and index == 3:
                    row["coverage_reduction"] = {}
                    violation = reduce_coverage(t,machine,reference,observed,
                        reference_merge,machine_merge,assumptions,violation,
                        fault_context,identity,row["coverage_reduction"])
                    record["coverage_reduction"] = dict(row["coverage_reduction"]["query_join"])
                query_once(z,t,files,record,violation,assumptions,deadline)
            row["completed"] = True
        phase = "final_source_and_solver_identity"
        require(len(queries) == PROOF_LIMITS["main_queries"] and
                len(bodies) == 2 and all(r["completed"] is True for r in bodies),
                "buffer complete body/query inventory")
        identity_after = source_identity(compiler_pins)
        solver_after = solver_identity(z)
        require(identity_after == identity and solver_after == actual_solver,
                "buffer checker or solver changed")
        checkpoint()
        status, phase = "smt_validated_local", "complete"
    except BaseException as exc:
        first = {"type": type(exc).__name__, "message": str(exc), "phase": phase,
                 "notes": list(getattr(exc,"__notes__",[]))}
        raise SafeCoreRejected("buffer validation incomplete:"+str(exc), validation=report()) from exc
    return report()
