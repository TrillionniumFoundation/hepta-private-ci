"""Bounded read-only scheduling and failed-prefix observation, no Torch import."""
import json, os, resource, signal, stat, time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (3,4))
signal.alarm(8)
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-anchored-feedback-functional-v1")
def textfile(path,cap):
    with open(path,"rb") as stream:
        raw=stream.read(cap+1)
    if len(raw)>cap:
        raise ValueError("read cap")
    return raw.decode("ascii")
def cpus():
    result={}
    for line in textfile("/proc/stat",131072).splitlines():
        fields=line.split()
        if fields and fields[0].startswith("cpu") and fields[0][3:].isdigit():
            v=list(map(int,fields[1:9]))
            result[int(fields[0][3:])]=(sum(v),v[3]+v[4])
    return result
first=cpus()
start=time.monotonic()
time.sleep(0.5)
second=cpus()
elapsed=time.monotonic()-start
allowed=sorted(os.sched_getaffinity(0))
rows=[]
for cpu in allowed:
    if cpu not in first or cpu not in second: continue
    total=second[cpu][0]-first[cpu][0]
    idle=second[cpu][1]-first[cpu][1]
    rows.append({"cpu":cpu,"total_ticks":total,"idle_ticks":idle,
                 "busy_fraction":None if total<=0 else (total-idle)/total})
rows.sort(key=lambda r: (1 if r["busy_fraction"] is None else r["busy_fraction"],r["cpu"]))
outputs=[]
directory=ROOT/"work"/"functional_actual_one"
for path in sorted(directory.iterdir()):
    s=path.lstat()
    if not stat.S_ISREG(s.st_mode) or path.is_symlink(): raise ValueError("ordinary fixed output required")
    row={"name":path.name,"bytes":s.st_size}
    if path.name in ("FAILURE.json","RUNTIME.json","MANIFEST.json"):
        row["content"]=textfile(path,65536)
    outputs.append(row)
record={"schema":"ROOT-anchored-first-timeout-readonly-diagnostic.v1",
        "sample_seconds":elapsed,"allowed_cpu_count":len(allowed),"allowed_cpus":allowed,
        "cpu0":next((r for r in rows if r["cpu"]==0),None),"lowest_busy_cpu_samples":rows[:10],
        "loadavg":textfile("/proc/loadavg",1024).strip(),
        "pressure":{kind:textfile("/proc/pressure/"+kind,4096) for kind in ("cpu","memory","io")},
        "original_output_files":outputs,"Torch_imports":0,"model_or_functional_replays":0,
        "diagnostic_cpu_seconds":time.process_time()}
signal.alarm(0)
print(json.dumps(record,sort_keys=True,separators=(",",":")),flush=True)
