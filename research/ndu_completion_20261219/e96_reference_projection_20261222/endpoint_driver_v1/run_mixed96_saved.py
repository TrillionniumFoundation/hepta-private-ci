"""Fixed 24 saved mixed96 candidates; reuses pinned byte/runtime and NPZ gates."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import types

SOURCE=Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_driver_review_v1")
OUTPUT=Path("/home/qian-qi/.cache/ndu-e96-mixed96-word-result-282018167c22-v1")
AUTH=SOURCE.parent/"endpoint_driver_authorization_v1/AUTHORIZATION.json"
HELPER=SOURCE.parent/"qualification_owner_review_v2/e96_qual_owner_io.py"
BOOT_BYTES,BOOT_SHA=5778,"656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3"


def load(name,path,raw):
    if name in sys.modules:raise ValueError("first_fixed_module:"+name)
    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),"exec"),vars(module))
    return module


def main():
    start,cpu=time.monotonic(),time.process_time_ns()
    parser=argparse.ArgumentParser();parser.add_argument("--authorization-sha256",required=True)
    args=parser.parse_args()
    state=dict(schema="hepta.e96.mixed96.saved-stage.v1",passed=False,failure=None,
               cleanup_failures=[],worker={},model_calls=0,AD_calls=0,LP_calls=0,endpoint_calls=0)
    io,book,data_book,gate,manifest,plan,deps,own_pin=(None,)*8
    made=False;written={};reserved=0;raw_sources={};expected_paths=None;library=None
    retained,extra=None,None
    prior_paths=list(sys.path);old_digits=sys.get_int_max_str_digits()
    def guard(reserve=0):
        if time.monotonic()-start+reserve>=170:raise TimeoutError("mixed96_final_deadline")
    def work_guard(reserve=0):
        guard(reserve)
        if time.monotonic()-start+reserve>=150:raise TimeoutError("mixed96_work_deadline")
    def fail(error):
        value=dict(type=type(error).__name__,message=str(error),
            traceback="".join(traceback.format_exception(type(error),error,error.__traceback__)))
        if state["failure"] is None:state["failure"]=value
        else:state["cleanup_failures"].append(value)
        state["passed"]=False
    def dump(name,value):
        nonlocal reserved
        guard()
        raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        io.need(name not in written and len(raw)<=4<<20 and reserved+len(raw)<=32<<20,
                "mixed96_output_reservation")
        reserved+=len(raw);written[name]=dict(complete=False,reserved_bytes=len(raw))
        pin=io.save(OUTPUT/name,value)
        io.need(pin["bytes"]==len(raw),"complete_reserved_output")
        written[name]=dict(complete=True,**pin)
        guard();return pin
    def sources():
        entries={str(SOURCE/n):v for n,v in manifest["files"].items()}
        entries[str(SOURCE/"SOURCE_MANIFEST.json")]=own_pin
        entries.update({v["path"]:v for v in deps["files"].values()})
        current=io.inventory(SOURCE,guard,1<<20,32)
        io.need(set(current["files"])==set(manifest["files"])|{"SOURCE_MANIFEST.json"},
                "closed_new_source_inventory")
        observed={}
        for name,pin in sorted(entries.items()):
            raw,observed[name]=book.read(Path(name),pin,1<<20,True)
            raw_sources[name]=raw
        return observed
    try:
        if not (__debug__ and sys.flags.isolated==sys.flags.no_site==1
                and sys.flags.dont_write_bytecode==1 and sys.flags.optimize==0
                and Path(__file__).resolve(strict=True).parent==SOURCE):
            raise ValueError("fixed_isolated_mixed96_entry")
        if OUTPUT.exists() or OUTPUT.is_symlink() or OUTPUT.parent.resolve(strict=True)!=OUTPUT.parent:
            raise ValueError("exclusive_new_mixed96_root")
        OUTPUT.mkdir(exist_ok=False);made=True
        for seed in (7103,8207,9301):(OUTPUT/str(seed)).mkdir(exist_ok=False)
        with HELPER.open("rb") as stream:raw=stream.read(BOOT_BYTES+1)
        if len(raw)!=BOOT_BYTES or hashlib.sha256(raw).hexdigest()!=BOOT_SHA:
            raise ValueError("same_pinned_byte_helper")
        io=load("e96_qual_owner_io",HELPER,raw)
        book=io.Book(guard);data_book=io.Book(work_guard)
        data_book.byte_cap,data_book.call_cap=64<<20,256
        auth,auth_pin=book.json(AUTH,limit=32768)
        io.need(auth_pin["sha256"]==args.authorization_sha256
             and auth["schema"]=="hepta.e96.mixed96.saved-authorization.v1"
             and auth["stage"]=="form_and_verify_24_saved_candidates"
             and auth["idempotency_key"]=="ndu-e96-mixed96-words-282018167c22-v1"
             and auth["run_root"]==str(OUTPUT) and auth["new_model_execution_authorized"] is False,
             "exact_root_mixed96_authorization")
        own_pin=auth["source_manifest"]
        manifest,_=book.json(SOURCE/"SOURCE_MANIFEST.json",own_pin)
        deps,_=book.json(SOURCE/"DEPENDENCIES.json",manifest["files"]["DEPENDENCIES.json"])
        plan,_=book.json(SOURCE/"INPUT_PLAN.json",manifest["files"]["INPUT_PLAN.json"])
        io.need(plan["output"]==str(OUTPUT),"fixed_output_plan")
        state["source_before"]=sources()
        spec=deps["files"]["runtime_gate"]
        gate=load("e96_qual_owner_gate",Path(spec["path"]),raw_sources[spec["path"]])
        gate.publication(auth["publications"]["driver"],own_pin["sha256"])
        gate.publication(auth["publications"]["math"],deps["math_manifest"]["sha256"],
                         "18510c208ae8fdebbb96508fc0f8ddabfedc673f")
        io.need(auth["upstream_sparse"]==deps["upstream_sparse"],"same_actual_sparse_H_projection")
        retained=io.strict(raw_sources[deps["files"]["runtime"]["path"]])
        extra=io.strict(raw_sources[deps["files"]["runtime_extra"]["path"]])
        io.need(prior_paths==extra["startup_sys_path"],"same_isolated_startup_path")
        state["runtime_before"]=gate.runtime(book,retained,extra)
        roots=deps["import_roots"]
        expected_paths=[*prior_paths,str(gate.SITE)]
        io.need("numpy" not in sys.modules and "torch" not in sys.modules,"no_prior_numerical_import")
        sys.path[:]=expected_paths;sys.set_int_max_str_digits(10000)
        for name in deps["module_order"]:
            path=deps["module_paths"][name]
            load(name,Path(path),raw_sources[path])
        module=load("mixed96_saved",SOURCE/"mixed96_saved.py",raw_sources[str(SOURCE/"mixed96_saved.py")])
        locations=gate.modules([SOURCE,*roots],expected_paths)
        for path in locations.values():
            if any(Path(path).is_relative_to(Path(r)) for r in [SOURCE,*roots]):
                io.need(path in state["source_before"],"every_local_import_pinned")
        state["module_locations_before"]=locations
        library=ctypes.CDLL(None);library.fegetround.argtypes=[];library.fegetround.restype=ctypes.c_int
        io.need(library.fegetround()==0,"RN_even_environment_before")
        state["authorization_copy"]=dump("AUTHORIZATION_COPY.json",auth)
        state["start_file"]=dump("START.json",dict(source_manifest=own_pin,
            model_execution=False,outer_H=dict(seconds=180,memory_bytes=512<<20,cpu_percent=100),
            work_seconds=150,final_seconds=170,original_NPZ_upper=3,mixed_form_upper=24,mixed_verify_upper=24,
            actual_models=0,new_sparse_constructor_or_checker=0))
        work_guard()
        result=module.execute(plan,data_book,dump,work_guard,state["worker"])
        state["passed"]=result["passed"] is True
        if not state["passed"]:
            state["failure"]=result["failure"] or dict(type="Incomplete",message="incomplete_saved_candidate_stage")
    except BaseException as error:fail(error)
    finally:
        if gate is not None and "source_before" in state:
            try:
                locations={} if expected_paths is None else gate.modules([SOURCE,*deps["import_roots"]],expected_paths)
                for path in locations.values():
                    if any(Path(path).is_relative_to(Path(r)) for r in [SOURCE,*deps["import_roots"]]):
                        io.need(path in state["source_before"],"all_final_local_imports_pinned")
                state["module_locations_after"]=locations
                state["source_after"]=sources()
                io.need(state["source_before"]==state["source_after"],"all_sources_unchanged")
            except BaseException as error:fail(error)
            try:
                if "runtime_before" in state:
                    state["runtime_after"]=gate.runtime(book,retained,extra)
                    io.need(state["runtime_before"]==state["runtime_after"],"same_retained_numpy_stdlib")
            except BaseException as error:fail(error)
        sys.path[:]=prior_paths;sys.set_int_max_str_digits(old_digits)
        state["startup_path_restored"]=sys.path==prior_paths
        state["integer_limit_restored"]=sys.get_int_max_str_digits()==old_digits
        try:
            if library is not None:io.need(library.fegetround()==0,"RN_even_environment_after")
            guard()
        except BaseException as error:fail(error)
    manifest_pin,final_inventory,tail=None,None,None
    try:
        if not made or io is None or book is None:raise RuntimeError("mixed96_setup_incomplete")
        current=io.inventory(OUTPUT,guard,32<<20,64)
        io.need(set(current["files"])==set(written),"all_attempted_outputs_accounted")
        if state["passed"]:
            io.need(current["file_count"]==54 and all(v["complete"] for v in written.values())
                 and state["startup_path_restored"] and state["integer_limit_restored"],
                 "complete_mixed96_pre_metadata_inventory")
        state.update(source_manifest=own_pin,bootstrap_read_bytes=BOOT_BYTES,
            owner_IO_before_RESULT=book.report(),data_IO_before_RESULT=data_book.report(),
            writer_before_RESULT=dict(reserved_bytes=reserved,files=written.copy()),
            output_before_RESULT=current,wall_before_RESULT_ns=int((time.monotonic()-start)*1e9),
            cpu_before_RESULT_ns=time.process_time_ns()-cpu,actual_H_success_required=True,
            old_and_new_parameter_writes=0,root_global_NDU_improvement_claimed=False)
        cutoff=len(book.events)
        result_pin=dump("RESULT.json",state)
        members={}
        for name,pin in sorted(written.items()):
            io.need(pin["complete"] is True,"complete_output_before_manifest")
            members[name]=book.read(OUTPUT/name,pin,4<<20)
        manifest_pin=dump("MANIFEST.json",dict(schema="hepta.e96.mixed96.saved-output-manifest.v1",
            files=members,passed_before_final_scan=state["passed"],actual_H0_and_both_EOF_required=True))
        book.read(OUTPUT/"MANIFEST.json",manifest_pin,4<<20)
        final_inventory=io.inventory(OUTPUT,guard,32<<20,64)
        io.need(set(final_inventory["files"])==set(members)|{"MANIFEST.json"},"exact_final_output_set")
        if state["passed"]:io.need(final_inventory["file_count"]==56,"all_fifty_six_saved_files")
        guard()
        tail=dict(read_bytes=book.bytes,read_calls=len(book.events),events_after_RESULT=book.events[cutoff:])
    except BaseException as error:fail(error)
    summary=dict(passed=state["passed"],failure=state["failure"],cleanup_failures=state["cleanup_failures"],
        output=str(OUTPUT),manifest=manifest_pin,final_inventory=final_inventory,final_IO=tail,
        form_returns=state["worker"].get("form_returns",0),verify_returns=state["worker"].get("verify_returns",0),
        all_slots_qualified=state["worker"].get("all_slots_qualified",False),
        actual_H0_complete_durable_confirmed_and_both_EOF_required=True)
    try:
        encoded=json.dumps(summary,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(encoded.encode())>65536:raise ValueError("bounded_final_summary")
        print(encoded,flush=True);guard()
    except BaseException as error:
        print(json.dumps(dict(passed=False,post_finalization_failure=str(error))),flush=True)
        return 1
    return 0 if state["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
