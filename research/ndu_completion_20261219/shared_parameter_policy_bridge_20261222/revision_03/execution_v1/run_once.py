"""Run only the fourteen published finite shared-policy examples with the existing Exact helper."""
import time
START = time.monotonic()
CPU = time.process_time_ns()
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-shared-parameter-policy-bridge-282018167c22-v1")
SOURCE = ROOT / "revision_03"
ENTRY = ROOT / "execution_v1"
OUTPUT = ROOT / "finite_run_v1"
HELPER = Path("/home/qian-qi/.cache/ndu-strict-margin-subspace-theory-282018167c22-v1/source_v1/check_examples.py")
RUNTIME = HELPER.parent / "RUNTIME_BINDINGS.json"
SOURCE_SHA = "30cf97793cafe5feac3c426c3d029a947e1181957a9fcf4b5f1b43c456ea2ca2"
HELPER_SHA = "2378e3182a75f1f32ddbf20620454b35900cca3dc37f6ed33e8d730705b2c797"
RUNTIME_SHA = "990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e"
READS = BYTES = 0

def need(ok, rule):
    if not ok:
        raise ValueError(rule)

def check():
    need(time.monotonic() - START < 20, "whole_finite_entry_20_seconds")

def stamp(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def read(path, expected=None):
    global READS,BYTES
    check()
    p=Path(path); before=p.lstat()
    need(p.is_absolute() and p.resolve(strict=True)==p and stat.S_ISREG(before.st_mode)
         and before.st_nlink==1 and before.st_size<=16777216, "ordinary_bounded_input")
    need(READS<1024 and BYTES+before.st_size+1<=100663296, "finite_metadata_io_cap")
    READS+=1
    with p.open("rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before), "same_opened_file")
        raw=stream.read(before.st_size+1);BYTES+=len(raw)
        need(stamp(os.fstat(stream.fileno()))==stamp(before), "same_finished_file")
    need(len(raw)==before.st_size and stamp(p.lstat())==stamp(before), "stable_complete_file")
    pin=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    need(expected is None or pin==expected, "complete_input_pin:"+str(p))
    check()
    return raw,pin

def document(path, expected_sha=None):
    raw,pin=read(path)
    need(len(raw)<=65536 and (expected_sha is None or pin["sha256"]==expected_sha), "JSON_identity")
    return json.loads(raw),pin

def inventory(root, manifest):
    expected=set(manifest["files"])|{"SOURCE_MANIFEST.json"}
    actual=set()
    for p in root.rglob("*"):
        need(not p.is_symlink(), "no_source_symlink")
        if p.is_file():actual.add(p.relative_to(root).as_posix())
        else:need(p.is_dir(), "source_member_type")
    need(actual==expected, "complete_source_inventory")
    return {str(root/name):read(root/name,pin)[1] for name,pin in manifest["files"].items()}

def load_module(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def save(name, value):
    check()
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<=1048576, "bounded_result")
    p=OUTPUT/name
    with p.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(p.read_bytes()==raw, "full_output_readback")
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def main():
    need(len(sys.argv)==3 and len(sys.argv[1])==64 and len(sys.argv[2])==40
         and all(c in "0123456789abcdef" for c in sys.argv[1]+sys.argv[2]), "actual_entry_and_publication")
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.dont_write_bytecode
         and Path(sys.executable).resolve(strict=True)==Path("/usr/bin/python3.14")
         and not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")),
         "fixed_isolated_interpreter")
    need(sys.pycache_prefix==str(ROOT/"unused_cache_v1") and not Path(sys.pycache_prefix).exists(),
         "fresh_ignored_bytecode")
    OUTPUT.mkdir(mode=0o700)
    result=dict(schema="hepta.shared-policy-bridge.finite-actual.v1",passed=False,
        publication=sys.argv[2],source_manifest_sha256=SOURCE_SHA,entry_manifest_sha256=sys.argv[1],
        first_error=None,progress={},new_models=0,new_gradients=0,new_LP_solves=0,
        new_Hessians=0,new_SDE_simulations=0,new_Native_calls=0,old_example_main_called=False,
        continuous_NDU_or_global_optimality_verified=False)
    pinned={};q=None;entry=source=None
    try:
        entry,ep=document(ENTRY/"SOURCE_MANIFEST.json",sys.argv[1])
        pinned[str(ENTRY/"SOURCE_MANIFEST.json")]=ep
        pinned.update(inventory(ENTRY,entry))
        source,sp=document(SOURCE/"SOURCE_MANIFEST.json",SOURCE_SHA)
        pinned[str(SOURCE/"SOURCE_MANIFEST.json")]=sp
        pinned.update(inventory(SOURCE,source))
        bindings,_=document(SOURCE/"SOURCE_BINDINGS.json")
        for path,pin in bindings["files"].items():pinned[path]=read(path,pin)[1]
        runtime,rp=document(RUNTIME,RUNTIME_SHA)
        need(runtime["interpreter"]=="/usr/bin/python3.14" and len(runtime["files"])==158
             and runtime["python_version"]==list(sys.version_info[:3]), "fixed_158_runtime")
        for path,pin in runtime["files"].items():pinned[path]=read(path,pin)[1]
        need(read(HELPER)[1]["sha256"]==HELPER_SHA, "same_existing_Exact_helper")
        helper=load_module("ndu_shared_existing_exact",HELPER)
        examples=load_module("ndu_shared_fixed_examples",SOURCE/"shared_policy_examples.py")
        plan,_=document(SOURCE/"EXAMPLE_PLAN.json")
        need(list(examples.CASE_NAMES)==plan["case_names"] and len(examples.CASE_NAMES)==14
             and helper.BITS==256 and helper.CHECK_CAP==100000, "unchanged_fourteen_case_plan")
        q=helper.Exact()
        examples.run(q,result["progress"])
        need(result["progress"]["complete"] and result["progress"]["active"] is None
             and [r["name"] for r in result["progress"]["completed"]]==plan["case_names"]
             and all(r["verified"] is True for r in result["progress"]["completed"]),
             "all_fourteen_predeclared_cases")
        result["passed"]=True
    except BaseException as error:
        result["first_error"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:
            need(bool(pinned), "complete_before_identity_required")
            for path,pin in pinned.items():read(path,pin)
            need(entry is not None and source is not None, "all_source_manifests_admitted")
            for base,manifest in ((ENTRY,entry),(SOURCE,source)):
                actual=set()
                for path in base.rglob("*"):
                    need(not path.is_symlink(), "no_final_source_symlink")
                    if path.is_file():actual.add(path.relative_to(base).as_posix())
                    else:need(path.is_dir(), "final_source_member_type")
                need(actual==set(manifest["files"])|{"SOURCE_MANIFEST.json"}, "closed_final_source_inventory")
            need(not Path(sys.pycache_prefix).exists(), "no_new_bytecode")
            allowed=set(pinned)
            for name,module in list(sys.modules.items()):
                spec=getattr(module,"__spec__",None)
                origin=getattr(spec,"origin",None) or getattr(module,"__file__",None)
                if origin is None or origin in ("built-in","frozen"):continue
                path=Path(origin).resolve()
                if path.suffix==".pyc":path=Path(importlib.util.source_from_cache(str(path))).resolve()
                need(str(path) in allowed, "imported_module_in_frozen_closure:"+name)
            result["all_pinned_inputs_unchanged"]=True
            check()
        except BaseException as error:
            result["passed"]=False
            result["final_identity_error"]=dict(type=type(error).__name__,message=str(error))
    result.update(fractions=None if q is None else q.report(),pinned_inputs=pinned,
        byte_reads=READS,bytes_read=BYTES,wall_through_checks_seconds=time.monotonic()-START,
        cpu_through_checks_ns=time.process_time_ns()-CPU,complete_cases=len(result["progress"].get("completed",[])),
        cost_scope="Snapshot before RESULT and manifest writes; authoritative H covers final process exit.")
    pin=save("RESULT.json",result)
    save("MANIFEST.json",{"RESULT.json":pin})
    need({p.name for p in OUTPUT.iterdir()}=={"RESULT.json","MANIFEST.json"}, "complete_output_inventory")
    print(json.dumps(dict(passed=result["passed"],complete_cases=result["complete_cases"],result=pin)),flush=True)
    check()
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
