"""One fixed E96 worker; executed only by the owned parent after explicit Root admission."""
import argparse
import ctypes
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/science_owner_review_v2")
ROOT = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-result-282018167c22-v1")
BOOT_BYTES,BOOT_SHA = 2416,"85afbe7dd1f8938f7ef51e795a5b38c74e935aae1e31105b48851576923d84a0"


def main():
    began,clock = time.perf_counter_ns(),time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization-sha256",required=True)
    parser.add_argument("--deadline-hex",required=True)
    args = parser.parse_args()
    deadline = float.fromhex(args.deadline_hex)
    output_root = ROOT/"science"
    state = dict(schema="hepta.e96.science-child-result.v1",passed=False,science_called=False,
        failure=None,cleanup_failures=[],source_before=None,source_after=None,
        driver_returned=False,observed_work=None,observed_arithmetic=None)
    context,result,output,metadata,library = None,None,None,None,None
    original_paths = list(sys.path)
    made = False
    def guard():
        if not math.isfinite(deadline) or time.monotonic() >= deadline:
            raise TimeoutError("absolute_science_child_deadline")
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
        if Path(__file__).resolve(strict=True).parent != SOURCE or ROOT.resolve(strict=True) != ROOT:
            raise ValueError("fixed_child_source_and_root")
        if output_root.exists() or output_root.is_symlink():
            raise ValueError("exclusive_science_output")
        output_root.mkdir(exist_ok=False)
        made = True
        path = SOURCE/"e96_science_bootstrap.py"
        with path.open("rb") as stream:
            raw = stream.read(BOOT_BYTES+1)
        if len(raw) != BOOT_BYTES or hashlib.sha256(raw).hexdigest() != BOOT_SHA:
            raise ValueError("child_bootstrap_before_import")
        boot = types.ModuleType("e96_science_bootstrap")
        boot.__file__ = str(path)
        sys.modules[boot.__name__] = boot
        exec(compile(raw,str(path),"exec"),vars(boot))
        context = boot.setup(guard,256 << 20,1000,ROOT/"AUTHORIZATION_COPY.json",
                             args.authorization_sha256)
        io,book,gate = (context[k] for k in ("io","book","gate"))
        closure = context["closure"]
        metadata = gate.Metadata(2 << 20)
        state["qualification_prerequisite"] = gate.authorize(book,context["auth"],closure,context["own_pin"])
        state["source_before"] = gate.source(book,context["own_pin"],closure)
        binding = closure["legacy"]["SOURCE_BINDINGS.json"]
        bindings,_ = book.json(Path(binding["path"]),binding)
        expected_paths = gate.import_paths(closure,original_paths)
        sys.path[:] = expected_paths
        guard()
        io.need("numpy" not in sys.modules and "torch" not in sys.modules,"first_worker_model_import")
        module,evidence = __import__("e96_driver"),__import__("e96_io")
        np,torch = sys.modules["numpy"],sys.modules["torch"]
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        io.need(torch.get_num_threads() == torch.get_num_interop_threads() == 1
             and torch.is_grad_enabled() and not torch.is_inference_mode_enabled(),
             "single_thread_enabled_reverse_runtime")
        state["modules_before"] = gate.modules(closure,expected_paths,True)
        state["numerical_environment"] = dict(numpy=np.__version__,torch=torch.__version__,
            intraop_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads())
        library = ctypes.CDLL(None)
        library.fegetround.argtypes,library.fegetround.restype = [],ctypes.c_int
        io.need(library.fegetround() == 0,"child_round_to_nearest_before")
        output = evidence.Output(output_root)
        io.need(output.report()["caps"] == dict(total_bytes=184 << 20,file_bytes=64 << 20,
            line_bytes=16 << 20,stream_raw_bytes=32 << 20,array_payload_bytes=16 << 20),
            "unchanged_frozen_science_writer_caps")
        guard()
        state["science_called"] = True
        result = module.execute(bindings,output,guard)
        state.update(driver_returned=True,observed_work=result["actual_work"],
            observed_arithmetic=result["arithmetic"],driver_failure=result["failure"],
            driver_finalization_failure=result["finalization_failure"],
            last_driver_attempt=result["last_attempt"])
        io.need(result["passed"] is True and not output.errors,"complete_fixed_E96_driver")
        state["passed"] = True
    except BaseException as error:
        fail(error)
    finally:
        if output is not None:
            try:
                output.close()
                if result is not None:
                    output.json("RESULT.json",result)
                state["writer_after_result"] = output.report()
                context["io"].need(not output.errors,"closed_scientific_output")
            except BaseException as error:
                fail(error)
        if context is not None and state["source_before"] is not None:
            io,book,gate = (context[k] for k in ("io","book","gate"))
            try:
                if state["science_called"]:
                    state["modules_after"] = gate.modules(context["closure"],
                        gate.import_paths(context["closure"],original_paths),True)
                state["source_after"] = gate.source(book,context["own_pin"],context["closure"])
                io.need(state["source_before"] == state["source_after"],"worker_sources_unchanged")
                io.need(library is None or library.fegetround() == 0,"child_round_to_nearest_after")
                guard()
            except BaseException as error:
                fail(error)
        sys.path[:] = original_paths
        state["startup_path_restored"] = sys.path == original_paths
    final_inventory,manifest_pin,tail = None,None,None
    try:
        guard()
        if not made or context is None:
            raise RuntimeError("worker_setup_incomplete")
        io,book,gate = (context[k] for k in ("io","book","gate"))
        current = io.inventory(output_root,guard,186 << 20,32)
        if state["passed"]:
            io.need(set(current["files"]) == gate.scientific_files(),"exact_scientific_file_set")
            saved,pin = book.json(output_root/"RESULT.json",limit=4 << 20)
            io.need(gate.encoded(saved) == gate.encoded(result),"same_saved_driver_result")
            state["scientific_result_identity"] = pin
            io.need(state["startup_path_restored"],"worker_path_restored")
        members = {name:book.read(output_root/name,limit=64 << 20) for name in sorted(current["files"])}
        guard()
        cutoff = len(book.events)
        state.update(source_manifest=context["own_pin"],authorization=context["authorization"],
            metadata_reads_before_child_result=book.report(),bootstrap_read_bytes=BOOT_BYTES+book.bootstrap_bytes,
            wall_before_child_result_ns=time.perf_counter_ns()-began,
            cpu_before_child_result_ns=time.process_time_ns()-clock,
            requires_actual_child_exit0_and_EOF=True,
            exact_new_forward_MAC=992919552,new_reverse_API_cap=4608,new_LP_calls=0,
            new_candidates=0,endpoint_gates_evaluated=False,positive_global_NDU_gain_proved=False)
        child_pin = metadata.write(output_root/"CHILD_RESULT.json",state)
        members["CHILD_RESULT.json"] = book.read(output_root/"CHILD_RESULT.json",child_pin,2 << 20)
        manifest_pin = metadata.write(output_root/"CHILD_MANIFEST.json",dict(
            schema="hepta.e96.science-child-manifest.v1",files=members,child_passed_before_final_scan=state["passed"]))
        book.read(output_root/"CHILD_MANIFEST.json",manifest_pin)
        final_inventory = io.inventory(output_root,guard,186 << 20,32)
        io.need(set(final_inventory["files"]) == set(members)|{"CHILD_MANIFEST.json"},
                "complete_final_child_inventory")
        guard()
        tail = dict(returned_bytes=book.bytes,calls=len(book.events),
            events_after_child_result=book.events[cutoff:],metadata_writes=metadata.report())
    except BaseException as error:
        fail(error)
        if made and context is None:
            path = output_root/"CHILD_SETUP_FAILURE.json"
            raw = (json.dumps(state,sort_keys=True,allow_nan=False)+"\n").encode()
            if len(raw) <= 2 << 20:
                with path.open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    __import__("os").fsync(stream.fileno())
    summary = dict(schema="hepta.e96.science-child-terminal.v1",passed=state["passed"],
        science_called=state["science_called"],failure=state["failure"],
        cleanup_failures=state["cleanup_failures"],manifest=manifest_pin,
        final_inventory=final_inventory,final_metadata_reads=tail,
        elapsed_before_stdout_ns=time.perf_counter_ns()-began)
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
