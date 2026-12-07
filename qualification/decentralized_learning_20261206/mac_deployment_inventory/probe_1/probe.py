import json, os, platform, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path
out={"scope":"read-only bounded Hepta deployment inventory","observed_utc":datetime.now(timezone.utc).isoformat(),"platform":platform.platform(),"machine":platform.machine(),"executables":{},"processes":[],"services":[],"directories":[],"candidates":[]}
names=["hepta","hepta-agentd","hepta-infer-worker","hepta-fleet","codex","python3","cargo","rustc"]
roots=[Path("/opt/homebrew/bin"),Path("/usr/local/bin"),Path("/usr/bin"),Path.home()/".cargo/bin",Path.home()/".local/bin"]
for name in names:
 found=[]
 p=shutil.which(name)
 if p:found.append(p)
 for root in roots:
  p=root/name
  if p.is_file() and os.access(p,os.X_OK) and str(p) not in found:found.append(str(p))
 out["executables"][name]=[{"path":p,"resolved":os.path.realpath(p)} for p in found]
for kind,args in [("processes",["ps","-axo","pid=,comm="]),("services",["launchctl","list"])]:
 try:
  p=subprocess.run(args,capture_output=True,text=True,timeout=8)
  out[kind]=[line for line in p.stdout.splitlines() if any(w in line.lower() for w in ("hepta","codex","agentd"))][:64]
  out[kind+"_exit_code"]=p.returncode
 except Exception as e:out[kind+"_error"]=str(e)
configs=[Path.home()/".hepta",Path.home()/".config/hepta",Path.home()/".codex",Path.home()/"Library/Application Support/Hepta",Path.home()/"Library/LaunchAgents",Path("/Library/LaunchDaemons")]
for path in configs:
 row={"path":str(path),"exists":path.exists(),"is_directory":path.is_dir()}
 if path.is_dir():
  try:row["matching_entry_names"]=[p.name for p in path.iterdir() if any(w in p.name.lower() for w in ("hepta","agentd","learning","observer","ledger","witness","authority","config"))][:64]
  except OSError as e:row["listing_error"]=str(e)
 out["directories"].append(row)
for root in [Path("/Applications"),Path.home()/"Applications",Path.home()/"work",Path.home()/"src",Path.home()/"dev",Path.home()/"Projects"]:
 if root.is_dir():
  try:
   for p in root.iterdir():
    if any(w in p.name.lower() for w in ("hepta","codex","trillion")):out["candidates"].append({"path":str(p),"is_directory":p.is_dir()})
  except OSError as e:out["candidates"].append({"path":str(root),"error":str(e)})
out["candidate_bound"]=64
out["candidates"]=out["candidates"][:64]
out["configuration_contents_read"]=False
out["credentials_read"]=False
print(json.dumps(out,indent=2))
