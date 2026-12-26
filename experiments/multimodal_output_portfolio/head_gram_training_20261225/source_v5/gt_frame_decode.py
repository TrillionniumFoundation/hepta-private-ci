"""Bounded independent decoder. It never imports/calls the encoder, QP, or model."""
import hashlib
import json
import zlib
from gt_frame_format import (MAGIC,HEADER,METADATA_CAP,RAW_RECORD_CAP,FRAME_CAP,
    FRAME_COUNT_CAP,CHANNEL_COUNT_CAP,PHYSICAL_CHANNEL_CAP,LOGICAL_CHANNEL_CAP,LOGICAL_ROLE_CAP,
    PHYSICAL_ROLE_CAP,metadata_bytes,positive_limit)


class FrameError(ValueError):
    pass


class IncompleteFrame(FrameError):
    pass


def _read_exact(handle,size):
    if type(size) is not int or not 0<=size<=FRAME_CAP:
        raise FrameError("Bounded read length required before allocation")
    parts=[];remaining=size
    while remaining:
        item=handle.read(min(remaining,1<<20))
        if not isinstance(item,bytes):
            raise FrameError("Binary input stream required")
        if not item:
            raise IncompleteFrame("The stored tail ends before its declared frame length")
        if len(item)>remaining:
            raise FrameError("Input stream exceeded its requested bound")
        parts.append(item);remaining-=len(item)
    return b"".join(parts)


def _header(raw,raw_cap,physical_remaining):
    if len(raw)!=HEADER.size:
        raise IncompleteFrame("Incomplete fixed frame header")
    magic,codec,meta_len,ordinal,raw_len,payload_len,raw_sha,meta_sha=HEADER.unpack(raw)
    if (HEADER.pack(magic,codec,meta_len,ordinal,raw_len,payload_len,raw_sha,meta_sha)!=raw
            or magic!=MAGIC or codec not in (0,1) or not 0<meta_len<=METADATA_CAP
            or not 0<raw_len<=raw_cap or not 0<payload_len<=raw_len
            or ordinal>=FRAME_COUNT_CAP
            or (codec==0 and payload_len!=raw_len)
            or (codec==1 and payload_len>=raw_len)):
        raise FrameError("Invalid bounded frame declaration")
    total=HEADER.size+meta_len+payload_len
    if total>physical_remaining or total>FRAME_CAP:
        raise FrameError("Declared frame exceeds the admitted physical prefix")
    return codec,meta_len,ordinal,raw_len,payload_len,raw_sha,meta_sha,total


def read_frame(handle,*,raw_cap=RAW_RECORD_CAP,physical_remaining=PHYSICAL_CHANNEL_CAP):
    """None only at exact EOF. Declaration checks precede payload read/decompression."""
    positive_limit(raw_cap,RAW_RECORD_CAP)
    positive_limit(physical_remaining,PHYSICAL_ROLE_CAP,allow_zero=True)
    start=handle.tell()
    first=handle.read(HEADER.size)
    if first==b"":
        return None
    if not isinstance(first,bytes):
        raise FrameError("Binary input stream required")
    if len(first)<HEADER.size:
        first+=_read_exact(handle,HEADER.size-len(first))
    codec,ml,ordinal,rl,pl,rsha,msha,total=_header(first,raw_cap,physical_remaining)
    meta_raw=_read_exact(handle,ml)
    if hashlib.sha256(meta_raw).digest()!=msha:
        raise FrameError("Metadata digest differs")
    try:
        meta=json.loads(meta_raw)
        if metadata_bytes(meta)!=meta_raw:
            raise FrameError("Metadata is not the exact canonical format")
    except (UnicodeError,ValueError,TypeError) as error:
        raise FrameError("Invalid frame metadata") from error
    payload=_read_exact(handle,pl)
    if codec==0:
        raw=payload
    else:
        decoder=zlib.decompressobj(15)
        # At most the admitted record length plus one detection byte is returned.
        # No unbounded flush, second stream, or dictionary is admitted.
        try:raw=decoder.decompress(payload,rl+1)
        except zlib.error as error:raise FrameError("Invalid independent zlib stream") from error
        if (len(raw)!=rl or not decoder.eof or decoder.unused_data
                or decoder.unconsumed_tail):
            raise FrameError("Compressed stream exceeds/does not equal its declared record")
    if len(raw)!=rl or hashlib.sha256(raw).digest()!=rsha:
        raise FrameError("Logical record length or digest differs")
    return {"metadata":meta,"global_sequence":ordinal,"raw":raw,"raw_sha256":rsha.hex(),
            "codec":codec,"offset":start,"physical_bytes":total,"logical_bytes":rl}


def scan_channel(path,*,raw_cap=RAW_RECORD_CAP,physical_cap=PHYSICAL_CHANNEL_CAP,
                 logical_cap=LOGICAL_CHANNEL_CAP,visitor=None):
    """Read only; returns a verified complete prefix and an explicit invalid tail."""
    from pathlib import Path
    positive_limit(physical_cap,PHYSICAL_CHANNEL_CAP,allow_zero=True)
    positive_limit(logical_cap,LOGICAL_CHANNEL_CAP,allow_zero=True)
    positive_limit(raw_cap,RAW_RECORD_CAP)
    p=Path(path)
    result={"path":str(p),"complete":False,"verified_frames":0,"verified_events":0,
        "logical_bytes":0,"verified_physical_bytes":0,"actual_file_bytes":p.stat().st_size,
        "last_global_sequence":None,"channel":p.parent.name,"error":None}
    names=set();last=-1
    try:
        if result["actual_file_bytes"]>physical_cap:
            raise FrameError("Actual channel exceeds the physical cap")
        with p.open("rb") as stream:
            while True:
                rec=read_frame(stream,raw_cap=raw_cap,
                    physical_remaining=physical_cap-result["verified_physical_bytes"])
                if rec is None:break
                m=rec["metadata"]
                if (m["channel"]!=p.parent.name or m["record_index"]!=result["verified_frames"]
                        or m["event_sequence"]!=result["verified_events"]
                        or rec["global_sequence"]<=last
                        or result["verified_frames"]>=FRAME_COUNT_CAP
                        or result["logical_bytes"]+rec["logical_bytes"]>logical_cap):
                    raise FrameError("Channel identity/order/logical quota differs")
                if m["kind"]=="artifact":
                    if any(m["name"]==old or m["name"].startswith(old+"/")
                           or old.startswith(m["name"]+"/") for old in names|{"journal.jsonl"}):
                        raise FrameError("Duplicate/conflicting logical artifact")
                    names.add(m["name"])
                else:
                    event=json.loads(rec["raw"])
                    if (type(event) is not dict or set(event)!={"sequence","event","fields"}
                            or type(event["sequence"]) is not int
                            or event["sequence"]!=result["verified_events"]
                            or type(event["event"]) is not str or type(event["fields"]) is not dict):
                        raise FrameError("Logical journal sequence/shape differs")
                if visitor is not None:visitor(rec)
                result["verified_frames"]+=1
                result["verified_events"]+=m["kind"]=="event"
                result["logical_bytes"]+=rec["logical_bytes"]
                result["verified_physical_bytes"]+=rec["physical_bytes"]
                last=rec["global_sequence"];result["last_global_sequence"]=last
        result["complete"]=result["verified_physical_bytes"]==result["actual_file_bytes"]
    except (FrameError,OSError,ValueError,UnicodeError) as error:
        result["error"]={"type":type(error).__name__,"message":str(error)}
    return result


def scan_role(root,visitor=None):
    """Global order is checked across channels without reconstructing model arrays."""
    from pathlib import Path
    root=Path(root);summaries=[];ordinals={};total_raw=0;total_physical=0
    def checked(rec):
        nonlocal total_raw,total_physical
        index=rec["global_sequence"]
        if index in ordinals:raise FrameError("Repeated global sequence")
        total_raw+=rec["logical_bytes"];total_physical+=rec["physical_bytes"]
        if total_raw>LOGICAL_ROLE_CAP or total_physical>PHYSICAL_ROLE_CAP:
            raise FrameError("Role cap differs")
        ordinals[index]=(rec["metadata"]["channel"],rec["metadata"]["record_index"])
        if visitor is not None:visitor(rec)
    paths=sorted(root.glob("*/records.hqf"))
    if len(paths)>CHANNEL_COUNT_CAP:raise FrameError("Fixed32 requests plus role channel cap")
    for path in paths:summaries.append(scan_channel(path,visitor=checked))
    contiguous=sorted(ordinals)==list(range(len(ordinals)))
    complete=all(s["complete"] for s in summaries) and contiguous
    return {"complete":complete,"channels":summaries,"global_sequence_contiguous":contiguous,
        "verified_frames":len(ordinals),"logical_bytes":total_raw,
        "verified_physical_bytes":total_physical,"scope":"stored prefix only, not an execution-success claim"}


def restore_role(root,output):
    """Create-only lossless reconstruction. A returned prefix is not a successful run."""
    import os
    from pathlib import Path
    from checked_io import write_bytes,write_all
    root=Path(root);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    journals={};errors=[];summary=None
    try:
        paths=sorted(root.glob("*/records.hqf"))
        if len(paths)>CHANNEL_COUNT_CAP:raise FrameError("Fixed channel cap")
        for path in paths:
            target=output/path.parent.name;target.mkdir()
            journals[path.parent.name]=os.open(target/"journal.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        def retain(rec):
            m=rec["metadata"];target=output/m["channel"]
            if m["kind"]=="event":
                write_all(journals[m["channel"]],rec["raw"])
            else:
                destination=target/m["name"];destination.parent.mkdir(parents=True,exist_ok=True)
                write_bytes(destination,rec["raw"])
        summary=scan_role(root,visitor=retain)
    finally:
        for channel,fd in journals.items():
            try:os.fsync(fd)
            except BaseException as error:errors.append({"channel":channel,"stage":"fsync","error":repr(error)})
            try:os.close(fd)
            except BaseException as error:errors.append({"channel":channel,"stage":"close","error":repr(error)})
    if summary is None:raise FrameError("No complete decoder summary")
    summary["restore_errors"]=errors
    summary["reconstruction_complete"]=summary["complete"] and not errors
    return summary
