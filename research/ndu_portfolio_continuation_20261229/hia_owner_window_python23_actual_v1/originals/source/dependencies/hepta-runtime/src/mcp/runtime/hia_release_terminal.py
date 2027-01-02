# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Private original Worker terminal-to-lease consumer.
Compiled Runtime supplies FrozenOwner/JobRecord bindings and fixed dependencies.
This does not select, launch, retry, retire, stop or delete any Worker.
"""
import contextlib,fcntl,hashlib,json,os,re,signal,stat,subprocess,sys,time,types
REQUEST_SCHEMA="hepta.hia.worker-release-terminal-request.v1"
PROOF_SCHEMA="hepta.hia.worker-release-terminal-proof.v1"
RESULT_SCHEMA="hepta.hia.worker-release-terminal-result.v1"
BINDINGS=frozenset(("owner_key","owner_sha256","job_id","job_dir","unit","request_digest",
    "subject_sha256","collection_sha256","inventory_sha256","authority_sha256","lease_sha256","job_sha256"))
DIGESTS=BINDINGS-{"owner_key","job_id","job_dir","unit"}
MODULES=("hepta.hia_loaded_source","hepta.hia_native_admission_io","hepta.hia_json_preflight_native",
    "hepta.hia_installed_release_ledger_protocol","hepta.hia_installed_release_ledger_native",
    "hepta.hia_installed_release_journal","hepta.hia_installed_release_helper_ops")
PROOF_FILE="worker-release-terminal.json"
LOCK_FILE="worker-release-terminal.lock"

def require(value,message):
    if not value:raise ValueError("original Worker terminal bridge: "+message)

def wire(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def decode(raw):
    def pairs(items):
        value={}
        for key,item in items:
            require(key not in value,"duplicate private field")
            value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:require(False,"nonfinite private number"))

def sha(raw):return hashlib.sha256(raw).hexdigest()

def remaining(deadline):
    value=deadline-time.monotonic()
    if value<=0:raise TimeoutError("original terminal helper deadline expired")
    return value

def stamp(st):
    return (st.st_dev,st.st_ino,st.st_uid,st.st_gid,st.st_mode,st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)

def private(st):
    require(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid()
        and stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1,"private original job member custody differs")

def namespace(source,name):
    scope={"__name__":name,"__file__":"<compiled-runtime:"+name+">"}
    exec(compile(source,scope["__file__"],"exec",dont_inherit=True,optimize=0),scope)
    return scope

def validate_query(q):
    require(type(q) is dict and set(q)=={"schema","bindings","config_path","config_sha256","config_json","timeout_seconds"}
        and q["schema"]==REQUEST_SCHEMA,"closed private request required")
    b=q["bindings"]
    require(type(b) is dict and frozenset(b)==BINDINGS,"complete original binding required")
    for name in DIGESTS|{"config_sha256"}:
        value=q[name] if name=="config_sha256" else b[name]
        require(type(value) is str and re.fullmatch("[0-9a-f]{64}",value) is not None
            and value!="0"*64,"complete nonzero digest required: "+name)
    require(type(b["owner_key"]) is str and re.fullmatch("hia-agent-[0-9a-f]{64}",b["owner_key"]) is not None,
        "original owner key differs")
    require(type(b["job_id"]) is str and re.fullmatch("[A-Za-z0-9_-]{1,96}",b["job_id"]) is not None,
        "original job ID differs")
    require(b["unit"]=="hepta-runtime-job-"+b["job_id"],"original unit differs")
    require(type(b["job_dir"]) is str and b["job_dir"].endswith("/jobs/"+b["job_id"]),
        "original private job directory differs")
    lease={"schema":"hepta.hia.worker-release-lease.v1","owner_key":b["owner_key"],"job_id":b["job_id"],
        "subject_sha256":b["subject_sha256"],"authority_sha256":b["authority_sha256"]}
    require(sha(wire(lease)[:-1])==b["lease_sha256"],"original lease identity differs")
    require(sha(b"hepta.hia.worker-release-job.v1\0"+b["job_id"].encode())==b["job_sha256"],
        "original native job identity differs")
    require(type(q["config_json"]) is str and 0<len(q["config_json"].encode())<=65536
        and sha(q["config_json"].encode())==q["config_sha256"],"complete captured helper configuration differs")
    require(type(q["timeout_seconds"]) is int and 0<q["timeout_seconds"]<=15,"original helper budget differs")
    return b

class OriginalJob:
    def __init__(self,bindings,deadline):
        self.bindings,self.deadline=bindings,deadline
        self.scope=namespace(DIRECTORY_SOURCE,"hia_private_original_directory")
        self.scope["private_job_directory"](bindings["job_dir"])
        self.fd=self.scope["_hepta_directory_pins"][-1]
        self.identity=(os.fstat(self.fd).st_dev,os.fstat(self.fd).st_ino)
        self.lock=None

    def check(self):
        remaining(self.deadline)
        pins=self.scope["_hepta_directory_pins"]
        held=len(pins)
        try:
            self.scope["private_job_directory"](self.bindings["job_dir"])
            fresh=os.fstat(pins[-1])
            require((fresh.st_dev,fresh.st_ino)==self.identity,"original job directory replaced")
        finally:
            # Revalidate the whole original path without retaining a new chain
            # per read. The initial descriptor chain remains held throughout.
            temporary=pins[held:]
            del pins[held:]
            for fd in reversed(temporary):os.close(fd)
        remaining(self.deadline)
        if self.lock is not None:
            current=os.stat(LOCK_FILE,dir_fd=self.fd,follow_symlinks=False)
            private(current)
            require((current.st_dev,current.st_ino)==(os.fstat(self.lock).st_dev,os.fstat(self.lock).st_ino),
                "original terminal writer lock replaced")

    def acquire(self):
        self.check()
        self.lock=os.open(LOCK_FILE,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,0o600,dir_fd=self.fd)
        private(os.fstat(self.lock))
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        os.fsync(self.fd)
        self.check()

    def read(self,name,limit,missing=False):
        self.check()
        try:fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,dir_fd=self.fd)
        except FileNotFoundError:
            if missing:return None
            raise
        with os.fdopen(fd,"rb") as stream:
            before=os.fstat(stream.fileno());private(before)
            require(0<before.st_size<=limit,"original job member extent differs")
            raw=stream.read(limit+1)
            after=os.fstat(stream.fileno())
            current=os.stat(name,dir_fd=self.fd,follow_symlinks=False)
        require(len(raw)==before.st_size and stamp(before)==stamp(after)==stamp(current),
            "original job member changed during capture")
        self.check()
        return raw

    def publish_proof(self,raw):
        self.check()
        fd=os.open(PROOF_FILE,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=self.fd)
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno());private(os.fstat(stream.fileno()))
        os.fsync(self.fd)
        self.check()
        require(self.read(PROOF_FILE,32768)==raw,"durable original proof differs")

    def close(self):
        if self.lock is not None:os.close(self.lock);self.lock=None
        for fd in reversed(self.scope["_hepta_directory_pins"]):os.close(fd)
        self.scope["_hepta_directory_pins"].clear()

def original_files(job,b):
    raw=job.read("request.json",4<<20);request=decode(raw)
    require(type(request) is dict and all(request.get(k)==b[k] for k in ("job_id","job_dir","unit","request_digest")),
        "remote request differs from original JobRecord")
    require(type(request.get("hia_worker_cgroup_protocol")) is int and request["hia_worker_cgroup_protocol"]==1,
        "original request has no pre-spawn cgroup protocol")
    selection=request.get("hia_worker_release")
    require(type(selection) is dict and selection.get("subject_sha256")==b["subject_sha256"],
        "remote installed Worker selection differs")
    require(type(selection.get("subject_json")) is str and sha(selection["subject_json"].encode())==b["subject_sha256"],
        "remote complete installed Worker subject differs")
    launch=decode(job.read("launch.json",16384))
    require(type(launch) is dict and launch.get("backend")=="systemd","original Worker was not launched by systemd")
    owner_raw=job.read("started.json",16384);owner=decode(owner_raw)
    require(type(owner) is dict,"original supervisor owner unavailable")
    return request,owner,{"request_sha256":sha(raw),"started_sha256":sha(owner_raw),
        "origin_raw":job.read("worker-release-cgroup.json",16384),
        "exit_raw":job.read("exit.json",1<<20),"witness_raw":job.read("exit.witness.json",4096)}

@contextlib.contextmanager
def captured_sources(q,b,deadline):
    transport=namespace(CAPTURE_SOURCE,"hia_private_pinned_capture")
    config_raw=transport["_capture"](q["config_path"],q["config_sha256"],65536,deadline)
    require(config_raw==q["config_json"].encode(),"original helper configuration locator differs")
    config=decode(config_raw)
    require(type(config) is dict and set(config)=={"schema","subject","policy_image","policy_source","helper",
        "authority_sha256","journal_root","modules"} and config["schema"]=="hepta.hia.installed-release-ledger-helper-config.v1"
        and wire(config)==config_raw and type(config["modules"]) is dict and set(config["modules"])==set(MODULES)
        and config["authority_sha256"]==b["authority_sha256"] and config["subject"]["sha256"]==b["subject_sha256"],
        "closed original helper authority differs")
    helper_raw=transport["_capture"](config["helper"]["path"],config["helper"]["sha256"],1<<20,deadline)
    helper=namespace(helper_raw,"hia_pinned_helper_dependency")
    require(tuple(helper["MODULES"])==MODULES,"pinned dependency closure differs")
    with contextlib.ExitStack() as stack:
        captures=[]
        def capture(row,bound):
            obj=stack.enter_context(helper["Capture"](row,bound,deadline));captures.append(obj);return obj
        cfg=capture({"path":q["config_path"],"sha256":q["config_sha256"]},65536)
        entry=capture(config["helper"],1<<20)
        require(cfg.raw==config_raw and entry.raw==helper_raw,"original helper changed before dependency capture")
        subject=capture(config["subject"],1<<20);sv=helper["_subject"](subject.raw)
        require(sv["collection"]["sha256"]==b["collection_sha256"]
            and sv["worker"]["inventory_sha256"]==b["inventory_sha256"],"complete original collection or inventory differs")
        image=capture(config["policy_image"],1<<20);capture(config["policy_source"],1<<20)
        sources={name:capture(config["modules"][name],1<<20) for name in MODULES}
        require(not any(name=="hepta" or name.startswith("hepta.") for name in sys.modules),
            "fresh isolated private package required")
        package=types.ModuleType("hepta");package.__path__=[];package.__package__="hepta"
        sys.modules["hepta"]=package;loaded={}
        def guard():
            remaining(deadline)
            for obj in captures:obj.check()
            require(sys.modules.get("hepta") is package and package.__path__==[],"captured package identity changed")
            for name,module in loaded.items():
                require(sys.modules.get(name) is module and module.__file__==sources[name].path
                    and getattr(package,name.rsplit(".",1)[1],None) is module,"captured module identity changed")
        try:
            for name in MODULES:
                guard();row=sources[name]
                require(row.path.rsplit("/",1)[-1]==name.rsplit(".",1)[1]+".py","captured module filename differs")
                module=types.ModuleType(name);module.__file__=row.path;module.__package__="hepta"
                sys.modules[name]=module;setattr(package,name.rsplit(".",1)[1],module);loaded[name]=module
                exec(compile(row.raw,row.path,"exec",dont_inherit=True,optimize=0),module.__dict__)
            guard()
            yield config,subject.raw,image.raw,loaded,guard
        finally:
            for name,module in loaded.items():
                if sys.modules.get(name) is module:del sys.modules[name]
            if sys.modules.get("hepta") is package:del sys.modules["hepta"]

def validate_proof(raw,b,original):
    value=decode(raw)
    require(type(value) is dict and set(value)=={"schema","bindings","request_sha256","started_sha256","evidence"}
        and value["schema"]==PROOF_SCHEMA and value["bindings"]==b and wire(value)==raw
        and value["request_sha256"]==original["request_sha256"]
        and value["started_sha256"]==original["started_sha256"],"durable original terminal proof differs")
    e=value["evidence"]
    require(type(e) is dict and e.get("schema")=="hepta.hia.worker-cgroup-observation.v1"
        and e.get("job_id")==b["job_id"] and e.get("request_digest")==b["request_digest"]
        and e.get("subject_sha256")==b["subject_sha256"]
        and e.get("origin_sha256")==sha(original["origin_raw"]) and e.get("exit_sha256")==sha(original["exit_raw"])
        and e.get("witness_sha256")==sha(original["witness_raw"]) and e.get("kernel_cgroup_empty") is True
        and e.get("lease_release_authorized") is False and e.get("installed_release_deletion_authorized") is False
        and e.get("business_effect_success_claimed") is False and e.get("hostile_operator_containment_claimed") is False
        and type(e.get("observation_monotonic_ns")) is int and e["observation_monotonic_ns"]>0,
        "original cgroup evidence binding differs")
    return value

def operate(q,deadline):
    require(sys.platform=="linux" and os.uname().machine=="x86_64"
        and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
        "fixed Linux x86-64 isolated interpreter required")
    b=validate_query(q);remaining(deadline)
    cgroup=namespace(CGROUP_SOURCE,"hia_original_cgroup_evidence")
    job=OriginalJob(b,deadline)
    try:
        job.acquire();request,owner,original=original_files(job,b)
        proof_raw=job.read(PROOF_FILE,32768,missing=True)
        proof=None if proof_raw is None else validate_proof(proof_raw,b,original)
        with captured_sources(q,b,deadline) as (config,subject,image,modules,guard):
            p=modules["hepta.hia_installed_release_ledger_protocol"]
            policy=modules["hepta.hia_installed_release_ledger_native"].NativeInstalledReleaseLedger(
                image,config["policy_image"]["sha256"],config["policy_source"]["sha256"])
            Journal=modules["hepta.hia_installed_release_journal"].InstalledReleaseJournal
            with Journal(config["journal_root"],subject,config["authority_sha256"],policy,create=False) as journal:
                guard();observed=journal.observe()
                require(observed["intent"] is None,"original journal intent remains pending; no automatic recovery")
                state=p.snapshot(observed["state"])
                def exact_row(snapshot):
                    row=next((row for row in snapshot["leases"] if row["lease"]==b["lease_sha256"]),None)
                    require(row is not None and row["body"]==b["request_digest"] and row["job"]==b["job_sha256"],
                        "complete original bound lease differs")
                    return row
                row=exact_row(state)
                require(row["state"] in (p.BOUND,p.FENCED,p.RELEASED),"original lease is not a bound terminal candidate")
                changed=False
                if row["state"]==p.RELEASED:
                    require(proof_raw is not None and row["receipt"]==sha(proof_raw),
                        "released original lease has no matching durable private proof")
                else:
                    guard()
                    fresh=cgroup["observe_hia_worker_quiescence"](request,owner,
                        original["origin_raw"],original["exit_raw"],original["witness_raw"],
                        b["request_digest"],b["subject_sha256"],deadline)
                    if proof is None:
                        proof={"schema":PROOF_SCHEMA,"bindings":b,"request_sha256":original["request_sha256"],
                            "started_sha256":original["started_sha256"],"evidence":fresh}
                        proof_raw=wire(proof)
                        require(len(proof_raw)<=32768,"original terminal proof exceeds its fixed bound")
                        validate_proof(proof_raw,b,original);job.publish_proof(proof_raw)
                    else:
                        previous=dict(proof["evidence"]);old_time=previous.pop("observation_monotonic_ns")
                        current=dict(fresh);new_time=current.pop("observation_monotonic_ns")
                        require(previous==current and old_time<=new_time,
                            "fresh original cgroup observation differs from the durable proof")
                    guard();job.check();remaining(deadline)
                    receipt=journal.apply_observed(p.RELEASE,lease=p.digest_bytes(b["lease_sha256"]),
                        body=p.digest_bytes(b["request_digest"]),job=p.digest_bytes(b["job_sha256"]),
                        receipt=p.digest_bytes(sha(proof_raw)),flags=7)
                    changed=receipt.changed
                    require(not receipt.recovered_original_update,"unexpected automatic journal recovery")
                guard();final=journal.observe()
                require(final["intent"] is None,"original release journal publication is unconfirmed")
                state=p.snapshot(final["state"]);row=exact_row(state)
                require(row["state"]==p.RELEASED and row["receipt"]==sha(proof_raw),
                    "native policy did not retain the exact original terminal proof")
                require(job.read(PROOF_FILE,32768)==proof_raw,"original private proof changed after release")
                guard();remaining(deadline)
                return {"schema":RESULT_SCHEMA,"status":"RELEASED","bindings":b,
                    "proof_json":proof_raw.decode(),"proof_sha256":sha(proof_raw),
                    "sequence":state["sequence"],"phase":state["phase"],
                    "current_reference":state["current_reference"],"rollback_reference":state["rollback_reference"],
                    "state_sha256":sha(final["state"]),"state_bytes":len(final["state"]),"retained_lease":row,
                    "changed":changed,"pending_intent":False,"recovered_original_update":False,
                    "process_launch_authorized":False,"installed_release_deletion_authorized":False,
                    "unit_cleanup_authorized":False,"business_effect_success_claimed":False,
                    "config_sha256":q["config_sha256"],"helper_sha256":config["helper"]["sha256"],
                    "policy_image_sha256":config["policy_image"]["sha256"],
                    "policy_source_sha256":config["policy_source"]["sha256"],
                    "module_sha256":{name:config["modules"][name]["sha256"] for name in MODULES},
                    "captured_sources_rechecked":True,"native_policy":True}
    finally:job.close()

CHILD=r'''
import json,sys
payload=json.loads(sys.stdin.buffer.read())
scope={"__name__":"hia_private_terminal_child","DIRECTORY_SOURCE":payload["directory"],
    "CGROUP_SOURCE":payload["cgroup"],"CAPTURE_SOURCE":payload["capture"]}
exec(compile(payload["source"],"<compiled-runtime:terminal-owner>","exec",dont_inherit=True,optimize=0),scope)
result=scope["operate"](payload["query"],payload["deadline"])
sys.stdout.buffer.write(scope["wire"](result))
'''

def run_transport(q):
    started=time.monotonic()
    validate_query(q)
    seconds=q["timeout_seconds"];deadline=started+seconds
    payload=wire({"query":q,"deadline":deadline,"source":TERMINAL_SOURCE,
        "directory":DIRECTORY_SOURCE,"cgroup":CGROUP_SOURCE,"capture":CAPTURE_SOURCE})
    child=None
    try:
        require(remaining(deadline)>0.25,"no remaining original child cleanup budget")
        child=subprocess.Popen(["/usr/bin/python3","-I","-S","-B","-c",CHILD],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        out,err=child.communicate(payload,timeout=max(0.001,remaining(deadline)-0.25))
        remaining(deadline)
        require(len(out)<=65536 and len(err)<=65536,"private terminal output exceeds its fixed bound")
        if child.returncode!=0:
            raise RuntimeError("private original terminal retained: "+err[:4096].decode("utf-8",errors="replace"))
        result=decode(out);require(wire(result)==out,"private native terminal response is not canonical")
        return {"result_json":out.decode(),"elapsed_seconds":time.monotonic()-started,
            "child_exit_code":child.returncode,"child_reaped":True,"deadline_seconds":seconds,
            "worker_process_started":False,"process_launch_authorized":False}
    finally:
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            left=deadline-time.monotonic()
            if left>0:
                try:child.wait(timeout=left)
                except subprocess.TimeoutExpired:pass

def main():
    raw=sys.stdin.buffer.read(131073)
    require(0<len(raw)<=131072,"bounded private terminal request required")
    sys.stdout.buffer.write(wire(run_transport(decode(raw))))

if __name__=="__main__":main()
