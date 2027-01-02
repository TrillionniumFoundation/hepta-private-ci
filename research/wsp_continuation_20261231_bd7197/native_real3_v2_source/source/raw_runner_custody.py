"""Passive custody of unchanged 329f runner returns; no runner invocations.
Backing bytes are original stable_read return bytes. They are bounded in memory
until that runner returns. Only fsynced readback-confirmed files are durable.
"""
import sys
from pathlib import Path
from qualification_common import need,wire,sha,COMPILER,create,regular_identity
from runner_custody import RunnerCustody

STORE_SHA="d51503beefbf043075deb7e626f1810b42d8842a51da21f4f71abddf1a3f0f9e"
MAX_ROLE_BYTES=1140480
MAX_STDOUT=2*1024**2
MAX_STDERR=65536

class RawRunnerCustody(RunnerCustody):
    def __init__(self,b,planned,records,workload_descriptor):
        super().__init__(b,planned,records,workload_descriptor)
        self.runner_function=None;self.reader_function=None
        self.read_frames={};self.pending={"baseline":[],"candidate":[]}
        self.pending_bytes={"baseline":0,"candidate":0}
        self.raw_files={"baseline":[],"candidate":[]};self.stream_files={};self.raw_index=None
        self.prevalidation_returns={}
        for name in ("raw_runner_return_events_observed","raw_return_snapshot_attempts","raw_return_snapshots_fsynced",
            "backing_read_entry_attempts","backing_read_return_events",
            "backing_read_bytes_returned","backing_reads_accepted",
            "backing_snapshot_attempts","backing_snapshots_fsynced","backing_bytes_fsynced",
            "raw_stream_snapshot_attempts","raw_stream_snapshots_fsynced",
            "raw_stream_complete_files","raw_stream_prefix_only_files"):
            need(name not in b.target_counts,"FRESH_RAW_CUSTODY_COUNTER");b.target_counts[name]=0

    def bind_original_functions(self,runner,reader):
        runner_path=str(COMPILER/"hepta/hia_agent_runner.py")
        store_path=str(COMPILER/"hepta/hia_agent_store.py")
        sd=self.b.frozen.get(store_path);rd=self.b.frozen.get(runner_path)
        need(sd is not None and sd["bytes"]==21825 and sd["sha256"]==STORE_SHA and
             rd is not None and rd["bytes"]==22432 and rd["sha256"]=="9fed1cd0b443723cf4dd9de28c966ed04929180b665d0abe343a814fdb2d5091","FROZEN_OFFICIAL_RUNNER_AND_STORE")
        for fn,module,name,path in ((runner,"hepta.hia_agent_runner","run_native_batch",runner_path),
                                   (reader,"hepta.hia_agent_store","stable_read",store_path)):
            obj=sys.modules.get(module)
            need(obj is not None and getattr(obj,name,None) is fn and
                 fn.__globals__ is obj.__dict__ and fn.__module__==module and
                 fn.__name__==name and fn.__code__.co_filename==path,
                 "ORIGINAL_RUNNER_READER_FUNCTION_OBJECT")
        need(runner.__globals__.get("stable_read") is reader,"RUNNER_ORIGINAL_STABLE_READ_IMPORT")
        need(self.runner_function is self.reader_function is None,"ONE_RAW_FUNCTION_BINDING")
        self.runner_function=runner;self.reader_function=reader

    def observe_read(self,frame,event,arg):
        if self.reader_function is None or frame.f_code is not self.reader_function.__code__:return
        caller=frame.f_back
        if caller is None or self.runner_function is None or caller.f_code is not self.runner_function.__code__:return
        need(frame.f_globals is self.reader_function.__globals__ and
             caller.f_globals is self.runner_function.__globals__,"ORIGINAL_RAW_CALLER_NAMESPACES")
        if event=="call":
            c=self.b.target_counts;c["backing_read_entry_attempts"]+=1
            state={"accepted":False,"returned":False,"runner_frame":id(caller)}
            self.read_frames[id(frame)]=state
            try:
                active=self.b.active_frames.get(id(caller));local=caller.f_locals
                need(active is not None and active.get("entry_accepted") is True and
                     active["kind"]=="native" and active["role"] in self.pending,
                     "RAW_READ_ONLY_INSIDE_ACCEPTED_NATIVE_BATCH")
                role=active["role"];index=local.get("index");record=local.get("record")
                files=local.get("snapshot_files")
                need(type(index) is int and 0<=index<3 and type(record) is dict and
                     set(record)=={"argument","kind","byte_length","path"} and
                     type(files) is list and len(files)==3 and
                     any(r is record for r in files[index]),"ORIGINAL_PARENT_SNAPSHOT_ROW")
                shape={"argument":record["argument"],"kind":record["kind"],
                       "byte_length":record["byte_length"]}
                need(shape in self.records[index]["buffer_shape"] and local.get("_mode")=="native" and
                     local.get("_execution_inputs") is None and local.get("capture_buffers") is False,
                     "NORMAL_UNMODIFIED_RUNNER_BUFFER_SHAPE")
                proc=local.get("proc")
                need(local.get("group_absent") is True and proc is not None and
                     type(proc.returncode) is int,"ORIGINAL_NATIVE_TERMINATION_BEFORE_READ")
                size=record["byte_length"];reader=frame.f_locals
                need(type(size) is int and 0<size<=231296 and local.get("size")==size and
                     reader.get("path")==record["path"] and reader.get("limit")==max(1,size) and
                     reader.get("dir_fd") is None,"ORIGINAL_EXACT_STABLE_READ_ARGUMENTS")
                path=Path(record["path"]);directory=Path(local["directory"])
                need(path.is_absolute() and path.parent==directory and directory.is_absolute(),
                     "OWNED_TEMPORARY_BACKING_PATH")
                pair=(index,record["argument"])
                need(not any((r["case"],r["argument"])==pair for r in self.pending[role]) and
                     len(self.pending[role])<6 and c["backing_read_entry_attempts"]<=12,
                     "ONE_READ_PER_ORIGINAL_BACKING")
                state.update(accepted=True,role=role,index=index,shape=shape,path=str(path),
                             returncode=proc.returncode)
            except BaseException:
                self.b.unknown=True;raise
            return
        state=self.read_frames.get(id(frame))
        if state is None:return
        c=self.b.target_counts;c["backing_read_return_events"]+=1;state["returned"]=True
        try:
            need(state["accepted"] is True and type(arg) is bytes,"RAW_READ_RETURNED_BYTES")
            shape=state["shape"];size=shape["byte_length"]
            before=frame.f_locals.get("before");after=frame.f_locals.get("after")
            need(len(arg)==size and before is not None and after is not None and
                 regular_identity(before)==regular_identity(after) and
                 regular_identity(before)[2]==size,"ORIGINAL_STABLE_READ_IDENTITY")
            role=state["role"];self.pending_bytes[role]+=len(arg)
            need(self.pending_bytes[role]<=MAX_ROLE_BYTES,"BOUNDED_RAW_BYTES_PENDING_RETURN")
            self.pending[role].append({"case":state["index"],**shape,"original_path":state["path"],
                 "original_file_identity":list(regular_identity(before)),
                 "native_child_returncode":state["returncode"],"data":arg})
            c["backing_read_bytes_returned"]+=len(arg);c["backing_reads_accepted"]+=1
            self.read_frames.pop(id(frame))
        except BaseException:
            self.b.unknown=True;raise

    def _commit_raw(self,role):
        for row in self.pending[role]:
            key=(row["case"],row["argument"])
            if any((x["case"],x["argument"])==key for x in self.raw_files[role]):continue
            self.b.due();self.b.target_counts["backing_snapshot_attempts"]+=1
            path=self.b.out/"raw_native"/role/("%02d_arg%d.bin"%key)
            raw=row["data"];descriptor=create(path,raw)
            self.b.target_counts["backing_snapshots_fsynced"]+=1
            self.b.target_counts["backing_bytes_fsynced"]+=len(raw)
            saved={k:v for k,v in row.items() if k!="data"};saved["artifact"]=descriptor
            saved["observation"]={"argument":row["argument"],"kind":row["kind"],
                                  "byte_length":len(raw),"sha256":sha(raw)}
            self.raw_files[role].append(saved)
        if self.pending[role]:
            self.b.write_json("RAW_NATIVE_%s_INDEX.private.json"%role.upper(),{
              "schema":"hepta.original379.native-backing-custody.v1","role":role,
              "files":self.raw_files[role],"full_data_origin":"original_stable_read_return_bytes",
              "additional_native_or_buffer_reads":0,"durable_completed_files":len(self.raw_files[role]),
              "in_memory_returned_bytes":self.pending_bytes[role],
              "all_three_real_outputs_have_full_independent_oracles":True})

    def _commit_streams(self,frame,active):
        values={}
        for label,cap in (("stdout",MAX_STDOUT),("stderr",MAX_STDERR)):
            raw=frame.f_locals.get(label)
            if type(raw) is not bytes:
                values[label]={"available":False,"bytes_not_inferred":True};continue
            self.b.target_counts["raw_stream_snapshot_attempts"]+=1
            saved=raw[:cap];complete=len(raw)<=cap
            name="RAW_%s_%s.%s"%(active["kind"].upper(),active["role"].upper(),label)
            descriptor=create(self.b.out/name,saved)
            self.b.target_counts["raw_stream_snapshots_fsynced"]+=1
            self.b.target_counts["raw_stream_complete_files" if complete else "raw_stream_prefix_only_files"]+=1
            values[label]={"available":True,"full_bytes":len(raw),"full_sha256":sha(raw),
              "artifact":descriptor,"complete":complete,"bounded_prefix_only":not complete}
        self.stream_files[active["kind"]+":"+active["role"]]=values

    def returned(self,frame,arg):
        active=self.b.active_frames.get(id(frame))
        if active is None:return
        self.b.target_counts["raw_runner_return_events_observed"]+=1
        try:
            self.b.target_counts["raw_return_snapshot_attempts"]+=1
            descriptor=self.b.write_json("PREVALIDATION_%s_%s_RETURN.private.json"%
                (active["kind"].upper(),active["role"].upper()),arg)
            self.b.target_counts["raw_return_snapshots_fsynced"]+=1
            self.prevalidation_returns[active["kind"]+":"+active["role"]]=descriptor
            self._commit_streams(frame,active)
            if active["kind"]=="native":self._commit_raw(active["role"])
            super().returned(frame,arg)
        except BaseException:
            self.b.unknown=True;raise

    def join_measurements(self,value):
        inherited=super().join_measurements(value)
        need(not self.read_frames,"NO_UNFINISHED_ORIGINAL_BACKING_READ")
        count=0;byte_count=0
        for role in ("baseline","candidate"):
            rows=self.raw_files[role]
            need(len(rows)==6 and self.pending_bytes[role]==MAX_ROLE_BYTES,"ALL_6_NATIVE_BACKINGS")
            saved={(r["case"],r["argument"]):r for r in rows}
            normal=value["native_runs"][role]["normal"];snapshots=normal.get("buffer_snapshots")
            need(type(snapshots) is list and len(snapshots)==3,"OFFICIAL_FULL_BUFFER_SNAPSHOTS")
            for index,snapshot in enumerate(snapshots):
                need(snapshot["case"]==index,"OFFICIAL_SNAPSHOT_ORDER")
                observations=normal["report"]["observations"][index]["buffers"]
                need(snapshot["buffers"]==observations,"OFFICIAL_PARENT_CHILD_BUFFER_PARITY")
                for observed in observations:
                    record=saved[(index,observed["argument"])]
                    need(record["observation"]==observed and
                         record["artifact"]["bytes"]==observed["byte_length"] and
                         record["artifact"]["sha256"]==observed["sha256"],"RAW_BYTES_EXACT_OFFICIAL_OBSERVATION")
                    count+=1;byte_count+=observed["byte_length"]
        for mode,role in (("reference","baseline"),("reference","candidate"),("native","baseline"),("native","candidate")):
            stream=self.stream_files[mode+":"+role]
            result=(value["reference_runs"][role] if mode=="reference" else value["native_runs"][role]["normal"])
            for label in ("stdout","stderr"):
                row=stream[label]
                need(row["available"] is True and row["complete"] is True and
                     row["artifact"]["sha256"]==result[label+"_sha256"],"FULL_RAW_CHILD_STREAM_IDENTITY")
        c=self.b.target_counts
        need(c["raw_runner_return_events_observed"]==c["raw_return_snapshot_attempts"]==
             c["raw_return_snapshots_fsynced"]==4 and count==12 and byte_count==2280960 and
             c["backing_read_entry_attempts"]==c["backing_read_return_events"]==
             c["backing_reads_accepted"]==c["backing_snapshot_attempts"]==
             c["backing_snapshots_fsynced"]==12 and
             c["backing_read_bytes_returned"]==c["backing_bytes_fsynced"]==2280960 and
             c["raw_stream_snapshot_attempts"]==c["raw_stream_snapshots_fsynced"]==
             c["raw_stream_complete_files"]==8 and c["raw_stream_prefix_only_files"]==0,
             "EXACT_RAW_CUSTODY_COUNTS")
        self.raw_index=self.b.write_json("RAW_CUSTODY_COMPLETE.private.json",self.summary())
        return {"original_return_custody":inherited,"raw_custody":self.summary(),"raw_index":self.raw_index}

    def summary(self):
        base=super().summary()
        base.update({"raw_child_stdout_or_native_output_bytes_claimed":
              all(len(self.raw_files[r])==6 for r in ("baseline","candidate")) and
              len(self.stream_files)==4 and all(x.get("complete") is True
                   for stream in self.stream_files.values() for x in stream.values()),
          "scope":"Original runner returns, child stream bytes and observed native backing bytes; not VM raw memory.",
          "prevalidation_original_returns":self.prevalidation_returns,
          "raw_native_backing_files":self.raw_files,"raw_child_streams":self.stream_files,
          "raw_native_pending_read_bytes":self.pending_bytes,
          "pending_read_frames":[dict(x) for x in self.read_frames.values()],
          "durability_rule":"only saved file descriptors count as durable; pending data may be lost on kill",
          "SDK_source_and_runner_arguments_unchanged":True,"extra_target_calls":0,
          "raw_VM_memory_buffers_claimed":False,
          "runner_wall_excludes_after_return_custody_fsync":True,
          "all_custody_charged_to_unchanged_absolute_owner_deadline":True})
        return base
