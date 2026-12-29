"""One persistent local worker; native and development-reference modes are explicit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

from . import native_renewal
from .native_renewal import NativeRenewal, NativeReturnPrefix, durable_json, exception_record
from .process_wire import (MAX_FRAME_BYTES, MAX_STREAM_BYTES, decoded, digest, envelope,
                           hexadecimal, identity, require, write_frame)
from .qualify_edit_admission import IntegerReference
from .state_router_native_support import source_package


class Commands:
    def __init__(self, output):
        self.fd = os.open(output/"COMMANDS.raw", os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
        self.bytes = self.frames = 0

    def read(self):
        raw = sys.stdin.buffer.readline(MAX_FRAME_BYTES+1)
        if not raw:
            raise EOFError("process_parent_EOF")
        require(self.bytes+len(raw) <= MAX_STREAM_BYTES and self.frames < 512, "process_command_budget")
        remaining = memoryview(raw)
        while remaining:
            size = os.write(self.fd, remaining)
            require(size > 0, "process_command_retention_no_progress")
            remaining = remaining[size:]
        os.fsync(self.fd)
        self.bytes += len(raw)
        self.frames += 1
        return decoded(raw)

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)


def validate_payload(payload, slot, task, owner):
    require(type(payload) is dict and set(payload) == {"state","coefficients","location"}, "process_task_fields")
    state, coefficients, location = payload["state"], payload["coefficients"], payload["location"]
    require(type(state) is list and len(state) == 2 and type(coefficients) is list and len(coefficients) == 5,
            "process_task_word_shape")
    require(all(type(word) is int and 0 <= word <= native_renewal.Q for word in state+coefficients),
            "process_task_word_domain")
    db,g,rb,da,ra = coefficients
    require(db+g+rb <= native_renewal.Q and da+ra <= native_renewal.Q
            and db+g <= native_renewal.ROW_MAX and da <= native_renewal.ROW_MAX,
            "process_task_local_domain")
    require(type(location) is dict and location.get("owner") == owner
            and type(location.get("transition")) is int and location["transition"] == task
            and type(location.get("worker")) is int and location["worker"] == slot
            and type(location.get("cell")) is int and location["cell"] == 2*(task%2)+slot
            and hexadecimal(location.get("logical_version"),64)
            and hexadecimal(location.get("executed_version"),64), "process_task_owner_clock")
    return tuple(state),tuple(coefficients),location


def run(args):
    output = Path(args.output).resolve()
    require(output.is_dir() and not output.is_symlink(), "process_worker_output")
    require(hexadecimal(args.nonce,32) and hexadecimal(args.owner,32)
            and hexadecimal(args.contract,64), "process_worker_boot_identity")
    require(args.slot in (0,1) and args.max_tasks in (1,128), "process_worker_boot_bounds")
    require(args.fault == "none" or args.slot == 1 and args.max_tasks == 1, "separate_fault_worker_only")
    root = Path(__file__).resolve().parents[4]
    started,cpu = time.monotonic_ns(),time.process_time_ns()
    commands = prefix = backend = None
    completed = pair_attempts = pair_returns = 0
    work_intervals = []
    closure = None
    source = {}
    source_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    require(source_hash == args.worker_sha256, "process_worker_source_changed")
    clock = vars(time.get_clock_info("monotonic"))
    boot = Path("/proc/sys/kernel/random/boot_id")
    boot_id = boot.read_text().strip() if boot.exists() else None

    def emit(kind, task=None, **fields):
        return write_frame(sys.stdout.fileno(), envelope(kind,args.nonce,args.slot,task,**fields))

    def snapshot():
        return None if prefix is None else prefix.snapshot()

    def finish(reason, error=None):
        nonlocal closure
        retention_errors = []
        source_after = source_error = None
        if args.mode == "native" and "manifest_sha256" in source:
            try:
                bound = source_package(root,args.source_commit)
                source_after = dict(source_commit=args.source_commit,manifest_sha256=bound["manifest_sha256"],
                                    source_files=len(bound["manifest"]["files"]))
                require(source_after == source,"process_worker_source_changed_before_exit")
            except BaseException as caught:
                source_error = exception_record(caught)
        if prefix is not None:
            try:
                if not prefix.closed and not prefix.poisoned:
                    prefix.finish("scientific_checks_completed" if reason == "completed" else "failed")
                else:
                    prefix.release()
            except BaseException as caught:
                retention_errors.append(exception_record(caught))
                prefix.release()
        if commands is not None:
            commands.close()
        usage = resource.getrusage(resource.RUSAGE_SELF)
        closure = dict(schema="hepta.hcsn.process-worker-result.v1", mode=args.mode,slot=args.slot,
            nonce=args.nonce,owner=args.owner,contract=args.contract,fault=args.fault,
            pid=os.getpid(),ppid=os.getppid(),boot_id=boot_id,clock=clock,source=source,
            worker_source_sha256=source_hash,reason=reason,error=error,retention_errors=retention_errors,
            source_after=source_after,source_binding_error=source_error,
            sealed_tasks=completed,backend_pair_attempts=pair_attempts,backend_pairs_returned=pair_returns,
            unfinished_backend_pair_work=None if pair_attempts != pair_returns else 0,
            reference_pair_evaluations=pair_returns if args.mode=="integer_reference" else 0,
            native_return_prefix=snapshot(),work_intervals=work_intervals,
            input_bytes=0 if commands is None else commands.bytes,
            input_frames=0 if commands is None else commands.frames,
            lifetime_wall_ns_through_retention=time.monotonic_ns()-started,
            process_cpu_ns_before_final_response=time.process_time_ns()-cpu,
            process_user_cpu_seconds_before_final_response=usage.ru_utime,
            process_system_cpu_seconds_before_final_response=usage.ru_stime,
            final_response_and_exit_cost_not_in_child_report=True)
        durable_json(output/"WORKER_RESULT.json",closure)
        require(not retention_errors and source_error is None, "process_worker_finalization_failure")
        return closure

    try:
        commands = Commands(output)
        if args.mode == "native":
            require(hexadecimal(args.source_commit,40) and platform.system()=="Linux" and boot_id is not None,
                    "native_process_requires_frozen_Linux_source")
            bound = source_package(root,args.source_commit)
            source = dict(source_commit=args.source_commit,manifest_sha256=bound["manifest_sha256"],
                          source_files=len(bound["manifest"]["files"]))
            prefix = NativeReturnPrefix(output)
            backend = NativeRenewal(Path(native_renewal.__file__).resolve().parent,prefix)
        else:
            require(args.source_commit is None,"development_reference_has_source_snapshot_not_fake_Git_binding")
            source = dict(development_only=True,source_commit=None,
                native_renewal_sha256=hashlib.sha256(Path(native_renewal.__file__).read_bytes()).hexdigest())
            backend = IntegerReference()
        emit("boot",pid=os.getpid(),ppid=os.getppid(),mode=args.mode,fault=args.fault,
             boot_id=boot_id,clock=clock,source=source,worker_source_sha256=source_hash,
             monotonic_ns=time.monotonic_ns(),native_return_prefix=snapshot())
        while True:
            packet = commands.read()
            if packet.get("kind") in ("close","abort"):
                kind = packet["kind"]
                identity(packet,kind,args.nonce,args.slot,None,{"completed_tasks"})
                require(type(packet["completed_tasks"]) is int and
                        (packet["completed_tasks"] == completed if kind=="close" else
                         0 <= packet["completed_tasks"] <= completed), "process_close_task_count")
                result = finish("completed" if kind=="close" else "aborted")
                emit("closed",result=result)
                return result
            require(completed < args.max_tasks,"process_worker_task_limit")
            identity(packet,"prepare",args.nonce,args.slot,completed,{"execution_contract","payload"})
            require(packet["execution_contract"] == args.contract,"process_execution_contract")
            payload = packet["payload"]
            state,coefficients,location = validate_payload(payload,args.slot,completed,args.owner)
            request_sha = digest(packet)
            emit("ready",completed,request_sha256=request_sha,prefix_before=snapshot())
            dispatch = commands.read()
            if dispatch.get("kind") == "abort":
                identity(dispatch,"abort",args.nonce,args.slot,None,{"completed_tasks"})
                require(type(dispatch["completed_tasks"]) is int and 0 <= dispatch["completed_tasks"] <= completed,
                        "process_abort_task_count")
                result = finish("aborted")
                emit("closed",result=result)
                return result
            if args.fault != "none":
                identity(dispatch,"inject",args.nonce,args.slot,completed,{"request_sha256","replay_result"})
                require(dispatch["request_sha256"] == request_sha,"process_fault_request")
                if args.fault == "missing":
                    return finish("injected_missing")
                if args.fault == "duplicate":
                    replay = dispatch["replay_result"]
                    identity(replay,"result",args.nonce,0,completed,
                        {"request_sha256","result","work_start_ns","work_end_ns","work_process_cpu_ns",
                         "prefix_after","reference_pair_evaluations"})
                    write_frame(sys.stdout.fileno(),replay)
                abort = commands.read()
                identity(abort,"abort",args.nonce,args.slot,None,{"completed_tasks"})
                require(type(abort["completed_tasks"]) is int and 0 <= abort["completed_tasks"] <= completed,
                        "process_fault_abort_task_count")
                result = finish("injected_"+args.fault)
                emit("closed",result=result)
                return result
            identity(dispatch,"go",args.nonce,args.slot,completed,{"request_sha256"})
            require(dispatch["request_sha256"] == request_sha,"process_dispatch_request")
            pair_attempts += 1
            began,part_cpu = time.monotonic_ns(),time.process_time_ns()
            try:
                value = backend.step(state,coefficients,location=location)
                pair_returns += 1
            finally:
                ended,part_cpu_end = time.monotonic_ns(),time.process_time_ns()
                work_intervals.append(dict(task=completed,start_ns=began,end_ns=ended,
                    process_cpu_ns=part_cpu_end-part_cpu,includes_native_prefix_retention=args.mode=="native"))
            require(type(value) is tuple and len(value)==2
                    and all(type(word) is int and 0<=word<=native_renewal.Q for word in value),
                    "process_backend_result_domain")
            result = envelope("result",args.nonce,args.slot,completed,request_sha256=request_sha,
                result=value,work_start_ns=began,work_end_ns=ended,work_process_cpu_ns=part_cpu_end-part_cpu,
                prefix_after=snapshot(),reference_pair_evaluations=pair_returns if args.mode=="integer_reference" else 0)
            write_frame(sys.stdout.fileno(),result)
            emit("sealed",completed,request_sha256=request_sha,result_sha256=digest(result))
            completed += 1
    except BaseException as error:
        observed = exception_record(error)
        if closure is None:
            try:
                finish("failed",observed)
            except BaseException as retention_error:
                print(json.dumps(dict(worker_error=observed,retention_error=exception_record(retention_error)),
                      sort_keys=True),file=sys.stderr)
        try:
            emit("error",error=observed,worker_result=closure)
        except BaseException:
            pass
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    parser.add_argument("--nonce",required=True)
    parser.add_argument("--owner",required=True)
    parser.add_argument("--contract",required=True)
    parser.add_argument("--slot",required=True,type=int,choices=(0,1))
    parser.add_argument("--mode",required=True,choices=("native","integer_reference"))
    parser.add_argument("--source-commit")
    parser.add_argument("--worker-sha256",required=True)
    parser.add_argument("--max-tasks",required=True,type=int,choices=(1,128))
    parser.add_argument("--fault",choices=("none","missing","duplicate","timeout"),default="none")
    run(parser.parse_args())
