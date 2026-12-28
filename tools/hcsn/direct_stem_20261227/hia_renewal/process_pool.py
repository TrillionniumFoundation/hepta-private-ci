"""Two owned local processes with bounded frames and separate durable native prefixes."""
from collections import deque
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import selectors
import subprocess
import sys
import time
import uuid

from .native_renewal import durable_json, exception_record
from .process_wire import (FrameReader, MAX_FRAME_BYTES, MAX_STREAM_BYTES, digest, encoded,
                           envelope, hexadecimal, identity, require)
from .state_router_native_support import TimedJournal, source_package
from .semantic_storage import _read
from .qualify_state_router import finish_checked


@dataclass
class Slot:
    number: int
    process: object
    stdout: object
    stderr: object
    started_ns: int
    reader: FrameReader = field(default_factory=FrameReader)
    pending: object = field(default_factory=deque)
    eof: bool = False
    sealed: int = 0
    boot: object = None
    last_result: object = None
    read_bytes: int = 0
    sent_bytes: int = 0
    decode_error: object = None
    exit_observed_ns: object = None


class ProcessPool:
    def __init__(self, output, mode, *, source_commit=None, max_tasks=128, fault="none"):
        require(mode in ("native","integer_reference") and type(max_tasks) is int and max_tasks in (1,128),
                "process_pool_mode")
        require(fault in ("none","missing","duplicate","timeout") and
                (fault=="none" or max_tasks==1),"process_pool_fault_scope")
        require((hexadecimal(source_commit,40) if mode=="native" else source_commit is None),
                "process_pool_source_binding")
        self.output=Path(output).resolve()
        self.output.mkdir(parents=True,exist_ok=False)
        (self.output/"ipc").mkdir()
        self.journal=TimedJournal(self.output/"ipc")
        self.mode,self.source_commit,self.max_tasks,self.fault=mode,source_commit,max_tasks,fault
        self.nonce=uuid.uuid4().hex
        self.owner=self.contract=None
        self.slots=[]
        self.selector=selectors.DefaultSelector()
        self.failed=self.closed=False
        self.tasks=0
        self.batches=[]
        self.started_ns=time.monotonic_ns()
        self.started_cpu=time.process_time_ns()
        self.child_usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
        self.last_failure=None
        self.cleanup_errors=[]
        self.final_report=None

    def observed_status(self,slot):
        status=slot.process.poll()
        if status is not None and slot.exit_observed_ns is None:
            slot.exit_observed_ns=time.monotonic_ns()
        return status

    def event(self,kind,data):
        self.journal.append(kind,data)

    def packet(self,slot,kind,task=None,**fields):
        return envelope(kind,self.nonce,slot.number,task,**fields)

    def send(self,slot,packet,deadline):
        raw=encoded(packet)
        began=time.monotonic_ns()
        self.event("send_attempt",dict(slot=slot.number,packet=packet,bytes=len(raw),
                                     sha256=hashlib.sha256(raw).hexdigest(),monotonic_ns=began))
        sent=0
        try:
            while sent<len(raw):
                remaining=(deadline-time.monotonic_ns())/1e9
                require(remaining>0,"process_send_timeout")
                try:
                    count=os.write(slot.process.stdin.fileno(),memoryview(raw)[sent:])
                    require(count>0,"process_send_no_progress")
                    sent+=count
                    slot.sent_bytes+=count
                except BlockingIOError:
                    select.select([], [slot.process.stdin.fileno()], [], remaining)
        except BaseException as error:
            try:
                self.event("send_failed",dict(slot=slot.number,completed_bytes=sent,frame_bytes=len(raw),
                                             exception=exception_record(error)))
            except BaseException as retention:
                self.retain_cleanup_error(retention)
            raise
        self.event("send_returned",dict(slot=slot.number,bytes=sent,
                                       monotonic_ns=time.monotonic_ns(),started_ns=began))

    def pump(self,deadline,*,draining=False):
        remaining=(deadline-time.monotonic_ns())/1e9
        if remaining<=0:
            return False
        events=self.selector.select(remaining)
        for key,_ in events:
            slot=key.data
            allowance=MAX_STREAM_BYTES-slot.read_bytes
            require(allowance>=0,"process_stdout_stream_limit")
            try:
                raw=os.read(key.fd,min(MAX_FRAME_BYTES,allowance+1))
            except BlockingIOError:
                continue
            if not raw:
                slot.eof=True
                self.selector.unregister(key.fd)
                try:
                    slot.reader.finish()
                except BaseException as error:
                    slot.decode_error=exception_record(error)
                    self.event("stdout_EOF_failure",dict(slot=slot.number,error=slot.decode_error))
                    if not draining:
                        raise
                self.event("stdout_EOF",dict(slot=slot.number,monotonic_ns=time.monotonic_ns()))
                continue
            slot.stdout.write(raw[:allowance])
            slot.stdout.flush()
            os.fsync(slot.stdout.fileno())
            slot.read_bytes+=len(raw)
            if len(raw)>allowance:
                durable_json(self.output/str(slot.number)/"STDOUT_OVERFLOW.json",
                    dict(read_bytes=slot.read_bytes,retained_limit=MAX_STREAM_BYTES,
                         overflow_bytes_hex=raw[allowance:].hex()))
                require(False,"process_stdout_stream_limit")
            observed=time.monotonic_ns()
            try:
                packets=slot.reader.feed(raw)
            except BaseException as error:
                slot.decode_error=exception_record(error)
                self.event("stdout_decode_failed",dict(slot=slot.number,error=slot.decode_error,
                    read_bytes=slot.read_bytes,chunk_sha256=hashlib.sha256(raw).hexdigest()))
                if not draining:
                    raise
                continue
            for packet,body in packets:
                self.event("received_frame",dict(slot=slot.number,packet=packet,bytes=len(body),
                    sha256=hashlib.sha256(body).hexdigest(),monotonic_ns=observed))
                slot.pending.append((packet,observed))
        return bool(events)

    def next(self,deadline,waiting):
        while True:
            require(time.monotonic_ns()<deadline,"process_response_timeout")
            for slot in self.slots:
                if slot.pending:
                    packet,observed=slot.pending.popleft()
                    return slot,packet,observed
            require(not any(self.slots[number].eof for number in waiting),"process_EOF_before_response")
            require(time.monotonic_ns()<deadline,"process_response_timeout")
            self.pump(deadline)

    def start(self,owner,contract):
        require(not self.slots and not self.failed and not self.closed
                and hexadecimal(owner,32) and hexadecimal(contract,64),"process_pool_start")
        self.owner,self.contract=owner,contract
        root=Path(__file__).resolve().parents[4]
        worker=Path(__file__).with_name("process_worker.py")
        worker_sha=hashlib.sha256(worker.read_bytes()).hexdigest()
        deadline=time.monotonic_ns()+30_000_000_000
        try:
            expected_source=None
            if self.mode=="native":
                bound=source_package(root,self.source_commit)
                expected_source=dict(source_commit=self.source_commit,manifest_sha256=bound["manifest_sha256"],
                                     source_files=len(bound["manifest"]["files"]))
            for number in (0,1):
                directory=self.output/str(number)
                directory.mkdir()
                stdout=(directory/"STDOUT.raw").open("xb")
                stderr=(directory/"STDERR.log").open("xb")
                command=[sys.executable,"-m","tools.hcsn.direct_stem_20261227.hia_renewal.process_worker",
                    "--output",str(directory),"--nonce",self.nonce,"--owner",owner,"--contract",contract,
                    "--slot",str(number),"--mode",self.mode,"--worker-sha256",worker_sha,
                    "--max-tasks",str(self.max_tasks),"--fault",self.fault if number==1 else "none"]
                if self.source_commit is not None:
                    command.extend(("--source-commit",self.source_commit))
                began=time.monotonic_ns()
                self.event("spawn_attempt",dict(slot=number,command=command,monotonic_ns=began))
                try:
                    process=subprocess.Popen(command,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                        stderr=stderr,bufsize=0,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
                except BaseException:
                    stdout.close()
                    stderr.close()
                    raise
                slot=Slot(number,process,stdout,stderr,began)
                self.slots.append(slot)
                os.set_blocking(process.stdin.fileno(),False)
                os.set_blocking(process.stdout.fileno(),False)
                self.selector.register(process.stdout,selectors.EVENT_READ,slot)
                self.event("spawn_returned",dict(slot=number,pid=process.pid,monotonic_ns=time.monotonic_ns()))
            waiting={0,1}
            while waiting:
                slot,packet,received=self.next(deadline,waiting)
                identity(packet,"boot",self.nonce,slot.number,None,
                    {"pid","ppid","mode","fault","boot_id","clock","source","worker_source_sha256",
                     "monotonic_ns","native_return_prefix"})
                require(slot.number in waiting and type(packet["pid"]) is int and packet["pid"]==slot.process.pid
                        and type(packet["ppid"]) is int and packet["ppid"]==os.getpid()
                        and packet["mode"]==self.mode and packet["fault"]==(self.fault if slot.number==1 else "none")
                        and packet["worker_source_sha256"]==worker_sha
                        and packet["clock"]==vars(time.get_clock_info("monotonic"))
                        and type(packet["monotonic_ns"]) is int and slot.started_ns<=packet["monotonic_ns"]<=received,
                        "process_boot_identity_or_clock")
                if self.mode=="native":
                    require(packet["source"]==expected_source and packet["native_return_prefix"]["requests"]==0
                            and packet["boot_id"]==Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                            "native_process_boot_binding")
                else:
                    require(packet["native_return_prefix"] is None and packet["source"]["development_only"],
                            "development_process_must_not_claim_native")
                slot.boot=packet
                waiting.remove(slot.number)
            require(self.slots[0].process.pid!=self.slots[1].process.pid,"distinct_processes_required")
            return tuple(slot.boot for slot in self.slots)
        except BaseException as error:
            self.failed=True
            self.last_failure=exception_record(error)
            try:
                self.abort()
            except BaseException as cleanup:
                self.retain_cleanup_error(cleanup)
            raise

    def prefix_counts(self,value,count):
        if self.mode=="integer_reference":
            require(value is None,"reference_process_cannot_report_native_prefix")
            return
        require(type(value) is dict,"native_prefix_response_shape")
        for key in ("requests","invocations_observed","returns_observed","durable_outcomes"):
            require(type(value.get(key)) is int and value[key]==count,"native_prefix_response_count")
        require(type(value.get("exceptions_observed")) is int and value["exceptions_observed"]==0
                and type(value.get("durable_records")) is int
                and type(value.get("durable_bytes")) is int and 0<value["durable_bytes"]<=64*1024*1024
                and value.get("pending_request") is None
                and value.get("poisoned") is False and value.get("closed") is False
                and value.get("durable_records")==2*count+1
                and hexadecimal(value.get("durable_prefix_sha256"),64),
                "native_prefix_response_state")

    def results(self,waiting,task,requests,dispatch_started,deadline):
        pending=set(waiting)
        while pending:
            slot,packet,received=self.next(deadline,pending)
            require(slot.number in pending,"process_duplicate_or_unexpected_slot")
            if slot.last_result is None or slot.last_result["task"] != task:
                identity(packet,"result",self.nonce,slot.number,task,
                    {"request_sha256","result","work_start_ns","work_end_ns","work_process_cpu_ns",
                     "prefix_after","reference_pair_evaluations"})
                require(packet["request_sha256"]==digest(requests[slot.number]),"process_result_request")
                value=packet["result"]
                require(type(value) is list and len(value)==2
                        and all(type(word) is int and 0<=word<=1<<24 for word in value),"process_result_domain")
                require(all(type(packet[name]) is int for name in
                            ("work_start_ns","work_end_ns","work_process_cpu_ns"))
                        and dispatch_started<=packet["work_start_ns"]<=packet["work_end_ns"]<=received
                        and packet["work_process_cpu_ns"]>=0,"process_result_work_clock")
                require(type(packet["reference_pair_evaluations"]) is int and
                        packet["reference_pair_evaluations"]==(task+1 if self.mode=="integer_reference" else 0),
                        "process_reference_work_count")
                self.prefix_counts(packet["prefix_after"],2*(task+1))
                slot.last_result=packet
            else:
                identity(packet,"sealed",self.nonce,slot.number,task,{"request_sha256","result_sha256"})
                require(packet["request_sha256"]==digest(requests[slot.number])
                        and packet["result_sha256"]==digest(slot.last_result),"process_sealed_response_identity")
                slot.sealed+=1
                pending.remove(slot.number)
        return tuple(self.slots[number].last_result for number in sorted(waiting))

    def batch(self,payloads,*,deadline=None,before_dispatch=None):
        require(not self.failed and not self.closed and len(self.slots)==2 and self.owner is not None,
                "process_pool_unavailable")
        require(type(payloads) is tuple and len(payloads)==2 and self.tasks<self.max_tasks,
                "process_batch_shape_or_limit")
        require(before_dispatch is None or self.mode=="integer_reference","development_barrier_only")
        began=time.monotonic_ns()
        deadline=began+2_000_000_000 if deadline is None else deadline
        require(type(deadline) is int and began<deadline<=began+2_000_000_000,"process_batch_deadline")
        task=self.tasks
        requests=tuple(json.loads(encoded(self.packet(slot,"prepare",task,
            execution_contract=self.contract,payload=payloads[slot.number]))) for slot in self.slots)
        try:
            require(all(slot.sealed==task and not slot.pending for slot in self.slots),
                    "process_batch_has_stale_response")
            self.event("batch_begin",dict(task=task,owner=self.owner,contract=self.contract,
                started_ns=began,deadline_ns=deadline,fault=self.fault))
            for slot,request in zip(self.slots,requests):
                self.send(slot,request,deadline)
            waiting={0,1}
            while waiting:
                slot,packet,_=self.next(deadline,waiting)
                identity(packet,"ready",self.nonce,slot.number,task,{"request_sha256","prefix_before"})
                require(slot.number in waiting and packet["request_sha256"]==digest(requests[slot.number]),
                        "process_ready_identity_or_duplicate")
                self.prefix_counts(packet["prefix_before"],2*task)
                waiting.remove(slot.number)
            if before_dispatch is not None:
                before_dispatch()
            dispatch_started=time.monotonic_ns()
            self.send(self.slots[0],self.packet(self.slots[0],"go",task,
                request_sha256=digest(requests[0])),deadline)
            if self.fault=="none":
                self.send(self.slots[1],self.packet(self.slots[1],"go",task,
                    request_sha256=digest(requests[1])),deadline)
                responses=self.results({0,1},task,requests,dispatch_started,deadline)
            else:
                first=self.results({0},task,requests,dispatch_started,deadline)[0]
                self.send(self.slots[1],self.packet(self.slots[1],"inject",task,
                    request_sha256=digest(requests[1]),replay_result=first),deadline)
                fault_deadline=min(deadline,time.monotonic_ns()+250_000_000) if self.fault=="timeout" else deadline
                self.results({1},task,requests,dispatch_started,fault_deadline)
                require(False,"registered_process_fault_did_not_fail")
            require(time.monotonic_ns()<deadline,"process_validation_timeout")
            require(all(not slot.pending for slot in self.slots),"process_extra_response_before_publication")
            starts=[item["work_start_ns"] for item in responses]
            ends=[item["work_end_ns"] for item in responses]
            record=dict(task=task,request_sha256=[digest(request) for request in requests],
                worker_responses=responses,dispatch_started_ns=dispatch_started,
                fully_validated_ns=time.monotonic_ns(),overlap_ns=max(0,min(ends)-max(starts)),
                result_words=[item["result"] for item in responses],
                fault="none",native_instruction_overlap_claim=False)
            self.event("batch_validated",record)
            record["return_guard_ns"]=time.monotonic_ns()
            require(record["return_guard_ns"]<deadline,"process_return_timeout")
            self.batches.append(record)
            self.tasks+=1
            return tuple(tuple(item["result"]) for item in responses)
        except BaseException as error:
            self.failed=True
            self.last_failure=exception_record(error)
            try:
                self.event("batch_failed",dict(task=task,exception=self.last_failure,
                    sealed_tasks_by_worker=[slot.sealed for slot in self.slots],
                    last_responses=[slot.last_result for slot in self.slots]))
            except BaseException as retention:
                self.retain_cleanup_error(retention)
            try:
                self.abort()
            except BaseException as cleanup:
                self.retain_cleanup_error(cleanup)
            raise

    def retain_cleanup_error(self,error):
        record=exception_record(error)
        if len(self.cleanup_errors)<32:
            self.cleanup_errors.append(record)
        return record

    def drain_and_reap(self,deadline):
        cooperative_deadline=deadline-1_000_000_000
        try:
            while any(not slot.eof or self.observed_status(slot) is None for slot in self.slots):
                require(time.monotonic_ns()<cooperative_deadline,"process_shutdown_timeout")
                if any(not slot.eof for slot in self.slots):
                    self.pump(cooperative_deadline,draining=True)
                else:
                    for slot in self.slots:
                        if self.observed_status(slot) is None:
                            slot.process.wait(timeout=max(0,(cooperative_deadline-time.monotonic_ns())/1e9))
        except BaseException as error:
            self.retain_cleanup_error(error)
            for slot in self.slots:
                if self.observed_status(slot) is None:
                    try:
                        slot.process.kill()
                    except BaseException as caught:
                        self.retain_cleanup_error(caught)
            for slot in self.slots:
                try:
                    if self.observed_status(slot) is None:
                        slot.process.wait(timeout=max(0,(deadline-time.monotonic_ns())/1e9))
                except BaseException as caught:
                    self.retain_cleanup_error(caught)
            final_deadline=deadline
            while any(not slot.eof for slot in self.slots) and time.monotonic_ns()<final_deadline:
                try:
                    if not self.pump(final_deadline,draining=True):
                        break
                except BaseException as caught:
                    self.retain_cleanup_error(caught)
                    break

    def finalize(self,outcome,closed_packets=None):
        reports=[]
        for slot in self.slots:
            for handle in (slot.stdout,slot.stderr):
                if not handle.closed:
                    handle.flush()
                    os.fsync(handle.fileno())
                    handle.close()
            for pipe in (slot.process.stdin,slot.process.stdout):
                if pipe is not None and not pipe.closed:
                    pipe.close()
            worker_result=None
            try:
                worker_result,_,_=_read(self.output/str(slot.number)/"WORKER_RESULT.json",1024*1024)
                if closed_packets is not None and slot.number in closed_packets:
                    require(closed_packets[slot.number]["result"]==worker_result,"process_final_response_file_differs")
            except BaseException as error:
                self.retain_cleanup_error(error)
            stderr_path=self.output/str(slot.number)/"STDERR.log"
            reports.append(dict(slot=slot.number,pid=slot.process.pid,returncode=self.observed_status(slot),
                process_started_ns=slot.started_ns,exit_observed_ns=slot.exit_observed_ns,
                process_wall_ns_to_observed_exit=None if slot.exit_observed_ns is None else slot.exit_observed_ns-slot.started_ns,
                exit_clock_is_parent_observation=True,
                stdout_bytes=(self.output/str(slot.number)/"STDOUT.raw").stat().st_size,
                stderr_bytes=stderr_path.stat().st_size,source_boot=slot.boot,
                sent_bytes=slot.sent_bytes,read_bytes=slot.read_bytes,frames=slot.reader.frames,
                sealed_tasks=slot.sealed,stdout_EOF=slot.eof,decode_error=slot.decode_error,
                actual_worker_result=worker_result))
        self.selector.close()
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        self.final_report=dict(schema="hepta.hcsn.process-pool-result.v1",mode=self.mode,fault=self.fault,
            nonce=self.nonce,owner=self.owner,contract=self.contract,outcome=outcome,
            fully_returned_batches=self.tasks,worker_processes=reports,
            last_failure=self.last_failure,cleanup_errors=list(self.cleanup_errors),
            natural_main_overlap_batches=sum(item["overlap_ns"]>0 for item in self.batches),
            natural_main_overlap_ns=sum(item["overlap_ns"] for item in self.batches),
            actual_batch_intervals=self.batches,
            pool_wall_ns_before_ipc_finalization=time.monotonic_ns()-self.started_ns,
            parent_process_cpu_ns_before_ipc_finalization=time.process_time_ns()-self.started_cpu,
            observed_reaped_worker_group_user_cpu_seconds=after.ru_utime-self.child_usage_before.ru_utime,
            observed_reaped_worker_group_system_cpu_seconds=after.ru_stime-self.child_usage_before.ru_stime,
            worker_group_cpu_complete=all(item["returncode"] is not None for item in reports),
            native_instruction_overlap_claim=False,training_speedup_claim=False,
            timing_scopes_overlap=True)
        try:
            self.final_report["ipc_events"]=finish_checked(self.journal,outcome)
        except BaseException as error:
            self.retain_cleanup_error(error)
            self.journal.close()
            self.final_report["ipc_events"]=self.journal.snapshot()
            self.final_report["cleanup_errors"]=list(self.cleanup_errors)
        self.final_report["ipc_journal_costs"]=self.journal.costs()
        self.final_report["pool_wall_ns_through_ipc_readback"]=time.monotonic_ns()-self.started_ns
        self.final_report["parent_cpu_ns_through_ipc_readback"]=time.process_time_ns()-self.started_cpu
        self.final_report["pool_result_write_cost_excluded_here_included_in_caller_cost"]=True
        self.closed=True
        durable_json(self.output/"POOL_RESULT.json",self.final_report)
        return self.final_report

    def abort(self):
        if self.closed:
            return self.final_report
        self.failed=True
        deadline=time.monotonic_ns()+5_000_000_000
        for slot in self.slots:
            if self.observed_status(slot) is None and not slot.eof:
                try:
                    self.send(slot,self.packet(slot,"abort",completed_tasks=slot.sealed),deadline)
                except BaseException as error:
                    self.retain_cleanup_error(error)
        self.drain_and_reap(deadline)
        return self.finalize("failed")

    def close(self):
        require(not self.closed and not self.failed,"process_pool_cannot_complete")
        deadline=time.monotonic_ns()+5_000_000_000
        closed={}
        try:
            for slot in self.slots:
                self.send(slot,self.packet(slot,"close",completed_tasks=slot.sealed),deadline)
            waiting={slot.number for slot in self.slots}
            while waiting:
                slot,packet,_=self.next(deadline,waiting)
                identity(packet,"closed",self.nonce,slot.number,None,{"result"})
                require(slot.number in waiting,"process_duplicate_close")
                report=packet["result"]
                require(report["reason"]=="completed" and report["error"] is None
                        and not report["retention_errors"] and report["source_binding_error"] is None
                        and report["sealed_tasks"]==slot.sealed==self.tasks
                        and report["backend_pair_attempts"]==report["backend_pairs_returned"]==self.tasks,
                        "process_final_work_or_retention")
                closed[slot.number]=packet
                waiting.remove(slot.number)
            self.drain_and_reap(deadline)
            require(not self.cleanup_errors and all(slot.eof and self.observed_status(slot)==0
                    and not slot.pending and slot.decode_error is None for slot in self.slots),
                    "process_clean_exit_or_extra_response")
            result=self.finalize("scientific_checks_completed",closed)
            require(not result["cleanup_errors"],"process_final_readback_failed")
            return result
        except BaseException as error:
            self.failed=True
            self.last_failure=exception_record(error)
            if not self.closed:
                try:
                    self.abort()
                except BaseException as cleanup:
                    self.retain_cleanup_error(cleanup)
            raise
