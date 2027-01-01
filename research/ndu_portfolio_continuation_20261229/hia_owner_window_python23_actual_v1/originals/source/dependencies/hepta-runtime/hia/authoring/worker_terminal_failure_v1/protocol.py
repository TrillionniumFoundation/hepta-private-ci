# Copyright 2026 TrillionniumFoundation; SPDX-License-Identifier: Apache-2.0
"""Fixed byte transport for the experimental terminal profile; no disposition policy."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import time
import uuid

REQUEST_MAGIC=b"HHTFRQ01"
RESULT_MAGIC=b"HHTFRS01"
REQUEST_BYTES=3008
BINDING_BYTES=448
RESULT_BYTES=256
BAD=1<<63
PROPERTIES=("LoadState","ActiveState","SubState","Result","MainPID","ExecMainPID",
    "InvocationID","Description","ControlGroup","RemainAfterExit","Restart","KillMode",
    "ProtectControlGroups","NoNewPrivileges","Delegate")

def sha(raw):
    return hashlib.sha256(raw).digest()

def canonical(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def decode(raw):
    def pairs(items):
        value={}
        for key,item in items:
            if key in value:
                raise ValueError("duplicate private observation field")
            value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite observation")))

def number(value):
    return value if type(value) is int and 0<=value<(1<<64) else BAD

def flag(value):
    return int(value) if type(value) is bool else BAD

def signed(value):
    return value&((1<<64)-1) if type(value) is int and -(1<<63)<=value<(1<<63) else BAD

def stamp(st):
    return (st.st_dev,st.st_ino,st.st_mode,st.st_nlink,st.st_uid,st.st_gid,
            st.st_size,st.st_mtime_ns,st.st_ctime_ns)

def capture(path,limit=1<<20):
    path=Path(path).absolute()
    if path.resolve(strict=True)!=path:
        raise ValueError("private observation path contains a symlink")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as handle:
        before=os.fstat(handle.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1
                or before.st_uid!=os.geteuid() or stat.S_IMODE(before.st_mode)!=0o600
                or not 0<=before.st_size<=limit):
            raise ValueError("private observation custody differs")
        raw=handle.read(limit+1)
        after=os.fstat(handle.fileno())
    current=path.lstat()
    if len(raw)!=before.st_size or stamp(before)!=stamp(after) or stamp(before)!=stamp(current):
        raise ValueError("private observation changed during capture")
    return raw

def publish(path,raw):
    path=Path(path)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    parent=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)

def env():
    value=dict(os.environ)
    value.update(LC_ALL="C",XDG_RUNTIME_DIR="/run/user/"+str(os.geteuid()),
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/"+str(os.geteuid())+"/bus")
    return value

def show(unit):
    result=subprocess.run(["/usr/bin/systemctl","--user","show",unit,"--no-pager",
        "--property="+",".join(PROPERTIES)],env=env(),stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=3,check=True)
    if len(result.stdout)>16384 or len(result.stderr)>4096:
        raise ValueError("unit observation exceeded bound")
    value={}
    for line in result.stdout.decode().splitlines():
        key,item=line.split("=",1)
        if key in value:
            raise ValueError("duplicate systemd property")
        value[key]=item
    if set(value)!=set(PROPERTIES):
        raise ValueError("incomplete systemd properties")
    return value

def namespace_id():
    return int(re.fullmatch(r"cgroup:\[([0-9]+)\]",os.readlink("/proc/self/ns/cgroup"))[1])

def ticks(pid):
    return int(Path("/proc/"+str(pid)+"/stat").read_text().rsplit(") ",1)[1].split()[19])

def cgroup_path():
    paths=[row[3:] for row in Path("/proc/self/cgroup").read_text().splitlines() if row.startswith("0::")]
    if len(paths)!=1:
        raise ValueError("unified cgroup identity unavailable")
    return paths[0]

def cgroup_fd(path):
    if not path.startswith("/") or any(p in ("",".","..") for p in path.split("/")[1:]):
        raise ValueError("noncanonical cgroup path")
    fd=os.open("/sys/fs/cgroup",os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        for part in path.split("/")[1:]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd)
            fd=child
        import ctypes
        st=(ctypes.c_long*32)()
        libc=ctypes.CDLL(None,use_errno=True)
        libc.fstatfs.argtypes=(ctypes.c_int,ctypes.c_void_p)
        libc.fstatfs.restype=ctypes.c_int
        if libc.fstatfs(fd,ctypes.byref(st))!=0 or st[0]!=0x63677270:
            raise ValueError("observation is outside the actual cgroup v2 filesystem")
        return fd
    except BaseException:
        os.close(fd)
        raise

def events(fd):
    stream=os.open("cgroup.events",os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=fd)
    try:
        raw=os.read(stream,4097)
    finally:
        os.close(stream)
    if len(raw)>4096:
        raise ValueError("kernel events exceeded bound")
    values={}
    for row in raw.decode("ascii").splitlines():
        key,value=row.split(" ")
        if key in values:
            raise ValueError("duplicate kernel event")
        values[key]=int(value)
    return raw,values

def origin(request,owner_raw,request_raw):
    path=cgroup_path()
    fd=cgroup_fd(path)
    try:
        st=os.fstat(fd)
        raw,_=events(fd)
    finally:
        os.close(fd)
    return {"schema":"hepta.runtime.experimental-terminal-origin.v1",
        "job_id":request["job_id"],"unit":request["unit"],"description":request["description"],
        "launch_nonce":request["launch_nonce"],"owner_sha256":sha(owner_raw).hex(),
        "request_file_sha256":sha(request_raw).hex(),"request_digest":request["request_digest"],
        "subject_sha256":request["subject_sha256"],"lease_sha256":request["lease_sha256"],
        "job_sha256":request["job_sha256"],"authority_sha256":request["authority_sha256"],
        "policy_source_sha256":request["policy_source_sha256"],"profile":request["profile"],
        "boot_id":str(uuid.UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip())),
        "namespace":namespace_id(),"cgroup_path":path,"device":st.st_dev,"inode":st.st_ino,
        "supervisor_pid":os.getpid(),"supervisor_start_ticks":ticks(os.getpid()),
        "supervisor_uid":os.geteuid(),"invocation_id":os.environ["INVOCATION_ID"],
        "events_before_spawn":raw.decode("ascii")}

def binding(owner_raw,request_raw,origin_raw,*,observed=False):
    owner,request,record=map(decode,(owner_raw,request_raw,origin_raw))
    logical=record if observed else request
    full=sha(b"hepta.runtime.experimental-terminal-binding.v1\0"+owner_raw+request_raw+origin_raw)
    hashes=[full,bytes.fromhex(record["owner_sha256"]) if observed else sha(owner_raw)]
    hashes.extend(bytes.fromhex(logical[key]) for key in
        ("request_digest","subject_sha256","lease_sha256","job_sha256","authority_sha256"))
    raw=b"".join(hashes)
    raw+=bytes.fromhex(record["launch_nonce"] if observed else request["launch_nonce"])
    raw+=bytes.fromhex(record["invocation_id"])+uuid.UUID(record["boot_id"]).bytes
    raw+=struct.pack("<6Q",record["namespace"],record["device"],record["inode"],
        record["supervisor_pid"],record["supervisor_start_ticks"],record["supervisor_uid"])
    raw+=sha((record["unit"] if observed else request["unit"]).encode())
    raw+=sha(record["cgroup_path"].encode())
    raw+=sha((record["description"] if observed else request["description"]).encode())
    raw+=bytes.fromhex(record["request_file_sha256"]) if observed else sha(request_raw)
    if len(raw)!=BINDING_BYTES:
        raise ValueError("binding transport extent differs")
    return raw

class CgroupPin:
    """Live original descriptor custody; it cannot be recreated after disappearance."""
    def __init__(self,record):
        self.creator=os.getpid()
        self.closed=False
        self.record=record
        self.directory=self.events=self.processes=None
        try:
            self.directory=cgroup_fd(record["cgroup_path"])
            self.events=os.open("cgroup.events",os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=self.directory)
            self.processes=os.open("cgroup.procs",os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=self.directory)
            self.identities=[self.identity(fd) for fd in (self.directory,self.events,self.processes)]
            raw,error=self.read(self.events,4096)
            processes,process_error=self.read(self.processes,65536)
            if error or process_error or b"populated 1\n" not in raw:
                raise ValueError("original live cgroup custody was not captured")
            self.initial={"events":raw.decode("ascii"),"processes":processes.decode("ascii"),
                "identities":self.identities,"observer_pid":self.creator}
        except BaseException:
            self.close()
            raise

    @staticmethod
    def identity(fd):
        st=os.fstat(fd)
        return (st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid)

    @staticmethod
    def read(fd,limit):
        try:
            os.lseek(fd,0,os.SEEK_SET)
            raw=os.read(fd,limit+1)
        except OSError as exc:
            return b"",exc.errno
        if len(raw)>limit:
            raise ValueError("original kernel descriptor exceeded its bound")
        return raw,0

    def check(self):
        if self.closed or self.creator!=os.getpid():
            raise ValueError("original cgroup descriptor custody is closed or from another process")
        observed=[self.identity(fd) for fd in (self.directory,self.events,self.processes)]
        if observed!=self.identities:
            raise ValueError("original cgroup descriptor identity changed")

    def close(self):
        if not self.closed:
            for fd in (self.processes,self.events,self.directory):
                if fd is not None:
                    os.close(fd)
            self.closed=True

def kernel_snapshot(record,pin=None):
    temporary=pin is None
    pin=CgroupPin(record) if temporary else pin
    try:
        pin.check()
        props=show(record["unit"])
        st=os.fstat(pin.directory)
        event_raw,event_error=pin.read(pin.events,4096)
        process_raw,process_error=pin.read(pin.processes,65536)
        populated=BAD
        if event_error==0:
            fields={}
            for line in event_raw.decode("ascii").splitlines():
                key,value=line.split(" ")
                if key in fields:
                    raise ValueError("duplicate original kernel event")
                fields[key]=int(value)
            populated=number(fields.get("populated"))
        member_error=0
        try:
            fresh=os.open("cgroup.events",os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=pin.directory)
            try:
                if pin.identity(fresh)!=pin.identities[1]:
                    member_error=BAD
            finally:
                os.close(fresh)
        except OSError as exc:
            member_error=exc.errno
        path_error=0
        try:
            fresh=cgroup_fd(record["cgroup_path"])
            try:
                if pin.identity(fresh)!=pin.identities[0]:
                    path_error=BAD
            finally:
                os.close(fresh)
        except OSError as exc:
            path_error=exc.errno
        raw=uuid.UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip()).bytes
        raw+=struct.pack("<3Q",namespace_id(),st.st_dev,st.st_ino)
        invocation=bytes.fromhex(props["InvocationID"])
        if len(invocation)!=16:
            raise ValueError("unit invocation is unavailable")
        raw+=invocation
        fields=(int(props["ExecMainPID"]),int(props["MainPID"]),
            {"active":1}.get(props["ActiveState"],BAD),
            {"running":1,"exited":2}.get(props["SubState"],BAD),
            {"success":1}.get(props["Result"],BAD),{"loaded":1}.get(props["LoadState"],BAD),
            {"yes":1,"no":0}.get(props["RemainAfterExit"],BAD),
            {"no":0}.get(props["Restart"],BAD),{"control-group":1}.get(props["KillMode"],BAD),
            {"yes":1,"no":0}.get(props["ProtectControlGroups"],BAD),
            {"yes":1,"no":0}.get(props["NoNewPrivileges"],BAD),
            {"yes":1,"no":0}.get(props["Delegate"],BAD),populated)
        raw+=struct.pack("<13Q",*fields)
        raw+=sha(record["unit"].encode())+sha(props["ControlGroup"].encode())+sha(props["Description"].encode())
        if len(raw)!=256:
            raise ValueError("kernel packet extent differs")
        pin.check()
        descriptor=struct.pack("<8Q",1,event_error,process_error,member_error,path_error,1,1,1)
        return raw,{"properties":props,"events":event_raw.decode("ascii"),"processes":process_raw.decode("ascii"),
            "boot_id":str(uuid.UUID(bytes=raw[:16])),"namespace":namespace_id(),"device":st.st_dev,"inode":st.st_ino,
            "nlink_diagnostic_only":st.st_nlink,"original_descriptor_identities":pin.identities,
            "events_errno":event_error,"processes_errno":process_error,
            "original_member_open_errno":member_error,"original_path_open_errno":path_error},descriptor
    finally:
        if temporary:
            pin.close()

def packet(directory,operation,actual_policy_pin,prior=bytes(256),pin=None):
    directory=Path(directory)
    if operation==2 and (pin is None or pin.closed):
        raise ValueError("original live cgroup pin is required; no post-exit reacquisition")
    names=("owner.json","request.json","origin.json","exit.json","exit.witness.json")
    captured={name:capture(directory/name) for name in names}
    owner_raw,request_raw,origin_raw,exit_raw,witness_raw=(captured[name] for name in names)
    request,record,terminal,witness=map(decode,(request_raw,origin_raw,exit_raw,witness_raw))
    if operation==2 and (os.getpid()!=request["observer_pid"]
            or ticks(os.getpid())!=request["observer_start_ticks"]):
        raise ValueError("original observer incarnation differs")
    expected=binding(owner_raw,request_raw,origin_raw)
    observed=bytes.fromhex(terminal["bindings_hex"])
    if len(observed)!=448 or len(prior)!=256:
        raise ValueError("fixed binding or retention extent differs")
    start=time.monotonic_ns()
    before,before_facts,before_descriptor=kernel_snapshot(record,pin)
    after,after_facts,after_descriptor=kernel_snapshot(record,pin)
    end=time.monotonic_ns()
    logs=terminal["logs"]
    out,err=logs["stdout"],logs["stderr"]
    log_raw={name:capture(directory/(name+".log"),16<<20) for name in ("stdout","stderr")}
    widths={name:len(raw) for name,raw in log_raw.items()}
    words=(int.from_bytes(REQUEST_MAGIC,"little"),1,operation,number(request.get("profile")),
        number(terminal.get("terminal_publication_protocol")),flag(terminal.get("status_authoritative")),
        flag(terminal.get("launch_confirmed")),flag(terminal.get("child_reaped")),
        flag(terminal.get("output_complete")),flag(terminal.get("output_durable")),
        len(terminal["cleanup_errors"]) if type(terminal.get("cleanup_errors")) is list else BAD,
        flag(terminal.get("effect_unknown")),flag(terminal.get("timed_out")),flag(terminal.get("cancelled")),
        signed(terminal.get("exit_code")),signed(terminal.get("child_exit_code")),number(out.get("seen")),number(out.get("stored")),widths["stdout"],
        flag(out.get("synced")),number(err.get("seen")),number(err.get("stored")),widths["stderr"],
        flag(err.get("synced")),flag(out.get("truncated")),flag(err.get("truncated")),
        len(out["errors"])+len(err["errors"]) if type(out.get("errors")) is list and type(err.get("errors")) is list else BAD,
        number(terminal.get("child_wait_errno")),start,end,number(witness.get("terminal_publication_protocol")),0)
    # Header time offsets are 224 and 232; word 30 carries the witness protocol.
    words=list(words)
    if len(words)!=32:
        raise ValueError("fixed terminal header extent differs")
    raw=struct.pack("<32Q",*words)+expected+observed+before+after
    exit_again=capture(directory/"exit.json")
    raw+=sha(exit_raw)+bytes.fromhex(witness["exit_sha256"])+sha(exit_again)+sha(witness_raw)
    raw+=sha(request_raw)+sha(owner_raw)+sha(origin_raw)+bytes.fromhex(actual_policy_pin)
    raw+=bytes.fromhex(request["policy_source_sha256"])+bytes.fromhex(record["policy_source_sha256"])
    raw+=bytes(64)+prior
    witness_binding=bytes.fromhex(witness["bindings_hex"])
    if len(witness_binding)!=448:
        raise ValueError("witness binding transport extent differs")
    raw+=witness_binding
    raw+=bytes.fromhex(out["sha256"])+sha(log_raw["stdout"])
    raw+=bytes.fromhex(err["sha256"])+sha(log_raw["stderr"])
    raw+=before_descriptor+after_descriptor
    if len(raw)!=REQUEST_BYTES:
        raise ValueError("complete terminal packet extent differs")
    for name,original in captured.items():
        if capture(directory/name)!=original:
            raise ValueError("original private evidence changed across observation")
    for name,original in log_raw.items():
        if capture(directory/(name+".log"),16<<20)!=original:
            raise ValueError("original stream changed across observation")
    return raw,{"before":before_facts,"after":after_facts,"input_sha256":sha(raw).hex(),
        "private_evidence_sha256":{name:sha(value).hex() for name,value in captured.items()}}

def result(raw):
    if len(raw)!=256 or raw[:8]!=RESULT_MAGIC:
        raise ValueError("native policy result extent or magic differs")
    fields=struct.unpack("<8Q",raw[:64])
    return {"version":fields[1],"status":fields[2],"action":fields[3],"outcome":fields[4],
        "operation":fields[5],"authority_flags":[fields[6],fields[7]],
        "bindings_sha256":raw[64:96].hex(),"exit_sha256":raw[96:128].hex(),
        "origin_sha256":raw[128:160].hex(),"policy_source_sha256":raw[160:192].hex(),
        "request_digest":raw[192:224].hex(),"lease_sha256":raw[224:256].hex()}
