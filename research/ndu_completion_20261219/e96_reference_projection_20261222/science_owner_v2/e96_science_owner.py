"""One explicitly admitted E96 child; Root alone launches and reads the actual outer H terminal."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/science_owner_review_v2")
ROOT = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-result-282018167c22-v1")
AUTH = SOURCE.parent/"science_owner_authorization_v1/AUTHORIZATION.json"
BOOT_BYTES,BOOT_SHA = 2416,"85afbe7dd1f8938f7ef51e795a5b38c74e935aae1e31105b48851576923d84a0"


def main():
    started,wall,cpu = time.monotonic(),time.perf_counter_ns(),time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization-sha256",required=True)
    args = parser.parse_args()
    context,metadata,process,saved,child,result = None,None,None,None,None,None
    made,expected = False,None
    original_paths = list(sys.path)
    state = dict(schema="hepta.e96.science-owner-result.v1",passed=False,child_launched=False,
        failure=None,cleanup_failures=[],source_before=None,source_after=None,
        runtime_before=None,runtime_after=None)
    def guard():
        if time.monotonic()-started >= 1190:
            raise TimeoutError("science_owner_final_deadline")
    def fail(error):
        value = dict(type=type(error).__name__,message=str(error),traceback="".join(
            traceback.format_exception(type(error),error,error.__traceback__)))
        state["passed"] = False
        if state["failure"] is None:
            state["failure"] = value
        else:
            state["cleanup_failures"].append(value)
    try:
        guard()
        if Path(__file__).resolve(strict=True).parent != SOURCE or SOURCE.resolve(strict=True) != SOURCE:
            raise ValueError("fixed_science_owner_source")
        if ROOT.exists() or ROOT.is_symlink() or ROOT.parent.resolve(strict=True) != ROOT.parent:
            raise ValueError("exclusive_science_owner_root")
        ROOT.mkdir(exist_ok=False)
        made = True
        disk = os.statvfs(ROOT)
        if disk.f_bavail*disk.f_frsize < 256 << 20:
            raise RuntimeError("science_owner_initial_disk_reserve")
        path = SOURCE/"e96_science_bootstrap.py"
        with path.open("rb") as stream:
            raw = stream.read(BOOT_BYTES+1)
        if len(raw) != BOOT_BYTES or hashlib.sha256(raw).hexdigest() != BOOT_SHA:
            raise ValueError("owner_bootstrap_before_import")
        boot = types.ModuleType("e96_science_bootstrap")
        boot.__file__ = str(path)
        sys.modules[boot.__name__] = boot
        exec(compile(raw,str(path),"exec"),vars(boot))
        context = boot.setup(guard,2 << 30,5000,AUTH,args.authorization_sha256)
        io,book,gate = (context[k] for k in ("io","book","gate"))
        manifest,closure = context["manifest"],context["closure"]
        metadata = gate.Metadata(3 << 20)
        state["qualification_prerequisite"] = gate.authorize(book,context["auth"],closure,context["own_pin"])
        state["authorization_copy_identity"] = metadata.write(ROOT/"AUTHORIZATION_COPY.json",context["auth"])
        state["start_identity"] = metadata.write(ROOT/"START.json",dict(
            schema="hepta.e96.science-owner-start.v1",source_manifest=context["own_pin"],
            authorization=context["authorization"],idempotency_key=gate.KEY,
            outer_H=dict(wall_seconds=1200,memory_bytes=2 << 30,cpu_percent=100),
            owner_final_seconds=1190,absolute_child_deadline_hex=(started+1160).hex(),
            driver_relative_science_seconds=1100,driver_relative_finalization_seconds=1160,
            final_new_root_bytes=192 << 20,source_and_runtime_remain_read_only=True))
        state["source_before"] = gate.source(book,context["own_pin"],closure)
        state["runtime_before"] = gate.runtime(book,context["retained"],context["extra"],
                                               context["auth"]["runtime_restore"])
        owner_row = closure["legacy"]["ownership.py"]
        raw,_ = book.read(Path(owner_row["path"]),owner_row,body=True)
        gate.load("ownership",Path(owner_row["path"]),raw)
        for name in ("e96_science_process","e96_science_saved"):
            path = SOURCE/(name+".py")
            raw,_ = book.read(path,manifest["files"][path.name],body=True)
            gate.load(name,path,raw)
        process,saved = sys.modules["e96_science_process"],sys.modules["e96_science_saved"]
        state["modules_before"] = gate.modules(closure,original_paths,False)
        command = [context["retained"]["executable"],"-I","-S","-B",
            str(SOURCE/"e96_science_child.py"),"--authorization-sha256",
            state["authorization_copy_identity"]["sha256"],"--deadline-hex",(started+1160).hex()]
        state["actual_child_argv"] = command
        guard()
        state["child_process"] = process.run(command,ROOT,guard,started+1160)
        state["child_launched"] = state["child_process"]["launched"]
        io.need(state["child_process"]["passed"] is True,"actual_owned_science_child")
        child_terminal,terminal_pin = book.json(ROOT/"CHILD_STDOUT.bin",limit=1 << 20)
        io.need(child_terminal["schema"] == "hepta.e96.science-child-terminal.v1"
             and child_terminal["passed"] is True and child_terminal["failure"] is None,
             "complete_actual_child_stdout")
        child_manifest,child_manifest_pin = book.json(ROOT/"science/CHILD_MANIFEST.json",child_terminal["manifest"])
        io.need(child_manifest["schema"] == "hepta.e96.science-child-manifest.v1"
             and child_manifest["child_passed_before_final_scan"] is True,"actual_child_manifest")
        files = child_manifest["files"]
        child,child_pin = book.json(ROOT/"science/CHILD_RESULT.json",files["CHILD_RESULT.json"],2 << 20)
        result,result_pin = book.json(ROOT/"science/RESULT.json",files["RESULT.json"],4 << 20)
        io.need(child["source_manifest"] == context["own_pin"]
             and child["authorization"] == state["authorization_copy_identity"]
             and child["source_before"] == child["source_after"] == state["source_before"],
             "same_admitted_child_and_source")
        plan,_ = book.json(Path(closure["bundles"]["driver"]["root"])/"INPUT_PLAN.json",
                          closure["bundles"]["driver"]["files"]["INPUT_PLAN.json"])
        state["saved_observation"] = {}
        state["saved_verification"] = saved.check(book,ROOT/"science",result,child,plan,files,
                                                  state["saved_observation"])
        state["scientific_result_identity"] = result_pin
        state["child_result_identity"] = child_pin
        state["child_manifest_identity"] = child_manifest_pin
        state["child_terminal"] = child_terminal
        expected = {"science/"+name:pin for name,pin in files.items()}
        expected["science/CHILD_MANIFEST.json"] = child_manifest_pin
        expected["START.json"] = state["start_identity"]
        expected["AUTHORIZATION_COPY.json"] = state["authorization_copy_identity"]
        expected["CHILD_STDOUT.bin"] = terminal_pin
        for name,filename in (("stderr","CHILD_STDERR.bin"),):
            pin = book.read(ROOT/filename,limit=(1 << 20)+1)
            io.need(pin["bytes"] == state["child_process"]["streams"][name]["returned_bytes"],
                    "same_actual_child_stream_length")
            expected[filename] = pin
        raw,event_pin = book.read(ROOT/"OWNER_EVENTS.jsonl",limit=256 << 10,body=True)
        io.need(raw == b"".join(gate.encoded(v) for v in state["child_process"]["events"])
             and event_pin["bytes"] == state["child_process"]["event_bytes"],"complete_owned_process_events")
        expected["OWNER_EVENTS.jsonl"] = event_pin
        io.need(len(expected) == 25,"exact_25_files_before_final_owner_metadata")
        state["passed"] = True
    except BaseException as error:
        fail(error)
    finally:
        if context is not None and state["child_launched"] and not state["passed"]:
            try:
                path = ROOT/"science/CHILD_RESULT.json"
                if path.exists():
                    failed,pin = context["book"].json(path,limit=2 << 20)
                    state["failed_child_saved"] = dict(identity=pin,**{k:failed.get(k) for k in
                        ("failure","science_called","driver_returned","observed_work",
                         "observed_arithmetic","driver_failure","driver_finalization_failure")})
            except BaseException as error:
                fail(error)
        if context is not None and state["source_before"] is not None:
            io,book,gate = (context[k] for k in ("io","book","gate"))
            try:
                state["modules_after"] = gate.modules(context["closure"],original_paths,False)
                state["source_after"] = gate.source(book,context["own_pin"],context["closure"])
                io.need(state["source_before"] == state["source_after"],"all_science_sources_unchanged")
            except BaseException as error:
                fail(error)
            if state["runtime_before"] is not None:
                try:
                    state["runtime_after"] = gate.runtime(book,context["retained"],context["extra"],
                                                         context["auth"]["runtime_restore"])
                    io.need(state["runtime_before"] == state["runtime_after"],"current_runtime_same_final_bytes_and_links")
                except BaseException as error:
                    fail(error)
        try:
            guard()
        except BaseException as error:
            fail(error)
    final_inventory,manifest_pin,tail = None,None,None
    try:
        guard()
        if not made or context is None:
            raise RuntimeError("science_owner_setup_incomplete")
        io,book,gate = (context[k] for k in ("io","book","gate"))
        current = io.inventory(ROOT,guard,192 << 20,64)
        if state["passed"]:
            io.need(set(current["files"]) == set(expected)
                 and state["saved_verification"]["passed"] is True
                 and state["child_process"]["passed"] is True,"exact_complete_science_owner_set")
        members = {name:book.read(ROOT/name,None if expected is None else expected.get(name),64 << 20)
                   for name in sorted(current["files"])}
        guard()
        cutoff = len(book.events)
        state.update(source_manifest=context["own_pin"],authorization=context["authorization"],
            metadata_reads_before_owner_result=book.report(),bootstrap_read_bytes=BOOT_BYTES+book.bootstrap_bytes,
            output_before_owner_result=current,wall_before_owner_result_ns=time.perf_counter_ns()-wall,
            parent_cpu_before_owner_result_ns=time.process_time_ns()-cpu,
            final_deadline_seconds=1190,new_output_cap_bytes=192 << 20,
            new_output_file_cap=64,expected_success_file_count=27,
            only_scientific_entry="e96_driver.execute",new_LP_calls=0,new_candidates=0,
            total_worker_cost_records=["science/RESULT.json","science/CHILD_RESULT.json","science/<seed>/E96_REFERENCE_TRACE.jsonl.gz"],
            interrupted_unreported_work_is_unknown_not_zero=True,
            requires_actual_H0_complete_durable_confirmed_and_both_EOF=True,
            actual_outer_H_checked_here=False,
            scientific_scope="Same STEP600 512 training rows; new reference columns and saved dual projection only.")
        guard()
        owner_pin = metadata.write(ROOT/"OWNER_RESULT.json",state)
        members["OWNER_RESULT.json"] = book.read(ROOT/"OWNER_RESULT.json",owner_pin,2 << 20)
        manifest_pin = metadata.write(ROOT/"MANIFEST.json",dict(
            schema="hepta.e96.science-output-manifest.v1",files=members,
            owner_passed_before_final_scan=state["passed"]))
        book.read(ROOT/"MANIFEST.json",manifest_pin)
        final_inventory = io.inventory(ROOT,guard,192 << 20,64)
        io.need(set(final_inventory["files"]) == set(members)|{"MANIFEST.json"},
                "all_final_science_owner_files")
        if state["passed"]:
            io.need(final_inventory["file_count"] == 27,"successful_complete_output_count")
        guard()
        tail = dict(returned_bytes=book.bytes,calls=len(book.events),
            events_after_owner_result=book.events[cutoff:],metadata_writes=metadata.report())
    except BaseException as error:
        fail(error)
        if made and context is None:
            raw = (json.dumps(state,sort_keys=True,allow_nan=False)+"\n").encode()
            if len(raw) <= 2 << 20:
                with (ROOT/"OWNER_SETUP_FAILURE.json").open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
    summary = dict(schema="hepta.e96.science-owner-terminal.v1",passed=state["passed"],
        failure=state["failure"],cleanup_failures=state["cleanup_failures"],
        child_launched=state["child_launched"],output=str(ROOT),manifest=manifest_pin,
        final_inventory=final_inventory,final_metadata_reads=tail,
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
