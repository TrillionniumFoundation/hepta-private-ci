"""One H-owned process for the frozen 60 synthetic cases; never launches science or a child."""
import argparse
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
import types

BOOT_BYTES = 5778
BOOT_SHA = "656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3"
SOURCE = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/qualification_owner_review_v2")
OUTPUT = Path("/home/qian-qi/.cache/ndu-e96-qualification-result-282018167c22-v1")
AUTH = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/qualification_owner_authorization_v2/AUTHORIZATION.json")


def load_bytes(name,path,raw):
    if name in sys.modules:
        raise ValueError("first_owner_helper_import:"+name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),vars(module))
    return module


def no_children():
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise RuntimeError("fixed_SIGCHLD_disposition")
    try:
        info = os.waitid(os.P_ALL,0,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    except ChildProcessError as error:
        if error.errno == errno.ECHILD:
            return "ECHILD"
        raise
    raise RuntimeError("unexpected_child_observation:"+str(info))


def main():
    started,wall,cpu = time.monotonic(),time.perf_counter_ns(),time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization-sha256",required=True)
    args = parser.parse_args()
    made,io,book,output,result = False,None,None,None,None
    gate,saved,manifest,specs,own_pin,retained,extra,library = (None,)*8
    expected_paths = None
    prior_paths,prior_close = list(sys.path),os.close
    state = dict(passed=False,qualification_called=False,failure=None,cleanup_failures=[],
                 source_before=None,source_after=None,runtime_before=None,runtime_after=None)
    def guard():
        if time.monotonic()-started >= 170:
            raise TimeoutError("qualification_owner_final_deadline")
    def work_guard():
        guard()
        if time.monotonic()-started >= 150:
            raise TimeoutError("qualification_owner_work_deadline")
    def failure(error):
        value = dict(type=type(error).__name__,message=str(error),traceback="".join(traceback.format_exception(type(error),error,error.__traceback__)))
        state["passed"] = False
        if state["failure"] is None:
            state["failure"] = value
        else:
            state["cleanup_failures"].append(value)
    try:
        if not (__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
                and sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little"):
            raise ValueError("isolated_qualification_owner_start")
        if Path(__file__).resolve(strict=True).parent != SOURCE or SOURCE.resolve(strict=True) != SOURCE:
            raise ValueError("fixed_owner_source_location")
        if OUTPUT.exists() or OUTPUT.is_symlink() or OUTPUT.parent.resolve(strict=True) != OUTPUT.parent:
            raise ValueError("exclusive_new_qualification_root")
        OUTPUT.mkdir(exist_ok=False)
        made = True
        disk = os.statvfs(OUTPUT)
        if disk.f_bavail*disk.f_frsize < 64 << 20:
            raise RuntimeError("qualification_owner_initial_disk_reserve")
        bootpath = SOURCE/"e96_qual_owner_io.py"
        with bootpath.open("rb") as stream:
            raw = stream.read(BOOT_BYTES+1)
        if len(raw) != BOOT_BYTES or hashlib.sha256(raw).hexdigest() != BOOT_SHA:
            raise ValueError("pinned_owner_IO_before_import")
        io = load_bytes("e96_qual_owner_io",bootpath,raw)
        book = io.Book(guard)
        state["bootstrap_returned_bytes"] = len(raw)
        state["children_before"] = no_children()
        auth,auth_pin = book.json(AUTH,limit=32768)
        io.need(auth_pin["sha256"] == args.authorization_sha256,"exact_root_authorization")
        own_pin = auth["owner_manifest"]
        manifest,_ = book.json(SOURCE/"SOURCE_MANIFEST.json",own_pin)
        for name in ("e96_qual_owner_gate","e96_qual_owner_saved"):
            path = SOURCE/(name+".py")
            raw,_ = book.read(path,manifest["files"][path.name],body=True)
            load_bytes(name,path,raw)
        gate,saved = sys.modules["e96_qual_owner_gate"],sys.modules["e96_qual_owner_saved"]
        specs,_ = book.json(SOURCE/"SOURCE_BUNDLES.json",manifest["files"]["SOURCE_BUNDLES.json"])
        gate.authorize(auth,specs,own_pin)
        state["source_before"] = dict(owner=gate.own_source(book,SOURCE,own_pin),
            bundles={k:gate.bundle(book,v) for k,v in specs.items()})
        retained,_ = book.json(SOURCE/"RETAINED_RUNTIME.json",manifest["files"]["RETAINED_RUNTIME.json"])
        extra,_ = book.json(SOURCE/"RETAINED_RUNTIME_EXTRA.json",manifest["files"]["RETAINED_RUNTIME_EXTRA.json"])
        io.need(prior_paths == extra["startup_sys_path"],"retained_isolated_startup_path")
        state["runtime_before"] = gate.runtime(book,retained,extra)
        state["authorization_copy_identity"] = io.save(OUTPUT/"AUTHORIZATION_COPY.json",auth)
        state["start_identity"] = io.save(OUTPUT/"START.json",dict(schema="hepta.e96.qualification-owner-start.v1",
            source_manifest=own_pin,authorization=auth_pin,outer_H_required=dict(seconds=180,
            memory_bytes=512 << 20,cpu_percent=100),work_seconds=150,final_seconds=170,
            original_science_inputs=0,child_processes_launched=0))
        roots = [specs[k]["root"] for k in ("qualification","driver","core")]
        expected_paths = roots+prior_paths+[str(gate.SITE)]
        io.need("numpy" not in sys.modules and "torch" not in sys.modules,"first_numerical_import")
        sys.path[:] = expected_paths
        work_guard()
        module = __import__("qualify_e96")
        evidence = __import__("e96_io")
        state["original_writer_caps"] = {k:getattr(evidence,k) for k in
            ("TOTAL_BYTES","FILE_BYTES","LINE_BYTES","STREAM_RAW_BYTES","ARRAY_BYTES")}
        for key in state["original_writer_caps"]:
            setattr(evidence,key,4 << 20)
        output = evidence.Output(OUTPUT)
        state["admitted_writer_caps"] = output.report()["caps"]
        state["module_locations_before"] = gate.modules([SOURCE,*roots],expected_paths)
        library = ctypes.CDLL(None)
        library.fegetround.argtypes,library.fegetround.restype = [],ctypes.c_int
        io.need(library.fegetround() == 0,"qualification_round_to_nearest_before")
        work_guard()
        state["qualification_called"] = True
        result = module.execute(output,work_guard)
        state["worker_failure"] = result["failure"]
        io.need(result["passed"] is True and not output.errors,"all_fixed_qualification_cases_passed")
        state["passed"] = True
    except BaseException as error:
        failure(error)
    finally:
        if os.close is not prior_close:
            os.close = prior_close
            failure(RuntimeError("qualification_did_not_restore_os_close"))
        state["os_close_restored"] = os.close is prior_close
        if output is not None:
            try:
                output.close()
                if result is not None:
                    output.json("RESULT.json",result)
                state["writer_after_result"] = output.report()
                io.need(not output.errors,"closed_qualification_evidence")
            except BaseException as error:
                failure(error)
        if book is not None and result is not None and result.get("passed") is True:
            try:
                saved_result,pin = book.json(OUTPUT/"RESULT.json",limit=4 << 20)
                saved_plan,plan_pin = book.json(OUTPUT/"QUALIFICATION_PLAN.json",limit=32768)
                plan,_ = book.json(Path(specs["qualification"]["root"])/"E96_QUALIFICATION_PLAN.json",
                    specs["qualification"]["files"]["E96_QUALIFICATION_PLAN.json"])
                io.need(saved.encoded(saved_result) == saved.encoded(result)
                     and saved.encoded(saved_plan) == saved.encoded(plan),"complete_result_and_plan_readback")
                state["saved_plan_identity"] = plan_pin
                state["saved_check_observation"] = {}
                state["saved_verification"] = saved.check(book,OUTPUT,saved_result,plan,
                    state["saved_check_observation"])
                state["qualification_result_identity"] = pin
            except BaseException as error:
                failure(error)
        if gate is not None and state["source_before"] is not None:
            try:
                state["module_locations_after"] = gate.modules(
                    [SOURCE,*[v["root"] for v in specs.values()]],expected_paths)
                state["source_after"] = dict(owner=gate.own_source(book,SOURCE,own_pin),
                    bundles={k:gate.bundle(book,v) for k,v in specs.items()})
                io.need(state["source_before"] == state["source_after"],"all_qualification_sources_unchanged")
            except BaseException as error:
                failure(error)
            try:
                state["runtime_after"] = gate.runtime(book,retained,extra)
                io.need(state["runtime_before"] == state["runtime_after"],"retained_numpy_stdlib_unchanged")
            except BaseException as error:
                failure(error)
        sys.path[:] = prior_paths
        state["startup_path_restored"] = sys.path == prior_paths
        try:
            state["children_after"] = no_children()
            if io is not None:
                io.need(library is None or library.fegetround() == 0,"qualification_round_to_nearest_after")
            guard()
        except BaseException as error:
            failure(error)
    final_inventory,manifest_pin,tail = None,None,None
    try:
        guard()
        if not made or io is None:
            raise RuntimeError("owner_setup_incomplete")
        checked = io.inventory(OUTPUT,guard)
        expected = {"START.json","AUTHORIZATION_COPY.json","RESULT.json",
                    "QUALIFICATION_PLAN.json","QUALIFICATION_CASES.jsonl.gz"}
        expected |= {f"fixtures/I{i:02}.bin" for i in range(1,18)}
        if state["passed"]:
            io.need(set(checked["files"]) == expected,"exact_successful_qualification_inventory")
            io.need(state.get("saved_verification",{}).get("passed") is True
                 and state["os_close_restored"] is True and state["startup_path_restored"] is True
                 and state.get("children_after") == "ECHILD","all_owner_success_conditions")
        expected_pins = {}
        if state["passed"]:
            expected_pins = {"START.json":state["start_identity"],
                "AUTHORIZATION_COPY.json":state["authorization_copy_identity"],
                "RESULT.json":state["qualification_result_identity"],
                "QUALIFICATION_PLAN.json":state["saved_plan_identity"],
                "QUALIFICATION_CASES.jsonl.gz":state["saved_verification"]["saved_case_stream"]}
            expected_pins.update({str(Path(p).relative_to(OUTPUT)):v for p,v
                in state["saved_verification"]["fixture_identities"].items()})
            io.need(set(expected_pins) == expected,"all_successful_saved_identities")
        members = {name:book.read(OUTPUT/name,expected_pins.get(name),8 << 20)
                   for name in sorted(checked["files"])}
        cutoff = len(book.events)
        state.update(schema="hepta.e96.qualification-owner-result.v1",
            qualification_result_requires_actual_H0=True,external_stdout_stderr_EOF_verified=False,
            metadata_reads_before_owner_result=book.report(),output_before_owner_result=checked,
            wall_before_owner_result_ns=time.perf_counter_ns()-wall,
            cpu_before_owner_result_ns=time.process_time_ns()-cpu,
            final_deadline_seconds=170,new_output_cap_bytes=16 << 20,
            new_output_file_cap=64,model_calls=0,new_LP_calls=0,child_processes_launched=0,
            process_profile="single H-owned process; actual H terminal and EOF remain external",
            additional_science_authorized=False)
        guard()
        owner_pin = io.save(OUTPUT/"OWNER_RESULT.json",state)
        members["OWNER_RESULT.json"] = book.read(OUTPUT/"OWNER_RESULT.json",owner_pin,8 << 20)
        manifest_pin = io.save(OUTPUT/"MANIFEST.json",dict(schema="hepta.e96.qualification-output-manifest.v1",
            files=members,owner_passed_before_final_scan=state["passed"]))
        book.read(OUTPUT/"MANIFEST.json",manifest_pin)
        final_inventory = io.inventory(OUTPUT,guard)
        io.need(set(final_inventory["files"]) == set(members)|{"MANIFEST.json"},
                "all_final_qualification_files")
        guard()
        tail = dict(returned_bytes=book.bytes,calls=len(book.events),
            events_after_owner_result=book.events[cutoff:],
            scope="Final owner/manifest full reads; earlier events are in OWNER_RESULT.json.")
    except BaseException as error:
        failure(error)
    summary = dict(schema="hepta.e96.qualification-owner-terminal.v1",passed=state["passed"],
        failure=state["failure"],cleanup_failures=state["cleanup_failures"],
        qualification_called=state["qualification_called"],output=str(OUTPUT),
        manifest=manifest_pin,final_inventory=final_inventory,final_metadata_reads=tail,
        elapsed_before_stdout_ns=time.perf_counter_ns()-wall,
        requires_actual_H0_complete_durable_confirmed_and_both_EOF=True)
    print(json.dumps(summary,sort_keys=True,allow_nan=False),flush=True)
    try:
        guard()
    except BaseException as error:
        print(json.dumps(dict(passed=False,post_stdout_failure=dict(
            type=type(error).__name__,message=str(error))),sort_keys=True),flush=True)
        return 1
    return 0 if state["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
