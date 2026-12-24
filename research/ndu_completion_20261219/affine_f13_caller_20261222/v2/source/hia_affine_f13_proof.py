"""Complete conditional f13 caller validation; old callee evidence is read, not rerun."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time

from .hia_safe_core import ARTIFACT_OBLIGATIONS, CHECKER_SOURCE_FILES, SafeCoreRejected, require
from .hia_affine_leaf_binding import PINS, reference_only_environment
from .hia_affine_leaf_proof import bounded_read, solver_identity, QueryFiles
from .hia_affine_f13_binding import PROFILE, SCHEMA, LIMITS, START, END, CALLS, bind_f13
from .hia_affine_f13_reference import CallerTheory
from .hia_affine_f13_machine import CallerExecutor
from .hia_affine_f13_evidence import verify_f12,F12_SOURCES

LEAF_ROOT = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/source")
LEAF_HASHES = {
    "hia_affine_leaf_binding.py":"8d9d6be23ba93db4b5ba9250625dd8d3bada667ee93ad9acf3ead6a26e8831f3",
    "hia_affine_leaf_decode.py":"87275eac0777d68d09b572ce901506bd72b17c7b4f78212b34f3b72e2afea987",
    "hia_affine_leaf_reference.py":"6d9d877102ccc6f7f36e6957acb90c491f512a85257ddc122689a01e4ff23f9a",
    "hia_affine_leaf_machine.py":"c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
    "hia_affine_leaf_proof.py":"c19c5c8fbcfdfec282a779f0dbc8323b1b4fbc730ab087db095e38557d4c7fcf",
    "hia_affine_leaf_receipt.py":"ded5974e8fa233dff47ed26236868e4ddce6dadbc5746fddaa5796f9e5f1b768",
}
CALL_ROOT = Path("/home/qian-qi/.cache/ndu-affine-call-capsule-source-282018167c22-v1/source")
CALL_HASHES = {
    "hia_affine_call_binding.py":"395ea513fde1c36384eccf2c67b74f1c104695f1b24b9e57df6f09e1249a18dd",
    "hia_affine_call_evidence.py":"897deef1d136afc962b675e73b2f7809e503062a747bcb00dd647a573879b175",
}
F12_ROOT = Path("/home/qian-qi/.cache/ndu-affine-f12-caller-checker-source-282018167c22-v1/source")
F12_HASHES = {"hia_affine_f12_"+name+".py":digest for name,digest in F12_SOURCES.items()}
NEW_NAMES = tuple("hia_affine_f13_"+name for name in
                 ("binding","decode","reference","summary","machine","evidence","proof","receipt"))
PROOF_LIMITS = {"queries":5,"query_bytes_each":1048576,"timeout_ms":60000,
                "query_files":40,"query_output_bytes":18874368}
OBLIGATIONS = ARTIFACT_OBLIGATIONS


def source_identity(compiler_pins):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    allowed = {name[:-3]:LEAF_ROOT/name for name in LEAF_HASHES}
    allowed.update({name[:-3]:CALL_ROOT/name for name in CALL_HASHES})
    allowed.update({name[:-3]:F12_ROOT/name for name in F12_HASHES})
    allowed.update({name:Path(__file__).with_name(name+".py") for name in NEW_NAMES})
    paths = {"existing/hepta/"+name:root/"hepta"/name for name in CHECKER_SOURCE_FILES}
    for name,module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf,path = name.rsplit(".",1)[-1],Path(module.__file__).resolve(strict=True)
        if leaf in allowed:
            require(path == allowed[leaf].resolve(strict=True), "f13 extension module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py", "f13 compiler module origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "f13 compiler loaded-source count")
    for name,path in allowed.items():
        paths["extension/"+name+".py"] = path
    rows,total = {},0
    for key,path in sorted(paths.items()):
        raw = bounded_read(path,min(1048576,5242880-total))
        total += len(raw)
        digest = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[9:]) == digest, "f13 actual compiler source identity")
        elif key[10:] in LEAF_HASHES:
            require(LEAF_HASHES[key[10:]] == digest, "f13 inherited leaf source identity")
        elif key[10:] in CALL_HASHES:
            require(CALL_HASHES[key[10:]] == digest, "f13 inherited call source identity")
        elif key[10:] in F12_HASHES:
            require(F12_HASHES[key[10:]] == digest, "f13 inherited f12 source identity")
        rows[key] = digest
    return rows


def query_once(z, theory, files, record, violation, assumptions, deadline):
    theory.check_time()
    solver = z.Solver(ctx=theory.ctx)
    requested = max(1,int((deadline-time.monotonic())*1000))
    solver.set(timeout=requested)
    solver.add(*assumptions,violation)
    raw = (solver.sexpr()+"\n(check-sat)\n").encode()
    require(len(raw) <= PROOF_LIMITS["query_bytes_each"], "f13 query byte cap")
    saved = files.put(record["query_file"],raw)
    record.update(query_bytes=saved["bytes"],query_sha256=saved["sha256"],
                  timeout_ms_requested=requested,started=False,returned=False,result=None)
    theory.check_time()
    record["started"] = True
    before = time.monotonic()
    try:
        answer = solver.check()
        record.update(returned=True,result=str(answer))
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
    require(record["result"] == record["expected"], "f13 obligation:"+record["name"]+":"+str(record["result"]))


def validate_f13(payload, f12_bundle, *, f12_metadata_pins,expected_solver,
                 query_directory, timeout_ms=60000):
    require(type(timeout_ms) is int and 100 <= timeout_ms <= PROOF_LIMITS["timeout_ms"],
            "f13 total proof time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name","version","binding_sha256","library_sha256"},"f13 solver identity shape")
    started = time.monotonic()
    deadline = started+timeout_ms/1000
    files = QueryFiles(query_directory)
    checked,identity,actual,t,machine,item,callees = (None,)*7
    first,status,phase = None,"unknown","binding"
    rows,decode = [],{}

    def checkpoint():
        require(time.monotonic() < deadline,"f13 proof deadline")

    def report():
        counts = {"core":None if t is None else getattr(t,"core_counts",None),
                  "summary_applications":0 if t is None else t.summary_applications,
                  "new_callee_solver_checks":0,"child_machine_instructions_executed":0}
        if machine is not None:
            counts.update(machine_steps=machine.steps,machine_states=machine.states,
                          machine_outcomes=len(machine.outcomes),
                          maximum_parent_stack_bytes=-machine.minimum_stack_offset,
                          symbolic_result_stores=machine.result_stores,
                          summaries=dict(machine.summary_counts),
                          summary_events=list(machine.summary_events),
                          frame_validation=dict(machine.frame_validation),
                          machine_imul_steps=machine.imul_steps,imul_events=list(machine.imul_events))
        complete = status == "smt_validated_full_f13_conditional_model"
        return {"schema":SCHEMA,"profile":PROFILE,"status":status,"complete":complete,
                "full_function_in_python_models":complete,"callee_frame_contracts_are_premises":True,
                "whole_affine_lowering_refinement":False,"hardware_ISA_proved":False,
                "production_adopted":False,"serialized_receipt_authorizes_execution":False,
                "subject":{"function":"f13","range":[START,END],"call_sites":list(CALLS),
                           "full_source_sha256":PINS["source"][1],"full_image_sha256":PINS["image"][1],
                           "canonical_core_sha256":None if checked is None else checked.sha256,
                           "local_text_sha256":None if item is None else item["text_sha256"]},
                "source_identity":identity,"solver":actual,
                "limits":{"model":dict(LIMITS),"proof":dict(PROOF_LIMITS)},
                "retained_callee_contracts":callees,"decode":decode,"counts":counts,
                "obligations":list(rows),"phase":phase,"first_error":first,"io":files.state(),
                "elapsed_seconds":time.monotonic()-started,
                "assumptions":[
                    "The full fixed text is IMMUTABLE and DISJOINT from writable result and the complete 12288-byte combined stack.",
                    "Execution begins at the fixed local f13 offset under the private argument/result ABI.",
                    "Valid initialized disjoint argument/result/combined-stack storage; no concurrent writes or asynchronous faults.",
                    "The same-image f12 call obeys its actually bound complete pure-word return/abort, termination, register and 8192-byte child-frame contract, conditional on its retained f10/f11 premises.",
                    "On callee abort no caller continuation or external result write occurs; normal return writes exactly its eight-byte result slot.",
                    "Child-private bytes may change arbitrarily; their projection relies on the validated fixed caller frame and inaccessible combined-stack region.",
                    "IMUL retains its low 64 product bits; signed CF and fresh arbitrary ZF follow the fixed d3 integer model.",
                    "UD2 is nonreturning abort; original Python Core/x86 models and fixed Z3 are trusted."],
                "unproved":["public caller-to-f13 reachability and all other bodies",
                            "hardware/loader validity of immutable text and stack separation",
                            "whole-affine three-buffer effects and hardware ISA",
                            "original public lowering_refinement and production admission"]}

    try:
        reference_only_environment()
        checked,item,compiler_pins = bind_f13(payload,checkpoint)
        phase = "retained_callee_evidence"
        callees = verify_f12(f12_bundle,f12_metadata_pins,expected_solver,checkpoint)
        require(callees["canonical_core_sha256"] == checked.sha256,"f13 same complete callee Core")
        identity = source_identity(compiler_pins)
        z = importlib.import_module("z3")
        actual = solver_identity(z)
        require(actual == expected_solver,"f13 actual solver identity")
        checkpoint()
        phase = "models"
        t = CallerTheory(z,max(1,int((deadline-time.monotonic())*1000)))
        t.deadline = deadline
        t.arguments(item["function"])
        reference = t.reference(item["function"],item["blocks"])
        machine = CallerExecutor(t,item,t.words,decode)
        observed = machine.run()
        rc,ra,rv,rm = t.merge(reference)
        mc,ma,mv,mm = t.merge(observed)
        false = z.BoolVal(False,ctx=t.ctx)
        violations = [z.BoolVal(True,ctx=t.ctx),z.Or(*machine.faults,false),
                      z.Or(*machine.abi_faults,false),z.Or(z.Not(rc),z.Not(mc)),
                      z.Or(ra != ma,z.And(z.Not(ra),rv != mv),rm != mm)]
        require(len(violations) == len(OBLIGATIONS) == PROOF_LIMITS["queries"],
                "f13 complete five-query plan")
        for i,((name,expected),violation) in enumerate(zip(OBLIGATIONS,violations)):
            checkpoint()
            phase = name
            row = {"function":"f13","name":name,"expected":expected,
                   "query_file":"f13-"+str(i).zfill(2)+"-"+name+".smt2"}
            rows.append(row)
            query_once(z,t,files,row,violation,machine.assumptions(),deadline)
        phase = "final_identity"
        require(identity == source_identity(compiler_pins) and actual == solver_identity(z),
                "f13 source/solver changed")
        checkpoint()
        status,phase = "smt_validated_full_f13_conditional_model","complete"
    except BaseException as exc:
        first = {"type":type(exc).__name__,"message":str(exc),"phase":phase,
                 "notes":list(getattr(exc,"__notes__",[]))}
        raise SafeCoreRejected("f13 validation incomplete:"+str(exc),validation=report()) from exc
    return report()
