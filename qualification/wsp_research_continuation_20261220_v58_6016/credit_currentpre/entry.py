"""One actual-bound supplementary W/G case in the current executor.

Only the independent parent starts this entry. No automatic retry, no case
selection by results, no new qualification on the real fixtures.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types
sys.dont_write_bytecode = True
ORDER = ("paired_runtime", "provenance_binding", "adam_dense_control",
         "control_artifacts", "exact_fields", "paired_case_driver")
OFFICIAL = ("__init__", "network", "contract", "rounds")
KEYS = ("wsp601614-corewsp-currentpre-credit-20261221-v1",)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_pin(path, pin, cap=4194304):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "fixed absolute real origin")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        first = os.fstat(f.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and first.st_size == pin["bytes"] and 0 <= first.st_size <= cap,
             "bounded regular input")
        raw = f.read(first.st_size+1)
        last = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"]
         and all(getattr(first,k) == getattr(last,k) for k in fields),
         "stable complete pinned bytes")
    return raw

def write_json(path, value, cap=131072):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    need(len(raw) <= cap, "entry receipt cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    done = 0
    try:
        while done < len(raw):
            n = os.write(fd, raw[done:])
            need(0 < n <= len(raw)-done, "entry positive write")
            done += n
        os.fsync(fd)
    finally:
        os.close(fd)
    need(Path(path).read_bytes() == raw, "entry complete readback")
    return {"bytes": len(raw), "sha256": digest(raw)}

def load(name, path, raw, package=False):
    need(name not in sys.modules, "fresh fixed module origin")
    module = types.ModuleType(name)
    module.__file__, module.__loader__ = str(path), None
    module.__package__ = name if package else name.rpartition(".")[0]
    if package:
        module.__path__ = [str(path.parent)]
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    if "." in name:
        parent, leaf = name.rsplit(".",1)
        setattr(sys.modules[parent], leaf, module)
    return module

def failure(stage, exc):
    return {"stage":stage, "type":type(exc).__name__, "message":str(exc)[:2000],
            "traceback":traceback.format_exc()[-8000:]}

def main():
    cpu0, wall0 = time.process_time(), time.monotonic()
    need(len(sys.argv) == 3, "one protocol and SHA")
    protocol_path = Path(sys.argv[1]).resolve()
    protocol_raw = protocol_path.read_bytes()
    need(len(protocol_raw) <= 131072 and digest(protocol_raw) == sys.argv[2],
         "complete frozen protocol")
    protocol = json.loads(protocol_raw)
    key = protocol["key"]
    need(key in KEYS and protocol["schema"] == "corewsp-credit-currentpre-paired-v1"
         and protocol["ready_for_science"] is True
         and protocol["root_execution_admission_required"] is True,
         "frozen finite case request")
    here = Path(protocol["preparation_root"]).resolve()
    work = Path.cwd().resolve()
    need(work.name == key and Path(__file__).resolve() == here/"entry.py",
         "fixed preparation and unique case work root")
    need(set(protocol["source_pins"]) == set(ORDER)
         and set(protocol["official_pins"]) == set(OFFICIAL), "complete source sets")
    sources, original_sources, inputs, modules, denied, errors = {}, {}, {}, {}, [], []
    sink = result = closeout = context = profile_after = None
    unchanged = False
    stage, body_intent, body_returned = "whole_byte_preflight", False, False
    def checkpoint():
        need(time.process_time()-cpu0 <= 43.0, "entry cooperative CPU budget")
        need(time.monotonic()-wall0 <= 58.0, "entry cooperative wall budget")
    def check_inputs():
        need(protocol_path.read_bytes() == protocol_raw, "protocol unchanged")
        for name,pin in protocol["source_pins"].items():
            read_pin(here/"source"/(name+".py"),pin)
        for name,pin in protocol["official_pins"].items():
            read_pin(here/"official_runtime"/"corewsp"/(name+".py"),pin)
        for rel,pin in protocol["input_pins"].items():
            need(not Path(rel).is_absolute() and ".." not in Path(rel).parts,
                 "fixed relative input name")
            read_pin(here/rel,pin)
    try:
        for name in ORDER:
            sources[name] = read_pin(here/"source"/(name+".py"),protocol["source_pins"][name])
        for name in OFFICIAL:
            original_sources[name] = read_pin(here/"official_runtime"/"corewsp"/(name+".py"),
                                               protocol["official_pins"][name])
        for rel,pin in protocol["input_pins"].items():
            need(not Path(rel).is_absolute() and ".." not in Path(rel).parts,
                 "fixed relative input name")
            inputs[rel] = read_pin(here/rel,pin)
        for name in ORDER:
            modules[name] = load(name, here/"source"/(name+".py"),sources[name])
        sink = modules["control_artifacts"].Artifacts(work/"scientific", None)
        sink.event("entry_intent", key=key, new_real_case_body_calls=0)
        metadata = modules["provenance_binding"].parse(inputs["provenance/RUNTIME_FILES_FROZEN.json"])
        # The binder consumes a canonical role map without decoding fixture arrays.
        roles = {rel.removeprefix("provenance/"): raw for rel,raw in inputs.items()}
        stage = "qualified_original_binding"
        binding, relation = modules["provenance_binding"].validate(
            protocol, roles, sources, metadata, here)
        sink.json("PROVENANCE_BINDING.json", relation)
        stage = "runtime_before_import"
        runtime = modules["paired_runtime"]
        context = runtime.before_import(metadata, protocol["cpu"], checkpoint)
        context["profile"]["audit_boundary"] = runtime.audit_boundary(
            work, here, metadata["private_site"], denied)
        private_site = str(Path(metadata["private_site"]).resolve())
        need(private_site not in sys.path, "private package path installed exactly once")
        sys.path.insert(0,private_site)
        stage = "import_pinned_dependencies"
        import numpy as np
        import pandas as pd
        import scipy
        import pyarrow as pa
        import threadpoolctl
        dependencies = (np,pd,scipy,pa,threadpoolctl)
        sink.np = np
        before = runtime.loaded_profile(context,*dependencies,checkpoint,first=True)
        sink.json("RUNTIME_BEFORE.json",before)
        stage = "load_original_official_modules"
        for name in OFFICIAL:
            fullname = "corewsp" if name == "__init__" else "corewsp."+name
            modules[fullname] = load(fullname,here/"official_runtime"/"corewsp"/(name+".py"),
                                     original_sources[name],package=(name=="__init__"))
        def profile_gate():
            checkpoint()
            need(not denied, "unexpected prior audit denial")
            runtime.loaded_profile(context,*dependencies,checkpoint,first=False)
        profile_gate()
        stage = "one_fixed_case_body"
        sink.event("case_body_intent", case=protocol["case_id"],
                   maximum_fits=15, maximum_Adam_updates=15000,
                   maximum_official_builds=5, maximum_AUC_calls=24)
        body_intent = True
        result = modules["paired_case_driver"].run_case(
            np,modules["corewsp.rounds"],modules["corewsp.network"],
            modules["adam_dense_control"],modules["exact_fields"],binding,sink,profile_gate)
        body_returned = True
        sink.json("RESULT.json",result)
        stage = "runtime_after"
        profile_after = runtime.after(context,dependencies,checkpoint)
        sink.json("RUNTIME_AFTER.json",profile_after)
        need(not denied, "audit denials after fixed body")
        sink.event("body_returned", science_body_completed=result["science_body_completed"],
                   body_errors=len(result["errors"]),denied=len(denied))
        checkpoint()
    except BaseException as exc:
        errors.append(failure(stage,exc))
    finally:
        try:
            check_inputs()
            unchanged = True
        except BaseException as exc:
            errors.append(failure("all_input_and_source_closeout",exc))
        if sink is not None:
            try:
                if "RESULT.json" not in sink.records and not sink.poisoned:
                    sink.json("RESULT.json",{
                        "schema":"corewsp-paired-case-entry-failure-v1",
                        "science_body_completed":False,"errors":errors,
                        "case_body_intent":body_intent,"case_body_returned":body_returned,
                        "no_missing_numerical_result_invented":True})
                if not sink.poisoned:
                    sink.event("terminal_intent",body_returned=body_returned,
                               unchanged=unchanged,entry_errors=len(errors),denied=len(denied))
            except BaseException as exc:
                errors.append(failure("terminal_event",exc))
            try:
                closeout = sink.close("body_returned" if body_returned else "entry_failed")
            except BaseException as exc:
                errors.append(failure("complete_evidence_close",exc))
        try:
            checkpoint()
        except BaseException as exc:
            errors.append(failure("entry_final_cooperative_budget",exc))
    passed = bool(result is not None and result.get("science_body_completed") is True
        and not result.get("errors") and profile_after is not None and unchanged
        and not denied and not errors and closeout
        and closeout["all_evidence_closed_and_readback"])
    outcome = {"schema":"corewsp-paired-case-entry-v1","key":key,
        "entry_completed":passed,"scientific_completed":passed,
        "case_body_intent":body_intent,"case_body_returned":body_returned,
        "case_body_completed":bool(result and result.get("science_body_completed")),
        "arm_completion":None if result is None else result.get("arm_completion"),
        "source_and_provenance_unchanged":unchanged,
        "errors":errors,"denied":{"count":len(denied),"events":denied},
        "closeout":closeout,"modules_loaded":list(modules),
        "entry_CPU_seconds_before_receipt":time.process_time()-cpu0,
        "entry_wall_seconds_before_receipt":time.monotonic()-wall0,
        "imports_binding_full_runtime_hash_and_closeout_outside_arm_costs":True,
        "child_resource_limits":{"CPU":[45,46],"wall":60,"AS":1073741824},
        "cooperative_entry_limits":{"CPU":43,"wall":58},
        "entry_is_independent_watchdog":False,
        "independent_parent_wait4_and_complete_archive_required":True,
        "kernel_seccomp_installed":False,"normal_Arrow_in_process_threads_allowed":True,
        "new_synthetic_qualification_calls":0,"Fresh6_read":False,
        "paper_exact_reproduction":False,"old_Colab_image_parity_claimed":False,
        "original_historical_pre_qualification_not_claimed":True,
        "new_current_pre_question":True,
        "no_automatic_retry_or_secondary_venue":True}
    record = write_json(work/"ENTRY_RESULT.json",outcome)
    print(json.dumps({"key":key,"scientific_completed":passed,"entry_result":record},
                     sort_keys=True),flush=True)
    return 0 if passed else 2

if __name__ == "__main__":
    raise SystemExit(main())

