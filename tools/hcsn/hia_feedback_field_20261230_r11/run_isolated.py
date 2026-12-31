"""Inspect by default. Exactly one gated worker per frozen stage, no retry."""
import argparse
import json
import math
import os
import platform
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback

from resource_utils import (MIB, FILE_BYTES, archive_all, become_subreaper,
    environment, identity, limit_worker, memory, pin, poll_owned,
    reap_adopted_group, require, save, sha, terminate_owned, usage, wait_owned)

PREFIX = "hcsn-hia-feedback-r11-20261230-v1"
RELATIVE = "tools/hcsn/hia_feedback_field_20261230_r11/"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
FIELD_BYTES = 6858811
STAGES = {
    "construct": dict(science_seconds=60, outer_seconds=90, parent_bytes=128*MIB,
                      worker_bytes=384*MIB, guard_bytes=0, worker_cpu=[62,65]),
    "native": dict(science_seconds=180, outer_seconds=240, parent_bytes=256*MIB,
                   worker_bytes=512*MIB, guard_bytes=256*MIB, worker_cpu=[182,185])}
BUILD_FILES = ("SERVICE_BUILD.json", "financial_feedback_g64.hepta",
    "FIELD_Q58.bin", "financial_feedback_g64.so", "CONSTRUCTION.json",
    "INDEPENDENT_CHECK.json", "HIA_BUILD_RECEIPT.json",
    "HIA_ENCODING_RECEIPT.json", "HIA_EVALUATION_RECEIPT.json",
    "HIA_CORE_RECEIPT.json", "HIA_BINDING.json", "WORKLOAD.json",
    "PREPARATION_RESULTS.json", "PREPARATION_FINAL_RECEIPT.json")
REQUIRED_SOURCE = ("compile_field.py", "independent_check.py", "reference.py",
    "service.py", "guard.py", "qualify_native.py", "prepare.py",
    "resource_utils.py", "run_isolated.py")


def verify(args):
    root, manifest_path = Path(args.root).resolve(), Path(args.manifest).resolve()
    require(manifest_path.is_file() and not manifest_path.is_symlink()
            and manifest_path.is_relative_to(root), "Manifest in frozen source root")
    require(sha(manifest_path) == args.manifest_sha256, "Pinned source manifest")
    manifest = json.loads(manifest_path.read_text())
    require(manifest["schema"] == "hepta.hcsn.feedback.native-execution-manifest.v1"
            and manifest["request_prefix"] == PREFIX and manifest["stages"] == STAGES
            and manifest["field"] == dict(sha256=FIELD_SHA,bytes=FIELD_BYTES),
            "Frozen manifest and stage contracts")
    require(len(manifest["source_commit"]) == 40 and all(c in "0123456789abcdef"
            for c in manifest["source_commit"]), "Exact source Git commit")
    checked = {}
    for item in manifest["files"]:
        relative = Path(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and item["path"] not in checked, "Unique safe source path")
        path = root/relative
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root)
                and path.stat().st_size == item["bytes"] and sha(path) == item["sha256"],
                "Actual frozen source: "+item["path"])
        checked[item["path"]] = item["sha256"]
    require(all(RELATIVE+name in checked for name in REQUIRED_SOURCE), "Complete executable closure")
    field = Path(args.field)
    require(field.is_file() and field.stat().st_size == FIELD_BYTES
            and sha(field) == FIELD_SHA, "Exact cached FIELD")
    build_checked = {}
    if args.stage == "native":
        require(args.build and args.build_manifest_sha256, "Exact completed HIA build")
        build = Path(args.build).resolve()
        require(sha(build/"SERVICE_BUILD.json") == args.build_manifest_sha256,
                "Pinned materialized build manifest")
        for name in BUILD_FILES:
            path = build/name
            require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8*MIB,
                    "Bounded actual build member")
            build_checked[name] = sha(path)
    return manifest, checked, build_checked


def inspect(args):
    environment()
    manifest, checked, build = verify(args)
    limits = STAGES[args.stage]
    if args.stage == "native":
        require(platform.machine() == "x86_64" and sys.byteorder == "little",
                "Actual native target must match frozen Linux x86-64")
    current = memory()
    require(current["VmSize_bytes"] <= limits["parent_bytes"], "Fixed parent address budget")
    hard = resource.getrlimit(resource.RLIMIT_AS)[1]
    require(hard == resource.RLIM_INFINITY or hard >= limits["worker_bytes"],
            "Inherited hard address limit")
    return dict(request_id=PREFIX+"-"+args.stage, source_commit=manifest["source_commit"],
                sources=checked, build_sources=build, source_count=len(checked),
                limits=limits, total_address_bytes=sum(limits[k] for k in
                    ("parent_bytes","worker_bytes","guard_bytes")),
                actual_memory=current, scientific_calls=0, resources_mutated=False,
                python=sys.version, available_cpus=sorted(os.sched_getaffinity(0)))


def worker(args):
    limits, work = STAGES[args.stage], Path(args.work)
    request_id = PREFIX+"-"+args.stage
    owner = json.loads((work/"OWNED_REQUEST.json").read_text())
    state = limit_worker(limits["worker_bytes"], tuple(limits["worker_cpu"]),
                         args.cpu, args.parent_pid, owner["parent"])
    require(owner["request_id"] == request_id and owner["parent"] == identity(args.parent_pid),
            "Owned parent identity")
    manifest, before, build_before = verify(args)
    state.update(request_id=request_id, manifest_sha256=args.manifest_sha256,
                 scientific_module_imported=False)
    require(state["identity"]["pgid"] == state["identity"]["pid"], "Worker owns its process group")
    save(work/"WORKER_READY.json", state)
    gate = os.read(args.gate_fd, 1)
    os.close(args.gate_fd)
    require(gate == b"G" and os.getppid() == args.parent_pid, "Unique scientific owner gate")
    handshake = json.loads((work/"RESOURCE_HANDSHAKE.json").read_text())
    require(handshake["worker"]["identity"] == state["identity"]
            and handshake["request_id"] == request_id
            and handshake["manifest_sha256"] == args.manifest_sha256
            and handshake["parent"]["rlimit_as"] == [limits["parent_bytes"]]*2,
            "Actual stage resource handshake")
    began = time.monotonic()
    deadline = min(began+limits["science_seconds"], handshake["scientific_deadline_monotonic"])
    terminal = dict(request_id=request_id,identity=state["identity"],accepted=False,failures=[])
    def alarm(_signal, _frame):
        raise TimeoutError("Fixed stage scientific wall budget")
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.001,deadline-time.monotonic()))
    save(work/"SCIENCE_STARTED.json", dict(request_id=request_id,identity=state["identity"],
         monotonic_start=began,deadline_monotonic=deadline,source_commit=manifest["source_commit"]))
    try:
        verify(args)
        sys.path.insert(0, str(Path(args.root).resolve()/RELATIVE))
        if args.stage == "construct":
            from prepare import run
            result = run(args.field,work/"science",request_id,manifest["source_commit"],deadline)
        else:
            from qualify_native import run
            result = run(args.field,args.build,args.build_manifest_sha256,work/"science",
                         request_id,manifest["source_commit"],args.cpu,deadline)
        terminal["accepted"] = result.get("accepted") is True and time.monotonic() <= deadline
    except BaseException as exc:
        terminal["failures"].append(dict(type=type(exc).__name__,message=str(exc),
                                         traceback=traceback.format_exc()))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        terminal["scientific_elapsed_seconds"] = time.monotonic()-began
        try:
            _, after, build_after = verify(args)
            terminal["source_identity_after"] = after == before and build_after == build_before
        except BaseException as exc:
            terminal["source_identity_after"] = False
            terminal["failures"].append(dict(stage="source_after",type=type(exc).__name__,message=str(exc)))
        terminal["accepted"] = terminal["accepted"] and terminal["source_identity_after"]
        terminal.update(memory=memory(),child_usage=usage(resource.RUSAGE_CHILDREN),
            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
            rlimit_fsize=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            thread_affinities=pin(args.cpu))
        save(work/"WORKER_TERMINAL.json", terminal)
    return 0 if terminal["accepted"] else 1


def execute(args):
    environment()
    limits = STAGES[args.stage]
    request_id = PREFIX+"-"+args.stage
    work, archive = Path(args.work).resolve(),Path(args.archive).resolve()
    require(not work.exists() and not archive.exists() and not archive.is_relative_to(work),
            "Existing owned stage refuses replay")
    work.mkdir(parents=True)
    began = time.monotonic()
    record = dict(request_id=request_id,stage=args.stage,accepted=False,science_gate_writes=0,
                  automatic_retries=0,worker={},cleanup=[],allocation_release_claimed=False,
                  popen_attempted=False,popen_returned_handle=False,startup_state="not_attempted")
    child, expected, gate_read, gate_write = None,None,None,None
    try:
        observation = inspect(args)
        save(work/"INSPECTION.json", observation)
        manifest,before,build_before = verify(args)
        root = Path(args.root).resolve()
        cpu = min(os.sched_getaffinity(0))
        become_subreaper()
        hard = resource.getrlimit(resource.RLIMIT_AS)[1]
        resource.setrlimit(resource.RLIMIT_AS,(limits["parent_bytes"],hard))
        pin(cpu)
        shutil.copyfile(args.manifest, work/"EXECUTION_MANIFEST.json")
        shutil.copyfile(args.field, work/"INPUT_FIELD.json")
        for item in manifest["files"]:
            path = work/"SOURCE_SNAPSHOT"/item["path"]
            path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(root/item["path"],path)
            require(sha(path) == item["sha256"], "Archived source snapshot")
        build = None
        if args.stage == "native":
            build = work/"INPUT_BUILD"
            build.mkdir()
            for name in BUILD_FILES:
                shutil.copyfile(Path(args.build)/name,build/name)
                require(sha(build/name) == build_before[name], "Archived actual build snapshot")
        parent_identity = identity(os.getpid())
        save(work/"OWNED_REQUEST.json",dict(request_id=request_id,parent=parent_identity))
        gate_read,gate_write = os.pipe()
        command = [sys.executable,"-B",str(Path(__file__).resolve()),"--worker",
            "--stage",args.stage,"--root",str(root),"--manifest",str(Path(args.manifest).resolve()),
            "--manifest-sha256",args.manifest_sha256,"--field",str(work/"INPUT_FIELD.json"),
            "--work",str(work),"--cpu",str(cpu),"--parent-pid",str(os.getpid()),
            "--gate-fd",str(gate_read)]
        if build is not None:
            command += ["--build",str(build),"--build-manifest-sha256",args.build_manifest_sha256]
        env = dict(os.environ)
        env.update(PYTHONDONTWRITEBYTECODE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
        save(work/"WORKER_INVOCATION.json",dict(request_id=request_id,stage=args.stage,
             provider=args.provider_label,source_manifest_sha256=args.manifest_sha256,
             automatic_retries=0,control="one owned sequential worker"))
        outer_deadline = began+limits["outer_seconds"]
        require(time.monotonic() < outer_deadline, "Fixed complete-stage outer budget")
        with (work/"STDOUT.txt").open("xb") as stdout,(work/"STDERR.txt").open("xb") as stderr:
            record.update(popen_attempted=True,startup_state="popen_call_inflight")
            save(work/"WRAPPER_STATUS.json",record)
            child = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                env=env,pass_fds=(gate_read,),start_new_session=True,cwd=root)
            record.update(popen_returned_handle=True,startup_state="owned_handle_returned",child_pid=child.pid)
            save(work/"WRAPPER_STATUS.json",record)
            os.close(gate_read)
            gate_read = None
            expected = identity(child.pid)
            record["worker"]["identity"] = expected
            resource.setrlimit(resource.RLIMIT_AS,(limits["parent_bytes"],limits["parent_bytes"]))
            used = usage()
            base_cpu = math.ceil(used["user_cpu_seconds"]+used["system_cpu_seconds"])
            resource.setrlimit(resource.RLIMIT_CPU,(base_cpu+30,base_cpu+35))
            resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            parent = dict(identity=parent_identity,memory=memory(),thread_affinities=pin(cpu),
                          rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
                          rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)))
            require(parent["memory"]["VmSize_bytes"] <= limits["parent_bytes"], "Actual parent memory")
            ready_deadline = min(outer_deadline,time.monotonic()+20.)
            while not (work/"WORKER_READY.json").exists():
                require(poll_owned(child,record["worker"]) is None,"Worker died before gate")
                require(time.monotonic() < ready_deadline,"Fixed worker readiness deadline")
                time.sleep(.02)
            ready = json.loads((work/"WORKER_READY.json").read_text())
            require(ready["identity"] == expected
                and ready["rlimit_as"] == [limits["worker_bytes"]]*2
                and ready["rlimit_cpu"] == limits["worker_cpu"]
                and ready["rlimit_fsize"] == [FILE_BYTES]*2
                and ready["rlimit_core"] == [0,0] and ready["scientific_module_imported"] is False
                and ready["manifest_sha256"] == args.manifest_sha256
                and ready["parent_death_signal_number"] == signal.SIGKILL
                and ready["parent_death_signal_get"] is True
                and ready["parent_identity_before"] == ready["parent_identity_after"] == parent_identity
                and all(mask == [cpu] for mask in ready["thread_affinities"].values()),
                "Actual worker resources and identity")
            science_deadline = min(outer_deadline,time.monotonic()+limits["science_seconds"])
            save(work/"RESOURCE_HANDSHAKE.json",dict(request_id=request_id,stage=args.stage,
                 manifest_sha256=args.manifest_sha256,parent=parent,worker=ready,
                 logical_cpu=cpu,limits=limits,
                 scientific_deadline_monotonic=science_deadline,
                 total_address_bytes=sum(limits[k] for k in
                     ("parent_bytes","worker_bytes","guard_bytes"))))
            record["gate_write_intent"] = True
            save(work/"WRAPPER_STATUS.json",record)
            require(poll_owned(child,record["worker"]) is None,"Worker died before gate")
            require(os.write(gate_write,b"G") == 1,"Unique scientific gate")
            os.close(gate_write)
            gate_write = None
            record["science_gate_writes"] = 1
            save(work/"WRAPPER_STATUS.json",record)
            wait_owned(child,record["worker"],min(outer_deadline,science_deadline))
        terminal = json.loads((work/"WORKER_TERMINAL.json").read_text())
        result = json.loads((work/"science"/"RESULTS.json").read_text())
        _,after,build_after = verify(args)
        record["accepted"] = (record["worker"]["returncode"] == 0
            and terminal["accepted"] is True and result["accepted"] is True
            and terminal["identity"] == expected and terminal["source_identity_after"] is True
            and terminal["request_id"] == request_id and result["execution_id"] == request_id
            and result["source_commit"] == manifest["source_commit"]
            and terminal["scientific_elapsed_seconds"] <= limits["science_seconds"]
            and terminal["rlimit_as"] == [limits["worker_bytes"]]*2
            and terminal["rlimit_cpu"] == limits["worker_cpu"]
            and terminal["rlimit_fsize"] == [FILE_BYTES]*2
            and all(mask == [cpu] for mask in terminal["thread_affinities"].values())
            and after == before and build_after == build_before)
    except BaseException as exc:
        record.update(accepted=False,failure=dict(type=type(exc).__name__,message=str(exc),
                                                  traceback=traceback.format_exc()))
    finally:
        record.setdefault("descriptor_close_errors",[])
        for fd in (gate_read,gate_write):
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as exc:
                    record["descriptor_close_errors"].append(dict(fd=fd,type=type(exc).__name__,message=str(exc)))
                    record["accepted"] = False
        try:
            terminate_owned(child,expected,record["worker"],group=True)
            if child is not None:
                reap_adopted_group(child.pid,record)
            else:
                record["owned_descendants_reaped"] = None if record["popen_attempted"] else True
        except BaseException as exc:
            record["accepted"] = False
            record["cleanup_failure"] = dict(type=type(exc).__name__,message=str(exc))
        if child is not None:
            record["worker_reaped"] = child.returncode is not None
        elif record["popen_attempted"]:
            record.update(worker_reaped=None,startup_state="unknown_after_popen_attempt",accepted=False)
        else:
            record.update(worker_reaped=True,startup_state="not_attempted")
        record.update(elapsed_before_archive_seconds=time.monotonic()-began,
                      parent_terminal_memory=memory(),parent_child_usage=usage(resource.RUSAGE_CHILDREN))
        save(work/"WRAPPER_STATUS.json",record)
    try:
        receipt = archive_all(work,archive)
    except BaseException as exc:
        receipt = dict(created=archive.exists(),failure=dict(type=type(exc).__name__,message=str(exc)))
        save(work/"ARCHIVE_FAILURE.json",receipt)
    final = dict(request_id=request_id,scientific_accepted=record["accepted"],worker_reaped=record["worker_reaped"],
                 owned_descendants_reaped=record.get("owned_descendants_reaped",False),
                 science_gate_writes=record["science_gate_writes"],archive=receipt,
                 elapsed_including_archive_seconds=time.monotonic()-began,
                 allocation_release_claimed=False)
    final["accepted"] = (final["scientific_accepted"] and final["worker_reaped"] is True
        and final["owned_descendants_reaped"] is True and receipt.get("within_32MiB",False)
        and final["elapsed_including_archive_seconds"] <= limits["outer_seconds"])
    save(work/"FINAL_EXECUTION_RECEIPT.json",final)
    print(json.dumps(final,allow_nan=False))
    return 0 if (final["accepted"] and final["worker_reaped"]
        and final["owned_descendants_reaped"] and receipt.get("within_32MiB")) else 1


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute",action="store_true")
    mode.add_argument("--worker",action="store_true")
    parser.add_argument("--stage",choices=tuple(STAGES),required=True)
    for name in ("root","manifest","manifest-sha256","field"):
        parser.add_argument("--"+name,required=True)
    for name in ("work","archive","build","build-manifest-sha256"):
        parser.add_argument("--"+name)
    for name in ("cpu","parent-pid","gate-fd"):
        parser.add_argument("--"+name,type=int)
    parser.add_argument("--provider-label",default="unspecified CPU")
    args = parser.parse_args()
    require(len(args.manifest_sha256) == 64 and all(c in "0123456789abcdef"
            for c in args.manifest_sha256),"Full frozen manifest SHA256")
    if args.worker:
        require(args.work and None not in (args.cpu,args.parent_pid,args.gate_fd),"Worker inputs")
        return worker(args)
    if args.execute:
        require(args.work and args.archive,"Fresh output paths")
        return execute(args)
    print(json.dumps(inspect(args),allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
