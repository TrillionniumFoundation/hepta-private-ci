"""Observe the actual owned numerical profile; never read a model or graph."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys


def main(request_path, request_sha):
    raw=Path(request_path).read_bytes()
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=request_sha:
        raise ValueError("original bounded profile request differs")
    request=json.loads(raw)
    if request["mode"]!="profile_control":
        raise ValueError("profile-only entry")
    def checked(spec):
        raw=Path(spec["path"]).read_bytes()
        if len(raw)>32<<20 or hashlib.sha256(raw).hexdigest()!=spec["sha256"]:
            raise ValueError("profile source pin differs")
        return raw
    for key in ("launcher","process","entry","scientific_entry","fresh_io"):
        checked(request[key])
    observed_raw=checked(request["observed_capability"])
    observed=json.loads(observed_raw)
    if observed["minimum_conditions"] is not True or observed["actual_fork_executions"]!=0:
        raise ValueError("original readonly capability receipt required")
    spec=importlib.util.spec_from_file_location("fresh_io",request["fresh_io"]["path"])
    fresh=importlib.util.module_from_spec(spec);spec.loader.exec_module(fresh)
    capsule=fresh.runtime_record(request["numeric_reader"]["path"],request["numeric_reader"]["sha256"])
    if (capsule["python_executable_sha256"]!=observed["python_executable"]["sha256"]
            or capsule["numpy_extension_sha256"]!=observed["numpy_extension"]["sha256"]
            or capsule["dispatch"]!=observed["dispatch"] or capsule["numpy_version"]!="2.3.5"
            or capsule["cpu_affinity"]!=observed["probe_affinity"]
            or Path("/proc/sys/kernel/random/boot_id").read_text().strip()!=observed["boot"]):
        raise ValueError("actual owned numeric profile differs from observed capability")
    if Path(importlib.util.find_spec("owned_process").origin).resolve()!=Path(request["process"]["path"]).resolve():
        raise ValueError("profile owner import path differs")
    from owned_process import LIMITS, THREADS, write
    if any(os.environ.get(k)!="1" for k in THREADS):
        raise ValueError("fixed single numerical threads")
    if resource.getrlimit(resource.RLIMIT_FSIZE)!=(32<<20,32<<20) or resource.getrlimit(resource.RLIMIT_AS)!=(2<<30,2<<30):
        raise ValueError("owned profile resource inheritance")
    profile=dict(schema="hepta-fixed-b-owned-profile-v1",kind="rog_owned_cpu",
        boot_id=observed["boot"],numeric_capsule=capsule,limits=LIMITS,
        capabilities=dict(fork=hasattr(os,"fork"),pidfd_open=hasattr(os,"pidfd_open"),
            pidfd_send_signal=hasattr(signal,"pidfd_send_signal"),
            sigchld_default=signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL),
        probe_source_sha256=request["entry"]["sha256"],
        launcher_source_sha256=request["launcher"]["sha256"],
        process_source_sha256=request["process"]["sha256"],
        entry_source_sha256=request["scientific_entry"]["sha256"],
        observed_capability_sha256=hashlib.sha256(observed_raw).hexdigest(),
        actual_models=0,actual_graphs=0,actual_gradients=0,actual_solvers=0,
        scope="Owned numerical child observation; original outer terminal/reap receipt is a separate required fact")
    write(Path(request["owned_root"])/"PROFILE.json",profile)


if __name__=="__main__":
    main(*sys.argv[1:])
