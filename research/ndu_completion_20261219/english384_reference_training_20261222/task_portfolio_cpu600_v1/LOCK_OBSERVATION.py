import json,os,stat
from pathlib import Path
p=Path("/home/qian-qi/.local/state/hepta-compute/locks/account-65deb115f9d05a96b1a86532407fa8094244a4ec296a63b75f50d75cc899acb5.lock")
s=p.stat()
assert stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid()
with open("/proc/locks","rb") as f:
 raw=f.read(1048577)
assert len(raw)<=1048576
owners=[]
for row in raw.decode("ascii").splitlines():
 fields=row.split()
 if len(fields)<8 or ":" not in fields[5]:continue
 dev=fields[5].split(":")
 if len(dev)!=3:continue
 if int(dev[0],16)!=os.major(s.st_dev) or int(dev[1],16)!=os.minor(s.st_dev) or int(dev[2])!=s.st_ino:continue
 pid=int(fields[4]); item={"pid":pid,"lock_kind":fields[1:4],"range":fields[6:]}
 try:
  with open("/proc/"+str(pid)+"/cmdline","rb") as f: args=f.read(8193)
  assert len(args)<=8192
  words=args.rstrip(b"\0").decode("utf-8","replace").split("\0")
  item["executable_name"]=Path(words[0]).name if words else None
  item["control_files"]=[Path(w).name for w in words if w.endswith(".py") or w.endswith("/hepta-compute")]
  item["known_verbs"]=[w for w in words if w in ("plan","execute","inspect","collect","evaluate","compute","batch-execute")]
  item["request_ids"]=[words[i+1] for i,w in enumerate(words[:-1]) if w=="--request-id"]
  with open("/proc/"+str(pid)+"/status","r") as f:
   for line in f:
    if line.startswith(("Name:","State:","PPid:","Threads:")):item[line.split(":")[0]]=line.split(":",1)[1].strip()
 except (OSError,AssertionError) as exc:item["observation_error"]=type(exc).__name__
 owners.append(item)
print(json.dumps({"schema":"hepta.account-lock-read-only-observation.v1","lock_path":str(p),"inode":s.st_ino,"device":s.st_dev,"owners":owners,"changed_files":0,"signals_sent":0},sort_keys=True))
