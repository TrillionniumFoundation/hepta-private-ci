"""Observe original invoke_lease runners; SDK and target calls stay unchanged."""
import base64
import contextlib
import json
import sys
from pathlib import Path
from qualification_common import need,wire,sha,COMPILER,regular_identity
from real_fields import ENTRY,NAMES
PAGE="wsp_f32_page_stage_v1"
TRANSITION="wsp_transition"
STEPS={"stage":(PAGE,TRANSITION),"guard":(ENTRY,),
       "restore":(TRANSITION,PAGE),"postcommit":(TRANSITION,)}
ORDER=tuple((n,o,f) for n in NAMES for o in ("stage","guard","restore","postcommit") for f in STEPS[o])
def lossless(v):
    if type(v) is bytes:
        return {"__original_bytes_base64__":base64.b64encode(v).decode("ascii"),
                "bytes":len(v),"sha256":sha(v)}
    if type(v) is dict:
        need(all(type(k) is str for k in v) and "__original_bytes_base64__" not in v,"RETURN_KEYS")
        return {k:lossless(x) for k,x in v.items()}
    if type(v) in (list,tuple):return [lossless(x) for x in v]
    need(v is None or type(v) in (str,int,float,bool),"RETURN_TYPE")
    return v
class LeaseCustody:
    def __init__(self,b,runner,reader):
        self.b=b;self.runner=runner;self.reader=reader
        self.scope=None;self.started=set();self.local_index=0;self.active={};self.reads={};self.entries=[]
        self.returns=[];self.raw=[];self.streams=[];self.unconfirmed=False
        self.counts={k:0 for k in ("entry_attempts","accepted_entries","terminal_returns",
          "full_returns_fsynced","reported_native_calls","backing_read_returns",
          "backing_bytes_observed","backing_files_fsynced","backing_bytes_fsynced",
          "streams_fsynced","compile_attempts","scope_entries","scope_returns")}
        for fn,module,name in ((runner,"hepta.hia_agent_runner","run_native_batch"),
                               (reader,"hepta.hia_agent_store","stable_read")):
            mod=sys.modules.get(module)
            need(mod is not None and getattr(mod,name,None) is fn and
                 fn.__globals__ is mod.__dict__ and fn.__code__.co_filename==
                 str(COMPILER/Path(*module.split(".")).with_suffix(".py")),"ORIGINAL_LEASE_FUNCTION")
        need(runner.__globals__.get("stable_read") is reader,"ORIGINAL_READER_IMPORT")
    def quiescent(self):
        return not self.active and not self.reads and not self.unconfirmed
    @contextlib.contextmanager
    def operation(self,name,operation):
        need(name in NAMES and operation in STEPS and self.scope is None and
             self.quiescent() and (name,operation) not in self.started and
             sys.getprofile() is None,"EXCLUSIVE_LEASE_SCOPE")
        self.b.due(90 if operation=="stage" else 40 if operation=="guard" else 35 if operation=="restore" else 15)
        self.started.add((name,operation));self.scope=(name,operation);self.local_index=0;self.counts["scope_entries"]+=1
        sys.setprofile(self.profile)
        try:
            yield
            need(self.local_index==len(STEPS[operation]) and self.quiescent(),"COMPLETE_LEASE_SCOPE")
            self.counts["scope_returns"]+=1
        finally:sys.setprofile(None);self.scope=None
    def profile(self,frame,event,arg):
        if event not in ("call","return"):return
        if frame.f_code.co_filename==str(COMPILER/"hepta/hia_agent_service.py") and frame.f_code.co_name=="_compile":
            if event=="call":
                self.counts["compile_attempts"]+=1
                raise PermissionError("NO_LEASE_COMPILE")
            return
        if frame.f_code is self.reader.__code__:self.observe_read(frame,event,arg);return
        if frame.f_code is not self.runner.__code__:return
        need(frame.f_globals is self.runner.__globals__,"UNCHANGED_RUNNER_NAMESPACE")
        if event=="call":self.enter(frame)
        else:self.returned(frame,arg)

    def enter(self,frame):
        self.counts["entry_attempts"]+=1;n=self.counts["entry_attempts"]
        state={"ordinal":n,"accepted":False,"pending":[],"pending_bytes":0}
        self.active[id(frame)]=state
        self.b.record({"event":"LEASE_RUNNER_ENTRY_ATTEMPT","ordinal":n,"scope":self.scope})
        try:
            need(self.scope is not None and self.local_index<len(STEPS[self.scope[1]]) and
                 n<=18 and len(self.active)==1,"LEASE_ATTEMPT_CAP")
            name,op=self.scope;fn=STEPS[op][self.local_index]
            caller=frame.f_back;local=frame.f_locals
            service=self.b.service if fn==ENTRY else self.b.parameter_service
            label="page" if fn==PAGE else "transition"
            lease=self.b.guard_lease if fn==ENTRY else self.b.parameter_leases[label]
            need(caller is not None and caller.f_code is type(service).invoke_lease.__code__ and
                 caller.f_globals is type(service).invoke_lease.__globals__ and
                 caller.f_code.co_name=="invoke_lease" and
                 caller.f_code.co_filename==str(COMPILER/"hepta/hia_agent_service.py") and
                 caller.f_locals.get("self") is service and caller.f_locals.get("lease")==lease and
                 caller.f_locals.get("function")==fn,"FORMAL_EXACT_INVOKE")
            args=caller.f_locals.get("arguments");cases=local.get("cases")
            need(type(cases) is list and cases==[{"function":fn,"arguments":args}] and
                 local.get("_mode","native")=="native" and local.get("_execution_inputs") is None and
                 local.get("warmup")==0 and local.get("repetitions")==1 and
                 local.get("capture_buffers") is True and
                 type(local.get("timeout_ms")) is int and 0<local["timeout_ms"]<=10000 and
                 int(local.get("memory_bytes"))<=536870912,"SINGLE_ORIGINAL_NATIVE_CALL")
            state.update(accepted=True,name=name,operation=op,function=fn,lease=lease,
                         arguments=json.loads(wire(args)),expected_buffers=2 if fn in (PAGE,ENTRY) else 0)
            self.entries.append({k:v for k,v in state.items() if k not in ("pending","pending_bytes")})
            self.local_index+=1;self.counts["accepted_entries"]+=1
            self.b.write_json("lease_calls/%02d/ENTRY.private.json"%n,self.entries[-1])
        except BaseException:self.unconfirmed=True;raise

    def observe_read(self,frame,event,arg):
        caller=frame.f_back
        if caller is None or caller.f_code is not self.runner.__code__:return
        need(frame.f_globals is self.reader.__globals__ and caller.f_globals is self.runner.__globals__,
             "ORIGINAL_STABLE_READ_NAMESPACES")
        if event=="call":
            active=self.active.get(id(caller));local=caller.f_locals;read=frame.f_locals
            need(active is not None and active["accepted"] is True,"ACCEPTED_NATIVE_READER")
            record=local.get("record");files=local.get("snapshot_files")
            need(local.get("index")==0 and type(files) is list and len(files)==1 and
                 type(record) is dict and set(record)=={"argument","kind","byte_length","path"} and
                 any(record is r for r in files[0]),"ONE_ORIGINAL_SNAPSHOT")
            size=record["byte_length"];proc=local.get("proc")
            need(type(size) is int and 0<size<=231296 and local.get("size")==size and
                 read.get("path")==record["path"] and read.get("limit")==max(1,size) and
                 read.get("dir_fd") is None and local.get("group_absent") is True and
                 proc is not None and type(proc.returncode) is int and
                 local.get("capture_buffers") is True,"TERMINATED_BOUND_BACKING")
            path=Path(record["path"]);directory=Path(local["directory"])
            need(path.is_absolute() and path.parent==directory and directory.is_absolute(),
                 "EXACT_NATIVE_TEMP_BACKING")
            self.reads[id(frame)]={"runner":id(caller),"record":dict(record),"returncode":proc.returncode}
            return
        state=self.reads.pop(id(frame),None)
        if state is None:return
        active=self.active.get(state["runner"]);rec=state["record"]
        before=frame.f_locals.get("before");after=frame.f_locals.get("after")
        need(active is not None and type(arg) is bytes and len(arg)==rec["byte_length"] and
             before is not None and after is not None and
             regular_identity(before)==regular_identity(after) and
             regular_identity(before)[2]==len(arg),"HELD_FD_STABLE_RAW_BYTES")
        need(not any(r["argument"]==rec["argument"] for r in active["pending"]) and
             len(active["pending"])<active["expected_buffers"],"ONE_SNAPSHOT_PER_ARGUMENT")
        active["pending_bytes"]+=len(arg)
        need(active["pending_bytes"]<=380160,"SINGLE_CALL_RAW_CAP")
        active["pending"].append({**rec,"data":arg,"original_identity":list(regular_identity(before))})
        self.counts["backing_read_returns"]+=1;self.counts["backing_bytes_observed"]+=len(arg)

    def returned(self,frame,arg):
        state=self.active.pop(id(frame),None)
        if state is None:return
        n=state["ordinal"];terminal=type(arg) is dict and arg.get("termination_confirmed") is True
        if terminal:self.counts["terminal_returns"]+=1
        else:self.unconfirmed=True
        # Terminal status is tracked independently of later persistence failure.
        self.b.record({"event":"LEASE_RUNNER_RETURN_OBSERVED","ordinal":n,
                       "termination_confirmed":terminal,"full_return_saved":False})
        encoded=lossless(arg)
        whole=self.b.write_json("lease_calls/%02d/FULL_RETURN.private.json"%n,encoded)
        self.returns.append({"ordinal":n,"artifact":whole,"termination_confirmed":terminal})
        self.counts["full_returns_fsynced"]+=1
        streams={}
        for label,cap in (("stdout",2*1024**2),("stderr",65536)):
            raw=frame.f_locals.get(label)
            if type(raw) is not bytes:
                streams[label]={"available":False};continue
            complete=len(raw)<=cap
            desc=self.b.write_bytes("lease_calls/%02d/%s.raw"%(n,label),raw[:cap])
            streams[label]={"artifact":desc,"complete":complete,"full_sha256":sha(raw),"full_bytes":len(raw)}
            self.counts["streams_fsynced"]+=1
        self.streams.append({"ordinal":n,"streams":streams})
        for row in state["pending"]:
            raw=row["data"]
            desc=self.b.write_bytes("lease_calls/%02d/arg%d.raw"%(n,row["argument"]),raw)
            saved={k:v for k,v in row.items() if k!="data"}
            self.raw.append({"ordinal":n,**saved,"artifact":desc})
            self.counts["backing_files_fsynced"]+=1
            self.counts["backing_bytes_fsynced"]+=len(raw)
        need(type(arg) is dict and terminal and state["accepted"],"KNOWN_ACCEPTED_NATIVE_RETURN")
        report=arg.get("report")
        full=(arg.get("status")=="returned" and type(report) is dict and
              report.get("complete") is True and report.get("completed_cases")==1 and
              type(report.get("measured_calls")) is int and report["measured_calls"]==1 and
              report.get("warmup")==0 and report.get("repetitions")==1)
        if type(report) is dict and type(report.get("measured_calls")) is int:
            need(0<=report["measured_calls"]<=1,"ONE_NATIVE_REPORTED_COUNT")
            self.counts["reported_native_calls"]+=report["measured_calls"]
        need(full,"FULL_SINGLE_NATIVE_COMPLETION")
        captured=arg.get("captured_buffers")
        need(type(captured) is list and len(captured)==len(state["pending"])==state["expected_buffers"],
             "ALL_RETURNED_CAPTURED_BACKINGS")
        by={row["argument"]:row for row in state["pending"]}
        need(len(by)==len(state["pending"]),"NO_DUPLICATE_CAPTURE")
        for row in captured:
            original=by.get(row.get("argument"))
            need(original is not None and row.get("data")==original["data"] and
                 row.get("kind")==original["kind"] and row.get("byte_length")==len(original["data"]) and
                 row.get("sha256")==sha(original["data"]),"RETURN_BYTES_EQUAL_HELD_FD_READ")
        for label in ("stdout","stderr"):
            item=streams[label]
            need(item.get("complete") is True and item["full_sha256"]==arg.get(label+"_sha256"),
                 "FULL_ORIGINAL_STREAMS")
        self.b.write_json("lease_calls/%02d/CUSTODY_COMPLETE.private.json"%n,{
            "full_return":whole,"original_bytes_encoding":"explicit base64 sentinel",
            "streams":streams,"raw":[r for r in self.raw if r["ordinal"]==n],
            "SDK_return_object_mutated_by_observer":False,"native_replay":False})

    def summary(self):
        return {"schema":"hepta.original379-real3.lease-custody.v1","counts":dict(self.counts),
          "entries":self.entries,"returns":self.returns,"raw_backings":self.raw,"streams":self.streams,
          "active":lossless(list(self.active.values())),"pending_reader_count":len(self.reads),
          "unconfirmed_native":self.unconfirmed,"quiescent":self.quiescent(),
          "missing_record_not_zero_work":True,"native_outputs_are_original_return_bytes":True}
    def finalized(self):
        c=self.counts
        need(tuple((r["name"],r["operation"],r["function"]) for r in self.entries)==ORDER and
             c["entry_attempts"]==c["accepted_entries"]==c["terminal_returns"]==
             c["full_returns_fsynced"]==c["reported_native_calls"]==18 and
             c["compile_attempts"]==0 and c["streams_fsynced"]==36 and
             c["backing_read_returns"]==c["backing_files_fsynced"]==18 and
             c["backing_bytes_observed"]==c["backing_bytes_fsynced"] and
             c["scope_entries"]==c["scope_returns"]==12 and self.quiescent(),
             "EXACT_3_GUARD_PLUS_15_PARAMETER_COMPLETED")
        return self.b.write_json("LEASE_CUSTODY_COMPLETE.private.json",self.summary())
