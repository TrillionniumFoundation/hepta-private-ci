"""Run original official evaluator helpers once inside an owned fixed container."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import time

from docker_observer import ExecObserver
from fixed_inputs import load_inputs
from host_commands import failure, require, save_json
from runtime_code import observe

def read_container_file(container, destination, expected, output):
    stream, metadata = container.get_archive(str(destination), chunk_size=16384)
    captured = bytearray()
    try:
        for block in stream:
            captured.extend(block)
            require(len(captured)<=1024**2, "small actual container file archive")
    finally:
        if hasattr(stream,"close"):
            stream.close()
    with output.open("xb") as handle:
        handle.write(captured)
    with tarfile.open(fileobj=io.BytesIO(captured),mode="r:") as archive:
        entries = archive.getmembers()
        require(len(entries)==1 and entries[0].isfile() and entries[0].name==destination.name,
                "actual single copied container file")
        actual = archive.extractfile(entries[0]).read()
    require(actual==expected, "original helper produced exact container bytes")
    return {"container_path":str(destination),"bytes":len(actual),
            "sha256":hashlib.sha256(actual).hexdigest(),"archive_metadata":metadata}

def main():
    require(len(sys.argv)==5, "input, original source, output, and actual container")
    inputs, official, output = [Path(value).resolve() for value in sys.argv[1:4]]
    container_id = sys.argv[4]
    output.mkdir(mode=0o700)
    result = {"status":"NOT_COMPLETE","task_assigned":1,"task_replacements":0,"task_attempts":0,
              "external_model_calls":0,"gold_solution_patch_reads":0,"scientific_admission":"BLOCKED",
              "run_instance_calls":0,"official_direct_calls":[],"training":0,"payment":0}
    observer = None
    client = None
    began = time.monotonic_ns()
    code = 1
    try:
        baseline, frozen, spec_data, eval_bytes = load_inputs(inputs,official)
        save_json(output/"FROZEN_TESTS.json", {key:spec_data[key] for key in ["instance_id","FAIL_TO_PASS","PASS_TO_PASS"]})
        sys.path.insert(0,str(official))
        import docker
        from swebench.harness.test_spec import TestSpec
        from swebench.harness.docker_utils import copy_to_container, exec_run_with_timeout
        from swebench.harness.grading import get_eval_report, get_logs_eval, test_failed, test_passed
        spec = TestSpec(**spec_data)
        require(spec.eval_script.encode()==eval_bytes, "original TestSpec property equals frozen original script")
        client = docker.DockerClient(base_url="unix:///var/run/docker.sock",version="1.45",timeout=10)
        container = client.containers.get(container_id)
        container.reload()
        require(container.attrs["Image"]==baseline["image"]["config"]["digest"], "actual fixed image")
        observer = ExecObserver(client,container_id,output/"exec",
                                baseline["resource_proposal"]["retained_exec_output_bytes"])
        def invoke(name, function, *args, **kwargs):
            index = len(result["official_direct_calls"])
            record = {"name":name,"invocation_started":False,"state":"INTENT",
                      "source_file":function.__code__.co_filename}
            save_json(output/f"call-{index:02d}.intent.json",record)
            result["official_direct_calls"].append(record)
            wall = time.monotonic_ns()
            cpu = time.process_time_ns()
            try:
                record["invocation_started"] = True
                returned = function(*args,**kwargs)
                record["state"] = "RETURNED"
                return returned
            except BaseException as error:
                record.update(state="FAILED",**failure(error))
                raise
            finally:
                record.update(function_wall_ns=time.monotonic_ns()-wall,
                              function_host_cpu_ns=time.process_time_ns()-cpu,
                              nested_with_worker_and_parent_costs=True)
                save_json(output/f"call-{index:02d}.receipt.json",record)
        head = container.exec_run(["git","rev-parse","HEAD"],workdir="/testbed")
        require(head.exit_code==0 and head.output.decode().strip()==
                baseline["original_first_panel_row"]["base_commit"], "actual image checkout base")
        initial = {}
        for label, args in [("before",["git","diff","--binary"]),
                            ("index-before",["git","diff","--cached","--binary"]),
                            ("status-before",["git","status","--porcelain=v1","-z","--untracked-files=all"])]:
            diff = container.exec_run(args,workdir="/testbed")
            initial[label] = {"exit_code":diff.exit_code,"bytes":len(diff.output),
                              "sha256":hashlib.sha256(diff.output).hexdigest()}
            with (output/("git-diff-"+label+".bin")).open("xb") as handle:
                handle.write(diff.output)
            require(diff.exit_code==0, "actual initial workspace/index observation")
        index = container.exec_run(["git","write-tree"],workdir="/testbed")
        base_tree = container.exec_run(["git","rev-parse","HEAD^{tree}"],workdir="/testbed")
        quiet = container.exec_run(["git","diff","--quiet","--exit-code"],workdir="/testbed")
        initial.update(index_tree=index.output.decode().strip(),base_tree=base_tree.output.decode().strip(),
                       write_tree_exit=index.exit_code,base_tree_exit=base_tree.exit_code,
                       working_tree_diff_exit=quiet.exit_code,tracked_setup_changes_allowed=False)
        save_json(output/"INITIAL_WORKSPACE.json",initial)
        require(index.exit_code==base_tree.exit_code==quiet.exit_code==0 and index.output==base_tree.output
                and initial["before"]["bytes"]==initial["index-before"]["bytes"]==0,
                "frozen baseline requires clean tracked working tree and index; no replacement task")
        log_directory = output/spec.instance_id
        log_directory.mkdir(mode=0o700)
        patch = log_directory/"patch.diff"
        with patch.open("xb") as handle:
            handle.write(b"")
        save_json(log_directory/"prediction.json", {"instance_id":spec.instance_id,
                  "model_name_or_path":"controlled-empty-fixture","model_patch":""})
        invoke("copy_to_container",copy_to_container,container,patch,Path("/tmp/patch.diff"))
        save_json(output/"PATCH_READBACK.json",
                  read_container_file(container,Path("/tmp/patch.diff"),b"",output/"patch-readback.tar"))
        noop = {"status":"EMPTY_PATCH_NOOP","git_apply_invocations":0,"fixture_patch_bytes":0,
                "git_apply_scope":"this zero-byte candidate only; original eval.sh test-patch applications are separate",
                "actual_empty_container_file_verified":True,"observations":{}}
        for label,args in [("head",["git","rev-parse","HEAD"]),("index",["git","write-tree"]),
                           ("working",["git","diff","--binary"]),
                           ("staged",["git","diff","--cached","--binary"])]:
            checked = container.exec_run(args,workdir="/testbed")
            with (output/("empty-noop-"+label+".bin")).open("xb") as handle:
                handle.write(checked.output)
            noop["observations"][label] = {"exit_code":checked.exit_code,"bytes":len(checked.output),
                                          "sha256":hashlib.sha256(checked.output).hexdigest()}
            expected = {"head":head.output,"index":index.output,"working":b"","staged":b""}[label]
            require(checked.exit_code==0 and checked.output==expected,
                    "the fixed zero-byte no-op must preserve actual HEAD, index and tracked workspace")
        save_json(output/"PATCH_APPLY.json",noop)
        script = log_directory/"eval.sh"
        with script.open("xb") as handle:
            handle.write(eval_bytes)
        invoke("copy_to_container",copy_to_container,container,script,Path("/eval.sh"))
        save_json(output/"SCRIPT_READBACK.json",
                  read_container_file(container,Path("/eval.sh"),eval_bytes,output/"eval-readback.tar"))
        result["task_attempts"] = 1
        text, timed_out, official_runtime = invoke("exec_run_with_timeout",exec_run_with_timeout,
            container,"/bin/bash /eval.sh",baseline["resource_proposal"]["official_test_timeout_seconds"])
        test_output = log_directory/"test_output.txt"
        with test_output.open("xb") as handle:
            handle.write(text.encode())
        result.update(timed_out=timed_out,official_runtime_seconds=official_runtime)
        prediction = {"instance_id":spec.instance_id,"model_name_or_path":"controlled-empty-fixture","model_patch":""}
        report = invoke("get_eval_report",get_eval_report,spec,prediction,test_output,True)
        statuses, found = invoke("get_logs_eval",get_logs_eval,test_output)
        save_json(log_directory/"report.json",report)
        save_json(log_directory/"PARSED_STATUSES.json",statuses)
        panels = {}
        for kind in ["FAIL_TO_PASS","PASS_TO_PASS"]:
            panels[kind] = [{"name":name,"actual_status":statuses.get(name,"MISSING")}
                            for name in spec_data[kind]]
        save_json(output/"COMPLETE_TEST_PANELS.json",panels)
        after = container.exec_run(["git","diff","--binary"],workdir="/testbed")
        with (output/"git-diff-after.bin").open("xb") as handle:
            handle.write(after.output)
        complete = all(name in statuses for name in spec.FAIL_TO_PASS+spec.PASS_TO_PASS)
        expected = (found and complete and not timed_out and after.exit_code==0
                    and all(test_failed(name,statuses) for name in spec.FAIL_TO_PASS)
                    and all(test_passed(name,statuses) for name in spec.PASS_TO_PASS)
                    and not report[spec.instance_id]["resolved"])
        result.update(status="EXPECTED_EMPTY_BASELINE_OBSERVED" if expected else "EXPECTED_BASELINE_NOT_ESTABLISHED",
                      all_46_named_tests_observed=complete,official_parser_found=found,official_report=report,
                      F2P_passed=sum(test_passed(name,statuses) for name in spec.FAIL_TO_PASS),
                      P2P_passed=sum(test_passed(name,statuses) for name in spec.PASS_TO_PASS))
        code = 0 if expected else 1
    except BaseException as error:
        result.update(status="FAILED_OR_INCOMPLETE",**failure(error))
    finally:
        if client is not None:
            try:
                client.close()
            except BaseException as error:
                result.update(status="CLIENT_CLOSE_INCOMPLETE",close_error=failure(error))
                code = 1
        try:
            result["loaded_code_observation"] = observe(output/"loaded-code")
        except BaseException as error:
            result.update(status="CODE_OBSERVATION_INCOMPLETE",code_error=failure(error))
            code = 1
        result.update(worker_wall_ns=time.monotonic_ns()-began,
                      observed_execs=list(observer.calls.values()) if observer is not None else [],
                      cleanup_owner="parent supervisor, followed by persistent parent CPU read")
        save_json(output/"RESULT.json",result)
        print(json.dumps({"status":result["status"],"task_assigned":1,"task_attempts":result["task_attempts"],
                          "external_model_calls":0,"scientific_admission":"BLOCKED"}))
    return code

if __name__ == "__main__":
    raise SystemExit(main())
