"""Literal phase argv, per-process resource limits, then one exec (no retry)."""
import json
import os
from pathlib import Path
import resource
import signal
import sys

def main():
    raw=Path(sys.argv[1]).read_bytes()
    if len(raw)>65536:raise ValueError("phase request size")
    p=json.loads(raw)
    if p["schema"]!="fee-act.production.phase-request.r0" or p["retry"]!=0:raise ValueError("phase schema")
    argv=p["argv"]
    if not argv or not all(type(x) is str for x in argv):raise ValueError("literal argv")
    signal.signal(signal.SIGALRM,signal.SIG_DFL)
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,tuple(p["CPU_soft_hard"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(p["file_bytes"],p["file_bytes"]))
    if p["AS_bytes"] is not None:resource.setrlimit(resource.RLIMIT_AS,(p["AS_bytes"],p["AS_bytes"]))
    signal.setitimer(signal.ITIMER_REAL,p["wall_seconds"])
    os.umask(0o077)
    os.execv(argv[0],argv)

if __name__=="__main__":main()
