"""Six fixed storage-only groups for the independent bytes extension."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import numpy as np
from n4_retention import Store, encoded, write_complete
from n4_return_pack import MAGIC, PackWriter, compact, content_key, scan_pack, read_record
from n4_return_reader import read_capture, read_captures

CASE_NAMES=("bytes_exact","cross_capture_reuse","mutable_refusal",
            "length_and_kind_refusal","short_bytes_writes","partial_and_fsync")

@dataclass(frozen=True)
class MemoryFixture:
    mode:int
    raw:bytes
    values:tuple
    missing:tuple

def qualify(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    rows=[]
    def before(name):
        write_complete(output/(name+".before.json"),encoded({"case":name}))
    def after(name,detail,passed):
        row={"case":name,"detail":detail,"passed":bool(passed)}
        write_complete(output/(name+".returned.json"),encoded(row));rows.append(row)
        if not passed:raise AssertionError("New storage qualification failed: "+name)
    def refusal(function):
        try:function()
        except (ValueError,TypeError,OSError,FileNotFoundError) as error:
            return {"rejected":True,"type":type(error).__name__,"message":str(error)}
        return {"rejected":False}
    def digest(raw):return hashlib.sha256(raw).hexdigest()

    raw=bytes(range(256))*257+b"\x00\xff"
    def fixture():
        shared=np.array([0.0,-0.0],dtype="<f8")
        return {"empty":b"","memory":MemoryFixture(0,bytes(bytearray(raw)),(1,2),(1,)),
                "path_map":{((1,-1),):[shared,shared]},"duplicate":bytes(bytearray(raw))}
    expected={content_key("bytes",b""):b"",content_key("bytes",raw):raw}
    before("bytes_exact")
    store=Store(output/"typed",seconds=30.,raw_cap=8<<20)
    store.capture("first",fixture(),completed_call={"role":"storage_fixture","model_calls":0})
    one=read_capture(store.root,"first")
    after("bytes_exact",{"byte_records":{k:{"bytes":len(v),"sha256":digest(v)}
        for k,v in one["byte_values"].items()},"value":one["value"]},
        one["byte_values"]==expected and len(one["array_bytes"])==1)

    before("cross_capture_reuse")
    store.capture("second",fixture(),completed_call={"role":"storage_fixture","model_calls":0})
    many=list(read_captures(store.root,("first","second")))
    after("cross_capture_reuse",{"manifests":[x[1]["manifest"] for x in many]},
        [x[0] for x in many]==["first","second"]
        and all(x[1]["byte_values"]==expected for x in many)
        and many[1][1]["manifest"]["new_content_records"]==0
        and many[1][1]["manifest"]["pack"]["bytes"]==len(MAGIC)
        and many[0][1]["array_bytes"]==many[1][1]["array_bytes"])

    before("mutable_refusal")
    bad=Store(output/"mutable",seconds=30.,raw_cap=1<<20)
    rejected=refusal(lambda:bad.capture("bytearray",bytearray(b"do not stringify"),
        completed_call={"role":"storage_fixture","model_calls":0}))
    prefix=(bad.root/"bytearray/PAYLOAD.pack").read_bytes()
    after("mutable_refusal",{**rejected,"prefix_hex":prefix.hex(),
        "return_exists":(bad.root/"bytearray/RETURN.json").exists()},
        rejected.get("type")=="TypeError" and prefix==MAGIC
        and (bad.root/"bytearray/RETURNED.json").is_file()
        and not (bad.root/"bytearray/RETURN.json").exists())

    def malformed(name,kind,length):
        directory=output/name/"capture";directory.mkdir(parents=True)
        intent=compact({"capture_sequence":1,"name":"capture","computation_returned":None})
        write_complete(directory/"RETURNED.json",intent)
        writer=PackWriter(directory/"PAYLOAD.pack")
        key=writer.append(kind,b"x")
        graph=writer.append("graph",compact({"root":{"python_bytes":key,"length":length},"nodes":[]}))
        pack=writer.finish()
        row={"schema":"hepta.natural400.return.v1","name":"capture","capture_sequence":1,
            "graph":graph,"pack":{"path":"PAYLOAD.pack",**pack},"new_content_records":2,
            "previous_return_sha256":None,"returned_intent_sha256":digest(intent)}
        write_complete(directory/"RETURN.json",compact(row))
        return refusal(lambda:read_capture(output/name,"capture"))

    before("length_and_kind_refusal")
    length_bad=malformed("wrong_length","bytes",2)
    kind_bad=malformed("wrong_kind","npy",1)
    after("length_and_kind_refusal",{"length":length_bad,"kind":kind_bad},
        length_bad.get("type")=="ValueError" and kind_bad.get("type")=="ValueError")

    before("short_bytes_writes")
    writer=PackWriter(output/"short.pack");calls=[]
    def short(fd,value):
        calls.append(len(value));return os.write(fd,value[:1023])
    writer._write=short
    key=writer.append("bytes",raw);receipt=writer.finish()
    index=scan_pack(writer.path,receipt)
    after("short_bytes_writes",{"write_calls":len(calls),"receipt":receipt},
        len(calls)>1 and read_record(index[key],key)==raw)

    before("partial_and_fsync")
    broken=PackWriter(output/"partial.pack");calls=[]
    def partial(fd,value):
        calls.append(len(value))
        if len(calls)==1:return os.write(fd,value[:7])
        raise OSError("Fixed bytes-record write failure")
    broken._write=partial
    append_error=refusal(lambda:broken.append("bytes",raw))
    close_error=refusal(broken.finish)
    prefix=broken.path.read_bytes()
    sync=PackWriter(output/"fsync.pack");sync_key=sync.append("bytes",b"fixed full bytes")
    original=os.fsync
    def fail_sync(fd):raise OSError("Fixed bytes-record fsync failure")
    os.fsync=fail_sync
    try:sync_error=refusal(sync.finish)
    finally:os.fsync=original
    sync_raw=sync.path.read_bytes()
    after("partial_and_fsync",{"append":append_error,"close":close_error,
        "partial_prefix_hex":prefix.hex(),"partial_write_calls":len(calls),
        "fsync":sync_error,"fsync_retained_sha256":digest(sync_raw),"fsync_retained_bytes":len(sync_raw)},
        append_error.get("type")=="OSError" and close_error.get("type")=="OSError"
        and prefix==MAGIC[:7] and len(calls)==2 and sync_error.get("type")=="OSError"
        and sync_raw==bytes(sync.raw) and sync.closed and sync_key.startswith("bytes:"))

    result={"schema":"hepta.natural400.bytes-retention-qualification.v1","passed":True,
        "case_groups":6,"case_names":list(CASE_NAMES),"cases":rows,
        "model_calls":0,"codec_calls":0,"qp_calls":0,"old_array_reads":0,
        "prior_v3_cases_replayed":0,"only_new_storage_fixture_words":True}
    write_complete(output/"RESULT.json",encoded(result))
    return result
