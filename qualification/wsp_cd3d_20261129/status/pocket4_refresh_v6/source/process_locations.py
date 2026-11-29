import json, os, pwd, resource, signal, time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (3,3))
resource.setrlimit(resource.RLIMIT_AS, (67108864,67108864))
signal.alarm(5)
def read(p, cap=4096):
    with open(p, "rb") as f:
        b=f.read(cap+1)
    if len(b)>cap: raise RuntimeError("metadata cap")
    return b.decode("utf-8")
boot=read("/proc/sys/kernel/random/boot_id",128).strip()
expected_boot="35b00187-d384-4dc5-adbf-e74fa843b88c"
rows=[]
for pid,ticks in ((3209,723),(3298,728)):
    try:
        a=read("/proc/"+str(pid)+"/stat")
        start=int(a[a.rfind(")")+2:].split()[19])
        if boot!=expected_boot or start!=ticks:
            rows.append({"pid":pid,"status":"IDENTITY_CHANGED"});continue
        cgroup=read("/proc/"+str(pid)+"/cgroup")
        exe=os.readlink("/proc/"+str(pid)+"/exe")
        cwd=os.readlink("/proc/"+str(pid)+"/cwd")
        b=read("/proc/"+str(pid)+"/stat")
        after=int(b[b.rfind(")")+2:].split()[19])
        rows.append({"pid":pid,"start_ticks":start,"identity_stable":start==after,"exe":exe,"cwd":cwd,"cgroup":cgroup})
    except (OSError,ValueError,RuntimeError) as e:
        rows.append({"pid":pid,"error":type(e).__name__+": "+str(e)})
print(json.dumps({"schema":"hepta.pocket4.fixed-process-location-observation.v1","observed_unix_ms":int(time.time()*1000),"boot_id":boot,"login_home":pwd.getpwuid(os.getuid()).pw_dir,"processes":rows,"cmdline_or_environment_read":False,"model_calls":0,"file_writes":0,"service_mutations":0,"prior_unknown_terminal_reconciled":False},sort_keys=True),flush=True)
