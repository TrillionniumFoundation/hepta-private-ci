"""Authorized local CPU1 dispatch of the unchanged frozen R7r2 payload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

REQUEST_ID="hcsn-ctmc-uniform-r7r2-20261231-v1"
LOCAL_DISPATCH_ID=REQUEST_ID+"-local-cpu1"
SOURCE_COMMIT="fbbbf511ddacd43750ce9a0f9e725f3c6130258a"
WRAPPER_COMMIT="1cd4a540d4190a952d000328a64bdd6385ba8a80"
PAYLOAD_SHA256="54d3aac97cef55595ceb4422a1a1f4c4e65886dfcd428eb82d7a1a28edf6b253"
PAYLOAD_BYTES=110544
CPU=1
PROVIDER="Local executor CPU1; root-authorized H transport fallback"

def main():
    started=time.perf_counter()
    parser=argparse.ArgumentParser()
    parser.add_argument("--work",required=True)
    args=parser.parse_args()
    payload=Path(__file__).resolve().with_name("cloud_payload.py")
    if payload.is_symlink() or not payload.is_file():
        raise ValueError("Frozen regular payload required")
    raw=payload.read_bytes()
    if len(raw)!=PAYLOAD_BYTES or hashlib.sha256(raw).hexdigest()!=PAYLOAD_SHA256:
        raise ValueError("Frozen payload identity differs")
    work=Path(args.work).absolute()
    if work.exists() or work.is_symlink():
        raise FileExistsError("Original local identity exists; recover it, never replay")
    work.mkdir(parents=True,exist_ok=False)
    before=sorted(os.sched_getaffinity(0))
    if CPU not in before:
        raise ValueError("Authorized CPU1 is not available")
    for path in Path("/proc/self/task").iterdir():
        try:
            os.sched_setaffinity(int(path.name),{CPU})
        except ProcessLookupError:
            pass
    masks={}
    for path in Path("/proc/self/task").iterdir():
        try:
            masks[path.name]=sorted(os.sched_getaffinity(int(path.name)))
        except ProcessLookupError:
            pass
    if not masks or any(mask!=[CPU] for mask in masks.values()):
        raise ValueError("Local parent CPU1 admission failed")
    groups=[]
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        item={"line":line}
        fields=line.split(":",2)
        if len(fields)==3 and fields[0]=="0":
            base=Path("/sys/fs/cgroup")/fields[2].lstrip("/")
            for name in ("cpu.max","memory.max","pids.max"):
                p=base/name
                if p.exists(): item[name]=p.read_text().strip()
        groups.append(item)
    record={"request_id":REQUEST_ID,"local_dispatch_id":LOCAL_DISPATCH_ID,
        "source_commit":SOURCE_COMMIT,"wrapper_commit":WRAPPER_COMMIT,
        "payload_bytes":len(raw),"payload_sha256":PAYLOAD_SHA256,
        "payload_path":str(payload),"provider":PROVIDER,"python":sys.version,
        "platform":platform.platform(),"pid":os.getpid(),
        "affinity_before":before,"thread_affinities_before_payload":masks,
        "rlimit_as_before_payload":list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_cpu_before_payload":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "cgroup_actual":groups,
        "external_supervisor_contract":{"executable":"/usr/bin/timeout",
            "wall_seconds":260,"signal":"TERM","kill_after_seconds":10,
            "version_at_preparation":"GNU coreutils 9.7"},
        "inner_science_seconds":180,"inner_complete_wrapper_seconds":240,
        "inner_address_limit":"actual parent dynamic B plus child 1 GiB",
        "H_original_preparation_status":"Internal error/timeout; original discovery/materialization identities unresolved",
        "cloud_plan_submitted":False,"cloud_science_submitted":False,
        "ROG_science_submitted":False,
        "provider_rejection_claimed":False,"new_identity_after_unknown_science":False,
        "payload_executed_before_this_gate":False,
        "dispatch_preparation_seconds":time.perf_counter()-started}
    with (work/"LOCAL_DISPATCH_PREFLIGHT.json").open("x",encoding="utf-8") as f:
        json.dump(record,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n");f.flush();os.fsync(f.fileno())
    os.environ["HCSN_EXECUTION_PROVIDER"]=PROVIDER
    os.chdir(work)
    exec(compile(raw,str(payload),"exec"),{"__name__":"__main__","__file__":str(payload)})

if __name__=="__main__": main()
