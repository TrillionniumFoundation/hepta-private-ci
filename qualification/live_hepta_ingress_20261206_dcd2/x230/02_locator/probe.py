import os,json,pathlib,stat,hashlib,subprocess,time,re
t=time.monotonic(); H=pathlib.Path.home()
out={"schema":"hepta.runtime-readonly-locator.v2","host_label":"x230","directories":[],"bin_candidates":[],"installed_units":[],"unit_properties":[],"packages":[],"errors":[]}
def info(p):
 p=pathlib.Path(p)
 try:
  s=p.lstat(); r={"path":str(p),"mode":oct(stat.S_IMODE(s.st_mode)),"uid":s.st_uid,"bytes":s.st_size,"kind":"symlink" if p.is_symlink() else "directory" if p.is_dir() else "socket" if stat.S_ISSOCK(s.st_mode) else "file"}
  if p.is_symlink(): r["link_target"]=os.readlink(p)
  return r
 except (OSError,ValueError) as e:return {"path":str(p),"error":type(e).__name__}
roots=[H,H/"projects",H/"src",H/"workspace",H/"work",H/"repos",H/"code",pathlib.Path("/opt"),pathlib.Path("/srv"),pathlib.Path("/usr/local/lib"),H/".local/share",H/".local/state",H/".config"]
for root in roots:
 if not root.is_dir():continue
 found=[]
 try:
  for e in list(os.scandir(root))[:4000]:
   if re.search(r"hepta|codex|trillion",e.name,re.I):
    i=info(e.path);found.append(i)
  out["directories"].append({"root":str(root),"matches":found})
 except OSError as e:out["errors"].append({"stage":"directories","path":str(root),"error":type(e).__name__})
for d in [H/".local/bin",H/".cargo/bin",pathlib.Path("/usr/local/bin"),pathlib.Path("/usr/bin"),H/"bin"]:
 if not d.is_dir():continue
 for e in list(os.scandir(d))[:5000]:
  if re.search(r"hepta|codex|(^hia$)|agentd|infer-worker",e.name,re.I):out["bin_candidates"].append(info(e.path))
for scope in ["system","user"]:
 base=["systemctl"]+(["--user"] if scope=="user" else [])
 try:
  p=subprocess.run(base+["list-unit-files","--no-legend","--no-pager","--plain"],capture_output=True,text=True,timeout=8)
  matches=[]
  for line in p.stdout.splitlines():
   fs=line.split()
   if len(fs)>1 and re.search(r"hepta|codex|agentd|hia",fs[0],re.I):
    item={"scope":scope,"unit":fs[0],"state":fs[1]}
    matches.append(item)
  out["installed_units"].extend(matches)
  selected=[x["unit"] for x in matches if not re.search(r"hepta-(native|goal|runtime-job|terminal|v62)|ib-paper",x["unit"])][:24]
  if selected:
   props=["Id","FragmentPath","DropInPaths","WorkingDirectory","RootDirectory","MainPID","ActiveState","SubState","UnitFileState"]
   q=subprocess.run(base+["show",*selected,*["--property="+x for x in props]],capture_output=True,text=True,timeout=8)
   for block in q.stdout.strip().split("\n\n"):
    it={"scope":scope}
    for line in block.splitlines():
     k,sep,v=line.partition("=")
     if sep and k in props:it[k]=v
    out["unit_properties"].append(it)
 except (OSError,subprocess.TimeoutExpired) as e:out["errors"].append({"stage":"systemctl","scope":scope,"error":type(e).__name__})
for p in [pathlib.Path("/usr/lib/node_modules/@openai/codex/package.json"),H/".local/lib/node_modules/@openai/codex/package.json",pathlib.Path("/usr/local/lib/node_modules/@openai/codex/package.json")]:
 if p.is_file() and p.stat().st_size<131072:
  try:
   d=json.loads(p.read_text());out["packages"].append({"path":str(p),"name":d.get("name"),"version":d.get("version"),"bin":d.get("bin"),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
  except (ValueError,OSError) as e:out["errors"].append({"stage":"package","path":str(p),"error":type(e).__name__})
out["wall_seconds"]=time.monotonic()-t
print(json.dumps(out,separators=(",",":")))
