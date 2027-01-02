# Copyright 2026 TrillionniumFoundation; SPDX-License-Identifier: Apache-2.0
"""Private original Worker custody: live descriptors survive outside its unit.

All eligibility and lease transitions still execute the two selected HIA images.
This optional same-boot development route never recreates a lost keeper or its
cgroup descriptors. Its socket only admits the complete first owner envelope.
"""
from __future__ import annotations
from contextlib import contextmanager
import base64
import errno
import hashlib
import json
import os
from pathlib import Path
import select
import re
import socket
import struct
import subprocess
import sys
import time
import types
import uuid
import zlib

QUERY_SCHEMA="hepta.hia.worker-terminal-custody-request.v1"
PROOF_SCHEMA="hepta.hia.worker-terminal-custody-proof.v1"
RESULT_SCHEMA="hepta.hia.worker-terminal-custody-result.v1"
CUSTODY_FILE="worker-terminal-custody.json"
PROOF_FILE="worker-terminal-custody-proof.json"
LOCK_FILE="worker-terminal-custody.lock"
RETAIN_FILE="worker-terminal-retain.bin"

def require(ok,message):
    if not ok:raise ValueError("original Worker custody: "+message)

def namespace(source,name,extra=None):
    scope={"__name__":name}
    if extra:scope.update(extra)
    exec(compile(source,"<compiled-runtime:"+name+">","exec",dont_inherit=True,optimize=0),scope)
    return types.SimpleNamespace(**scope)

def setup(sources):
    global p,native,core,COMPILED_SOURCES
    require(type(sources) is dict and set(sources)=={"protocol","native","capture","terminal","directory","custody"},
        "fixed compiled source closure required")
    COMPILED_SOURCES=sources
    # Python is capture and effect transport. It never reconstructs HIA policy.
    p=namespace(sources["protocol"],"terminal_wire")
    native=namespace(sources["native"],"terminal_image")
    core=namespace(sources["terminal"],"terminal_original_io",{
        "DIRECTORY_SOURCE":sources["directory"],"CAPTURE_SOURCE":sources["capture"]})
    # The actual functions retain their original module global dictionary.
    scope=core.OriginalJob.__init__.__globals__
    scope["PROOF_FILE"]=PROOF_FILE
    scope["LOCK_FILE"]=LOCK_FILE

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def boot():
    return str(uuid.UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip()))

def namespace_number(value):
    # The production pre-exec observer retains the original /proc link text.
    # Only its exact kernel spelling is projected into the HIA u64 field.
    match=re.fullmatch(r"cgroup:\[([0-9]+)\]",value) if type(value) is str else None
    require(match is not None,"original kernel cgroup namespace spelling differs")
    return int(match[1])

def query(q):
    require(type(q) is dict and set(q)=={"schema","bindings","ledger","terminal","timeout_seconds","custody_seconds"}
        and q["schema"]==QUERY_SCHEMA,"closed original private request required")
    require(type(q["custody_seconds"]) is int and 60<q["custody_seconds"]<=86400,
        "finite original keeper lifetime required")
    old={"schema":core.REQUEST_SCHEMA,"bindings":q["bindings"],**q["ledger"],
        "timeout_seconds":q["timeout_seconds"]}
    b=core.validate_query(old)
    return b,old

def remaining(deadline):
    value=deadline-time.monotonic()
    require(value>0,"original operation deadline expired")
    return value

def read_frame(stream,deadline,limit=65536):
    raw=bytearray()
    needed=4
    while len(raw)<needed:
        stream.settimeout(remaining(deadline))
        chunk=stream.recv(needed-len(raw))
        require(chunk,"incomplete original keeper response")
        raw.extend(chunk)
        if len(raw)==4 and needed==4:
            size=struct.unpack("<I",raw)[0]
            require(0<size<=limit,"keeper message exceeded its bound")
            needed=4+size
    return p.decode(bytes(raw[4:]))

def send_frame(stream,value,deadline):
    raw=p.canonical(value)
    require(0<len(raw)<=65536,"keeper message exceeded its bound")
    stream.settimeout(remaining(deadline))
    stream.sendall(struct.pack("<I",len(raw))+raw)

def peer(stream):
    return struct.unpack("3i",stream.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))

def socket_name(b,nonce):
    return "hepta-terminal-"+sha(p.canonical({"owner":b["owner_sha256"],
        "job":b["job_id"],"nonce":nonce}))

def private_publish(job,name,raw):
    job.check()
    fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=job.fd)
    with os.fdopen(fd,"wb") as out:
        out.write(raw);out.flush();os.fsync(out.fileno())
    os.fsync(job.fd)
    require(job.read(name,len(raw))==raw,"durable original publication differs")

def record_for_pin(origin,request):
    return {"cgroup_path":origin["cgroup_path"],"unit":request["unit"]+".service",
        "description":"Hepta Runtime job "+request["job_id"]+" "+request["launch_nonce"],
        "supervisor_pid":origin["supervisor_pid"],"supervisor_start_ticks":int(origin["supervisor_start_ticks"]),
        "supervisor_uid":origin["supervisor_uid"],"namespace":namespace_number(origin["cgroup_namespace"]),
        "device":origin["cgroup_device"],"inode":origin["cgroup_inode"],
        "boot_id":origin["boot_id"],"invocation_id":origin["invocation_id"]}

def original(job,q,custody_raw):
    b,_=query(q)
    request_raw=job.read("request.json",4<<20)
    request=p.decode(request_raw)
    require(type(request) is dict and request.get("hia_worker_terminal")==q
        and all(request.get(k)==b[k] for k in ("job_id","job_dir","unit","request_digest"))
        and type(request.get("hia_worker_cgroup_protocol")) is int
        and request["hia_worker_cgroup_protocol"]==1,"complete original native request differs")
    selected=request.get("hia_worker_release")
    require(type(selected) is dict and selected.get("subject_sha256")==b["subject_sha256"]
        and sha(selected["subject_json"].encode())==b["subject_sha256"],"original selected Worker differs")
    custody=p.decode(custody_raw)
    require(custody["request_sha256"]==sha(request_raw) and custody["bindings"]==b
        and custody["query_sha256"]==sha(p.canonical(q)),"original keeper request binding differs")
    started_raw=job.read("started.json",16384)
    started=p.decode(started_raw)
    origin_raw=job.read("worker-release-cgroup.json",16384)
    origin=p.decode(origin_raw)
    require(origin.get("schema")=="hepta.hia.worker-cgroup-origin.v1"
        and origin.get("job_id")==b["job_id"] and origin.get("unit")==b["unit"]+".service"
        and origin.get("request_digest")==b["request_digest"]
        and origin.get("subject_sha256")==b["subject_sha256"]
        and origin.get("launch_nonce")==request["launch_nonce"]
        and origin.get("supervisor_uid")==os.geteuid()
        and started.get("job_id")==b["job_id"] and started.get("launch_nonce")==request["launch_nonce"]
        and started.get("supervisor_pid")==origin["supervisor_pid"]
        and started.get("supervisor_uid")==origin["supervisor_uid"]
        and started.get("invocation_id")==origin["invocation_id"]
        and started.get("supervisor_identity")=={"kind":"proc_start_ticks",
            "value":origin["boot_id"]+":"+str(origin["supervisor_start_ticks"])},
        "original supervisor and pre-exec capture differ")
    require(origin["boot_id"]==custody["boot_id"]==boot()
        and namespace_number(origin["cgroup_namespace"])==p.namespace_id(),"boot or cgroup namespace differs")
    pin_record=record_for_pin(origin,request)
    full=hashlib.sha256(b"hepta.hia.worker-terminal-custody-binding.v1\0"+
        p.canonical(q)+request_raw+started_raw+origin_raw+custody_raw).digest()
    wire=full+bytes.fromhex(b["owner_sha256"])
    wire+=b"".join(bytes.fromhex(b[key]) for key in
        ("request_digest","subject_sha256","lease_sha256","job_sha256","authority_sha256"))
    wire+=bytes.fromhex(origin["launch_nonce"])+bytes.fromhex(origin["invocation_id"])+uuid.UUID(origin["boot_id"]).bytes
    wire+=struct.pack("<6Q",namespace_number(origin["cgroup_namespace"]),origin["cgroup_device"],origin["cgroup_inode"],
        origin["supervisor_pid"],int(origin["supervisor_start_ticks"]),origin["supervisor_uid"])
    wire+=hashlib.sha256(origin["unit"].encode()).digest()
    wire+=hashlib.sha256(origin["cgroup_path"].encode()).digest()
    wire+=hashlib.sha256(pin_record["description"].encode()).digest()+hashlib.sha256(request_raw).digest()
    require(len(wire)==448,"complete native binding extent differs")
    return {"request_raw":request_raw,"request":request,"started_raw":started_raw,
        "origin_raw":origin_raw,"origin":origin,"pin_record":pin_record,"binding":wire}

def packet(job,q,custody_raw,operation,pin,prior=bytes(256)):
    data=original(job,q,custody_raw)
    b=q["bindings"]
    require(operation in (1,2) and len(prior)==256,"native operation or receipt extent differs")
    pin.check()
    require(pin.record==data["pin_record"],"original cgroup descriptor belongs to another origin")
    if operation==2:
        custody=p.decode(custody_raw)
        require(custody["pid"]==os.getpid() and custody["start_ticks"]==p.ticks(os.getpid()),
            "the original keeper incarnation was lost")
    exit_raw=job.read("exit.json",1<<20)
    witness_raw=job.read("exit.witness.json",4096)
    terminal,witness=p.decode(exit_raw),p.decode(witness_raw)
    metadata=terminal.get("hia_terminal")
    require(type(metadata) is dict and set(metadata)=={"bindings_hex","child_wait_errno","child_exit_code","log_sha256"}
        and metadata["bindings_hex"]==data["binding"].hex(),
        "original supervisor terminal binding is unavailable")
    require(terminal.get("job_id")==witness.get("job_id")==b["job_id"]
        and terminal.get("launch_nonce")==witness.get("launch_nonce")==data["request"]["launch_nonce"],
        "terminal publication incarnation differs")
    start=time.monotonic_ns()
    before,before_facts,before_fd=p.kernel_snapshot(data["pin_record"],pin)
    after,after_facts,after_fd=p.kernel_snapshot(data["pin_record"],pin)
    end=time.monotonic_ns()
    logs={name:p.capture(Path(b["job_dir"])/(name+".log"),16<<20) for name in ("stdout","stderr")}
    counts=terminal["log_bytes"]
    errors=terminal["log_errors"]
    cleanup=terminal.get("supervisor_cleanup_errors",[])
    words=(int.from_bytes(p.REQUEST_MAGIC,"little"),1,operation,1,
        p.number(terminal.get("terminal_publication_protocol")),
        p.flag(terminal.get("status_authoritative")),p.flag(terminal.get("launch_confirmed")),
        p.flag(terminal.get("child_reaped")),p.flag(terminal.get("output_complete")),
        p.flag(terminal.get("output_durable")),len(cleanup) if type(cleanup) is list else p.BAD,
        p.flag(terminal.get("effect_unknown")),p.flag(terminal.get("timed_out")),p.flag(terminal.get("cancelled")),
        p.signed(terminal.get("exit_code")),p.signed(metadata.get("child_exit_code")),
        p.number(counts["stdout"].get("seen")),p.number(counts["stdout"].get("stored")),len(logs["stdout"]),
        p.flag(terminal["log_synced"].get("stdout")),p.number(counts["stderr"].get("seen")),
        p.number(counts["stderr"].get("stored")),len(logs["stderr"]),p.flag(terminal["log_synced"].get("stderr")),
        p.flag(terminal["log_truncated"].get("stdout")),p.flag(terminal["log_truncated"].get("stderr")),
        sum(value is not None for value in errors.values()),p.number(metadata.get("child_wait_errno")),
        start,end,p.number(witness.get("terminal_publication_protocol")),0)
    wire=struct.pack("<32Q",*words)+data["binding"]+bytes.fromhex(metadata["bindings_hex"])+before+after
    exit_again=job.read("exit.json",1<<20)
    wire+=hashlib.sha256(exit_raw).digest()+bytes.fromhex(witness["exit_sha256"])
    wire+=hashlib.sha256(exit_again).digest()+hashlib.sha256(witness_raw).digest()
    wire+=hashlib.sha256(data["request_raw"]).digest()+bytes.fromhex(b["owner_sha256"])
    wire+=hashlib.sha256(data["origin_raw"]).digest()+bytes.fromhex(native.SOURCE_SHA)*3+bytes(64)+prior
    # The original witness hash authenticates the entire exit including this binding.
    wire+=bytes.fromhex(metadata["bindings_hex"])
    for name in ("stdout","stderr"):
        wire+=bytes.fromhex(metadata["log_sha256"][name])+hashlib.sha256(logs[name]).digest()
    wire+=before_fd+after_fd
    require(len(wire)==3008,"complete native terminal packet extent differs")
    require(exit_again==exit_raw and job.read("exit.witness.json",4096)==witness_raw
        and original(job,q,custody_raw)==data,"original terminal evidence changed")
    for name,raw in logs.items():
        require(p.capture(Path(b["job_dir"])/(name+".log"),16<<20)==raw,"original stream changed")
    facts={"before":before_facts,"after":after_facts,"input_sha256":sha(wire),
        "private_evidence_sha256":{"request":sha(data["request_raw"]),"started":sha(data["started_raw"]),
            "origin":sha(data["origin_raw"]),"exit":sha(exit_raw),"witness":sha(witness_raw),
            "custody":sha(custody_raw),"query":sha(p.canonical(q))}}
    return wire,facts

def decision(receipt,wire,operation):
    value=p.result(receipt)
    require(value["version"]==1 and value["status"]==0 and value["action"]==operation
        and value["operation"]==operation and value["outcome"] in (1,2,3)
        and value["authority_flags"]==[0,0] and value["bindings_sha256"]==wire[256:288].hex()
        and value["policy_source_sha256"]==native.SOURCE_SHA
        and value["request_digest"]==wire[320:352].hex()
        and value["lease_sha256"]==wire[384:416].hex(),"native terminal policy refused")
    return value

class Keeper:
    def __init__(self,q):
        self.b,self.old=query(q)
        self.q=q
        self.creator=os.getpid()
        self.ticks=p.ticks(self.creator)
        self.until=time.monotonic()+q["custody_seconds"]
        self.job=core.OriginalJob(self.b,time.monotonic()+q["timeout_seconds"])
        self.policy=None
        self.pin=None
        self.origin_raw=None
        self.server=None
        self.closed=False
        try:
            self.job.acquire()
            self.request_raw=self.job.read("request.json",4<<20)
            request=p.decode(self.request_raw)
            require(request.get("hia_worker_terminal")==q
                and request.get("hia_worker_terminal_sources")==COMPILED_SOURCES
                and all(request.get(k)==self.b[k] for k in ("job_id","job_dir","unit","request_digest")),
                "first keeper does not own the complete original native request")
            require(type(request.get("timeout_seconds")) is int
                and 0<request["timeout_seconds"]<=q["custody_seconds"]-60,
                "keeper lifetime does not cover the original bounded Worker")
            for name in (CUSTODY_FILE,PROOF_FILE,RETAIN_FILE,"started.json","worker-release-cgroup.json","exit.json"):
                require(self.job.read(name,1<<20,missing=True) is None,
                    "keeper creation must precede the first original supervisor")
            self.policy=native.Native(q["terminal"],self.job.deadline)
            with self.journal() as (_,journal,lp,guard):
                observed=journal.observe()
                require(observed["intent"] is None,"original journal intent is pending")
                row=self.row(lp.snapshot(observed["state"]))
                require(row["state"]==lp.BOUND and row["receipt"]=="0"*64,
                    "keeper requires the already bound original lease")
                guard()
            name=socket_name(self.b,request["launch_nonce"])
            self.server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
            self.server.bind("\0"+name)
            self.server.listen(1)
            custody={"schema":"hepta.hia.worker-terminal-original-keeper.v1","bindings":self.b,
                "query_sha256":sha(p.canonical(q)),"request_sha256":sha(self.request_raw),
                "pid":self.creator,"start_ticks":self.ticks,"uid":os.geteuid(),"boot_id":boot(),
                "socket":name,"expires_monotonic_ns":int(self.until*1e9),
                "profile":native.PROFILE,"cold_qualified":False,"cross_boot_qualified":False}
            self.custody_raw=p.canonical(custody)
            private_publish(self.job,CUSTODY_FILE,self.custody_raw)
        except BaseException:
            self.close()
            raise

    def check(self):
        require(not self.closed and self.creator==os.getpid() and self.ticks==p.ticks(os.getpid())
            and time.monotonic()<self.until,"original keeper is closed, replaced or expired")
        self.job.check()
        self.policy.inputs.deadline=self.job.deadline
        self.policy.inputs.recheck()
        require(self.job.read("request.json",4<<20)==self.request_raw,"complete original request changed")
        if hasattr(self,"custody_raw"):
            require(self.job.read(CUSTODY_FILE,16384)==self.custody_raw,"original keeper record changed")

    def row(self,snapshot):
        row=next((r for r in snapshot["leases"] if r["lease"]==self.b["lease_sha256"]),None)
        require(row is not None and row["body"]==self.b["request_digest"] and row["job"]==self.b["job_sha256"],
            "complete original native lease differs")
        return row

    @contextmanager
    def journal(self):
        with core.captured_sources(self.old,self.b,self.job.deadline) as (config,subject,image,modules,guard):
            lp=modules["hepta.hia_installed_release_ledger_protocol"]
            policy=modules["hepta.hia_installed_release_ledger_native"].NativeInstalledReleaseLedger(
                image,config["policy_image"]["sha256"],config["policy_source"]["sha256"])
            cls=modules["hepta.hia_installed_release_journal"].InstalledReleaseJournal
            with cls(config["journal_root"],subject,config["authority_sha256"],policy,create=False) as journal:
                guard()
                yield config,journal,lp,guard
                guard()
                self.check()

    def attach(self,caller):
        self.check()
        require(self.pin is None and self.origin_raw is None,"original live custody cannot be recaptured")
        data=original(self.job,self.q,self.custody_raw)
        origin=data["origin"]
        require(caller==(origin["supervisor_pid"],os.geteuid(),os.getegid())
            and p.ticks(caller[0])==int(origin["supervisor_start_ticks"])
            and self.job.read("exit.json",1<<20,missing=True) is None,
            "only the actual original supervisor can attach before exec")
        pin=p.CgroupPin(data["pin_record"])
        try:
            require(os.fstat(pin.directory).st_dev==origin["cgroup_device"]
                and os.fstat(pin.directory).st_ino==origin["cgroup_inode"],"original kernel directory differs")
            pin.check()
            self.check()
            require(original(self.job,self.q,self.custody_raw)==data,"original origin changed during attachment")
            self.pin=pin
            self.origin_raw=data["origin_raw"]
            return {"status":"ATTACHED","binding_sha256":sha(data["binding"]),"custody_sha256":sha(self.custody_raw)}
        except BaseException:
            pin.close()
            raise

    def consume(self):
        self.check()
        require(self.pin is not None and self.origin_raw is not None,"original pre-exec custody is missing")
        self.pin.check()
        require(self.job.read("worker-release-cgroup.json",16384)==self.origin_raw,"original origin changed")
        prior=self.job.read(RETAIN_FILE,256)
        wire,facts=packet(self.job,self.q,self.custody_raw,2,self.pin,prior)
        receipt=self.policy.once(wire,self.job.deadline)
        eligible=decision(receipt,wire,2)
        self.check()
        with self.journal() as (config,journal,lp,guard):
            observed=journal.observe()
            require(observed["intent"] is None,"original journal intent is pending; recovery is forbidden")
            row=self.row(lp.snapshot(observed["state"]))
            require(row["state"] in (lp.BOUND,lp.FENCED,lp.RELEASED),"original lease phase is ineligible")
            proof_raw=self.job.read(PROOF_FILE,32768,missing=True)
            if proof_raw is None:
                require(row["state"]!=lp.RELEASED,"released original lease lost its durable proof")
                proof={"schema":PROOF_SCHEMA,"bindings":self.b,"query_sha256":sha(p.canonical(self.q)),
                    "config_sha256":self.q["ledger"]["config_sha256"],"terminal_source_sha256":native.SOURCE_SHA,
                    "terminal_image_sha256":native.IMAGE_SHA,"terminal_request_hex":wire.hex(),
                    "native_result_hex":receipt.hex(),"observations":facts}
                proof_raw=p.canonical(proof)
                require(len(proof_raw)<=32768,"complete proof exceeded its fixed bound")
                private_publish(self.job,PROOF_FILE,proof_raw)
            proof=p.decode(proof_raw)
            require(type(proof) is dict and set(proof)=={"schema","bindings","query_sha256","config_sha256",
                "terminal_source_sha256","terminal_image_sha256","terminal_request_hex","native_result_hex","observations"}
                and p.canonical(proof)==proof_raw and proof["schema"]==PROOF_SCHEMA and proof["bindings"]==self.b
                and proof["query_sha256"]==sha(p.canonical(self.q))
                and proof["config_sha256"]==self.q["ledger"]["config_sha256"]
                and proof["terminal_source_sha256"]==native.SOURCE_SHA and proof["terminal_image_sha256"]==native.IMAGE_SHA,
                "complete original durable proof differs")
            old=bytes.fromhex(proof["terminal_request_hex"])
            old_receipt=bytes.fromhex(proof["native_result_hex"])
            require(len(old)==3008 and old[256:704]==wire[256:704] and old_receipt==receipt
                and proof["observations"]["input_sha256"]==sha(old)
                and proof["observations"]["private_evidence_sha256"]==facts["private_evidence_sha256"]
                and self.policy.once(old,self.job.deadline)==old_receipt,"durable native proof does not replay")
            changed=False
            if row["state"]==lp.RELEASED:
                require(row["receipt"]==sha(proof_raw),"released original lease has a different proof")
            else:
                guard()
                self.check()
                self.pin.check()
                require(0<=time.monotonic_ns()-int.from_bytes(wire[232:240],"little")<=15_000_000_000,
                    "fresh original kernel observation expired")
                applied=journal.apply_observed(lp.RELEASE,lease=lp.digest_bytes(self.b["lease_sha256"]),
                    body=lp.digest_bytes(self.b["request_digest"]),job=lp.digest_bytes(self.b["job_sha256"]),
                    receipt=lp.digest_bytes(sha(proof_raw)),flags=7)
                require(not applied.recovered_original_update,"unexpected native journal recovery")
                changed=applied.changed
            guard()
            final=journal.observe()
            require(final["intent"] is None,"original release acknowledgement is incomplete")
            snapshot=lp.snapshot(final["state"])
            row=self.row(snapshot)
            require(row["state"]==lp.RELEASED and row["receipt"]==sha(proof_raw)
                and self.job.read(PROOF_FILE,32768)==proof_raw,"complete committed original proof differs")
            self.check()
            return {"schema":RESULT_SCHEMA,"status":"RELEASED","bindings":self.b,"changed":changed,
                "sequence":snapshot["sequence"],"phase":snapshot["phase"],"retained_lease":row,
                "state_sha256":sha(final["state"]),"proof_json":proof_raw.decode(),"proof_sha256":sha(proof_raw),
                "terminal_decision":eligible,"query_sha256":sha(p.canonical(self.q)),
                "config_sha256":self.q["ledger"]["config_sha256"],
                "ledger_source_sha256":config["policy_source"]["sha256"],
                "ledger_image_sha256":config["policy_image"]["sha256"],
                "module_sha256":{k:r["sha256"] for k,r in config["modules"].items()},
                "native_terminal_policy":True,"native_ledger_policy":True,"captured_sources_rechecked":True,
                "pending_intent":False,"automatic_recovery":False,"process_launch_authorized":False,
                "unit_cleanup_authorized":False,"installed_release_deletion_authorized":False,
                "business_effect_success_claimed":False,"cross_boot_qualified":False,"observer_restart_qualified":False,
                "cold_qualified":False,"whole_stack_closure":False}

    def serve(self):
        while time.monotonic()<self.until:
            self.server.settimeout(min(1.0,remaining(self.until)))
            try:connection,_=self.server.accept()
            except socket.timeout:continue
            with connection:
                self.job.deadline=min(self.until,time.monotonic()+self.q["timeout_seconds"])
                try:
                    caller=peer(connection)
                    require(caller[1:]==(os.geteuid(),os.getegid()),"private caller identity differs")
                    message=read_frame(connection,self.job.deadline)
                    require(type(message) is dict and set(message)=={"operation","query"}
                        and message["query"]==self.q,"complete original private IPC binding differs")
                    if message["operation"]=="attach":result=self.attach(caller)
                    elif message["operation"]=="consume":result=self.consume()
                    else:raise ValueError("unsupported original custody operation")
                    send_frame(connection,{"ok":True,"result":result},self.job.deadline)
                except Exception:
                    try:send_frame(connection,{"ok":False,"status":"HOLD"},self.job.deadline)
                    except Exception:pass

    def close(self):
        if not self.closed:
            self.closed=True
            if self.server is not None:self.server.close()
            if self.pin is not None:self.pin.close()
            if self.policy is not None:self.policy.close()
            self.job.close()

def contact(q,operation,deadline):
    b,_=query(q)
    job=core.OriginalJob(b,deadline)
    try:
        raw=job.read(CUSTODY_FILE,16384)
        record=p.decode(raw)
        require(type(record) is dict and record.get("schema")=="hepta.hia.worker-terminal-original-keeper.v1"
            and record.get("bindings")==b and record.get("query_sha256")==sha(p.canonical(q))
            and record.get("boot_id")==boot() and record.get("uid")==os.geteuid()
            and record.get("profile")==native.PROFILE and record.get("cold_qualified") is False
            and record.get("cross_boot_qualified") is False,"original keeper incarnation differs")
        pid=record["pid"]
        require(type(pid) is int and pid>1 and record["start_ticks"]==p.ticks(pid)
            and Path("/proc/"+str(pid)).stat().st_uid==os.geteuid()
            and time.monotonic_ns()<record["expires_monotonic_ns"],"original keeper is gone or expired")
        request_raw=job.read("request.json",4<<20)
        request=p.decode(request_raw)
        require(request.get("hia_worker_terminal")==q and sha(request_raw)==record["request_sha256"]
            and record["socket"]==socket_name(b,request["launch_nonce"]),"original request or private socket differs")
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as stream:
            stream.settimeout(remaining(deadline))
            stream.connect("\0"+record["socket"])
            require(peer(stream)==(pid,os.geteuid(),os.getegid())
                and p.ticks(pid)==record["start_ticks"],"socket is not the original keeper")
            send_frame(stream,{"operation":operation,"query":q},deadline)
            value=read_frame(stream,deadline)
            require(job.read(CUSTODY_FILE,16384)==raw and job.read("request.json",4<<20)==request_raw
                and p.ticks(pid)==record["start_ticks"] and boot()==record["boot_id"],
                "original custody changed across IPC")
        require(type(value) is dict and value.get("ok") is True,"original keeper retained the lease")
        return value["result"]
    finally:job.close()

def keeper_main(sources,q,ready_fd):
    sys.dont_write_bytecode=True
    setup(sources)
    keeper=None
    try:
        keeper=Keeper(q)
        os.write(ready_fd,b"R")
        os.close(ready_fd)
        ready_fd=None
        keeper.serve()
    finally:
        if ready_fd is not None:os.close(ready_fd)
        if keeper is not None:keeper.close()

def start_keeper(sources,request,deadline):
    """First launcher only. The caller has already staged the exact request."""
    q=request["hia_worker_terminal"]
    query(q)
    read_fd,write_fd=os.pipe2(os.O_CLOEXEC)
    child=None
    try:
        encoded=base64.b64encode(zlib.compress(p.canonical(sources),9)).decode()
        code="import sys,base64,zlib,json\nsys.dont_write_bytecode=True\nSOURCES=json.loads(zlib.decompress(base64.b64decode("+repr(encoded)+")))\nQUERY="+repr(q)+"\n"
        code+="exec(compile(SOURCES['custody'],'<compiled-runtime:custody>','exec',dont_inherit=True,optimize=0),globals())\n"
        code+="keeper_main(SOURCES,QUERY,"+str(write_fd)+")\n"
        child=subprocess.Popen([sys.executable,"-I","-S","-B","-c",code],
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            close_fds=True,pass_fds=(write_fd,),start_new_session=True)
        os.close(write_fd);write_fd=None
        readable,_,_=select.select([read_fd],[],[],remaining(deadline))
        require(readable and os.read(read_fd,2)==b"R","original keeper did not acknowledge before launch")
        require(child.poll() is None,"original keeper exited before supervisor admission")
    except BaseException:
        # A lost ack never permits a second keeper or a new workload launch.
        # Terminate/reap only this exact Popen child; no pid from durable files.
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=2)
        raise
    finally:
        os.close(read_fd)
        if write_fd is not None:os.close(write_fd)

def before_exec(q,deadline):
    result=contact(q,"attach",deadline)
    require(result.get("status")=="ATTACHED","original live descriptors were not acknowledged")
    return result

def retain_supervisor(q,terminal,child,deadline):
    """Original child was actually waitpid-reaped by the production supervisor."""
    b,_=query(q)
    job=core.OriginalJob(b,deadline)
    policy=None
    pin=None
    try:
        custody_raw=job.read(CUSTODY_FILE,16384)
        data=original(job,q,custody_raw)
        require(os.getpid()==data["origin"]["supervisor_pid"]
            and p.ticks(os.getpid())==int(data["origin"]["supervisor_start_ticks"]),
            "retention is not executing in the original supervisor")
        wait_errno=0
        try:os.waitpid(child.pid,os.WNOHANG)
        except ChildProcessError as exc:wait_errno=exc.errno
        require(wait_errno==errno.ECHILD and child.returncode is not None,"original child reap is incomplete")
        require(terminal.get("output_complete") is True and terminal.get("output_durable") is True
            and terminal.get("status_authoritative",True) is True
            and terminal.get("supervisor_cleanup_errors",[])==[]
            and terminal.get("effect_outcome")!="unknown"
            and terminal.get("supervisor_error") is None,"unknown or incomplete terminal cleanup remains held")
        terminal.update(status_authoritative=True,launch_confirmed=True,child_reaped=True,effect_unknown=False)
        terminal["hia_terminal"]={"bindings_hex":data["binding"].hex(),"child_wait_errno":wait_errno,
            "child_exit_code":child.returncode,"log_sha256":{
                name:sha(p.capture(Path(b["job_dir"])/(name+".log"),16<<20)) for name in ("stdout","stderr")}}
        # Caller publishes the unchanged domain exit plus this original evidence
        # before making the separate HIA decision below.
        return terminal
    finally:
        if pin is not None:pin.close()
        if policy is not None:policy.close()
        job.close()

def retention_decision(q,deadline):
    b,_=query(q)
    job=core.OriginalJob(b,deadline)
    policy=None
    pin=None
    try:
        custody_raw=job.read(CUSTODY_FILE,16384)
        data=original(job,q,custody_raw)
        require(os.getpid()==data["origin"]["supervisor_pid"],"retention supervisor identity differs")
        pin=p.CgroupPin(data["pin_record"])
        policy=native.Native(q["terminal"],deadline)
        wire,_=packet(job,q,custody_raw,1,pin)
        receipt=policy.once(wire,deadline)
        decision(receipt,wire,1)
        private_publish(job,RETAIN_FILE,receipt)
        return True
    finally:
        if pin is not None:pin.close()
        if policy is not None:policy.close()
        job.close()
