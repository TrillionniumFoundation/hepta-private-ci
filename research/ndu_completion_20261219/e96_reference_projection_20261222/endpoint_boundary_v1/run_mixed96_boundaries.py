"""One bounded finite-check entry using existing source/runtime/byte helpers."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import types

SOURCE=Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_boundary_review_v1")
OUTPUT=Path("/home/qian-qi/.cache/ndu-e96-mixed96-boundary-result-282018167c22-v1")
HELPER=SOURCE.parent/"qualification_owner_review_v2/e96_qual_owner_io.py"
BOOT_BYTES,BOOT_SHA=5778,"656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3"


def load(name,path,raw):
    if name in sys.modules:raise ValueError("first_bounded_module:"+name)
    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),"exec"),vars(module));return module


def main():
    started,cpu=time.monotonic(),time.process_time_ns()
    parser=argparse.ArgumentParser();parser.add_argument("--manifest-sha256",required=True);args=parser.parse_args()
    state=dict(passed=False,failure=None,cleanup_failures=[],finite_result=None)
    io,book,gate,manifest,deps,own_pin,retained,extra=(None,)*8
    made=False;raws={};library=None;prior=list(sys.path)
    def guard(reserve=0):
        if time.monotonic()-started+reserve>=55:raise TimeoutError("finite_boundary_final_deadline")
    def work(reserve=0):
        guard(reserve)
        if time.monotonic()-started+reserve>=45:raise TimeoutError("finite_boundary_work_deadline")
    def fail(error):
        item=dict(type=type(error).__name__,message=str(error),
                  traceback="".join(traceback.format_exception(type(error),error,error.__traceback__)))
        if state["failure"] is None:state["failure"]=item
        else:state["cleanup_failures"].append(item)
        state["passed"]=False
    def sources():
        pins={str(SOURCE/n):v for n,v in manifest["files"].items()}
        pins[str(SOURCE/"SOURCE_MANIFEST.json")]=own_pin
        pins.update({v["path"]:v for v in deps["files"].values()})
        actual=io.inventory(SOURCE,guard,1<<20,32)
        io.need(set(actual["files"])==set(manifest["files"])|{"SOURCE_MANIFEST.json"},"closed_finite_source")
        observed={}
        for path,pin in sorted(pins.items()):
            raws[path],observed[path]=book.read(Path(path),pin,1<<20,True)
        return observed
    def modules():
        io.need(sys.path==prior,"no_new_import_search_paths")
        result={}
        for name,module in sorted(sys.modules.items()):
            io.need(not(name=="numpy" or name.startswith("numpy.") or name=="torch" or name.startswith("torch.")
                        or name in ("model","reference_graph","sparse_nullspace")),"no_model_or_solver_import")
            value=getattr(module,"__file__",None)
            if value is None:continue
            path=Path(value).resolve(strict=True)
            io.need(path.is_relative_to(gate.STDLIB) or str(path) in state["source_before"],"pinned_finite_module")
            result[name]=str(path)
        return result
    try:
        if not(__debug__ and sys.flags.isolated==sys.flags.no_site==1 and sys.flags.dont_write_bytecode==1
               and sys.flags.optimize==0 and Path(__file__).resolve(strict=True).parent==SOURCE):
            raise ValueError("isolated_finite_boundary_entry")
        if OUTPUT.exists() or OUTPUT.is_symlink() or OUTPUT.parent.resolve(strict=True)!=OUTPUT.parent:
            raise ValueError("exclusive_finite_boundary_output")
        OUTPUT.mkdir(exist_ok=False);made=True
        with HELPER.open("rb") as stream:raw=stream.read(BOOT_BYTES+1)
        if len(raw)!=BOOT_BYTES or hashlib.sha256(raw).hexdigest()!=BOOT_SHA:raise ValueError("fixed_byte_helper")
        io=load("e96_qual_owner_io",HELPER,raw);book=io.Book(guard)
        manifest,own_pin=book.json(SOURCE/"SOURCE_MANIFEST.json",limit=65536)
        io.need(own_pin["sha256"]==args.manifest_sha256,"published_boundary_manifest")
        deps,_=book.json(SOURCE/"DEPENDENCIES.json",manifest["files"]["DEPENDENCIES.json"])
        state["source_before"]=sources()
        p=deps["files"]["runtime_gate"]["path"];gate=load("e96_qual_owner_gate",Path(p),raws[p])
        retained=io.strict(raws[deps["files"]["runtime"]["path"]])
        extra=io.strict(raws[deps["files"]["runtime_extra"]["path"]])
        io.need(prior==extra["startup_sys_path"],"same_retained_startup_paths")
        state["runtime_before"]=gate.runtime(book,retained,extra)
        for name in deps["module_order"]:
            p=deps["module_paths"][name];load(name,Path(p),raws[p])
        for name in ("mixed96_boundary_fixtures","mixed96_boundaries"):
            p=SOURCE/(name+".py");load(name,p,raws[str(p)])
        state["modules_before"]=modules()
        library=ctypes.CDLL(None);library.fegetround.argtypes=[];library.fegetround.restype=ctypes.c_int
        io.need(library.fegetround()==0,"RN_even_before")
        work()
        state["finite_result"]=sys.modules["mixed96_boundaries"].execute(work)
        state["passed"]=state["finite_result"]["passed"] is True
        if not state["passed"]:state["failure"]=state["finite_result"]["failure"]
    except BaseException as error:fail(error)
    finally:
        if gate is not None and "source_before" in state:
            try:
                state["modules_after"]=modules()
                state["source_after"]=sources()
                io.need(state["source_before"]==state["source_after"],"all_finite_sources_unchanged")
            except BaseException as error:fail(error)
            if "runtime_before" in state:
                try:
                    state["runtime_after"]=gate.runtime(book,retained,extra)
                    io.need(state["runtime_before"]==state["runtime_after"],"same_retained_runtime")
                except BaseException as error:fail(error)
        try:
            if library is not None:io.need(library.fegetround()==0,"RN_even_after")
            guard()
        except BaseException as error:fail(error)
    final_inventory,manifest_pin,tail=None,None,None
    try:
        if not made or book is None:raise RuntimeError("finite_setup_incomplete")
        io.need(io.inventory(OUTPUT,guard,8<<20,4)["file_count"]==0,"empty_before_finite_RESULT")
        state.update(schema="hepta.e96.mixed96.finite-stage.v1",source_manifest=own_pin,
            IO_before_RESULT=book.report(),bootstrap_returned_bytes=BOOT_BYTES,
            wall_before_RESULT_ns=int((time.monotonic()-started)*1e9),
            cpu_before_RESULT_ns=time.process_time_ns()-cpu,models_AD_NPZ_LP_endpoint_calls=0,
            actual_H0_complete_durable_confirmed_and_both_EOF_required=True)
        raw=(json.dumps(state,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        io.need(len(raw)<=4<<20,"finite_result_4MiB_before_write")
        cutoff=len(book.events)
        result_pin=io.save(OUTPUT/"RESULT.json",state);book.read(OUTPUT/"RESULT.json",result_pin,4<<20)
        manifest_pin=io.save(OUTPUT/"MANIFEST.json",dict(schema="hepta.e96.mixed96.finite-manifest.v1",
            files={"RESULT.json":result_pin},passed_before_final_scan=state["passed"],actual_H0_required=True))
        book.read(OUTPUT/"MANIFEST.json",manifest_pin)
        final_inventory=io.inventory(OUTPUT,guard,8<<20,4)
        io.need(set(final_inventory["files"])=={"RESULT.json","MANIFEST.json"},"complete_final_finite_inventory")
        guard()
        tail=dict(read_bytes=book.bytes,read_calls=len(book.events),events_after_RESULT=book.events[cutoff:])
    except BaseException as error:fail(error)
    summary=dict(passed=state["passed"],failure=state["failure"],cleanup_failures=state["cleanup_failures"],
        output=str(OUTPUT),manifest=manifest_pin,final_inventory=final_inventory,final_IO=tail,
        actual_H0_and_both_EOF_required=True)
    try:
        raw=json.dumps(summary,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(raw.encode())>65536:raise ValueError("finite_stdout_cap")
        print(raw,flush=True);guard()
    except BaseException as error:
        print(json.dumps(dict(passed=False,late_error=str(error))),flush=True);return 1
    return 0 if state["passed"] else 1


if __name__=="__main__":raise SystemExit(main())
