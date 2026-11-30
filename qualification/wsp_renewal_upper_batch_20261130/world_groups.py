"""Atomic ordered whole-world groups, preserving CURRENT until committed."""
import os
from pathlib import Path
import zipfile
import world_journal as J

GROUP_CAP=64<<20
GROUP_TOTAL_CAP=448<<20
META_CAP=4<<20
GROUP_COUNT=29


def read(path,cap):
    if Path(path).is_symlink():raise ValueError("owned regular retained file")
    with Path(path).open("rb") as stream:raw=stream.read(cap+1)
    if len(raw)>cap:raise ValueError("retained file cap")
    return raw


def info(name):
    if not name.isascii():raise ValueError("ASCII fixed world member")
    row=zipfile.ZipInfo(name,(1980,1,1,0,0,0));row.compress_type=zipfile.ZIP_STORED
    row.extra=b"";row.comment=b"";row.create_system=0
    return row


class Groups:
    def __init__(self,root,work,budget=lambda:None):
        self.root,self.work,self.budget=Path(root),work,budget
        self.root.mkdir(mode=0o700,exist_ok=False)
        st=self.root.stat();self.identity=(st.st_dev,st.st_ino)
        self.failed=False;self.active=0
        self.manifest=dict(schema="hepta-complete-world-groups-v1",worlds=[],groups=[])
        self.ledger=dict(schema="hepta-world-group-ledger-v1",events=[])
        for index in range(GROUP_COUNT):
            self.budget();name=f"GROUP_{index:02}.zip"
            with zipfile.ZipFile(self.root/name,"x",compression=zipfile.ZIP_STORED,allowZip64=False):pass
            self._sync(self.root/name)
            raw=read(self.root/name,GROUP_CAP)
            self.manifest["groups"].append(dict(name=name,bytes=len(raw),sha256=J.digest(raw),members=[]))
        with (self.root/"CURRENT_WORLD.bin").open("xb"):pass
        self._sync(self.root/"CURRENT_WORLD.bin")
        self._metadata("MANIFEST.json",self.manifest)
        self._event("GROUPS_INITIALIZED")

    def _owned(self):
        st=self.root.stat()
        if (st.st_dev,st.st_ino)!=self.identity or self.failed:raise ValueError("owned active group directory required")

    def _sync(self,path):
        self.work["group_file_and_directory_sync_pairs_attempted"]=self.work.get("group_file_and_directory_sync_pairs_attempted",0)+1
        with Path(path).open("rb") as stream:os.fsync(stream.fileno())
        J.sync_directory(self.root)
        self.work["group_file_and_directory_sync_pairs_completed"]=self.work.get("group_file_and_directory_sync_pairs_completed",0)+1

    def _metadata(self,name,value):
        self._owned();self.budget()
        raw=J.canonical(value)+b"\n"
        if len(raw)>META_CAP:raise ValueError("fixed metadata cap")
        pending=self.root/"METADATA.pending"
        with pending.open("xb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        self.work["group_metadata_bytes_written"]=self.work.get("group_metadata_bytes_written",0)+len(raw)
        os.replace(pending,self.root/name);J.sync_directory(self.root)

    def _event(self,event,**fields):
        self.ledger["events"].append(dict(event=event,**fields,work_before_event_write=dict(self.work)))
        self._metadata("LEDGER.json",self.ledger)

    def commit(self,index):
        self._owned();self.work["group_commits_attempted"]=self.work.get("group_commits_attempted",0)+1
        try:
            if type(index) is not int or index!=len(self.manifest["worlds"]) or index>=512:
                raise ValueError("original complete world order; no retry")
            self.budget();current=read(self.root/"CURRENT_WORLD.bin",J.CAP)
            self.work["group_current_bytes_read"]=self.work.get("group_current_bytes_read",0)+len(current)
            recovered=J.recover(current,self.work,self.budget);checkpoint=recovered["checkpoint"]
            if (recovered["tail"]!="COMPLETE" or checkpoint is None or checkpoint["index"]!=index
                    or checkpoint["stage"]!="WORLD_COMPLETED" or checkpoint["prefix"]["result"] is None):
                raise ValueError("only a complete successful world may be grouped")
            name=f"world_{index:04}.bin";addition=len(current)+76+2*len(name)
            old=self.manifest["groups"][self.active]
            if old["bytes"]+addition>GROUP_CAP:
                self.active+=1
                if self.active>=GROUP_COUNT:raise ValueError("fixed group slots exhausted")
                old=self.manifest["groups"][self.active]
            if old["bytes"]+addition>GROUP_CAP or sum(g["bytes"] for g in self.manifest["groups"])+addition>GROUP_TOTAL_CAP:
                raise ValueError("fixed complete-group retention budget")
            actual=read(self.root/old["name"],GROUP_CAP)
            self.work["group_previous_bytes_read"]=self.work.get("group_previous_bytes_read",0)+len(actual)
            if len(actual)!=old["bytes"] or J.digest(actual)!=old["sha256"]:raise ValueError("original group changed")
            member=dict(name=name,bytes=len(current),sha256=J.digest(current))
            self._event("GROUP_REPLACEMENT_STARTED",index=index,group=old["name"],member=member)
            pending=self.root/"GROUP.pending"
            with zipfile.ZipFile(self.root/old["name"]) as previous,zipfile.ZipFile(
                    pending,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as new:
                if previous.namelist()!=[r["name"] for r in old["members"]]:raise ValueError("original group membership")
                for spec in old["members"]:
                    self.budget();raw=previous.read(spec["name"])
                    if len(raw)!=spec["bytes"] or J.digest(raw)!=spec["sha256"]:raise ValueError("original world changed")
                    new.writestr(info(spec["name"]),raw)
                    self.work["group_member_payload_bytes_written"]=self.work.get("group_member_payload_bytes_written",0)+len(raw)
                new.writestr(info(name),current)
                self.work["group_member_payload_bytes_written"]=self.work.get("group_member_payload_bytes_written",0)+len(current)
            self._sync(pending);group_raw=read(pending,GROUP_CAP)
            if len(group_raw)!=old["bytes"]+addition:raise ValueError("exact stored ZIP byte accounting differs")
            members=old["members"]+[member]
            with zipfile.ZipFile(pending) as archive:
                if archive.namelist()!=[r["name"] for r in members]:raise ValueError("complete group membership differs")
                for spec in members:
                    self.budget();self.work["group_member_roundtrips_attempted"]=self.work.get("group_member_roundtrips_attempted",0)+1
                    raw=archive.read(spec["name"])
                    if len(raw)!=spec["bytes"] or J.digest(raw)!=spec["sha256"]:raise ValueError("complete world roundtrip differs")
                    self.work["group_member_roundtrips_completed"]=self.work.get("group_member_roundtrips_completed",0)+1
                    self.work["group_bytes_roundtrip_verified"]=self.work.get("group_bytes_roundtrip_verified",0)+len(raw)
            os.replace(pending,self.root/old["name"]);J.sync_directory(self.root)
            self.manifest["groups"][self.active]=dict(name=old["name"],bytes=len(group_raw),sha256=J.digest(group_raw),members=members)
            self.manifest["worlds"].append(dict(index=index,group=old["name"],**member))
            self._metadata("MANIFEST.json",self.manifest)
            self._event("WORLD_GROUPED",index=index,group=old["name"],member=member)
            # The actual complete group, manifest and ledger are durable before CURRENT is cleared.
            with (self.root/"CURRENT_WORLD.bin").open("wb",buffering=0) as stream:os.fsync(stream.fileno())
            J.sync_directory(self.root)
            self.work["group_commits_completed"]=self.work.get("group_commits_completed",0)+1
            self.budget();return member
        except BaseException:
            self.failed=True
            raise

    def finish(self,record):
        self._owned()
        if len(self.manifest["worlds"])!=512 or read(self.root/"CURRENT_WORLD.bin",J.CAP):
            raise ValueError("all512 complete worlds and empty CURRENT required")
        self._event("BATCH_COMPLETED",record=record)
        self.budget()
        return dict(worlds=512,group_files=GROUP_COUNT,manifest_sha256=J.digest(read(self.root/"MANIFEST.json",META_CAP)),
            ledger_sha256=J.digest(read(self.root/"LEDGER.json",META_CAP)),
            group_total_bytes=sum(g["bytes"] for g in self.manifest["groups"]),
            scope="Local files only. The original complete owner/collection and source contract are still required.")
