"""Complete fixed f10 supplied-byte validation through existing Safe Core/Z3 IO."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time

from .hia_safe_core import ARTIFACT_OBLIGATIONS, CHECKER_SOURCE_FILES, SafeCoreRejected, require
from .hia_affine_leaf_binding import PINS, reference_only_environment
from .hia_affine_leaf_proof import bounded_read, solver_identity, QueryFiles
from .hia_affine_f10_binding import PROFILE, SCHEMA, LIMITS, START, END, bind_f10
from .hia_affine_f10_reference import LoopTheory
from .hia_affine_f10_machine import LoopExecutor

LEAF_ROOT = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/source")
LEAF_HASHES = {
    "hia_affine_leaf_binding.py":"8d9d6be23ba93db4b5ba9250625dd8d3bada667ee93ad9acf3ead6a26e8831f3",
    "hia_affine_leaf_decode.py":"87275eac0777d68d09b572ce901506bd72b17c7b4f78212b34f3b72e2afea987",
    "hia_affine_leaf_reference.py":"6d9d877102ccc6f7f36e6957acb90c491f512a85257ddc122689a01e4ff23f9a",
    "hia_affine_leaf_machine.py":"c1c379dfd31e4285f960c85037ed333a747510089d6547f8f5e817ec6379cbfe",
    "hia_affine_leaf_proof.py":"c19c5c8fbcfdfec282a779f0dbc8323b1b4fbc730ab087db095e38557d4c7fcf",
    "hia_affine_leaf_receipt.py":"ded5974e8fa233dff47ed26236868e4ddce6dadbc5746fddaa5796f9e5f1b768",
}
NEW_NAMES = tuple("hia_affine_f10_"+name for name in
                  ("binding","decode","reference","machine","proof","receipt"))
OBLIGATIONS = ARTIFACT_OBLIGATIONS+(
    ("loop_header_invariant_and_no_cutoff","unsat"),
    ("no_abort_and_exact_u64_bit_length","unsat"),
)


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
            require(path == allowed[leaf].resolve(strict=True), "f10 extension module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py", "f10 compiler module origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "f10 compiler loaded-source count")
    for name,path in allowed.items():
        paths["extension/"+name+".py"] = path
    rows,total = {},0
    for key,path in sorted(paths.items()):
        raw = bounded_read(path,min(1048576,5242880-total))
        total += len(raw)
        digest = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[9:]) == digest, "f10 actual compiler source identity")
        elif key[10:] in LEAF_HASHES:
            require(LEAF_HASHES[key[10:]] == digest, "f10 inherited leaf source identity")
        rows[key] = digest
    return rows


def query_once(z, theory, files, record, violation, assumptions, deadline):
    theory.check_time()
    solver = z.Solver(ctx=theory.ctx)
    requested = max(1,int((deadline-time.monotonic())*1000))
    solver.set(timeout=requested)
    solver.add(*assumptions,violation)
    raw = (solver.sexpr()+"\n(check-sat)\n").encode()
    require(len(raw) <= LIMITS["query_bytes_each"], "f10 query byte cap")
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
    require(record["result"] == record["expected"], "f10 obligation:"+record["name"]+":"+str(record["result"]))


def validate_f10(payload, *, expected_solver, query_directory, timeout_ms=60000):
    require(type(timeout_ms) is int and 100 <= timeout_ms <= LIMITS["timeout_ms"], "f10 total time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name","version","binding_sha256","library_sha256"}, "f10 solver identity shape")
    started,deadline = time.monotonic(),time.monotonic()+timeout_ms/1000
    files = QueryFiles(query_directory)
    checked,identity,actual,t,machine,item = (None,)*6
    first,status,phase = None,"unknown","binding"
    rows,decode = [],{}

    def checkpoint():
        require(time.monotonic() < deadline, "f10 proof deadline")

    def report():
        counts = {"core":None if t is None else getattr(t,"core_counts",None)}
        if t is not None:
            counts.update(core_cutoffs=len(getattr(t,"cutoff_paths",[])),
                          core_invariant_observations=len(getattr(t,"invariant_faults",[])))
        if machine is not None:
            counts.update(machine_steps=machine.steps,machine_states=machine.states,
                          machine_outcomes=len(machine.outcomes),machine_cutoffs=len(machine.cutoff_paths),
                          machine_header_observations=machine.header_observations,
                          machine_extra_invariant_word_reads=2*machine.header_observations,
                          maximum_backedges=machine.maximum_backedges,
                          maximum_stack_bytes=-machine.minimum_stack_offset,
                          symbolic_result_stores=machine.result_stores)
        return {"schema":SCHEMA,"profile":PROFILE,"status":status,
                "complete":status == "smt_validated_full_f10_model",
                "full_function_in_python_models":status == "smt_validated_full_f10_model",
                "whole_affine_lowering_refinement":False,"hardware_ISA_proved":False,
                "production_adopted":False,"serialized_receipt_authorizes_execution":False,
                "subject":{"function":"f10","range":[START,END],
                           "full_source_sha256":PINS["source"][1],"full_image_sha256":PINS["image"][1],
                           "canonical_core_sha256":None if checked is None else checked.sha256,
                           "local_text_sha256":None if item is None else item["text_sha256"]},
                "source_identity":identity,"solver":actual,"limits":dict(LIMITS),
                "decode":decode,"counts":counts,"obligations":list(rows),
                "phase":phase,"first_error":first,"io":files.state(),
                "elapsed_seconds":time.monotonic()-started,
                "assumptions":[
                    "The full fixed text is IMMUTABLE and DISJOINT from writable result and stack.",
                    "Execution begins at the fixed local f10 offset under the private argument/result ABI.",
                    "Valid initialized disjoint argument/result/stack storage; no concurrent writes or asynchronous faults.",
                    "UD2 is nonreturning abort; original Python word/x86 models and fixed Z3 are trusted."],
                "unproved":["public caller-to-f10 reachability and all other bodies",
                            "whole-affine three-buffer effects and hardware ISA",
                            "original public lowering_refinement and production admission"]}

    try:
        reference_only_environment()
        checked,item,compiler_pins = bind_f10(payload,checkpoint)
        identity = source_identity(compiler_pins)
        z = importlib.import_module("z3")
        actual = solver_identity(z)
        require(actual == expected_solver, "f10 actual solver identity")
        phase = "models"
        t = LoopTheory(z,max(1,int((deadline-time.monotonic())*1000)))
        t.deadline = deadline
        t.arguments(item["function"])
        reference = t.reference(item["function"],item["blocks"])
        machine = LoopExecutor(t,item["text"],t.words,decode)
        observed = machine.run()
        rc,ra,rv,rm = t.merge(reference)
        mc,ma,mv,mm = t.merge(observed)
        false = z.BoolVal(False,ctx=t.ctx)
        cutoff = z.Or(*t.cutoff_paths,*machine.cutoff_paths,false)
        invariant = z.Or(*t.invariant_faults,*machine.invariant_faults,false)
        spec = t.bit_length_spec(t.words[0])
        violations = [
            z.BoolVal(True,ctx=t.ctx),z.Or(*machine.faults,false),
            z.Or(*machine.abi_faults,false),z.Or(z.Not(rc),z.Not(mc),cutoff),
            z.Or(ra != ma,z.And(z.Not(ra),rv != mv),rm != mm),
            z.Or(invariant,cutoff),z.Or(ra,ma,rv != spec,mv != spec,z.UGT(rv,t.bv(64))),
        ]
        require(len(violations) == len(OBLIGATIONS) == LIMITS["queries"], "f10 complete query plan")
        for i,((name,expected),violation) in enumerate(zip(OBLIGATIONS,violations)):
            checkpoint()
            phase = name
            row = {"function":"f10","name":name,"expected":expected,
                   "query_file":"f10-"+str(i).zfill(2)+"-"+name+".smt2"}
            rows.append(row)
            query_once(z,t,files,row,violation,machine.assumptions(),deadline)
        phase = "final_identity"
        require(identity == source_identity(compiler_pins) and actual == solver_identity(z),
                "f10 source/solver changed")
        checkpoint()
        status,phase = "smt_validated_full_f10_model","complete"
    except BaseException as exc:
        first = {"type":type(exc).__name__,"message":str(exc),"phase":phase,
                 "notes":list(getattr(exc,"__notes__",[]))}
        raise SafeCoreRejected("f10 validation incomplete:"+str(exc),validation=report()) from exc
    return report()
