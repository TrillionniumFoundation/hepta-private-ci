"""Actual Linux process-tree observations; no workload is started at import."""
import os
import pathlib
import time
from bindings import require, checked_path
import runtime_owner

LIMIT_OUTPUT = 512*1024*1024
LIMIT_MEMORY = 2*1024*1024*1024

def clock():
    info=time.get_clock_info("monotonic")
    require(info.monotonic and not info.adjustable
            and info.implementation=="clock_gettime(CLOCK_MONOTONIC)",
            "the actual A2 CLOCK_MONOTONIC domain")
    return {"kind":"CLOCK_MONOTONIC","monotonic_ns":time.monotonic_ns(),
            "unix_ns":time.time_ns(),
            "boot_id":pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "time_namespace":os.readlink("/proc/self/ns/time")}

def identity(sample):
    return "CLOCK_MONOTONIC|"+sample["boot_id"]+"|"+sample["time_namespace"]

def cgroup():
    rows=pathlib.Path("/proc/self/cgroup").read_text().splitlines()
    matches=[r[3:] for r in rows if r.startswith("0::")]
    require(len(matches)==1 and matches[0].startswith("/")
            and ".." not in pathlib.PurePosixPath(matches[0]).parts,"one unified cgroup")
    return pathlib.Path("/sys/fs/cgroup")/matches[0].lstrip("/")

def retained(root):
    root=checked_path(root)
    total=0
    for directory,dirs,files in os.walk(root,followlinks=False):
        for name in dirs:
            require(not (pathlib.Path(directory)/name).is_symlink(),"no output directory alias")
        for name in files:
            path=pathlib.Path(directory)/name
            stat=path.lstat()
            require(path.is_file() and not path.is_symlink() and stat.st_nlink==1,
                    "independent retained regular files")
            total+=stat.st_size
    return total

def snapshot(root, *, exclusive):
    owner=runtime_owner.observed()
    group=cgroup()
    require(str(group)==owner["cgroup"],"the bound original runtime cgroup")
    quota=(group/"cpu.max").read_text().split()
    memory=(group/"memory.max").read_text().strip()
    require(len(quota)==2 and quota[0]!="max"
            and 0<int(quota[0])<=int(quota[1]),"actual cgroup at most one CPU")
    require(memory!="max" and 0<int(memory)<=LIMIT_MEMORY,"actual two GiB tree bound")
    pids=sorted(int(v) for v in (group/"cgroup.procs").read_text().split())
    if exclusive:
        require(pids==owner["allowed_owner_pids"],
                "only the bound original supervisor/controller; no unfinished or unrelated child")
    cpu=dict(line.split() for line in (group/"cpu.stat").read_text().splitlines())
    peak=int((group/"memory.peak").read_text().strip())
    observed=clock()
    return {"clock":observed,"clock_id":identity(observed),"cgroup":str(group),
            "pids":pids,"controller_pid":os.getpid(),"owner_binding":owner,
            "quiescent":pids==owner["allowed_owner_pids"],"cpu_max":quota,"memory_max_bytes":int(memory),
            "cpu_usage_ns":int(cpu["usage_usec"])*1000,"cpu_resolution_ns":1000,
            "cgroup_memory_peak_bytes":peak,"retained_unit_output_bytes":retained(root),
            "physical_bytes_written":None,
            "rss_basis":"TREE_PEAK_UPPER_BOUND",
            "scope":"entire original cgroup including its bound h supervisor and controller"}

def difference(before,after):
    require(before["cgroup"]==after["cgroup"] and before["clock_id"]==after["clock_id"]
            and before["controller_pid"]==after["controller_pid"]
            and before["owner_binding"]==after["owner_binding"]
            and after["cpu_usage_ns"]>=before["cpu_usage_ns"]
            and after["clock"]["monotonic_ns"]>=before["clock"]["monotonic_ns"],
            "same observed original process tree and clock")
    return {"cpu_ns":after["cpu_usage_ns"]-before["cpu_usage_ns"],
            "cpu_coverage":"COMPLETE_PROCESS_TREE",
            "rss_bytes":after["cgroup_memory_peak_bytes"],
            "rss_basis":"TREE_PEAK_UPPER_BOUND",
            "cgroup_memory_peak_bytes":after["cgroup_memory_peak_bytes"],
            "bytes_written":None,"retained_unit_output_bytes":after["retained_unit_output_bytes"]}
