"""Bind the original HeptaRuntime supervisor and controller; no work at import."""
import os
import copy
import pathlib
import re
from bindings import require, checked_path, decode, pin, pinned, sha

RUNNER_SHA = "65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1"
_JOB = re.compile(r"hepta-runtime-job-([0-9a-f]+-[0-9a-f]+-[0-9a-f]+)\.service\Z")
_BOUND = None

def group_of(pid):
    rows=(pathlib.Path("/proc")/str(pid)/"cgroup").read_text().splitlines()
    values=[line[3:] for line in rows if line.startswith("0::")]
    require(len(values)==1 and values[0].startswith("/")
            and ".." not in pathlib.PurePosixPath(values[0]).parts,"one original unified cgroup")
    return str(pathlib.Path("/sys/fs/cgroup")/values[0].lstrip("/"))

def process(pid,boot):
    base=pathlib.Path("/proc")/str(pid)
    raw=(base/"stat").read_text()
    end=raw.rfind(")")
    require(end>=0,"actual proc stat")
    fields=raw[end+2:].split()
    require(len(fields)>19 and int(raw.split("(",1)[0])==pid,"actual proc PID")
    status={}
    for line in (base/"status").read_text().splitlines():
        key,_,value=line.partition(":")
        if key in ("Uid","Tgid"):
            status[key]=[int(x) for x in value.split()]
    require(status["Tgid"]==[pid] and all(v==os.geteuid() for v in status["Uid"]),
            "original same-user process leader")
    return {"pid":pid,"parent_pid":int(fields[1]),"start_ticks":int(fields[19]),
            "identity":{"kind":"proc_start_ticks","value":boot+":"+fields[19]},
            "cgroup":group_of(pid),"executable":os.readlink(base/"exe"),
            "time_namespace":os.readlink(base/"ns/time")}

def configure(contract_pin):
    """Called once by the reviewed study entry, before any unit admission."""
    global _BOUND
    require(_BOUND is None,"one immutable original runtime owner binding")
    contract=decode(pinned(contract_pin,65536))
    require(contract["schema"]=="hepta.learn.har.a4-runtime-owner-contract.v3"
            and contract["backend"]=="hepta-runtime-linux-systemd"
            and contract["runner_sha256"]==RUNNER_SHA,"reviewed actual h runtime profile")
    group=group_of(os.getpid())
    match=_JOB.fullmatch(pathlib.Path(group).name)
    require(match is not None,"actual h systemd job cgroup")
    job_id=match.group(1)
    jobs=checked_path(contract["jobs_root"])
    require(jobs.name=="jobs" and jobs.is_dir(),"explicit existing h jobs root")
    directory=checked_path(jobs/job_id)
    require(directory.is_dir(),"original runtime job directory")
    names=("request.json","started.json","owner-intent.json","child.json","launch.json","runner.py")
    original={name:pin(directory/name,65536) for name in names}
    docs={name:decode(pinned(original[name],65536)) for name in names[:-1]}
    request,started,child,launch=(docs[name] for name in
                                 ("request.json","started.json","child.json","launch.json"))
    require(original["runner.py"]["sha256"]==RUNNER_SHA
            and docs["owner-intent.json"]==started,"same original durable supervisor intent")
    require(request["job_id"]==started["job_id"]==job_id
            and request["job_dir"]==str(directory)
            and request["launch_nonce"]==started["launch_nonce"]
            and request["platform"]=="linux"
            and request["unit"]==launch["unit"]==pathlib.Path(group).name.removesuffix(".service")
            and launch["backend"]=="systemd","actual request/intent/launch identities")
    require(child["pid"]==os.getpid() and started["supervisor_pid"]==os.getppid()
            and started["supervisor_uid"]==os.geteuid(),"actual parent/child ownership")
    require(not (directory/"exit.json").exists()
            and not (directory/"exit.witness.json").exists(),"original live owner, not a terminal replay")
    boot=pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    controller=process(os.getpid(),boot)
    supervisor=process(os.getppid(),boot)
    require(controller["identity"]==child["identity"]
            and supervisor["identity"]==started["supervisor_identity"]
            and controller["parent_pid"]==supervisor["pid"]
            and controller["cgroup"]==supervisor["cgroup"]==group
            and controller["time_namespace"]==supervisor["time_namespace"],
            "boot/start ticks, parent, clock namespace and actual original cgroup")
    executable=contract["controller_executable"]
    pinned(executable,128*1024*1024)
    require(controller["executable"]==supervisor["executable"]==executable["path"],
            "both actual original process executables")
    actual_argv=[x.decode() for x in pathlib.Path("/proc/self/cmdline").read_bytes().split(b"\0") if x]
    require(actual_argv==[request["executable"],*request["args"]],
            "the runtime's original explicit controller argv")
    binding={"schema":"hepta.learn.har.a4-runtime-owner-binding.v3","contract":contract_pin,
             "job_id":job_id,"job_directory":str(directory),"cgroup":group,"boot_id":boot,
             "original_files":original,"controller":controller,"supervisor":supervisor,
             "allowed_owner_pids":sorted((controller["pid"],supervisor["pid"])),
             "request_digest":request["request_digest"],"launch_nonce":started["launch_nonce"],
             "invocation_id":started["invocation_id"]}
    pids=sorted(int(v) for v in (pathlib.Path(group)/"cgroup.procs").read_text().split())
    require(pids==binding["allowed_owner_pids"],"no unrelated process at original owner admission")
    _BOUND=binding
    return copy.deepcopy(binding)

def observed():
    """Every observation rechecks original identities; it grants no effect authority."""
    require(_BOUND is not None,"runtime owner must be explicitly bound before unit admission")
    binding=_BOUND
    require(pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()==binding["boot_id"],
            "same original boot")
    for original in binding["original_files"].values():
        pinned(original,65536)
    for role in ("controller","supervisor"):
        expected=binding[role]
        require(process(expected["pid"],binding["boot_id"])==expected,
                "same original process, not a reused PID or changed parent/cgroup")
    require(binding["controller"]["pid"]==os.getpid()
            and binding["supervisor"]["pid"]==os.getppid(),"same live controller and original supervisor")
    directory=pathlib.Path(binding["job_directory"])
    require(not (directory/"exit.json").exists()
            and not (directory/"exit.witness.json").exists(),"no terminal owner while admitting work")
    return copy.deepcopy(binding)
