import json, os, resource, signal, time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(67108864,67108864))
signal.alarm(5)
root=Path("/home/alex/.local/share/heptatrader/laya-resident")
current=root/"releases/08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223"
records=[]
for label,folder in (("laya_root",root),("live_release",current)):
    try:
        entries=list(os.scandir(folder))
        if len(entries)>128: raise RuntimeError("bounded directory entry cap")
        rows=[]
        for e in sorted(entries,key=lambda e:e.name):
            rows.append({"name":e.name,"directory":e.is_dir(follow_symlinks=False),"symlink":e.is_symlink()})
        records.append({"label":label,"path":str(folder),"entries":rows})
    except OSError as e: records.append({"label":label,"error":type(e).__name__+": "+str(e)})
print(json.dumps({"schema":"hepta.pocket4.model-location-listing.v1","observed_unix_ms":int(time.time()*1000),"directories":records,"file_content_reads":0,"model_calls":0,"file_writes":0,"service_mutations":0},sort_keys=True),flush=True)
