"""New append-only physical schema; preserve exact CURRENT bytes, never resume."""
import hashlib
import os
from pathlib import Path
import struct
import zlib
import world_journal as J

MAGIC=b"HEPTA-GROUP-FRAME-1\n"
HEADER=struct.Struct("<4sIQQB7x32s32s")
GROUP_CAP,GROUP_TOTAL,META_CAP=64<<20,448<<20,4<<20
COUNT=29
WORK_CAP=3400


def inspect_group(raw,group,members,work,budget=lambda:None):
    """Verify only the manifest-committed prefix; retain any tail, never resume."""
    end=group["committed_end"]
    if (type(raw) is not bytes or len(raw)>GROUP_CAP or type(end) is not int
            or not len(MAGIC)<=end<=len(raw) or not raw.startswith(MAGIC)
            or J.digest(raw[:end])!=group["sha256"]):raise ValueError("committed group identity")
    position=len(MAGIC);verified=[]
    for item in members:
        budget()
        if item["group"]!=group["name"] or item["start"]!=position or not position<item["end"]<=end:
            raise ValueError("ordered committed membership")
        frame=raw[position:item["end"]];index,world=decode(frame,work,budget)
        if (index!=item["index"] or len(world)!=item["bytes"] or J.digest(world)!=item["sha256"]
                or J.digest(frame)!=item["frame_sha256"]):raise ValueError("original committed member")
        verified.append(dict(item));position=item["end"]
    if position!=end:raise ValueError("complete committed coverage")
    tail=raw[end:]
    return dict(members=verified,tail_bytes=len(tail),tail_sha256=J.digest(tail),
        tail_status="UNCOMMITTED" if tail else "EMPTY",scientific_resume_authorized=False)


def read(path,cap):
    path=Path(path)
    if path.is_symlink():raise ValueError("owned regular file")
    with path.open("rb") as f:raw=f.read(cap+1)
    if len(raw)>cap:raise ValueError("fixed file cap")
    return raw


def encode(index,raw,work,budget):
    if type(index) is not int or not 0<=index<512 or len(raw)>J.CAP:raise ValueError("whole-world bounds")
    work["whole_world_compressions_attempted"]=work.get("whole_world_compressions_attempted",0)+1;budget()
    candidate=zlib.compress(raw,6)
    work["whole_world_compressions_completed"]=work.get("whole_world_compressions_completed",0)+1
    codec=1 if len(candidate)<len(raw) else 0;stored=candidate if codec else raw
    header=HEADER.pack(b"WF01",index,len(raw),len(stored),codec,
        hashlib.sha256(raw).digest(),hashlib.sha256(stored).digest())
    frame=header+stored+hashlib.sha256(header+stored).digest()
    work["uncompressed_world_bytes"]=work.get("uncompressed_world_bytes",0)+len(raw)
    work["stored_world_payload_bytes"]=work.get("stored_world_payload_bytes",0)+len(stored)
    return frame


def decode(frame,work,budget):
    work["whole_world_decodes_attempted"]=work.get("whole_world_decodes_attempted",0)+1;budget()
    if len(frame)<HEADER.size+32:raise ValueError("partial frame header")
    tag,index,raw_size,size,codec,raw_sha,stored_sha=HEADER.unpack(frame[:HEADER.size])
    if (tag!=b"WF01" or index>=512 or codec not in (0,1) or max(raw_size,size)>J.CAP
            or len(frame)!=HEADER.size+size+32):raise ValueError("bounded complete frame")
    stored=frame[HEADER.size:-32]
    if (hashlib.sha256(stored).digest()!=stored_sha
            or hashlib.sha256(frame[:-32]).digest()!=frame[-32:]):raise ValueError("frame byte identity")
    if codec:
        d=zlib.decompressobj();raw=d.decompress(stored,raw_size+1)
        if not d.eof or d.unconsumed_tail or d.unused_data:raise ValueError("single bounded zlib stream")
    else:raw=stored
    if len(raw)!=raw_size or hashlib.sha256(raw).digest()!=raw_sha:raise ValueError("original world identity")
    work["whole_world_decodes_completed"]=work.get("whole_world_decodes_completed",0)+1
    return index,raw


class Groups:
    def __init__(self,root,work,budget=lambda:None):
        self.root,self.work,self.budget=Path(root),work,budget
        self.root.mkdir(mode=0o700,exist_ok=False);s=self.root.stat();self.identity=(s.st_dev,s.st_ino)
        self.failed=False;self.finished=False;self.active=0;self.hashers=[];self.ledger_hash=hashlib.sha256();self.ledger_size=0
        self.manifest=dict(schema="hepta-append-world-groups-v1",complete=False,groups=[],worlds=[])
        for i in range(COUNT):
            name=f"GROUP_{i:02}.frames"
            with (self.root/name).open("xb") as f:
                if f.write(MAGIC)!=len(MAGIC):raise OSError("short group header write")
                self.work["frame_group_bytes_written"]=self.work.get("frame_group_bytes_written",0)+len(MAGIC)
                f.flush();os.fsync(f.fileno())
            self.hashers.append(hashlib.sha256(MAGIC))
            self.manifest["groups"].append(dict(name=name,committed_end=len(MAGIC),sha256=J.digest(MAGIC)))
        for name in ("CURRENT_WORLD.bin","LEDGER.jsonl"):
            with (self.root/name).open("xb") as f:os.fsync(f.fileno())
        J.sync_directory(self.root);self._manifest();self._event("GROUPS_INITIALIZED")

    def _owned(self):
        s=self.root.stat()
        if self.failed or self.finished or (s.st_dev,s.st_ino)!=self.identity:raise ValueError("owned active group writer")

    def _manifest(self):
        try:
            self._owned();self.budget();raw=J.canonical(self.manifest)+b"\n"
            if len(raw)>META_CAP:raise ValueError("fixed manifest cap")
            pending=self.root/"MANIFEST.pending"
            with pending.open("xb") as f:
                if f.write(raw)!=len(raw):raise OSError("short manifest write")
                self.work["frame_manifest_bytes_written"]=self.work.get("frame_manifest_bytes_written",0)+len(raw)
                f.flush();os.fsync(f.fileno())
            os.replace(pending,self.root/"MANIFEST.json");J.sync_directory(self.root)
            if read(self.root/"MANIFEST.json",META_CAP)!=raw:raise ValueError("manifest readback")
        except BaseException:self.failed=True;raise

    def _event(self,event,**fields):
        try:
            self._owned();self.budget()
            if any(type(v) is not int or not 0<=v<1<<64 for v in self.work.values()):
                raise ValueError("flat bounded original work counters")
            if len(J.canonical(self.work))>WORK_CAP:raise ValueError("fixed work snapshot cap")
            if event in ("WORLD_APPEND_STARTED","WORLD_GROUPED"):limit=400
            elif event in ("GROUPS_INITIALIZED","MODEL_CONTEXT_STARTED","MODEL_CONTEXT_COMPLETED"):limit=1024
            elif event in ("BATCH_COMPLETED","BATCH_FAILED"):limit=65536
            else:raise ValueError("declared ledger event")
            if len(J.canonical(fields))>limit:raise ValueError("fixed event metadata cap")
            raw=J.canonical(dict(event=event,**fields,work_before_write=dict(self.work)))+b"\n"
            if self.ledger_size+len(raw)>META_CAP:raise ValueError("fixed append ledger cap")
            with (self.root/"LEDGER.jsonl").open("ab",buffering=0) as f:
                if f.tell()!=self.ledger_size:raise ValueError("original ledger length")
                if f.write(raw)!=len(raw):raise OSError("short append ledger write")
                self.work["frame_ledger_bytes_written"]=self.work.get("frame_ledger_bytes_written",0)+len(raw)
                os.fsync(f.fileno())
            with (self.root/"LEDGER.jsonl").open("rb") as f:
                f.seek(self.ledger_size)
                if f.read(len(raw)+1)!=raw:raise ValueError("ledger readback")
            self.ledger_size+=len(raw);self.ledger_hash.update(raw)
        except BaseException:self.failed=True;raise

    def commit(self,index):
        self._owned();self.work["frame_commits_attempted"]=self.work.get("frame_commits_attempted",0)+1
        try:
            if type(index) is not int or index!=len(self.manifest["worlds"]):raise ValueError("original world order")
            raw=read(self.root/"CURRENT_WORLD.bin",J.CAP)
            self.work["frame_current_bytes_read"]=self.work.get("frame_current_bytes_read",0)+len(raw)
            state=J.recover(raw,self.work,self.budget)
            p=state["checkpoint"]
            if (state["tail"]!="COMPLETE" or p is None or p["index"]!=index or p["stage"]!="WORLD_COMPLETED"
                    or p["prefix"]["result"] is None):raise ValueError("only completed original world")
            frame=encode(index,raw,self.work,self.budget);old=self.manifest["groups"][self.active]
            if old["committed_end"]+len(frame)>GROUP_CAP:
                self.active+=1
                if self.active>=COUNT:raise ValueError("fixed group slots")
                old=self.manifest["groups"][self.active]
            if (old["committed_end"]+len(frame)>GROUP_CAP or
                    sum(g["committed_end"] for g in self.manifest["groups"])+len(frame)>GROUP_TOTAL):
                raise ValueError("unchanged complete-group capacity")
            item=dict(index=index,group=old["name"],start=old["committed_end"],end=old["committed_end"]+len(frame),
                bytes=len(raw),sha256=J.digest(raw),frame_sha256=J.digest(frame))
            self._event("WORLD_APPEND_STARTED",member=item)
            path=self.root/old["name"]
            with path.open("ab",buffering=0) as f:
                if f.tell()!=old["committed_end"]:raise ValueError("unexpected uncommitted group tail")
                remaining=memoryview(frame)
                while remaining:
                    n=f.write(remaining)
                    if not n:raise OSError("short group append")
                    self.hashers[self.active].update(remaining[:n]);remaining=remaining[n:]
                    self.work["frame_group_bytes_written"]=self.work.get("frame_group_bytes_written",0)+n
                os.fsync(f.fileno())
            with path.open("rb") as f:f.seek(item["start"]);actual=f.read(len(frame)+1)
            if actual!=frame or decode(actual,self.work,self.budget)!=(index,raw):raise ValueError("actual appended world readback")
            self.work["frame_append_bytes_verified"]=self.work.get("frame_append_bytes_verified",0)+len(actual)
            old.update(committed_end=item["end"],sha256=self.hashers[self.active].hexdigest())
            self.manifest["worlds"].append(item);self._manifest();self._event("WORLD_GROUPED",member=item)
            with (self.root/"CURRENT_WORLD.bin").open("wb",buffering=0) as f:os.fsync(f.fileno())
            J.sync_directory(self.root)
            self.work["frame_commits_completed"]=self.work.get("frame_commits_completed",0)+1
            self.budget();return item
        except BaseException:self.failed=True;raise

    def finish(self,record):
        self._owned()
        try:
            if len(self.manifest["worlds"])!=512 or read(self.root/"CURRENT_WORLD.bin",J.CAP):raise ValueError("all512 complete worlds")
            for group in self.manifest["groups"]:
                self.budget();raw=read(self.root/group["name"],GROUP_CAP)
                recovered=inspect_group(raw,group,[r for r in self.manifest["worlds"]
                    if r["group"]==group["name"]],self.work,self.budget)
                if recovered["tail_status"]!="EMPTY":raise ValueError("uncommitted final tail")
                self.work["frame_final_bytes_verified"]=self.work.get("frame_final_bytes_verified",0)+len(raw)
            self.manifest["complete"]=True;self._manifest();self._event("BATCH_COMPLETED",record=record)
            if J.digest(read(self.root/"LEDGER.jsonl",META_CAP))!=self.ledger_hash.hexdigest():raise ValueError("final whole ledger")
            self.budget();self.finished=True
            return dict(schema="hepta-append-world-groups-v1",worlds=512,group_files=COUNT,
                manifest_sha256=J.digest(read(self.root/"MANIFEST.json",META_CAP)),ledger_sha256=self.ledger_hash.hexdigest(),
                group_total_bytes=sum(g["committed_end"] for g in self.manifest["groups"]),
                scope="New physical schema only. Original complete owner/source/collection still required.")
        except BaseException:self.failed=True;raise
