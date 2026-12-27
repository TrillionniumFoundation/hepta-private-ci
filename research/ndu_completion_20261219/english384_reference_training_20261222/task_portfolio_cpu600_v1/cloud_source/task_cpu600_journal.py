"""Append-only bounded output frames, including explicit incomplete-tail evidence."""
import os
import stat
import struct
from pathlib import Path
from task_cpu600_frames import (MAGIC, PHYSICAL_CAP, HEADER_CAP, pin, need,
                               encode_frame, decode_record, decode_archive)


class Journal:
    def __init__(self, directory, allowed, tick, work, filename="science.frames"):
        need(filename in ("science.frames","data.frames","source.frames"), "fixed physical journal name")
        self.path = Path(directory) / filename
        self.allowed, self.tick, self.work = set(allowed), tick, work
        self.rows, self.expected = {}, {}
        self.position, self.complete_end, self.logical_bytes = 0, 0, 0
        self.poisoned, self.closed = False, False
        need(not self.path.exists() and not self.path.is_symlink(), "fresh output journal")
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.work["opens"] = self.work.get("opens",0) + 1
        try:
            self._write(MAGIC)
            self._sync()
            need(self._read_at(0,len(MAGIC)) == MAGIC, "journal magic full readback")
            self.complete_end = self.position
        except BaseException:
            self.poisoned = True
            self.close()
            raise

    def _budget(self, key, amount, limit):
        value = self.work.get(key,0) + amount
        need(value <= limit, "bounded journal I/O:" + key)
        self.work[key] = value

    def _sync(self):
        self._budget("fsync_attempts",1,512)
        os.fsync(self.fd)
        self.work["fsyncs"] = self.work.get("fsyncs",0) + 1

    def _write(self, raw, row=None):
        cursor = 0
        while cursor < len(raw):
            self.tick()
            size = min(65536,len(raw)-cursor)
            need(self.position + size <= PHYSICAL_CAP, "physical4MiB journal reservation")
            self._budget("write_attempts",1,8192)
            amount = os.write(self.fd,raw[cursor:cursor+size])
            need(0 < amount <= size, "journal write progress")
            cursor += amount
            self.position += amount
            self.work["written_bytes"] = self.work.get("written_bytes",0) + amount
            if row is not None:
                row["physical_written"] += amount

    def _read_at(self, offset, length):
        chunks, got = [], 0
        while got < length:
            self.tick()
            self._budget("read_attempts",1,8192)
            part = os.pread(self.fd,min(65536,length-got),offset+got)
            need(part, "complete journal record readback")
            chunks.append(part)
            got += len(part)
            self.work["read_bytes"] = self.work.get("read_bytes",0) + len(part)
        return b"".join(chunks)

    def persist(self, name, raw, member_cap):
        self.tick()
        need(not self.closed and not self.poisoned, "unpoisoned live append-only journal")
        need(name in self.allowed and name not in self.rows and type(raw) is bytes,
             "one declared logical output")
        row = {"name":name,"intended":pin(raw),"complete":False,"physical_written":0,
               "offset":self.position,"frame_bytes":None,"failure":None}
        self.rows[name] = row
        try:
            need(self.logical_bytes + len(raw) < 64 << 20,
                 "explicit64MiB aggregate uncompressed output cap")
            frame, header = encode_frame(name,raw,member_cap,self.work)
            row["frame_bytes"], row["compressed"] = len(frame), {
                "bytes":header["zbytes"],"sha256":header["zsha256"]}
            need(self.position + len(frame) <= PHYSICAL_CAP,
                 "whole next frame fits unchanged physical4MiB cap")
            self._write(frame,row)
            self._sync()
            actual = self._read_at(row["offset"],len(frame))
            need(actual == frame, "whole physical frame readback")
            hs = struct.unpack(">I",actual[:4])[0]
            need(0 < hs <= HEADER_CAP, "saved bounded header")
            returned_name, decoded, _ = decode_record(
                actual[4:4+hs],actual[4+hs:],{name:row["intended"]},
                member_cap,(64<<20)-self.logical_bytes,self.work)
            need(returned_name == name and decoded == raw,
                 "whole logical output survives compressed persistence")
            self.expected[name] = row["intended"]
            self.logical_bytes += len(raw)
            self.complete_end = self.position
            row["complete"] = True
            return {"name":name,**row["intended"]}
        except BaseException as exc:
            self.poisoned = True
            row["failure"] = {"type":type(exc).__name__,"message":str(exc)[:2000]}
            row["unpersisted_or_unverified_tail"] = True
            raise

    def verify(self):
        """Read every complete frame again; retain, but never certify, a partial tail."""
        self.tick()
        need(not self.closed, "journal open during final verification")
        before = os.fstat(self.fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and stat.S_IMODE(before.st_mode) == 0o600
             and before.st_size == self.position <= PHYSICAL_CAP,
             "regular bounded journal with expected physical length")
        raw = self._read_at(0,self.position)
        after, named = os.fstat(self.fd), os.stat(self.path,follow_symlinks=False)
        identity = lambda value:(value.st_dev,value.st_ino,value.st_mode,value.st_nlink,
                                  value.st_size,value.st_mtime_ns,value.st_ctime_ns)
        need(identity(before) == identity(after) == identity(named),
             "stable named journal identity and full final read")
        need(0 <= self.complete_end <= len(raw), "bounded complete prefix")
        if self.expected:
            decoded = decode_archive(raw[:self.complete_end],self.expected,64<<20,
                                     64<<20,self.tick,self.work)
            need(set(decoded) == set(self.expected), "whole completed logical prefix")
        else:
            need(raw[:self.complete_end] in (b"",MAGIC), "empty journal prefix")
        incomplete = [name for name,row in self.rows.items() if not row["complete"]]
        return {"physical":pin(raw),"complete_prefix_bytes":self.complete_end,
                "physical_tail_bytes":len(raw)-self.complete_end,
                "logical_bytes":self.logical_bytes,"complete_members":dict(self.expected),
                "rows":self.rows,"incomplete_names":incomplete,
                "poisoned":self.poisoned,
                "complete":not self.poisoned and not incomplete
                           and self.complete_end == len(raw),
                "unpersisted_tail_is_not_a_complete_result":True}

    def close(self):
        if not self.closed:
            self.closed = True
            fd,self.fd = self.fd,None
            self.work["close_attempts"] = self.work.get("close_attempts",0) + 1
            os.close(fd)
            self.work["closes"] = self.work.get("closes",0) + 1
