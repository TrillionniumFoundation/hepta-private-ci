# Copyright 2026 TrillionniumFoundation; SPDX-License-Identifier: Apache-2.0
"""Fixed development terminal image; immutable operator capture and sealed RX.

The Buffer/Image guards are preserved from the previously qualified diagnostic
loader. Input files additionally retain their original descriptor identities.
This optional profile grants no cold or production compiler admission.
"""
from __future__ import annotations
import ctypes
import fcntl
import hashlib
import json
import mmap
import os
from pathlib import Path
import stat
import sys
import time

COMPILER_SHA="515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
SOURCE_SHA="a39f539add17763fe3be21beab2402c70929ba93e47eeeaf9ccd07fe99960f08"
IMAGE_SHA="65e07083bb99c4466ba8e939f1467345e1d8e66a54749ee6799d0c7be35fda8d"
PROFILE="same-boot-native-terminal-development-v1"
INSTALLED_GATEWAY_PROFILE="same-boot-system-manager-installed-gateway-development-v1"
COMPILER_PROFILES={
    PROFILE:COMPILER_SHA,
    "same-boot-native-terminal-development-v2":
        "b795b6c7113388d6beb58e0e545164ad1cd03cc30ab07a7786b740efe4b9df96",
}

def require(ok,message):
    if not ok:raise ValueError("original terminal image: "+message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def stamp(st):
    return (st.st_dev,st.st_ino,st.st_mode,st.st_nlink,st.st_uid,st.st_gid,
        st.st_size,st.st_mtime_ns,st.st_ctime_ns)

def decode(raw):
    def pairs(items):
        out={}
        for key,value in items:
            require(key not in out,"duplicate input key")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite input")))

def canonical(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode()

class Inputs:
    def __init__(self,deadline):
        self.deadline=deadline
        self.files={}
        self.closed=False

    def _open(self,path):
        require(not self.closed and time.monotonic()<self.deadline,"capture deadline expired")
        path=str(path)
        require(path.startswith("/") and all(x not in ("",".","..") for x in path.split("/")[1:]),
            "noncanonical immutable path")
        walk=os.O_PATH|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
        parent=os.open("/",walk)
        try:
            parts=path.split("/")[1:]
            for part in parts[:-1]:
                child=os.open(part,walk,dir_fd=parent)
                os.close(parent)
                parent=child
            return os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,dir_fd=parent)
        finally:os.close(parent)

    def _read(self,fd):
        before=os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink==1
            and before.st_uid in (0,os.geteuid()) and before.st_mode&0o022==0
            and 0<before.st_size<=1<<20,"immutable input type, custody or extent differs")
        raw=bytearray()
        while len(raw)<=before.st_size:
            require(time.monotonic()<self.deadline,"original capture deadline expired")
            part=os.pread(fd,min(65536,before.st_size+1-len(raw)),len(raw))
            if not part:break
            raw.extend(part)
        require(len(raw)==before.st_size and stamp(os.fstat(fd))==stamp(before),"captured file changed")
        return bytes(raw),stamp(before)

    def read(self,path):
        path=str(path)
        fresh=self._open(path)
        try:
            raw,identity=self._read(fresh)
            if path in self.files:
                held,original,old_identity=self.files[path]
                require(identity==old_identity and raw==original and self._read(held)==(original,old_identity),
                    "original immutable descriptor or locator changed")
            else:
                self.files[path]=(fresh,raw,identity)
                fresh=None
            return raw
        finally:
            if fresh is not None:os.close(fresh)

    def recheck(self):
        for path in tuple(self.files):self.read(path)

    def close(self):
        if not self.closed:
            self.closed=True
            for fd,_,_ in self.files.values():os.close(fd)

class Buffer:
    """Both boundaries are inaccessible pages; source is separately checked."""
    def __init__(self, size):
        assert 0 <= size <= 16 << 20
        self.size = size
        page = mmap.PAGESIZE
        usable = (size + page - 1) // page * page
        self.mapping = mmap.mmap(-1, usable + 2 * page, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS)
        base = ctypes.addressof(ctypes.c_char.from_buffer(self.mapping))
        libc = ctypes.CDLL(None)
        libc.mprotect.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)
        assert libc.mprotect(base, page, 0) == libc.mprotect(base + page + usable, page, 0) == 0
        self.address = base + page + usable - size

    def read(self, size=None, at=0):
        size = self.size if size is None else size
        assert 0 <= at <= at + size <= self.size
        return ctypes.string_at(self.address + at, size)

    def grow(self, size):
        assert self.size < size <= 16 << 20
        result = Buffer(size)
        if self.size:
            ctypes.memmove(result.address, self.address, self.size)
        self.close()
        return result

    def close(self):
        self.mapping.close()


class Image:
    """Sealed development image; no production or cold compiler admission."""
    def __init__(self, row, inputs, compiler_sha=COMPILER_SHA):
        require(compiler_sha in COMPILER_PROFILES.values(), "unsupported fixed compiler image")
        source = inputs.read(row['source'])
        image = inputs.read(row['image'])
        receipt_path = Path(row['compile_receipt'])
        receipt = json.loads(inputs.read(receipt_path))
        assert hashlib.sha256(source).hexdigest() == row['source_sha256'] == receipt['input_sha256']
        assert hashlib.sha256(image).hexdigest() == row['image_sha256'] == receipt['produced_sha256']
        assert receipt['status'] == 'returned' and receipt['abi_status'] == 0
        assert receipt['artifact_sha256'] == receipt['image_sha256'] == compiler_sha
        assert receipt['core_u32'] == receipt['result_u64'] == receipt['produced_bytes'] == len(image)
        assert receipt['source_unchanged'] is True and receipt['forbidden_compiler_modules_loaded'] == []
        assert receipt['limits']['output_capacity'] == receipt['limits']['workspace_bytes'] == 1 << 20
        assert inputs.read(row['compile_input']) == source
        full_output = inputs.read(row['compile_output'])
        assert len(full_output) == 1 << 20 and full_output[:len(image)] == image
        assert hashlib.sha256(full_output).hexdigest() == receipt['output_sha256']
        self.row = row
        self.size = len(image)
        libc = ctypes.CDLL(None, use_errno=True)
        libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
        libc.mmap.restype = ctypes.c_void_p
        libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        libc.munmap.restype = ctypes.c_int
        self.libc = libc
        descriptor = os.memfd_create('hia-terminal-original-development', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        try:
            cursor = 0
            while cursor < len(image):
                count = os.write(descriptor, image[cursor:])
                assert count > 0
                cursor += count
            # Linux UAPI values, also used by the retained runtime loader.
            # Python builds do not all export the symbolic fcntl constants.
            seals = 0x0008 | 0x0004 | 0x0002 | 0x0001
            fcntl.fcntl(descriptor, 1033, seals)
            assert fcntl.fcntl(descriptor, 1034) & seals == seals
            address = libc.mmap(None, len(image), mmap.PROT_READ | mmap.PROT_EXEC, mmap.MAP_PRIVATE, descriptor, 0)
            assert address not in (None, ctypes.c_void_p(-1).value)
            self.address = address
            self.entry = ctypes.CFUNCTYPE(ctypes.c_uint64, *([ctypes.c_void_p, ctypes.c_uint64] * 3))(address)
        finally:
            os.close(descriptor)

    def call(self, raw, out, work):
        assert len(raw) <= 1 << 20
        request = Buffer(len(raw))
        try:
            if raw:
                ctypes.memmove(request.address, raw, len(raw))
            result = self.entry(request.address, len(raw), out.address, out.size, work.address, work.size)
            assert request.read() == raw
            assert 0 <= result <= 0xffffffff
            return result
        finally:
            request.close()

    def close(self):
        self.entry = None
        assert self.libc.munmap(self.address, self.size) == 0



class Native:
    def __init__(self,capture,deadline):
        require(sys.platform=="linux" and os.uname().machine=="x86_64"
            and not sys.flags.optimize and sys.flags.isolated and sys.flags.no_site
            and sys.dont_write_bytecode,"fixed isolated Linux interpreter is required")
        self.inputs=Inputs(deadline)
        self.image=None
        self.calls=0
        try:
            require(type(capture) is dict and set(capture)=={"selection","manifest_json"},
                "closed captured selection required")
            selected=capture["selection"]
            require(set(selected)=={"profile","manifest","manifest_sha256"}
                and type(selected["profile"]) is str and selected["profile"] in COMPILER_PROFILES,
                "unsupported operator selection")
            compiler_sha=COMPILER_PROFILES[selected["profile"]]
            raw=self.inputs.read(selected["manifest"])
            require(raw==capture["manifest_json"].encode() and sha(raw)==selected["manifest_sha256"],
                "complete original operator manifest changed")
            manifest=decode(raw)
            fields={"schema","profile","compiler_sha256","policy_source","policy_image",
                "compiler_input","compiler_output","compiler_receipt","cold_qualified","whole_stack_closure"}
            installed = selected["profile"] == INSTALLED_GATEWAY_PROFILE
            if installed:fields.add("manager_installation")
            require(type(manifest) is dict and set(manifest)==fields and canonical(manifest)==raw
                and manifest["schema"]=="hepta.hia.worker-terminal-native-manifest.v1"
                and manifest["profile"]==selected["profile"] and manifest["compiler_sha256"]==compiler_sha
                and manifest["cold_qualified"] is False and manifest["whole_stack_closure"] is False,
                "manifest does not select the bounded development profile")
            paths={selected["manifest"]}
            members=("policy_source","policy_image","compiler_input","compiler_output","compiler_receipt")
            if installed:members+=("manager_installation",)
            for key in members:
                row=manifest[key]
                require(type(row) is dict and set(row)=={"path","sha256"} and row["path"] not in paths,
                    "immutable manifest member overlaps")
                paths.add(row["path"])
                require(sha(self.inputs.read(row["path"]))==row["sha256"],"complete "+key+" pin differs")
            require(manifest["policy_source"]["sha256"]==manifest["compiler_input"]["sha256"]==SOURCE_SHA
                and manifest["policy_image"]["sha256"]==IMAGE_SHA,"fixed HIA/image identity differs")
            self.row={"source":manifest["policy_source"]["path"],"source_sha256":SOURCE_SHA,
                "image":manifest["policy_image"]["path"],"image_sha256":IMAGE_SHA,
                "compile_receipt":manifest["compiler_receipt"]["path"],
                "compile_input":manifest["compiler_input"]["path"],
                "compile_output":manifest["compiler_output"]["path"]}
            self.pin=SOURCE_SHA
            self.image=Image(self.row,self.inputs,compiler_sha)
            self.inputs.recheck()
        except BaseException:
            self.close()
            raise

    def once(self,wire,deadline):
        self.inputs.deadline=deadline
        self.inputs.recheck()
        out,work=Buffer(320),Buffer(64)
        try:
            ctypes.memset(out.address,0xa5,out.size)
            ctypes.memset(work.address,0x5a,work.size)
            returned=self.image.call(wire,out,work)
            self.calls+=1
            raw=out.read()
            require(work.read()==b"\x5a"*64,"stateless policy modified its workspace")
            require(returned==256 and raw[256:]==b"\xa5"*64,"native result or untouched output tail differs")
            self.inputs.recheck()
            return raw[:256]
        finally:
            out.close()
            work.close()

    def close(self):
        try:
            if self.image is not None:self.image.close();self.image=None
        finally:self.inputs.close()
