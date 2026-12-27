"""Actual bounded science environment. Reuses the frozen original file lock."""
import os
import resource
import natural400_runtime as old
LIMITS={"RLIMIT_CPU":[110,115],"RLIMIT_AS":[1610612736,1610612736],
        "RLIMIT_FSIZE":[1073741824,1073741824],"RLIMIT_CORE":[0,0]}
def apply_limits():
    cpus=sorted(os.sched_getaffinity(0))
    if not cpus:raise ValueError("At least one permitted CPU")
    os.sched_setaffinity(0,{cpus[0]})
    for name,values in LIMITS.items():resource.setrlimit(getattr(resource,name),tuple(values))
    actual={name:list(resource.getrlimit(getattr(resource,name))) for name in LIMITS}
    row={"requested":LIMITS,"actual":actual,"affinity_before":cpus,
         "affinity_after":sorted(os.sched_getaffinity(0))}
    if actual!=LIMITS or len(row["affinity_after"])!=1:raise ValueError("Limits readback differs")
    return row
def before(lock,np):
    return old.before(lock,np)
def after(lock,prior):
    return old.after(lock,prior)
