"""Fixed eight-group source-only qualification. Execute only through approved runner."""
from pathlib import Path
import copy
import hashlib
import json
import os
import struct
import sys
import threading
import traceback
import types

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def save(path, value):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(value if type(value) is bytes else encoded(value))
        f.flush();os.fsync(f.fileno())

def load_source(name, path, digest):
    data=Path(path).read_bytes()
    need(sha(data)==digest,"source pin "+name)
    module=types.ModuleType(name)
    module.__file__=str(path)
    sys.modules[name]=module
    exec(compile(data,str(path),"exec"),module.__dict__)
    return module

class Journal:
    def __init__(self,out):
        self.out=out;self.events=[];self.sequence=0
        self.counts=dict(constructor_attempts=0,constructor_successes=0,
                         read_attempts=0,read_successes=0,software_fetch_calls=0)
    def event(self,kind,**data):
        self.sequence+=1
        row=dict(sequence=self.sequence,kind=kind,**data)
        self.events.append(row)
        with (self.out/"CALLS.jsonl").open("ab") as f:
            f.write((json.dumps(row,sort_keys=True,allow_nan=False)+"\n").encode())
            f.flush();os.fsync(f.fileno())
        return row
    def check(self,name,ok,**details):
        self.event("check",name=name,passed=bool(ok),**details)
        need(ok,name)

class Harness:
    def __init__(self,out,original,candidate,oracle,np):
        self.out=out;self.original=original;self.candidate=candidate
        self.oracle=oracle;self.np=np;self.j=Journal(out);self.read_id=0;self.live=[];self.identities={}
        self.j.counts.update(statistics_calls=0,close_calls=0,writer_calls=0,
            original_reader_constructors=0,explicit_full_verifications=0)
    def fail(self,label,call,error,contains=None):
        try: call()
        except error as exc:
            self.j.check(label,contains is None or contains in str(exc),
                exception_type=type(exc).__name__,message=str(exc))
            return
        raise AssertionError(label+" did not reject")
    def make(self,label,data,fetch,cache=4096,expected=None):
        self.j.counts["constructor_attempts"]+=1
        self.j.event("constructor_started",label=label,manifest_sha256=sha(data))
        def provider(cid,size):
            self.j.counts["software_fetch_calls"]+=1
            self.j.event("fetch_started",reader=label,sha256=cid,exact_bytes=size)
            try: value=fetch(cid,size)
            except BaseException as exc:
                self.j.event("fetch_failed",reader=label,type=type(exc).__name__,message=str(exc))
                raise
            self.j.event("fetch_returned",reader=label,type=type(value).__name__,
                bytes=len(value) if isinstance(value,(bytes,bytearray)) else None)
            return value
        try:
            value=self.candidate.PinnedSliceReader(data,
                expected_manifest_sha256=expected or sha(data),fetch=provider,
                cache_bytes=cache,max_slice_scalars=6000)
        except BaseException as exc:
            self.j.event("constructor_failed",label=label,type=type(exc).__name__,message=str(exc))
            raise
        self.j.counts["constructor_successes"]+=1
        self.j.event("constructor_returned",label=label)
        self.j.check(label+" fixed identity",value.manifest_sha256==(expected or sha(data)))
        self.live.append(value)
        self.identities[value]=expected or sha(data)
        return value

    def read(self,label,reader,name,start,count,expected=None):
        self.j.counts["read_attempts"]+=1;self.read_id+=1
        call=self.read_id
        self.j.event("read_started",label=label,call=call,tensor=name,start=start,count=count)
        try: result=reader.read_slice(name,start,count)
        except BaseException as exc:
            self.j.event("read_failed",label=label,call=call,type=type(exc).__name__,message=str(exc))
            raise
        self.j.counts["read_successes"]+=1
        body=result.values.tobytes()
        save(self.out/("READ_%03d.bin"%call),body)
        self.j.check(label+" bytes",expected is not None and body==expected,
            actual_sha256=sha(body),expected_sha256=sha(expected or b""))
        self.j.check(label+" receipt",result.tensor==name and result.start==start
            and result.count==count and result.verification_scope=="selected-chunks"
            and result.manifest_sha256==self.identities[reader]
            and result.values.dtype==self.original.DTYPE and result.values.shape==(count,))
        self.j.event("read_returned",label=label,call=call,bytes=len(body),
            manifest_sha256=result.manifest_sha256,
            selected=list(result.selected_chunk_sha256),
            provider_calls=result.provider_calls,
            verified=result.newly_verified_bytes,hits=result.cache_hit_bytes)
        return result
    def stats(self,label,reader):
        self.j.counts["statistics_calls"]+=1
        try: value=reader.statistics()
        except BaseException as exc:
            self.j.event("statistics_failed",label=label,type=type(exc).__name__)
            raise
        self.j.event("statistics_returned",label=label,value=value)
        return value
    def close(self,label,reader):
        self.j.counts["close_calls"]+=1
        try: reader.close()
        except BaseException as exc:
            self.j.event("close_failed",label=label,type=type(exc).__name__)
            raise
        self.j.event("close_returned",label=label)
        if reader in self.live: self.live.remove(reader)

def tensor(m,name):
    return next(t for t in m["tensors"] if t["name"]==name)

def project(h,label,expected,shapes=None):
    path=h.out/label
    specs=[h.original.TensorSpec(name,(shapes or {}).get(name,(len(body)//4,)),
               assignment="fixed-software-qualification") for name,body in expected.items()]
    h.j.counts["writer_calls"]+=1
    h.original.write_checkpoint(path,specs,
        lambda spec,start,count:h.np.frombuffer(expected[spec.name],
            dtype=h.original.DTYPE,count=count,offset=start*4),max_chunk_bytes=1024)
    data=(path/"manifest.json").read_bytes();m=json.loads(data)
    bodies={c["sha256"]:(path/c["file"]).read_bytes()
            for t in m["tensors"] for c in t["chunks"]}
    facts=h.oracle.projection(m,bodies,expected)
    save(h.out/(label+"_ORACLE.json"),facts)
    return path,data,m,bodies

def group1(h,fixture,expected):
    path,data,m,bodies=fixture
    c=tensor(m,"small64")["chunks"][0]
    allowed={c["sha256"]:bodies[c["sha256"]]}
    r=h.make("g1",data,lambda cid,n:allowed[cid])
    s=h.stats("g1 initial",r)
    h.j.check("constructor zero fetch",s["provider_calls"]==0 and s["cached_bytes"]==0)
    s["provider_calls"]=999
    h.j.check("statistics copy",h.stats("g1 stats copy",r)["provider_calls"]==0)
    a=h.read("g1 first",r,"small64",0,16,expected["small64"][:64])
    h.j.check("selected only",a.provider_calls==1 and a.manifest_sha256==sha(data))
    a.values[0]=123
    b=h.read("g1 cached",r,"small64",0,16,expected["small64"][:64])
    h.j.check("cache hit",b.provider_calls==0 and b.cache_hit_bytes==c["file_bytes"])
    h.fail("identity readonly",lambda:setattr(r,"manifest_sha256","0"*64),AttributeError)
    h.close("g1 close",r)
    h.fail("closed read",lambda:h.read("g1 closed",r,"small64",0,1),
           h.candidate.SliceError,"closed")
    s=h.stats("g1 closed stats",r)
    h.j.check("closed cache empty",s["closed"] and s["cached_bytes"]==0)

def group2(h,fixture,expected):
    _,data,m,bodies=fixture
    h.j.check("fixed writer partition",len(tensor(m,"span6000")["chunks"])==27
              and tensor(m,"span6000")["chunks"][0]["count"]==224)
    r=h.make("g2",data,lambda cid,n:bodies[cid],cache=1024)
    for label,name,start,count in [
        ("cross","span6000",220,10),("full","span6000",0,6000),
        ("empty-end","span6000",6000,0),("small","small64",0,1),
        ("cold","cold128",0,1),("small-hit","small64",0,1),
        ("evict","span6000",0,1)]:
        ans=h.read("g2 "+label,r,name,start,count,expected[name][4*start:4*(start+count)])
        s=h.stats("g2 "+label,r)
        h.j.check("g2 cache cap "+label,0<=s["cached_bytes"]<=1024)
        if label in {"empty-end","small-hit"}:
            h.j.check("g2 zero fetch "+label,ans.provider_calls==0)
    h.close("g2 close",r)
    observe_original_constructor(h,fixture)

def group3(h,fixture,expected):
    _,data,m,bodies=fixture
    fetch=lambda cid,n:bodies[cid]
    h.fail("wrong manifest pin",
        lambda:h.make("g3 pin",data,fetch,expected="0"*64),h.candidate.SliceError)
    duplicate=b'{"schema":'+json.dumps(m["schema"]).encode()+b','+data.lstrip()[1:]
    h.fail("duplicate JSON",
        lambda:h.make("g3 duplicate",duplicate,fetch),h.candidate.SliceError)
    r=h.make("g3 range",data,fetch)
    for label,name,start,count in [
        ("bool-start","small64",True,1),("bool-count","small64",0,False),
        ("negative-start","small64",-1,1),("negative-count","small64",0,-1),
        ("start-past","small64",65,0),("end-past","small64",63,2),
        ("unknown-name","missing",0,1)]:
        h.fail("g3 "+label,lambda name=name,start=start,count=count,label=label:
            h.read("g3 "+label,r,name,start,count),h.candidate.SliceError)
    s=h.stats("g3 rejected",r)
    h.j.check("bad ranges unaccepted",s["accepted_requests"]==0 and s["provider_calls"]==0)
    h.close("g3 close",r)

def group4(h,fixture,expected):
    _,data,m,bodies=fixture
    c=tensor(m,"small64")["chunks"][0];body=bodies[c["sha256"]]
    variants=[("missing",None,OSError,0),("short",body[:-1],h.candidate.SliceError,len(body)-1),
        ("long",body+b"x",h.candidate.SliceError,len(body)+1),
        ("wrong",bytes([body[0]^1])+body[1:],h.candidate.SliceError,len(body)),
        ("mutable",bytearray(body),h.candidate.SliceError,0)]
    for label,value,error,received in variants:
        def fetch(cid,n,value=value):
            if value is None: raise OSError("fixed software missing chunk")
            return value
        r=h.make("g4 "+label,data,fetch)
        h.fail("g4 "+label,lambda:h.read("g4 "+label,r,"small64",0,1),error)
        s=h.stats("g4 "+label,r)
        h.j.check("g4 costs "+label,s["accepted_requests"]==1
            and s["failed_requests"]==1 and s["successful_requests"]==0
            and s["provider_calls"]==1 and s["received_immutable_bytes"]==received
            and s["newly_verified_bytes"]==0 and s["cached_bytes"]==0)
        h.close("g4 "+label,r)

def group5(h,fixture,expected):
    path,data,m,bodies=fixture
    base=tensor(m,"small64")["chunks"][0];body=bodies[base["sha256"]]
    for label in ["header","finite","nonzero","aggregate"]:
        variant=copy.deepcopy(m);t=tensor(variant,"small64");c=t["chunks"][0]
        local=dict(bodies);changed=body
        if label=="header": changed=bytes([body[0]^1])+body[1:]
        elif label=="finite":
            offset=h.oracle.npy(body)["offset"]
            changed=body[:offset]+struct.pack("<I",0x7f800000)+body[offset+4:]
        elif label=="nonzero":
            c["nonzero"]+=1;t["nonzero"]+=1
            variant["counts"]["nonzero_parameter_scalars"]+=1
        else: t["payload_sha256"]="0"*64
        c["sha256"]=sha(changed);local[c["sha256"]]=changed
        changed_manifest=encoded(variant)
        r=h.make("g5 "+label,changed_manifest,lambda cid,n:local[cid])
        if label!="aggregate":
            h.fail("g5 "+label,lambda:h.read("g5 "+label,r,"small64",0,1),
                h.candidate.SliceError)
            s=h.stats("g5 "+label,r)
            h.j.check("g5 not verified "+label,s["newly_verified_bytes"]==0)
        else:
            h.read("g5 partial aggregate",r,"small64",0,1,expected["small64"][:4])
            dest=h.out/"aggregate-negative"
            dest.mkdir()
            save(dest/"manifest.json",changed_manifest)
            for source in path.glob("chunk_*.npy"):
                save(dest/source.name,source.read_bytes())
            h.j.counts["explicit_full_verifications"]+=1
            h.fail("full verifier rejects bad aggregate",
                lambda:h.original.verify_checkpoint(dest),h.original.ArtifactError,
                "tensor payload SHA256 mismatch")
        h.close("g5 "+label,r)

def group6(h,fixture,expected):
    _,data,m,bodies=fixture
    chunks=tensor(m,"span6000")["chunks"]
    denied=chunks[1]["sha256"];state={"repaired":False}
    def fetch(cid,n):
        if cid==denied and not state["repaired"]:
            raise OSError("fixed second chunk missing")
        return bodies[cid]
    r=h.make("g6",data,fetch)
    h.fail("g6 late failure",lambda:h.read("g6 first",r,"span6000",220,10),OSError)
    s=h.stats("g6 failed",r)
    h.j.check("g6 retained first",s["accepted_requests"]==1
        and s["failed_requests"]==1 and s["provider_calls"]==2
        and s["newly_verified_bytes"]==1024 and s["cached_bytes"]==1024)
    state["repaired"]=True
    a=h.read("g6 explicit repaired call",r,"span6000",220,10,
        expected["span6000"][880:920])
    s=h.stats("g6 success",r)
    h.j.check("g6 only missing fetched",a.provider_calls==1 and a.cache_hit_bytes==1024
        and s["accepted_requests"]==2 and s["successful_requests"]==1
        and s["failed_requests"]==1 and s["provider_calls"]==3
        and s["newly_verified_bytes"]==2048 and s["cache_hit_bytes"]==1024)
    h.close("g6 close",r)

def group7(h,fixture,expected):
    _,data,m,bodies=fixture
    for mode in ["same-thread","cross-thread"]:
        box={};threads=[];errors=[];state={"entered":False,"complete":False}
        def callback():
            try:
                r=box["reader"]
                h.fail("g7 "+mode+" read",
                    lambda:h.read("g7 nested "+mode,r,"small64",0,1),
                    h.candidate.SliceError,"already in use")
                h.fail("g7 "+mode+" statistics",
                    lambda:h.stats("g7 nested "+mode,r),
                    h.candidate.SliceError,"already in use")
                h.fail("g7 "+mode+" close",
                    lambda:h.close("g7 nested "+mode,r),
                    h.candidate.SliceError,"already in use")
                state["complete"]=True
            except BaseException as exc:
                errors.append({"type":type(exc).__name__,"message":str(exc)})
        def fetch(cid,n):
            if state["entered"]: raise RuntimeError("unexpected recursive software fetch")
            state["entered"]=True
            if mode=="same-thread": callback()
            else:
                thread=threading.Thread(target=callback,name="r2-fixed-reentry",daemon=True)
                threads.append(thread);thread.start();thread.join(timeout=1.0)
                need(not thread.is_alive(),"cross-thread callback did not finish")
            need(state["complete"] and not errors,"callback controls failed")
            return bodies[cid]
        r=h.make("g7 "+mode,data,fetch)
        box["reader"]=r
        try:
            h.read("g7 outer "+mode,r,"small64",0,1,expected["small64"][:4])
        finally:
            for thread in threads: thread.join(timeout=1.0)
            h.j.event("test_threads",mode=mode,created=len(threads),
                remaining=[t.name for t in threads if t.is_alive()],errors=errors)
        h.j.check("g7 complete "+mode,state["complete"] and not errors
            and all(not t.is_alive() for t in threads))
        h.close("g7 "+mode,r)

def group8(h,root):
    old,new,identities=h.oracle.models(root/"inputs/MODEL0.npz",root/"inputs/MODEL1.npz")
    save(h.out/"RETAINED_PARAMETER_IDENTITIES.json",identities)
    projections=[]
    for label,body in [("readout0",old),("readout1",new)]:
        fixture=project(h,label,{"readout":body},{"readout":(28,71)})
        projections.append(fixture)
        _,data,m,bodies=fixture
        h.j.check(label+" nine chunks",len(tensor(m,"readout")["chunks"])==9)
        r=h.make("g8 "+label,data,lambda cid,n:bodies[cid])
        h.read("g8 "+label,r,"readout",0,1988,body)
        h.close("g8 "+label,r)
    p0,_,m0,_=projections[0];_,data1,m1,_=projections[1]
    old_by_new_id={c["sha256"]:(p0/c["file"]).read_bytes()
                  for c in tensor(m1,"readout")["chunks"]}
    r=h.make("g8 old bytes new manifest",data1,lambda cid,n:old_by_new_id[cid])
    h.fail("old bytes rejected by new manifest",
        lambda:h.read("g8 wrong version",r,"readout",8*71+70,1),
        h.candidate.SliceError,"identity mismatch")
    h.close("g8 wrong version",r)

def observe_original_constructor(h,fixture):
    path,_,m,_=fixture
    original_open=h.original._open_regular
    counts={}
    class Observed:
        def __init__(self,handle,name): self.handle=handle;self.name=name
        def __getattr__(self,name): return getattr(self.handle,name)
        def __enter__(self): self.handle.__enter__();return self
        def __exit__(self,*args): return self.handle.__exit__(*args)
        def read(self,*args):
            data=self.handle.read(*args)
            counts[self.name]=counts.get(self.name,0)+len(data)
            return data
    def traced(path):
        return Observed(original_open(path),Path(path).name)
    h.original._open_regular=traced
    try:
        h.j.counts["original_reader_constructors"]+=1
        reader=h.original.CheckpointReader(path)
        reader.close()
    finally: h.original._open_regular=original_open
    expected={"manifest.json"}|{c["file"] for t in m["tensors"] for c in t["chunks"]}
    h.j.check("original scans all members",set(counts)==expected)
    for name in expected:
        h.j.check("original returned all bytes "+name,counts[name]>=(path/name).stat().st_size)
    save(h.out/"ORIGINAL_CONSTRUCTOR_READ_OBSERVATION.json",
         dict(read_returned_bytes=counts,total=sum(counts.values()),
              scope="Python read() returned bytes, not disk or network wire",
              wrapped_function_restored=h.original._open_regular is original_open))

def run(root,out,plan):
    import numpy as np
    need(np.__version__=="2.3.5","NumPy exact version")
    pins={x["path"]:x["sha256"] for x in plan["inputs"]}
    for name in ["tools","tools.hcsn","tools.hcsn.foundation_20261227"]:
        need(name not in sys.modules,"fresh original module namespace")
        module=types.ModuleType(name);module.__path__=[];sys.modules[name]=module
        if "." in name:
            parent,short=name.rsplit(".",1);setattr(sys.modules[parent],short,module)
    original=load_source("tools.hcsn.foundation_20261227.artifacts",
                         root/"source/artifacts.py",pins["source/artifacts.py"])
    sys.modules["tools.hcsn.foundation_20261227"].artifacts=original
    candidate=load_source("pinned_reader_r2_under_test",root/"source/reader.py",
                          pins["source/reader.py"])
    oracle=load_source("independent_byte_oracle_r2",root/"independent_byte_oracle_r2.py",
                       pins["independent_byte_oracle_r2.py"])
    out.mkdir()
    h=Harness(out,original,candidate,oracle,np)
    expected=oracle.synthetic()
    for name,body in expected.items(): save(out/(name+"_EXPECTED_F32.bin"),body)
    failure=None
    try:
        fixture=project(h,"synthetic",expected)
        groups=[group1,group2,group3,group4,group5,group6,group7]
        for index,group in enumerate(groups,1):
            h.j.event("group_started",group=index)
            group(h,fixture,expected)
            h.j.event("group_passed",group=index)
        h.j.event("group_started",group=8)
        group8(h,root);h.j.event("group_passed",group=8)
        required={"constructor_attempts":20,"constructor_successes":18,
                  "read_attempts":35,"read_successes":15,"software_fetch_calls":66,
                  "writer_calls":3,"original_reader_constructors":1,
                  "explicit_full_verifications":1}
        h.j.check("fixed direct call counts",
                  all(h.j.counts[k]==v for k,v in required.items()),
                  expected=required,actual=h.j.counts)
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),
                 "traceback":traceback.format_exc()}
        raise
    finally:
        cleanup=[]
        for reader in list(h.live):
            try: h.close("final owned reader cleanup",reader)
            except BaseException as exc: cleanup.append(type(exc).__name__+": "+str(exc))
        remaining=[t.name for t in threading.enumerate() if t is not threading.current_thread()]
        summary=dict(schema="a053.pinned-reader.qualification.r2",
            failure=failure,counts=h.j.counts,groups_passed=sum(
                e["kind"]=="group_passed" for e in h.j.events),
            checks=sum(e["kind"]=="check" for e in h.j.events),
            cleanup_errors=cleanup,remaining_python_threads=remaining,
            real_network_provider_calls=0,model_calls=0,subprocesses_started=0)
        save(out/"SUMMARY.json",summary)
        save(out/"CALLS.json",h.j.events)
        need(not cleanup and not remaining,"owned reader/thread cleanup")
    return summary
