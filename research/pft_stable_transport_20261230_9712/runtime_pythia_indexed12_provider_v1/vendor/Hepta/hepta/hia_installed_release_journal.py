"""Durably transport one HIA installed-release ledger.

This is private operator state, never a public MCP input selector. The native
policy decides transitions; this module performs ordinary descriptor-relative
file I/O, locking, fsync, exact byte checks, and explicit recovery. Recovery
only finishes the original pure journal update. It cannot launch a process,
release a foreign handle, or remove an installed release.

The trusted operator must authenticate observation receipts and serialize
release selection/rollback with its reclamation admission. This journal alone
does not establish that integration or protect against privileged disk rollback.
"""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import struct
import time
import threading
from . import hia_installed_release_ledger_protocol as p
from .hia_installed_release_ledger_native import NativeInstalledReleaseLedger

class LedgerCustodyError(RuntimeError):
    pass

class LedgerCommitUnknown(LedgerCustodyError):
    pass

class LedgerRecoveryRequired(LedgerCustodyError):
    pass

def _digest(raw):
    return sha256(raw).hexdigest()

def _wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=True)+"\n").encode()

def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise LedgerCustodyError("duplicate private ledger field")
        result[key]=value
    return result

def _json(raw):
    return json.loads(raw,object_pairs_hook=_unique)

def _stamp(info):
    return (info.st_dev,info.st_ino,info.st_uid,info.st_mode,info.st_nlink,
            info.st_size,info.st_mtime_ns,info.st_ctime_ns)

def _owned(info, *, directory=False):
    kind=stat.S_ISDIR if directory else stat.S_ISREG
    mode=0o700 if directory else 0o600
    if (not kind(info.st_mode) or info.st_uid!=os.geteuid()
            or stat.S_IMODE(info.st_mode)!=mode or (not directory and info.st_nlink!=1)):
        raise LedgerCustodyError("private ledger custody differs")

@dataclass(frozen=True)
class LedgerReceipt:
    sequence: int
    sha256: str
    changed: bool
    recovered_original_update: bool
    process_launch_authorized: bool = False
    installed_release_deletion_authorized: bool = False

class InstalledReleaseJournal:
    """An explicitly admitted, process-local journal transport."""

    def __init__(self, root, subject_raw, authority_sha256, policy, *, create=False):
        if type(policy) is not NativeInstalledReleaseLedger:
            raise TypeError("a captured native ledger policy is required")
        if type(subject_raw) is not bytes or not 0<len(subject_raw)<=1<<20:
            raise ValueError("a complete bounded immutable Worker subject is required")
        subject=_json(subject_raw)
        if (type(subject) is not dict or subject.get("schema")!="hepta.hia.worker-release-subject.v1"
                or subject.get("selection_kind")!="operator-pinned-manifest-v1"):
            raise ValueError("unsupported installed Worker release subject")
        self.subject=_digest(subject_raw)
        self.collection=subject["collection"]["sha256"]
        self.inventory=subject["worker"]["inventory_sha256"]
        self.authority=authority_sha256
        for value in (self.subject,self.collection,self.inventory,self.authority):
            if p.digest_bytes(value)==p.ZERO:
                raise ValueError("zero ledger authority binding")
        self.policy=policy
        self.root=Path(root).absolute()
        if self.root.resolve(strict=False)!=self.root:
            raise LedgerCustodyError("ledger root must be an ordinary canonical path")
        self.creator=os.getpid()
        self.closed=False
        self._initializing=bool(create)
        self.local_lock=threading.Lock()
        self.directory=self.lock_descriptor=None
        self.identity={"schema":p.SCHEMA,"subject_sha256":self.subject,
                       "collection_sha256":self.collection,"worker_inventory_sha256":self.inventory,
                       "authority_sha256":self.authority,"policy_image_sha256":policy.image_sha256,
                       "policy_source_sha256":policy.admitted_source_sha256}
        self.identity_raw=_wire(self.identity)
        try:
            if create:
                parent=os.open(self.root.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
                try:
                    self.root.mkdir(mode=0o700)
                    os.fsync(parent)
                finally:
                    os.close(parent)
            self.directory=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
            _owned(os.fstat(self.directory),directory=True)
            self.directory_identity=(os.fstat(self.directory).st_dev,os.fstat(self.directory).st_ino)
            if create:
                self._write_new("identity.json",self.identity_raw)
                self._write_new("subject.json",subject_raw)
                self._write_new("ledger.lock",b"")
                os.fsync(self.directory)
            self.lock_descriptor=os.open("ledger.lock",os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=self.directory)
            _owned(os.fstat(self.lock_descriptor))
            self.lock_identity=(os.fstat(self.lock_descriptor).st_dev,os.fstat(self.lock_descriptor).st_ino)
            with self._lock():
                if self._read("identity.json",4096)!=self.identity_raw or self._read("subject.json",1<<20)!=subject_raw:
                    raise LedgerCustodyError("journal's original subject, authority or policy changed")
            if create:
                self.apply(p.request(p.INITIALIZE,0,p.digest_bytes(self.subject),
                                     lease=p.digest_bytes(self.collection),body=p.digest_bytes(self.inventory),
                                     job=p.digest_bytes(self.authority)))
            self._initializing=False
        except BaseException:
            self.close()
            raise

    def _check(self):
        if self.closed or self.creator!=os.getpid():
            raise LedgerCustodyError("journal belongs to its original open process")
        info=os.stat(self.root,follow_symlinks=False)
        _owned(info,directory=True)
        actual=os.fstat(self.directory)
        _owned(actual,directory=True)
        if (info.st_dev,info.st_ino)!=self.directory_identity or (actual.st_dev,actual.st_ino)!=self.directory_identity:
            raise LedgerCustodyError("journal directory was replaced")
        lock=os.stat("ledger.lock",dir_fd=self.directory,follow_symlinks=False)
        _owned(lock)
        held_lock=os.fstat(self.lock_descriptor)
        _owned(held_lock)
        if ((lock.st_dev,lock.st_ino)!=self.lock_identity
                or (held_lock.st_dev,held_lock.st_ino)!=self.lock_identity):
            raise LedgerCustodyError("journal writer lock was replaced")
        permitted={"identity.json","subject.json","ledger.lock","ledger.bin","intent.json","next.bin"}
        if set(os.listdir(self.directory))-permitted:
            raise LedgerCustodyError("unexpected private journal member")
        if self._read("identity.json",4096)!=self.identity_raw or _digest(self._read("subject.json",1<<20))!=self.subject:
            raise LedgerCustodyError("original journal authority files changed")

    @contextmanager
    def _lock(self):
        self._check()
        if not self.local_lock.acquire(timeout=10):
            raise LedgerCustodyError("this journal's original writer is busy")
        acquired=False
        try:
            self._check()
            deadline=time.monotonic()+10
            while True:
                try:
                    fcntl.flock(self.lock_descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    acquired=True
                    break
                except BlockingIOError:
                    if time.monotonic()>=deadline:
                        raise LedgerCustodyError("journal writer lock is busy")
                    time.sleep(0.01)
            self._check()
            yield
            self._check()
        finally:
            try:
                if acquired:
                    fcntl.flock(self.lock_descriptor,fcntl.LOCK_UN)
            finally:
                self.local_lock.release()

    def _read(self,name,limit,*,missing=False):
        try:
            fd=os.open(name,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=self.directory)
        except FileNotFoundError:
            if missing:
                return None
            raise
        try:
            before=os.fstat(fd)
            _owned(before)
            if before.st_size>limit:
                raise LedgerCustodyError("journal member exceeds its bound")
            chunks=[];total=0
            while True:
                data=os.read(fd,min(65536,limit+1-total))
                if not data:
                    break
                chunks.append(data);total+=len(data)
                if total>limit:
                    raise LedgerCustodyError("journal member grew beyond its bound")
            raw=b"".join(chunks)
            after=os.stat(name,dir_fd=self.directory,follow_symlinks=False)
            if _stamp(before)!=_stamp(os.fstat(fd)) or _stamp(before)!=_stamp(after) or len(raw)!=before.st_size:
                raise LedgerCustodyError("journal member changed during observation")
            return raw
        finally:
            os.close(fd)

    def _write_new(self,name,raw):
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=self.directory)
        try:
            offset=0
            while offset<len(raw):
                count=os.write(fd,raw[offset:])
                if count<=0:
                    raise OSError("incomplete journal write")
                offset+=count
            os.fsync(fd)
            _owned(os.fstat(fd))
        finally:
            os.close(fd)

    def _after_io(self,stage):
        """No production action; a crash-test subclass can stop at a real boundary."""

    def _state(self):
        raw=self._read("ledger.bin",p.MAX_STATE_BYTES,missing=True)
        return b"" if raw is None else raw

    def _validate_state(self,raw):
        if not raw:
            return
        if len(raw)<p.HEADER_BYTES:
            raise LedgerCustodyError("incomplete ledger snapshot")
        sequence=struct.unpack_from("<Q",raw,16)[0]
        checked=self.policy.transition(p.request(p.OBSERVE,sequence,p.digest_bytes(self.subject)),raw)
        if checked!=raw or raw[96:192]!=(p.digest_bytes(self.collection)+p.digest_bytes(self.inventory)+p.digest_bytes(self.authority)):
            raise LedgerCustodyError("ledger's original complete authority changed")

    def _intent(self,raw):
        value=_json(raw)
        if (type(value) is not dict or set(value)!={"schema","identity_sha256","previous_sha256",
                "next_sha256","next_bytes","request_hex"} or _wire(value)!=raw
                or value["schema"]!="hepta.hia.installed-release-ledger-intent.v1"
                or value["identity_sha256"]!=_digest(self.identity_raw)
                or type(value["next_bytes"]) is not int
                or not p.HEADER_BYTES<=value["next_bytes"]<=p.MAX_STATE_BYTES
                or type(value["request_hex"]) is not str or len(value["request_hex"])!=2*p.REQUEST_BYTES
                or any(c not in "0123456789abcdef" for c in value["request_hex"])):
            raise LedgerCustodyError("invalid original journal intent")
        for key in ("previous_sha256","next_sha256"):
            p.digest_bytes(value[key])
        return value

    def observe(self):
        """Read current state and original pending intent without completing either."""
        with self._lock():
            raw=self._state()
            self._validate_state(raw)
            pending=self._read("intent.json",4096,missing=True)
            intent=None if pending is None else self._intent(pending)
            if not raw and pending is None:
                raise LedgerCustodyError("journal initialization or original snapshot is missing")
            if pending is None and self._read("next.bin",p.MAX_STATE_BYTES,missing=True) is not None:
                raise LedgerCustodyError("orphan journal stage requires reconciliation")
            return {"state":raw,"intent":intent,"process_launch_authorized":False,
                    "installed_release_deletion_authorized":False}

    def apply(self,event):
        with self._lock():
            return self._apply_locked(event)

    def apply_observed(self,event,**bindings):
        """Bind this new pure event to the sequence observed under its writer lock.

        Pending intents still refuse. This method neither recovers an earlier
        update nor repeats external work; original lease/body/job identities
        remain mandatory inputs to the native policy.
        """
        if event==p.INITIALIZE:
            raise LedgerCustodyError("initialization belongs only to a new journal")
        with self._lock():
            state=self._state()
            if not state:
                raise LedgerCustodyError("original ledger snapshot is missing")
            self._validate_state(state)
            request=p.request(event,struct.unpack_from("<Q",state,16)[0],
                              p.digest_bytes(self.subject),**bindings)
            return self._apply_locked(request)

    def _apply_locked(self,event):
        if self._read("intent.json",4096,missing=True) is not None:
            raise LedgerRecoveryRequired("observe and recover the original journal update before any new transition")
        if self._read("next.bin",p.MAX_STATE_BYTES,missing=True) is not None:
            raise LedgerCustodyError("unexpected staged snapshot")
        previous=self._state()
        if not previous and not self._initializing:
            raise LedgerCustodyError("a missing original ledger cannot be reinitialized")
        self._validate_state(previous)
        next_state=self.policy.transition(event,previous)
        self._validate_state(next_state)
        if next_state==previous:
            return LedgerReceipt(struct.unpack_from("<Q",previous,16)[0],_digest(previous),False,False)
        intent={"schema":"hepta.hia.installed-release-ledger-intent.v1",
                "identity_sha256":_digest(self.identity_raw),"previous_sha256":_digest(previous),
                "next_sha256":_digest(next_state),"next_bytes":len(next_state),"request_hex":event.hex()}
        try:
            intent_raw=_wire(intent)
            self._write_new("intent.json",intent_raw)
            os.fsync(self.directory)
            self._after_io("intent_durable")
            self._finish_update(next_state,intent_raw)
        except BaseException as error:
            raise LedgerCommitUnknown("original journal update may be durable; observe its existing intent") from error
        return LedgerReceipt(struct.unpack_from("<Q",next_state,16)[0],_digest(next_state),True,False)

    def _finish_update(self,next_state,intent_raw):
        if self._read("intent.json",4096)!=intent_raw:
            raise LedgerCustodyError("original journal intent changed")
        staged=self._read("next.bin",p.MAX_STATE_BYTES,missing=True)
        if staged is None:
            self._write_new("next.bin",next_state)
        elif staged!=next_state:
            raise LedgerCustodyError("staged snapshot differs from the original intent")
        os.fsync(self.directory)
        self._after_io("next_durable")
        self._check()
        os.replace("next.bin","ledger.bin",src_dir_fd=self.directory,dst_dir_fd=self.directory)
        os.fsync(self.directory)
        self._after_io("state_durable")
        if self._read("ledger.bin",p.MAX_STATE_BYTES)!=next_state:
            raise LedgerCustodyError("committed ledger snapshot differs")
        if self._read("intent.json",4096)!=intent_raw:
            raise LedgerCustodyError("original journal intent changed after publication")
        os.unlink("intent.json",dir_fd=self.directory)
        os.fsync(self.directory)
        self._after_io("intent_removed")

    def recover(self):
        """Finish only the persisted pure transition; never repeat its external work."""
        with self._lock():
            raw=self._read("intent.json",4096,missing=True)
            if raw is None:
                if self._read("next.bin",p.MAX_STATE_BYTES,missing=True) is not None:
                    raise LedgerCustodyError("orphan stage has no authenticated original intent")
                state=self._state()
                self._validate_state(state)
                if not state:
                    raise LedgerCustodyError("journal initialization is incomplete")
                return LedgerReceipt(struct.unpack_from("<Q",state,16)[0],_digest(state),False,False)
            intent=self._intent(raw)
            state=self._state()
            self._validate_state(state)
            actual=_digest(state)
            try:
                if actual==intent["next_sha256"]:
                    if len(state)!=intent["next_bytes"] or self._read("next.bin",p.MAX_STATE_BYTES,missing=True) is not None:
                        raise LedgerCustodyError("published journal extent or staged identity differs")
                    os.fsync(self.directory)
                    if self._read("intent.json",4096)!=raw:
                        raise LedgerCustodyError("original published journal intent changed")
                    os.unlink("intent.json",dir_fd=self.directory)
                    os.fsync(self.directory)
                elif actual==intent["previous_sha256"]:
                    event=bytes.fromhex(intent["request_hex"])
                    next_state=self.policy.transition(event,state)
                    self._validate_state(next_state)
                    if _digest(next_state)!=intent["next_sha256"] or len(next_state)!=intent["next_bytes"]:
                        raise LedgerCustodyError("original journal transition does not reproduce its retained bytes")
                    self._finish_update(next_state,raw)
                    state=next_state
                else:
                    raise LedgerCustodyError("original journal predecessor or successor cannot be authenticated")
            except BaseException as error:
                raise LedgerCommitUnknown("original journal recovery is unconfirmed; keep its identity fenced") from error
            return LedgerReceipt(struct.unpack_from("<Q",state,16)[0],_digest(state),True,True)

    def close(self):
        if self.closed:
            return
        self.closed=True
        first=None
        for name in ("lock_descriptor","directory"):
            fd=getattr(self,name,None)
            setattr(self,name,None)
            if fd is not None:
                try:
                    os.close(fd)
                except OSError as error:
                    if first is None:
                        first=error
        if first is not None:
            raise first

    def __enter__(self):
        return self

    def __exit__(self,*error):
        self.close()
