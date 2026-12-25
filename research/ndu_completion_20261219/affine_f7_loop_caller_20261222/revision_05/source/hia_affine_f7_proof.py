"""Complete conditional f7 caller validation; old callee evidence is read, not rerun."""
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
import time

from .hia_safe_core import ARTIFACT_OBLIGATIONS, CHECKER_SOURCE_FILES, SafeCoreRejected, require
from .hia_affine_leaf_binding import PINS, reference_only_environment
from .hia_affine_leaf_proof import bounded_read, solver_identity, QueryFiles
from .hia_affine_f7_binding import PROFILE, SCHEMA, LIMITS, START, END, CALLS, bind_f7
from .hia_affine_f7_reference import LoopCallerTheory
from .hia_affine_f7_machine import LoopCallerExecutor
from .hia_affine_call_evidence import verify_leaf_evidence
from .hia_affine_leaf_reference import LeafTheory
from .hia_affine_f7_reference import jam_word
from .hia_affine_f7_dag import SERIALIZATION_PROFILE,DAG_LIMITS,serialize_exact
from .hia_affine_f7_identity import IDENTITY_PROFILE,IDENTITY_LIMITS
from .hia_affine_f7_observable import REDUCTION_PROFILE,REDUCTION_LIMITS,scalar_observable_goal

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
NEW_NAMES = tuple("hia_affine_f7_"+name for name in
                 ("binding","decode","reference","summary","machine","dag","identity","observable","proof","receipt"))
PROOF_LIMITS = {"queries":7,"query_bytes_each":1048576,"timeout_ms":60000,
                "query_files":40,"query_output_bytes":18874368,
                "serialization_profile":SERIALIZATION_PROFILE,"serialization":DAG_LIMITS,
                "observable_reduction_profile":REDUCTION_PROFILE,"observable_reduction":REDUCTION_LIMITS,
                "observable_identity_profile":IDENTITY_PROFILE,"observable_identity":IDENTITY_LIMITS}
OBLIGATIONS = (("f6_complete_core_total_jam_word_spec","unsat"),)+ARTIFACT_OBLIGATIONS+(
    ("both_loop_invariants_no_cutoff_and_no_abort","unsat"),)


def source_identity(compiler_pins):
    from . import hia_safe_core
    root = Path(hia_safe_core.__file__).resolve(strict=True).parents[1]
    allowed = {name[:-3]:LEAF_ROOT/name for name in LEAF_HASHES}
    allowed.update({name[:-3]:CALL_ROOT/name for name in CALL_HASHES})
    allowed.update({name:Path(__file__).with_name(name+".py") for name in NEW_NAMES})
    paths = {"existing/hepta/"+name:root/"hepta"/name for name in CHECKER_SOURCE_FILES}
    for name,module in list(sys.modules.items()):
        if name != "hepta" and not name.startswith("hepta."):
            continue
        leaf,path = name.rsplit(".",1)[-1],Path(module.__file__).resolve(strict=True)
        if leaf in allowed:
            require(path == allowed[leaf].resolve(strict=True), "f7 extension module origin")
        else:
            relative = path.relative_to(root).as_posix()
            require(relative.startswith("hepta/") and path.suffix == ".py", "f7 compiler module origin")
            paths["existing/"+relative] = path
    require(len(paths) <= 128, "f7 compiler loaded-source count")
    for name,path in allowed.items():
        paths["extension/"+name+".py"] = path
    rows,total = {},0
    for key,path in sorted(paths.items()):
        raw = bounded_read(path,min(1048576,5242880-total))
        total += len(raw)
        digest = sha256(raw).hexdigest()
        if key.startswith("existing/"):
            require(compiler_pins.get(key[9:]) == digest, "f7 actual compiler source identity")
        elif key[10:] in LEAF_HASHES:
            require(LEAF_HASHES[key[10:]] == digest, "f7 inherited leaf source identity")
        elif key[10:] in CALL_HASHES:
            require(CALL_HASHES[key[10:]] == digest, "f7 inherited call source identity")
        rows[key] = digest
    return rows


def query_once(z, theory, files, record, violation, assumptions, deadline):
    theory.check_time()
    original = list(assumptions)+[violation]
    record.update(started=False,returned=False,result=None,serialization={})
    before = time.monotonic()
    try:
        raw,parsed = serialize_exact(z,theory,original,record["serialization"])
    finally:
        record["serialization_elapsed_seconds"] = time.monotonic()-before
    require(len(raw) <= min(PROOF_LIMITS["query_bytes_each"],LIMITS["query_bytes_each"]),
            "f7 query byte cap")
    saved = files.put(record["query_file"],raw)
    record.update(query_bytes=saved["bytes"],query_sha256=saved["sha256"])
    theory.check_time()
    solver = z.Solver(ctx=theory.ctx)
    solver.add(*parsed)
    admitted = solver.assertions()
    require(len(admitted) == len(original) and all(a.eq(b) for a,b in zip(admitted,original)),
            "f7 checked solver assertions equal original")
    record["serialization"]["solver_assertions_equal"] = True
    theory.check_time()
    requested = max(1,int((deadline-time.monotonic())*1000))
    solver.set(timeout=requested)
    record["timeout_ms_requested"] = requested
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
    require(record["result"] == record["expected"], "f7 obligation:"+record["name"]+":"+str(record["result"]))


def validate_f7(payload, leaf_bundle, *, expected_solver,query_directory,timeout_ms=60000):
    require(type(timeout_ms) is int and 100 <= timeout_ms <= min(PROOF_LIMITS["timeout_ms"],LIMITS["timeout_ms"]),
            "f7 total proof time cap")
    require(type(expected_solver) is dict and set(expected_solver) ==
            {"name","version","binding_sha256","library_sha256"},"f7 solver identity shape")
    started = time.monotonic()
    deadline = started+timeout_ms/1000
    files = QueryFiles(query_directory)
    checked,identity,actual,t,machine,item,callees,ct = (None,)*8
    first,status,phase = None,"unknown","binding"
    rows,decode,reduction = [],{},{}

    def checkpoint():
        require(time.monotonic() < deadline,"f7 proof deadline")

    def report():
        counts = {"core":None if t is None else getattr(t,"core_counts",None),
                  "summary_applications":0 if t is None else t.summary_applications,
                  "new_f6_core_lemma_queries":sum(r["name"] == OBLIGATIONS[0][0] and r.get("started") is True for r in rows),
                  "old_callee_solver_replays":0,"child_machine_instructions_executed":0,
                  "f6_core_model":None if ct is None else getattr(ct,"core_counts",None)}
        if t is not None:
            counts.update(core_cutoffs=len(getattr(t,"cutoff_paths",[])),
                          core_invariant_observations=len(getattr(t,"invariant_faults",[])))
        if machine is not None:
            counts.update(machine_steps=machine.steps,machine_states=machine.states,
                          machine_outcomes=len(machine.outcomes),
                          maximum_parent_stack_bytes=-machine.minimum_stack_offset,
                          symbolic_result_stores=machine.result_stores,
                          summaries=dict(machine.summary_counts),
                          summary_events=list(machine.summary_events),
                          frame_validation=dict(machine.frame_validation),
                          machine_cutoffs=len(machine.cutoff_paths),
                          machine_cutoff_counts=dict(machine.cutoff_counts),
                          machine_header_observations=machine.header_observations,
                          machine_extra_invariant_word_reads=3*machine.header_observations,
                          maximum_high_backedges=machine.maximum_high_backedges,
                          maximum_low_backedges=machine.maximum_low_backedges)
        complete = status == "smt_validated_full_f7_conditional_model"
        return {"schema":SCHEMA,"profile":PROFILE,"status":status,"complete":complete,
                "full_function_in_python_models":complete,"callee_frame_contracts_are_premises":True,
                "whole_affine_lowering_refinement":False,"hardware_ISA_proved":False,
                "production_adopted":False,"serialized_receipt_authorizes_execution":False,
                "subject":{"function":"f7","range":[START,END],"call_sites":list(CALLS),
                           "full_source_sha256":PINS["source"][1],"full_image_sha256":PINS["image"][1],
                           "canonical_core_sha256":None if checked is None else checked.sha256,
                           "local_text_sha256":None if item is None else item["text_sha256"]},
                "source_identity":identity,"solver":actual,
                "limits":{"model":dict(LIMITS),"proof":dict(PROOF_LIMITS)},
                "retained_callee_contracts":callees,"decode":decode,"counts":counts,
                "obligations":list(rows),"observable_reduction":reduction,
                "phase":phase,"first_error":first,"io":files.state(),
                "elapsed_seconds":time.monotonic()-started,
                "assumptions":[
                    "The full fixed text is IMMUTABLE and DISJOINT from writable result and the complete 8192-byte combined stack.",
                    "Execution begins at the fixed local f7 offset under the private argument/result ABI.",
                    "Valid initialized disjoint argument/result/combined-stack storage; no concurrent writes or asynchronous faults.",
                    "The same-image f6 call obeys its retained complete word/frame model; a separate new Core obligation proves the exact total jam formula used here.",
                    "On callee abort no caller continuation or external result write occurs; normal return writes exactly its eight-byte result slot.",
                    "Child-private bytes may change arbitrarily; their projection relies on the validated fixed caller frame and inaccessible combined-stack region.",
                    "UD2 is nonreturning abort; original Python Core/x86 models and fixed Z3 are trusted.",
                    "The fixed priority merge and semantics-preserving default pure Z3 simplify are trusted; all original terminal rows are retained.",
                    "On this invocation's proved original coverage, complete all-return Store8 rows make the sixth goal equivalent to its original scalar inequality; no guard bijection or exclusivity is assumed."],
                "unproved":["public caller-to-f7 reachability and all other bodies",
                            "hardware/loader validity of immutable text and stack separation",
                            "whole-affine three-buffer effects and hardware ISA",
                            "original public lowering_refinement and production admission"]}

    try:
        reference_only_environment()
        checked,item,compiler_pins = bind_f7(payload,checkpoint)
        phase = "retained_callee_evidence"
        callees = verify_leaf_evidence(leaf_bundle,expected_solver,checkpoint)
        require(callees["canonical_core_sha256"] == checked.sha256,"f7 same complete callee Core")
        identity = source_identity(compiler_pins)
        z = importlib.import_module("z3")
        actual = solver_identity(z)
        require(actual == expected_solver,"f7 actual solver identity")
        checkpoint()
        phase = "f6_core_formula"
        ct = LeafTheory(z,max(1,int((deadline-time.monotonic())*1000)))
        ct.deadline = deadline
        ct.arguments(item["callee_function"])
        callee_source = ct.reference(item["callee_function"],item["callee_blocks"])
        cc,ca,cv,cm = ct.merge(callee_source)
        expected = jam_word(ct,*ct.words)
        expected_memory = ct.memory
        for i in range(8):
            expected_memory = z.Store(expected_memory,ct.bv(i),z.Extract(8*i+7,8*i,expected))
        name,answer = OBLIGATIONS[0]
        row = {"function":"f7","name":name,"expected":answer,
               "query_file":"f7-00-"+name+".smt2"}
        rows.append(row)
        query_once(z,ct,files,row,z.Or(z.Not(cc),ca,cv != expected,cm != expected_memory),[],deadline)
        phase = "models"
        t = LoopCallerTheory(z,max(1,int((deadline-time.monotonic())*1000)))
        t.deadline = deadline
        t.arguments(item["function"])
        reference = t.reference(item["function"],item["blocks"])
        machine = LoopCallerExecutor(t,item,t.words,decode)
        observed = machine.run()
        rc,ra,rv,rm = t.merge(reference)
        mc,ma,mv,mm = t.merge(observed)
        false = z.BoolVal(False,ctx=t.ctx)
        cutoff = z.Or(*t.cutoff_paths,*machine.cutoff_paths,false)
        invariant = z.Or(*t.invariant_faults,*machine.invariant_faults,false)
        violations = [z.BoolVal(True,ctx=t.ctx),z.Or(*machine.faults,false),
                      z.Or(*machine.abi_faults,false),z.Or(z.Not(rc),z.Not(mc),cutoff),
                      z.Or(ra != ma,z.And(z.Not(ra),rv != mv),rm != mm),
                      z.Or(invariant,cutoff,ra,ma)]
        require(len(violations)+1 == len(OBLIGATIONS) == PROOF_LIMITS["queries"] == LIMITS["queries"],
                "f7 complete seven-query plan")
        for i,((name,expected),violation) in enumerate(zip(OBLIGATIONS[1:],violations),1):
            checkpoint()
            phase = name
            row = {"function":"f7","name":name,"expected":expected,
                   "query_file":"f7-"+str(i).zfill(2)+"-"+name+".smt2"}
            rows.append(row)
            assumptions = machine.assumptions()
            if i == 5:
                phase = "observable_reduction"
                violation = scalar_observable_goal(t,machine,reference,observed,
                    ((rc,ra,rv,rm),(mc,ma,mv,mm)),assumptions,violation,violations[3],
                    cutoff,rows,files.state(),identity,reduction)
                row["goal_transform"] = {
                    "profile":REDUCTION_PROFILE,
                    "original_goal_sha256":reduction["original_goal_sha256"],
                    "equivalent_goal_sha256":reduction["equivalent_goal_sha256"],
                    "original_assumptions_sha256":reduction["original_assumptions_sha256"],
                    "coverage_goal_sha256":reduction["coverage_goal_sha256"],
                    "coverage_query_sha256":reduction["same_invocation_coverage"]["query_sha256"]}
                phase = name
            query_once(z,t,files,row,violation,assumptions,deadline)
        phase = "final_identity"
        require(identity == source_identity(compiler_pins) and actual == solver_identity(z),
                "f7 source/solver changed")
        checkpoint()
        status,phase = "smt_validated_full_f7_conditional_model","complete"
    except BaseException as exc:
        first = {"type":type(exc).__name__,"message":str(exc),"phase":phase,
                 "notes":list(getattr(exc,"__notes__",[]))}
        raise SafeCoreRejected("f7 validation incomplete:"+str(exc),validation=report()) from exc
    return report()
