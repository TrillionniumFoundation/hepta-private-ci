"""Conditional proof of one fixed publication window; no Native execution."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time

from .hia_safe_core import CHECKER_SOURCE_FILES, SafeCoreRejected, require
from .hia_affine_leaf_binding import PINS, reference_only_environment
from .hia_affine_leaf_proof import QueryFiles, bounded_read, solver_identity
from .hia_affine_publish_binding import PROFILE, SCHEMA, LIMITS, REFERENCE_SOURCES, bind_publication
from .hia_affine_publish_model import CopyModel

LEAF = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/source")
RETAINED = {
    "hia_affine_leaf_binding.py": "8d9d6be23ba93db4b5ba9250625dd8d3bada667ee93ad9acf3ead6a26e8831f3",
    "hia_affine_leaf_decode.py": "87275eac0777d68d09b572ce901506bd72b17c7b4f78212b34f3b72e2afea987",
    "hia_affine_leaf_reference.py": "6d9d877102ccc6f7f36e6957acb90c491f512a85257ddc122689a01e4ff23f9a",
    "hia_affine_leaf_machine.py": "c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
    "hia_affine_leaf_proof.py": "c19c5c8fbcfdfec282a779f0dbc8323b1b4fbc730ab087db095e38557d4c7fcf",
    "hia_affine_leaf_receipt.py": "ded5974e8fa233dff47ed26236868e4ddce6dadbc5746fddaa5796f9e5f1b768",
}
NEW_NAMES = ("hia_affine_publish_binding", "hia_affine_publish_model",
             "hia_affine_publish_proof", "hia_affine_publish_receipt")
QUERIES = (
    ("caller_contract_nonvacuous", "sat"),
    ("complete_prefix_capacity_and_registers", "unsat"),
    ("selected_extents_nonwrapping_disjoint", "unsat"),
    ("prefix_memory_base_case", "unsat"),
    ("source_byte_unchanged_by_prior_stores", "unsat"),
    ("all_address_inductive_store_step", "unsat"),
    ("complete_snapshot_copy_specification", "unsat"),
    ("per_byte_bounds_and_decreasing_rank", "unsat"),
    ("mutant_missing_direction_clear", "sat"),
    ("mutant_count_255", "sat"),
    ("mutant_source_offset_omitted", "sat"),
    ("mutant_overlapping_source", "sat"),
)
ASSUMPTIONS = (
    "The exact retained text is immutable throughout this window and separate from all writable bytes.",
    "The caller has reached PC7959 with the stated live Core views and exact bound private-frame slots.",
    "The valid private frame is separate from both complete data buffers; its five prefix stores are private.",
    "The complete nonwrapping buffers have the stated permissions and are physically disjoint.",
    "M denotes memory after the private prefix writes and immediately before REP MOVSB.",
    "Sequential normal execution excludes interrupts, signals, page faults and concurrent observation or writes.",
    "The fixed Core/reference consumer, explicit instruction model and identified Z3 are trusted.",
    "Per-byte induction is an extensional Array theorem; no hardware atomic-publication claim is made.",
)


def source_identity(compiler_pins, checkpoint):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    paths = {"existing/hepta/"+n:root/"hepta"/n for n in CHECKER_SOURCE_FILES}
    paths.update({"existing/"+n:root/n for n in REFERENCE_SOURCES})
    allowed = {n[:-3]:LEAF/n for n in RETAINED}
    allowed.update({n:Path(__file__).with_name(n+".py") for n in NEW_NAMES})
    for name,module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf = name.rsplit(".",1)[-1]
        path = Path(module.__file__).resolve(strict=True)
        if leaf in allowed:
            require(path == allowed[leaf].resolve(strict=True), "copy checker module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py", "existing Core origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "copy existing-source count")
    paths.update({"extension/"+n+".py":p for n,p in allowed.items()})
    rows,total = {},0
    for key,path in sorted(paths.items()):
        checkpoint()
        raw = bounded_read(path,min(1048576,5242880-total))
        total += len(raw)
        digest = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[9:]) == digest, "actual d3 source bytes")
        elif key[10:] in RETAINED:
            require(RETAINED[key[10:]] == digest, "retained checker source bytes")
        rows[key] = digest
    return rows


def query_once(z, model, files, record, goal, assumptions, deadline):
    model.checkpoint()
    solver = z.Solver(ctx=model.ctx)
    requested = min(20000,max(1,int((deadline-time.monotonic())*1000)))
    solver.set(timeout=requested)
    assertions = [*assumptions,goal]
    solver.add(*assertions)
    installed = list(solver.assertions())
    require(len(installed) == len(assertions)
            and all(a.eq(b) for a,b in zip(installed,assertions)), "copy exact solver assertions")
    raw = (solver.sexpr()+"\n(check-sat)\n").encode()
    record.update(serialized_bytes=len(raw), assertion_count=len(assertions),
                  timeout_ms_requested=requested)
    require(len(raw) <= LIMITS["query_bytes_each"], "copy query byte cap")
    pin = files.put(record["query_file"],raw)
    record.update(query_bytes=pin["bytes"],query_sha256=pin["sha256"])
    model.checkpoint()
    record["started"] = True
    began = time.monotonic()
    try:
        record.update(returned=True,result=str(solver.check()))
        if record["result"] == "unknown":
            record["reason_unknown"] = solver.reason_unknown()
        elif record["result"] == "sat":
            printed = str(solver.model())
            record.update(model_printer_text=printed[:16384],
                manual_length_truncated=len(printed)>16384,
                model_printer_is_complete_valuation=False)
    finally:
        record["solver_elapsed_seconds"] = time.monotonic()-began
    files.put(record["query_file"]+".result.json",
              (json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    model.checkpoint()
    require(record["result"] == record["expected"], "copy obligation:"+record["name"])


def obligations(m):
    z,b,h = m.z,m.bv,m.assumptions()
    require(len(h) == 5, "complete original copy assumptions")
    d,s,w,k,a = m.dst,m.source,m.work,m.k,m.address
    active = z.ULT(k,b(256))
    selected_overlap = z.And(z.ULE(d,a),z.ULT(a,d+b(256)),
                             z.ULE(s,a),z.ULT(a,s+b(256)))
    extent_bad = z.Or(z.ULT(d+b(256),d),z.ULT(s+b(256),s),selected_overlap)
    moved,next_s,next_d = m.move_byte(m.current,s+k,d+k,m.false)
    induction = [z.Select(m.current,a) == m.prefix_byte(k,a),
                 z.Select(m.current,s+k) == m.prefix_byte(k,s+k)]
    step_bad = z.Or(z.Select(moved,a) != m.prefix_byte(k+b(1),a),
                    next_s != s+k+b(1),next_d != d+k+b(1),
                    b(256)-k-b(1) != b(256)-(k+b(1)))
    range_bad = z.Or(z.Not(z.ULE(d,d+k)),z.Not(z.ULT(d+k,d+m.dlen)),
                     z.Not(z.ULE(w,s+k)),z.Not(z.ULT(s+k,w+m.wlen)),
                     z.UGT(k+b(1),b(256)),z.ULT(k+b(1),k),
                     b(256)-k == b(0),z.UGE(b(256)-k-b(1),b(256)-k))
    _memory,bad_s,bad_d = m.move_byte(m.initial,s,d,m.initial_df)
    missing_offset = z.If(z.ULT(a-d,b(256)),z.Select(m.initial,w+(a-d)),
                          z.Select(m.initial,a))
    return (
        (m.true,[*h,m.valid]),
        (m.prefix_violation(),h),
        (extent_bad,[*h,m.valid]),
        (m.prefix_byte(b(0),a) != z.Select(m.initial,a),[*h,m.valid]),
        (m.prefix_byte(k,s+k) != z.Select(m.initial,s+k),[*h,m.valid,active]),
        (step_bad,[*h,m.valid,active,*induction]),
        (m.prefix_byte(b(256),a) != m.reference_byte(a),[*h,m.valid]),
        (range_bad,[*h,m.valid,active]),
        (z.Or(bad_s != s+b(1),bad_d != d+b(1)),[*h,m.valid,m.initial_df]),
        (m.prefix_byte(b(255),a) != m.reference_byte(a),[*h,m.valid]),
        (missing_offset != m.reference_byte(a),[*h,m.valid]),
        (m.prefix_byte(k,s+k) != z.Select(m.initial,s+k),
         [*h[:-1],m.valid,k == b(1),d == s+b(1)]),
    )


def validate_publication_copy(payload, *, expected_solver, query_directory, timeout_ms=60000):
    require(type(timeout_ms) is int and 100 <= timeout_ms <= LIMITS["timeout_ms"],
            "copy total proof time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name","version","binding_sha256","library_sha256"}, "actual solver identity")
    began = time.monotonic()
    deadline = began+timeout_ms/1000
    files = QueryFiles(query_directory)
    model = checked = subject = identity = actual_solver = None
    phase,status,first = "source_and_actual_image","unknown",None
    reports = []

    def checkpoint():
        require(time.monotonic() < deadline, "copy total proof deadline")

    def report():
        complete = status == "smt_validated_conditional_publish_copy"
        return {
            "schema":SCHEMA,"profile":PROFILE,"status":status,
            "conditional_ok":complete,"complete":complete,
            "subject":subject,"source_identity":identity,"solver":actual_solver,
            "obligations":list(reports),"phase":phase,"first_error":first,
            "limits":dict(LIMITS),"io":files.state(),
            "prefix_counts":None if model is None else dict(model.prefix_counts),
            "prefix_terminal_rows":None if model is None else len(model.rows),
            "proof_method":"Exact fixed prefix; arbitrary-address byte-copy induction for 256 normal steps.",
            "copy_native_iterations_executed":0,
            "symbolic_move_byte_instances_planned":2,
            "identity_read_actual_bytes_measured":False,
            "elapsed_seconds":time.monotonic()-began,
            "assumptions":list(ASSUMPTIONS),
            "whole_f0_lowering_refinement":False,
            "whole_affine_lowering_refinement":False,
            "caller_reachability_proved":False,"machine_checked_hardware_ISA_refinement":False,
            "atomic_publication_proved":False,"production_adoption_authority":False,
            "serialized_receipt_authorizes_execution":False,
        }
    try:
        reference_only_environment()
        checked,code,subject,compiler_pins = bind_publication(payload,checkpoint)
        identity = source_identity(compiler_pins,checkpoint)
        phase = "solver_identity"
        z = importlib.import_module("z3")
        actual_solver = solver_identity(z)
        require(actual_solver == expected_solver, "copy pinned actual solver")
        checkpoint()
        phase = "prefix_models"
        model = CopyModel(z,checkpoint)
        model.run_prefix(code)
        phase = "inductive_formula_construction"
        goals = obligations(model)
        require(len(goals) == len(QUERIES) == LIMITS["queries"] == 12, "copy complete query inventory")
        for i,((name,expected),(goal,h)) in enumerate(zip(QUERIES,goals)):
            phase = name
            row = dict(index=i,name=name,expected=expected,query_file="publish-"+str(i).zfill(2)+"-"+name+".smt2",
                       started=False,returned=False,result=None,negative_control=i>=8,
                       original_nonalias_contract_removed=i==11)
            reports.append(row)
            query_once(z,model,files,row,goal,h,deadline)
        phase = "final_source_and_solver_identity"
        require(identity == source_identity(compiler_pins,checkpoint)
                and actual_solver == solver_identity(z), "copy source or solver changed")
        checkpoint()
        status,phase = "smt_validated_conditional_publish_copy","complete"
    except BaseException as exc:
        first = dict(type=type(exc).__name__,message=str(exc),phase=phase,
                     notes=list(getattr(exc,"__notes__",[])))
        raise SafeCoreRejected("conditional copy validation incomplete:"+str(exc),
                               validation=report()) from exc
    return report()
