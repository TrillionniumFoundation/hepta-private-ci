"""Source-only indexed-reader qualification utilities; Python standard library."""
import ast
import bisect
import dataclasses
import gc
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import time
import types
import zipfile

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def sha(body):
    return hashlib.sha256(body).hexdigest()

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()

OUTPUT_ROOT=None

def configure_output_root(root):
    global OUTPUT_ROOT
    OUTPUT_ROOT=root.resolve()
    need(OUTPUT_ROOT.is_dir(),"existing owned output root")
    output_space(0)

def output_space(additional):
    need(OUTPUT_ROOT is not None,"configured output root")
    volume=os.statvfs(OUTPUT_ROOT)
    need(volume.f_bavail*volume.f_frsize>=(1<<30)+additional,"retain current 1GiB available space")
    paths=list(OUTPUT_ROOT.rglob("*"))
    need(not any(p.is_symlink() for p in paths),"no output symlinks")
    total=sum(p.stat().st_size for p in paths if p.is_file())
    need(total+additional<=(40<<20),"40MiB owned output write bound")

def save(path, body):
    need(OUTPUT_ROOT is not None and path.is_relative_to(OUTPUT_ROOT),"owned output path")
    output_space(len(body))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    output_space(0)

def load_source(root, path, name, inputs, package=False):
    body=(root/path).read_bytes()
    wanted=next(i for i in inputs if i["path"]==path)
    need(len(body)==wanted["bytes"] and sha(body)==wanted["sha256"], "source pin "+path)
    module=types.ModuleType(name)
    module.__file__=str(root/path)
    module.__package__=name if package else name.rpartition(".")[0]
    if package:
        module.__path__=[str((root/path).parent)]
    sys.modules[name]=module
    exec(compile(body,module.__file__,"exec"),module.__dict__)
    return module

def npy(dtype, count, payload):
    fields={"descr":dtype,"fortran_order":False,"shape":(count,)}
    header=repr(fields).encode("ascii")
    header+=b" "*((-10-len(header)-1)%64)+b"\n"
    return b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+payload

def author_fixture(m):
    metadata=('{"fixture":"indexed-reader-r1","chunks":%d}'%m).encode()
    payloads={"metadata":metadata,
              "weights64":b"".join(struct.pack("<Q",0x3ff0000000000000+i) for i in range(m)),
              "weights32":b"".join(struct.pack("<I",0x3f800000+i) for i in range(2*m))}
    rows=[("metadata","|u1",len(metadata)),("weights64","<f8",m),("weights32","<f4",2*m)]
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
        for name,dtype,count in rows:
            info=zipfile.ZipInfo(name+".npy",(1980,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100600<<16
            archive.writestr(info,npy(dtype,count,payloads[name]))
    return stream.getvalue(),payloads

def normalized(answer):
    result={f.name:getattr(answer,f.name) for f in dataclasses.fields(answer) if f.name!="data"}
    result["data_hex"]=answer.data.hex()
    return json.loads(json.dumps(result,allow_nan=False))
def trace_slice(reader, array_name, start, count, kind):
    method=type(reader)._slice
    tree=ast.parse(Path(method.__code__.co_filename).read_bytes())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="TypedChunkReader")
    fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=="_slice")
    if kind=="R0":
        matches=[n for n in ast.walk(fn) if isinstance(n,ast.Assign) and
                 isinstance(n.targets[0],ast.Tuple) and
                 [x.id for x in n.targets[0].elts]==["lo","hi"]]
    else:
        matches=[n for n in ast.walk(fn) if isinstance(n,ast.Assign) and
                 isinstance(n.targets[0],ast.Name) and n.targets[0].id=="entry"]
    need(len(matches)==1 and fn.lineno==method.__code__.co_firstlineno,"frozen trace anchor")
    anchor=matches[0].lineno
    observed={"entry_visits":0,"bisect_calls":0,"anchor_line":anchor}
    def trace(frame,event,arg):
        if frame.f_code is method.__code__ and event=="line" and frame.f_lineno==anchor:
            observed["entry_visits"]+=1
        return trace
    def profile(frame,event,arg):
        if frame.f_code is method.__code__ and event=="c_call" and arg is bisect.bisect_right:
            observed["bisect_calls"]+=1
    need(sys.gettrace() is None and sys.getprofile() is None,"no preexisting instrumentation")
    try:
        sys.settrace(trace)
        sys.setprofile(profile)
        answer=reader.read_slice(array_name,start,count)
    finally:
        sys.settrace(None)
        sys.setprofile(None)
    observed["internal_offset_probes"]="not measured; logarithmic bound is analytical"
    return answer,observed

def retained_index_bytes(reader,kind):
    if kind=="R0":
        return dict(retained_index_container_bytes=0,scope="R0 has no offset index")
    proxy=reader._offsets
    mappings=[x for x in gc.get_referents(proxy) if type(x) is dict]
    need(len(mappings)==1,"one underlying index dictionary")
    mapping=mappings[0]
    need(set(mapping)==set(reader.array_names),"index array names")
    for name,offsets in mapping.items():
        chunks=reader._arrays[name].chunks
        need(type(offsets) is tuple and len(offsets)==len(chunks) and
             all(value is chunk.offset for value,chunk in zip(offsets,chunks)),
             "immutable offsets share existing integer objects")
    components=dict(proxy=sys.getsizeof(proxy),mapping=sys.getsizeof(mapping),
                    tuples=sum(sys.getsizeof(v) for v in mapping.values()))
    return dict(components=components,retained_index_container_bytes=sum(components.values()),
                scope="Shallow retained new index containers only; not allocator/peak RSS/process RAM delta.")
class Harness:
    def __init__(self,out,modules,oracle,limits):
        self.out,self.modules,self.oracle,self.limits=out,modules,oracle,limits
        self.events,self.provider_events,self.live=[],[],[]
        self.counts=dict(publisher_attempts=0,publisher_returns=0,constructor_attempts=0,
                        constructor_returns=0,read_attempts=0,read_returns=0,
                        statistics_calls=0,close_calls=0,provider_calls=0,provider_bytes=0)
        self.checks=0
    def event(self,kind,**fields):
        raw=json.dumps(dict(sequence=len(self.events)+1,kind=kind,**fields),
                       sort_keys=True,allow_nan=False)
        self.events.append(json.loads(raw))
    def check(self,name,condition,**details):
        self.checks+=1
        self.event("check",name=name,passed=bool(condition),**details)
        need(condition,name)
    def make(self,kind,label,fixture,available=None,cache_bytes=64<<20):
        events=[]
        available=fixture["blocks"] if available is None else available
        def fetch(identity,size):
            self.counts["provider_calls"]+=1
            need(self.counts["provider_calls"]<=self.limits["max_provider_calls"],"provider call budget")
            if identity not in available:
                row=dict(sha256=identity,requested_bytes=size,outcome="FileNotFoundError")
                events.append(row)
                self.provider_events.append(dict(reader=label,**row))
                raise FileNotFoundError(identity)
            body=available[identity]
            self.counts["provider_bytes"]+=len(body)
            need(self.counts["provider_bytes"]<=self.limits["max_provider_bytes"],"provider byte budget")
            row=dict(sha256=identity,requested_bytes=size,outcome="bytes",
                     returned_bytes=len(body),returned_sha256=sha(body))
            events.append(row)
            self.provider_events.append(dict(reader=label,**row))
            return body
        self.counts["constructor_attempts"]+=1
        need(sys.gettrace() is None and sys.getprofile() is None,"constructor instrumentation disabled")
        manifest_identity=sha(fixture["manifest"])
        npz_identity=sha(fixture["raw"])
        start=time.perf_counter_ns()
        reader=self.modules[kind].TypedChunkReader(
            fixture["manifest"],expected_manifest_sha256=manifest_identity,
            expected_npz_sha256=npz_identity,fetch=fetch,cache_bytes=cache_bytes)
        elapsed=time.perf_counter_ns()-start
        self.counts["constructor_returns"]+=1
        pack=dict(reader=reader,kind=kind,label=label,fixture=fixture,provider_events=events,
                  available=available,constructor_ns=elapsed)
        self.live.append(pack)
        memory=retained_index_bytes(reader,kind)
        self.event("constructor_returned",kind_name=kind,label=label,elapsed_ns=elapsed,
                   index_memory=memory,cache_bytes=cache_bytes)
        return pack
    def capture_returns(self,pack,name,start,count,answers):
        self.counts["read_returns"]+=len(answers)
        values,capture_error=[],None
        for position,answer in enumerate(answers):
            try:
                value=normalized(answer)
                self.event("read_returned",label=pack["label"],array=name,start=start,count=count,
                           value=value)
                values.append(value)
            except BaseException as exc:
                self.event("read_return_capture_failed",label=pack["label"],array=name,
                           start=start,count=count,position=position,
                           original_type=type(answer).__qualname__,original_repr=repr(answer),
                           failure_type=type(exc).__name__,failure_message=str(exc))
                values.append(None)
                if capture_error is None:
                    capture_error=exc
        if capture_error is not None:
            raise capture_error
        return values
    def verify_returned(self,pack,name,start,count,answer):
        expected=self.oracle.expected(name,pack["fixture"]["m"],start,count)
        dtype,n,width=self.oracle.layout(name,pack["fixture"]["m"])
        self.check(pack["label"]+" result",answer.data==expected and answer.dtype==dtype and
                   answer.array_shape==(n,) and answer.start==start and answer.count==count and
                   answer.manifest_sha256==sha(pack["fixture"]["manifest"]) and
                   answer.npz_sha256==sha(pack["fixture"]["raw"]) and
                   answer.selected_chunk_sha256==self.oracle.selected_ids(
                       name,pack["fixture"]["m"],start,count,8) and
                   answer.verification_scope=="selected-typed-payload-chunks")
    def returned(self,pack,name,start,count,answer):
        values=self.capture_returns(pack,name,start,count,[answer])
        self.verify_returned(pack,name,start,count,answer)
        return values[0]
    def read(self,pack,name,start,count,trace=False):
        self.counts["read_attempts"]+=1
        try:
            if trace:
                answer,observed=trace_slice(pack["reader"],name,start,count,pack["kind"])
            else:
                answer=pack["reader"].read_slice(name,start,count)
                observed=None
        except BaseException as exc:
            self.event("read_failed",label=pack["label"],array=name,start=start,count=count,
                       type=type(exc).__name__,message=str(exc))
            raise
        value=self.returned(pack,name,start,count,answer)
        return (value,observed) if trace else value
    def reject(self,pack,name,start,count,expected_type):
        try:
            self.read(pack,name,start,count)
        except BaseException as exc:
            self.check(pack["label"]+" exact rejection",type(exc) is expected_type)
            return dict(type=type(exc).__name__,message=str(exc))
        raise AssertionError("required rejection did not occur")
    def stats(self,pack):
        self.counts["statistics_calls"]+=1
        state=pack["reader"].statistics()
        snapshot=json.loads(json.dumps(state,sort_keys=True))
        self.event("statistics_returned",label=pack["label"],state=snapshot)
        return snapshot
    def close(self,pack):
        self.counts["close_calls"]+=1
        pack["reader"].close()
        self.live.remove(pack)
        self.event("close_returned",label=pack["label"])
    def timed_reads(self,pack,count=64):
        need(sys.gettrace() is None and sys.getprofile() is None,"timing instrumentation disabled")
        answers,attempts,error=[],0,None
        scalar=pack["fixture"]["m"]-1
        started=time.perf_counter_ns()
        for _ in range(count):
            attempts+=1
            try:
                answers.append(pack["reader"].read_slice("weights64",scalar,1))
            except BaseException as exc:
                error=exc
                break
        elapsed=time.perf_counter_ns()-started
        self.counts["read_attempts"]+=attempts
        self.event("timed_batch",label=pack["label"],elapsed_ns=elapsed,
                   attempted=attempts,returned=len(answers),logging_inside_timing=False,
                   included_overhead="Python loop, local attempt counter, result-list append and two clocks")
        if error is not None:
            self.event("timed_batch_failure",label=pack["label"],
                       type=type(error).__name__,message=str(error))
        values=self.capture_returns(pack,"weights64",scalar,1,answers)
        if error is not None:
            raise error
        need(len(values)==count,"complete fixed timed batch")
        for answer in answers:
            self.verify_returned(pack,"weights64",scalar,1,answer)
        return elapsed,values
    def cleanup(self):
        failures=[]
        for pack in list(self.live):
            try:
                self.close(pack)
            except BaseException as exc:
                failures.append(dict(type=type(exc).__name__,message=str(exc)))
        return failures
    def finish(self,summary):
        summary.update(checks=self.checks,counts=dict(self.counts),
                       live_readers=len(self.live),event_count=len(self.events),
                       provider_event_count=len(self.provider_events))
        save(self.out/"SUMMARY.json",encode(summary))
        save(self.out/"CALLS.json",encode(self.events))
        lines=b"".join((json.dumps(e,sort_keys=True,allow_nan=False)+"\n").encode()
                       for e in self.events)
        save(self.out/"CALLS.jsonl",lines)
        save(self.out/"PROVIDER_EVENTS.json.gz",gzip.compress(encode(self.provider_events),
                                                            compresslevel=1,mtime=0))
        return summary
