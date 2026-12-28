"""Linux startup cost only. One fresh cgroup per batch. No shared writable store."""
import fcntl
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns

from lineage_source import check,wire

CAP={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
ORDER=[0,1,1,0,1,0,0,1,1,0,0,1,0,1,1,0]


def measure(program,shared):
    group=Path("/proc/self/cgroup").read_text().strip()
    check(group.startswith("0::/"))
    root=Path("/sys/fs/cgroup")/group[4:]
    cap={k:(root/k).read_text().strip() for k in CAP}
    check(cap==CAP and os.sched_getaffinity(0)=={1})

    def counters():
        info=dict(row.split() for row in (root/"cpu.stat").read_text().splitlines())
        return {k:int(info[k]) for k in ("usage_usec","nr_periods","nr_throttled","throttled_usec")}

    def pressure():
        return {i:Path("/proc/pressure",i).read_text().splitlines() for i in ("memory","io","cpu")}

    initial=pressure()
    before=counters()
    start=monotonic_ns()
    fds=()
    argument="local"
    size=0
    if shared:
        fd=os.memfd_create("ownerless",flags=os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        subprocess.run([program,"emit"],stdout=fd,timeout=35,check=True)
        mask=fcntl.F_SEAL_SEAL|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_GROW|fcntl.F_SEAL_WRITE
        fcntl.fcntl(fd,fcntl.F_ADD_SEALS,mask)
        check(fcntl.fcntl(fd,fcntl.F_GET_SEALS)&mask==mask)
        size=os.fstat(fd).st_size
        check(8208<=size<=32*1024*1024+16)
        fds=(fd,)
        argument=str(fd)
    jobs=[subprocess.Popen([program,argument],stdout=subprocess.PIPE,pass_fds=fds) for _ in range(16)]
    if shared:
        os.close(fd)
    stages=[0]*22
    stats=[]
    for p in jobs:
        data,_=p.communicate(timeout=75)
        check(p.returncode==0)
        row,parts=json.loads(data)
        check(len(parts)==22 and all(type(z) is int and z>=0 for z in parts))
        check(sum(parts)<=row[3]+row[6])
        stages=[a+b for a,b in zip(stages,parts,strict=True)]
        check(len(row)==10 and all(type(t) is int and t>0 for t in row))
        check(row[-1]>=sum(row[:-1]))
        stats.append(row)
    elapsed=monotonic_ns()-start
    after=counters()
    peaks={k:int((root/k).read_text()) for k in ("pids.peak","memory.peak","memory.swap.peak")}
    events={k:dict(s.split() for s in (root/k).read_text().splitlines()) for k in ("pids.events","memory.events")}
    check(not any(int(x) for d in events.values() for x in d.values()))
    return dict(stages=stages,shared=shared,before=before,after=after,pressure=[initial,pressure()],ns=elapsed,size=size,stats=stats,
                peaks=peaks,events=events,cap=cap)


def launch(program,folder,order):
    folder.mkdir()
    with program.open("rb") as f:
        pin=file_digest(f,"sha256").hexdigest()
    rows=[]
    for n,mode in enumerate(order):
        args=["systemd-run","--user","--wait","--quiet","--collect","--pipe","--service-type=exec",
              "-p","CPUQuota=25%","-p","CPUQuotaPeriodSec=100ms","-p","MemoryMax=2G",
              "-p","MemorySwapMax=0","-p","TasksMax=256","--working-directory",str(Path.cwd()),
              "--setenv=TMPDIR=/dev/shm","/usr/bin/taskset","--cpu-list","1",sys.executable,
              "-B","-S",str(Path(__file__).resolve()),str(program),"child",str(mode)]
        with (folder/f"{n}.out").open("xb") as out,(folder/f"{n}.err").open("xb") as err:
            subprocess.run(args,stdout=out,stderr=err,timeout=115,check=True)
        check(not (folder/f"{n}.err").read_bytes())
        row=json.loads((folder/f"{n}.out").read_bytes())
        check(row["shared"]==mode)
        rows.append(row)
    with program.open("rb") as f:
        check(file_digest(f,"sha256").hexdigest()==pin)
    return dict(binary=pin,rows=rows)


if __name__=="__main__":
    exe=Path(sys.argv[1]).resolve(strict=True)
    if sys.argv[2]=="child":
        result=measure(exe,int(sys.argv[3]))
    else:
        check(sys.argv[2] in ("pilot","full"))
        result=launch(exe,Path(sys.argv[3]),ORDER if sys.argv[2]=="full" else ORDER[:2])
    sys.stdout.buffer.write(wire(result))
