"""Conditional CALL wiring via the existing Safe Core/Z3 proof and custody chain."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time

from .hia_safe_core import (ARTIFACT_OBLIGATIONS, CHECKER_SOURCE_FILES,
                            SafeCoreRejected, _Theory, require)
from .hia_affine_leaf_binding import PINS, reference_only_environment
from .hia_affine_leaf_proof import bounded_read, solver_identity, QueryFiles
from .hia_affine_call_binding import PROFILE, SCHEMA, LIMITS, SPECS, bind_call_capsules
from .hia_affine_call_model import CallCapsule
from .hia_affine_call_evidence import verify_leaf_evidence, LOCAL_SOURCE_HASHES

LEAF_ROOT = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/source")
LOCAL_NAMES = ("hia_affine_call_binding","hia_affine_call_model","hia_affine_call_evidence",
               "hia_affine_call_proof","hia_affine_call_receipt")


def source_identity(compiler_pins):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    paths = {"existing/hepta/"+name:root/"hepta"/name for name in CHECKER_SOURCE_FILES}
    allowed = {name[:-3]:LEAF_ROOT/name for name in LOCAL_SOURCE_HASHES}
    allowed.update({name:Path(__file__).with_name(name+".py") for name in LOCAL_NAMES})
    for name,module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf = name.rsplit(".",1)[-1]
        path = Path(module.__file__).resolve(strict=True)
        if leaf in allowed:
            require(path == allowed[leaf].resolve(strict=True), "call checker module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py",
                    "call checker existing module origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "call checker source count")
    for name,path in allowed.items():
        paths["extension/"+name+".py"] = path
    rows,total = {},0
    for key,path in sorted(paths.items()):
        raw = bounded_read(path,min(1048576,5242880-total))
        total += len(raw)
        h = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[len("existing/"):]) == h, "actual d3 source identity")
        elif key[len("extension/"):] in LOCAL_SOURCE_HASHES:
            require(LOCAL_SOURCE_HASHES[key[len("extension/"):]] == h, "actual saved leaf source identity")
        rows[key] = h
    return rows


def query_once(z, theory, files, record, violation, assumptions, deadline, *, cap=1048576):
    theory.check_time()
    solver = z.Solver(ctx=theory.ctx)
    requested = max(1,int((deadline-time.monotonic())*1000))
    solver.set(timeout=requested)
    solver.add(*assumptions,violation)
    raw = (solver.sexpr()+"\n(check-sat)\n").encode()
    require(len(raw) <= cap, "call query byte cap")
    q = files.put(record["query_file"],raw)
    record.update(query_bytes=q["bytes"],query_sha256=q["sha256"],
                  timeout_ms_requested=requested,started=False,returned=False,result=None)
    theory.check_time()
    record["started"] = True
    before = time.monotonic()
    try:
        record.update(returned=True,result=str(solver.check()))
        if record["result"] == "unknown":
            record["reason_unknown"] = solver.reason_unknown()
        elif record["result"] == "sat":
            model = str(solver.model())
            record["model_text"] = model[:16384]
            record["model_text_may_be_truncated"] = len(model) > 16384
    finally:
        record["solver_elapsed_seconds"] = time.monotonic()-before
    files.put(record["query_file"]+".result.json",
              (json.dumps(record,sort_keys=True,indent=2)+"\n").encode())
    theory.check_time()
    require(record["result"] == record["expected"],
            "call obligation "+record["name"]+":"+str(record["result"]))


def validate_affine_call_capsules(payload, leaf_bundle, *, expected_solver,
                                  query_directory, timeout_ms=60000):
    """No Native execution; caller wiring composes only the retained local model."""
    require(type(timeout_ms) is int and 100 <= timeout_ms <= LIMITS["timeout_ms"],
            "conditional call total time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name","version","binding_sha256","library_sha256"}, "actual solver identity")
    started = time.monotonic()
    deadline = started+timeout_ms/1000
    files = QueryFiles(query_directory)
    phase,status,first = "binding","unknown",None
    identity,actual_solver,checked,evidence = None,None,None,None
    capsules,reports = [],[]

    def checkpoint():
        require(time.monotonic() < deadline, "conditional call proof total deadline")

    def report():
        return {
            "schema":SCHEMA,"profile":PROFILE,"status":status,
            "conditional_ok":status == "smt_validated_conditional_calls",
            "complete":status == "smt_validated_conditional_calls",
            "callee_evidence":evidence,
            "whole_affine_lowering_refinement":False,
            "machine_checked_hardware_ISA_refinement":False,
            "production_adoption_authority":False,
            "serialized_receipt_authorizes_execution":False,
            "subject":{"full_source_sha256":PINS["source"][1],
                       "full_flat_image_sha256":PINS["image"][1],
                       "canonical_core_sha256":None if checked is None else checked.sha256,
                       "call_sites":[s["id"] for s in SPECS]},
            "source_identity":identity,"solver":actual_solver,
            "capsules":list(capsules),"obligations":list(reports),
            "first_error":first,"phase":phase,"limits":dict(LIMITS),
            "elapsed_seconds":time.monotonic()-started,"io":files.state(),
            "assumptions":[
                "Named callee return/abort and frame are the retained local Python x86/Core model theorem.",
                "Callee preserves its return slot, arguments and bytes outside its exclusive result/private stack.",
                "Returning callee restores entry RSP+8 and SysV callee-saved registers; abort never continues.",
                "The complete fixed text is IMMUTABLE and DISJOINT from every writable caller/child stack byte.",
                "The caller has reached this capsule with live source SSA values in the bound private slots.",
                "Stack storage is valid and initialized; hardware faults, signals and concurrency are excluded.",
                "The fixed Python source/x86 models and identified Z3 are trusted.",
            ],
            "unproved":["public entry reachability and caller control-flow/loops",
                        "three-buffer full-affine effects and termination",
                        "public flat-image admission and hardware ISA refinement"],
        }
    try:
        reference_only_environment()
        checked,bound,compiler_pins = bind_call_capsules(payload,checkpoint)
        evidence = verify_leaf_evidence(leaf_bundle,expected_solver,checkpoint)
        require(evidence["canonical_core_sha256"] == checked.sha256, "same saved leaf Core")
        identity = source_identity(compiler_pins)
        z = importlib.import_module("z3")
        actual_solver = solver_identity(z)
        require(actual_solver == expected_solver, "conditional call solver identity")
        for item in bound:
            phase = item["id"]+":model"
            row = {"id":item["id"],"range":item["range"],"call_pc":item["call"],
                   "callee":item["callee"],"callee_range":item["callee_range"],
                   "text_sha256":item["sha256"],"callee_text_sha256":item["callee_text_sha256"],
                   "source_call":item["source_call"],"argument_offsets":item["argument_offsets"],
                   "destination_offset":item["destination_offset"],"decode":item["decode"],
                   "completed":False,"counts":None}
            capsules.append(row)
            model = None
            begin = time.monotonic()
            try:
                t = _Theory(z,max(1,int((deadline-time.monotonic())*1000)))
                t.deadline = deadline
                model = CallCapsule(t,item)
                observed = model.run()
                row.update(reference_call_operations=1,
                           execution_prefix_on_abort=observed["execution_prefix_on_abort"],
                           execution_prefix_on_return=observed["execution_prefix_on_return"])
            finally:
                row["model_elapsed_seconds"] = time.monotonic()-begin
                if model is not None:
                    row["counts"] = dict(model.counts)
            obligations = (
                ("caller_contract_nonvacuous",z.BoolVal(True,ctx=t.ctx),"sat"),
                ("machine_memory_access_bounds",observed["memory_fault"],"unsat"),
                ("sysv_stack_alignment_and_preservation",observed["abi_fault"],"unsat"),
                ("all_inputs_reach_a_terminal_model_outcome",z.Not(observed["coverage"]),"unsat"),
                ("core_to_final_image_return_abort_and_caller_bytes",observed["mismatch"],"unsat"),
            )
            require(tuple((n,e) for n,_,e in obligations) == ARTIFACT_OBLIGATIONS,
                    "same original five-obligation inventory")
            for i,(name,violation,expected) in enumerate(obligations):
                phase = item["id"]+":"+name
                checkpoint()
                record = {"site":item["id"],"name":name,"expected":expected,
                          "query_file":item["id"]+"-"+str(i).zfill(2)+"-"+name+".smt2"}
                reports.append(record)
                query_once(z,t,files,record,violation,model.assumptions(),deadline)
            row["completed"] = True
        phase = "final_identity"
        require(len(reports) == 15 and len(capsules) == 3
                and all(r["completed"] for r in capsules), "complete conditional call inventory")
        require(identity == source_identity(compiler_pins) and actual_solver == solver_identity(z),
                "call checker/solver changed")
        require(evidence == verify_leaf_evidence(leaf_bundle,expected_solver,checkpoint),
                "saved leaf evidence changed")
        checkpoint()
        status,phase = "smt_validated_conditional_calls","complete"
    except BaseException as exc:
        first = {"type":type(exc).__name__,"message":str(exc),"phase":phase,
                 "notes":list(getattr(exc,"__notes__",[]))}
        raise SafeCoreRejected("conditional call validation incomplete: "+str(exc),
                               validation=report()) from exc
    return report()
