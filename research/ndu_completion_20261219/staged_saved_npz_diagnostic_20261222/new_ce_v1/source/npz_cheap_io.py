"""One diagnostic's create-only JSON files; no subprocess, process owner or provider code."""
import hashlib
import json
import os
from pathlib import Path
from baseline_io import close_preserving
from exact_cost import need

OUTPUT_CAP=32<<20
FILE_CAP=16<<20
LINE_CAP=1<<16
EXPECTED_STREAMS={"7103_k4_NEW_CHEAP_ROWS.jsonl","8207_k5_NEW_CHEAP_ROWS.jsonl",
                  "9301_k4_NEW_CHEAP_ROWS.jsonl","NPZ_MEMBERS.jsonl","PROGRESS.jsonl"}


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


class Outputs:
    def __init__(self,root,reads,checkpoint):
        self.root,self.reads,self.checkpoint=root,reads,checkpoint
        self.active={};self.files={};self.state={};self.state_getters={};self.cleanup_failures=[]
        self.bytes_returned=self.write_calls=self.records=0
        self.invalid_write_returns=[]

    def open_rows(self,name):
        need(name in EXPECTED_STREAMS and name not in self.active and name not in self.files,
             "unique_fixed_new_diagnostic_stream")
        path=self.root/name
        self.active[name]=dict(stream=path.open("xb",buffering=0),bytes=0,records=0,
                               hash=hashlib.sha256(),close_attempted=False)

    def write(self,name,raw):
        self.checkpoint()
        item=self.active[name]
        need(type(raw) is bytes and item["bytes"]+len(raw)<=FILE_CAP
             and self.bytes_returned+len(raw)<=OUTPUT_CAP,"pre_reserved_new_diagnostic_output")
        view=memoryview(raw)
        while view:
            self.write_calls+=1
            count=item["stream"].write(view)
            if type(count) is int and count>0:
                self.bytes_returned+=count;item["bytes"]+=count
            if type(count) is not int or not 0<count<=len(view):
                self.invalid_write_returns.append(dict(name=name,reported=count,requested=len(view)))
                raise ValueError("new_output_write_returned")
            item["hash"].update(bytes(view[:count]))
            view=view[count:]

    def append_row(self,name,record):
        raw=encoded(record)
        need(len(raw)<=LINE_CAP,"bounded_new_diagnostic_JSON_line")
        self.write(name,raw)
        self.active[name]["records"]+=1;self.records+=1

    def finish_volume(self,name):
        self.checkpoint()
        os.fsync(self.active[name]["stream"].fileno())
        self.checkpoint()

    def close_rows(self,name):
        item=self.active[name]
        need(not item["close_attempted"],"new_output_prior_close_incomplete")
        item["close_attempted"]=True
        primary=None
        try:os.fsync(item["stream"].fileno())
        except BaseException as error:primary=error
        cleanup=close_preserving(item["stream"],self.cleanup_failures,"output:"+name)
        if primary is not None:
            if cleanup is not None:primary.add_note(str(self.cleanup_failures[-1]))
            raise primary
        if cleanup is not None:raise cleanup
        expected=dict(bytes=item["bytes"],sha256=item["hash"].hexdigest())
        _,observed=self.reads.read(self.root/name,expected,FILE_CAP)
        self.files[name]=dict(observed,records=item["records"])
        del self.active[name]

    def snapshot(self):
        return dict(self.state,**{key:read() for key,read in self.state_getters.items()})

    def checkpoint_progress(self):
        if "PROGRESS.jsonl" not in self.active:self.open_rows("PROGRESS.jsonl")
        self.append_row("PROGRESS.jsonl",self.snapshot())
        self.finish_volume("PROGRESS.jsonl")

    def save(self,name,value):
        need(type(name) is str and Path(name).name==name and name.endswith(".json")
             and name not in self.active and name not in self.files,"new_owned_JSON_name")
        raw=encoded(value)
        need(len(raw)<=FILE_CAP,"bounded_new_diagnostic_JSON")
        path=self.root/name
        self.active[name]=dict(stream=path.open("xb",buffering=0),bytes=0,records=0,
                               hash=hashlib.sha256(),close_attempted=False)
        self.write(name,raw)
        self.close_rows(name)
        return {k:self.files[name][k] for k in ("bytes","sha256")}

    def close_all(self,primary):
        first=None
        for name in list(self.active):
            try:self.close_rows(name)
            except BaseException as error:
                self.cleanup_failures.append(dict(stage="close_all:"+name,type=type(error).__name__,
                    message=str(error),notes=list(getattr(error,"__notes__",[]))))
                if first is None:first=error
        if self.cleanup_failures:
            chosen=primary if primary is not None else first
            if chosen is not None:chosen.add_note("new_diagnostic_cleanup:"+json.dumps(self.cleanup_failures,sort_keys=True))
        if primary is None and first is not None:raise first

    def inventory(self):
        found={}
        for path in sorted(self.root.iterdir()):
            need(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1,
                 "ordinary_owned_diagnostic_output")
            pin=self.files.get(path.name)
            if pin is not None:
                raw,observed=self.reads.read(path,{k:pin[k] for k in ("bytes","sha256")},FILE_CAP)
                found[path.name]=observed
            else:
                found[path.name]=dict(bytes=path.stat().st_size,complete=False)
        return found

    def report(self):
        return dict(bytes_returned=self.bytes_returned,write_calls=self.write_calls,records=self.records,
            aggregate_cap=OUTPUT_CAP,file_cap=FILE_CAP,line_cap=LINE_CAP,closed_files=self.files,
            unresolved_streams=list(self.active),cleanup_failures=self.cleanup_failures,
            invalid_write_returns=self.invalid_write_returns,
            scope="Actual bytes returned by this process's unbuffered writes; fsync and complete readback required for closed_files.")
