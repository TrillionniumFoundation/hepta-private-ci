"""Capped metadata and result bytes for the one-process finite qualification owner."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time


def need(value,name):
    if not value:
        raise ValueError(name)


def strict(raw):
    def pairs(items):
        value = {}
        for key,item in items:
            need(key not in value,"duplicate_owner_JSON_key")
            value[key] = item
        return value
    def reject(value):
        raise ValueError("nonfinite_owner_JSON:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)


class Book:
    def __init__(self,checkpoint):
        self.checkpoint,self.bytes,self.events = checkpoint,0,[]
        self.byte_cap,self.call_cap = 512 << 20,4000

    def read(self,path,pin=None,limit=1 << 20,body=False,nlink=1):
        self.checkpoint()
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path,"canonical_owner_file")
        need(len(self.events) < self.call_cap and (not body or limit <= 8 << 20),"owner_read_cap")
        item = dict(path=str(path),returned_bytes=0,complete=False,close_attempted=False,
                    close_returned=False,close_failure=None)
        self.events.append(item)
        wall,cpu,fd,primary = time.perf_counter_ns(),time.process_time_ns(),None,None
        def close_once():
            nonlocal fd
            closing,fd = fd,None
            item["close_attempted"] = True
            try:
                os.close(closing)
                item["close_returned"] = True
            except BaseException as error:
                item["close_failure"] = dict(type=type(error).__name__,message=str(error))
                raise
        try:
            fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == nlink
                 and 0 <= before.st_size <= limit,"bounded_owner_regular_file")
            if pin is not None:
                need(before.st_size == pin["bytes"],"owner_exact_file_size")
            digest,chunks = hashlib.sha256(),[]
            while item["returned_bytes"] < before.st_size:
                self.checkpoint()
                remaining = min(before.st_size-item["returned_bytes"],self.byte_cap-self.bytes)
                need(remaining > 0,"owner_metadata_byte_cap")
                block = os.read(fd,min(1 << 20,remaining))
                self.bytes += len(block)
                item["returned_bytes"] += len(block)
                need(block,"owner_complete_file_read")
                digest.update(block)
                if body:
                    chunks.append(block)
            after = os.fstat(fd)
            need(all(getattr(before,k) == getattr(after,k) for k in
                 ("st_dev","st_ino","st_size","st_mode","st_nlink","st_mtime_ns","st_ctime_ns")),
                 "owner_stable_open_file")
            observed = dict(bytes=item["returned_bytes"],sha256=digest.hexdigest())
            if pin is not None:
                need(observed == {k:pin[k] for k in ("bytes","sha256")},"owner_file_pin")
            close_once()
            self.checkpoint()
            item.update(complete=True,**observed)
            return (b"".join(chunks),observed) if body else observed
        except BaseException as error:
            primary = error
            item["failure"] = dict(type=type(error).__name__,message=str(error))
            raise
        finally:
            try:
                if fd is not None:
                    try:
                        close_once()
                    except BaseException:
                        if primary is None:
                            raise
            finally:
                item.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)

    def json(self,path,pin=None,limit=1 << 20):
        raw,identity = self.read(path,pin,limit,True)
        return strict(raw),identity

    def report(self):
        return dict(returned_bytes=self.bytes,calls=len(self.events),events=self.events,
            caps=dict(returned_bytes=self.byte_cap,calls=self.call_cap),
            scope="Explicit owner metadata/result reads only; imports, qualification IO and compression are separate.")


def inventory(root,checkpoint,byte_cap=16 << 20,file_cap=64):
    need(root.is_absolute() and root.resolve(strict=True) == root,"ordinary_owner_tree")
    files,total,dirs = {},0,0
    for base,names,leaves in os.walk(root,followlinks=False):
        checkpoint()
        dirs += 1
        need(dirs <= 16 and len(names)+len(leaves) <= file_cap+16,"bounded_owner_directory")
        for name in names:
            path = Path(base)/name
            need(not path.is_symlink() and path.is_dir(),"ordinary_owner_subdirectory")
        for name in leaves:
            path = Path(base)/name
            info = path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,"ordinary_owner_output")
            key = str(path.relative_to(root))
            files[key] = info.st_size
            total += info.st_size
            need(len(files) <= file_cap and total <= byte_cap,"owner_final_inventory_cap")
    checkpoint()
    return dict(files=files,file_count=len(files),directory_count=dirs,bytes=total)


def save(path,value):
    raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw) <= 8 << 20,"bounded_owner_JSON")
    with path.open("xb") as stream:
        count = stream.write(raw)
        need(count == len(raw),"complete_owner_JSON_write")
        stream.flush()
        os.fsync(stream.fileno())
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
