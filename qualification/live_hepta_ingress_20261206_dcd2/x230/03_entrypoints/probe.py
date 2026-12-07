import os,json,pathlib,stat,hashlib,subprocess,time,re
t=time.monotonic();H=pathlib.Path.home()
out={"schema":"hepta.runtime-readonly-entrypoints.v3","host_label":"x230","pointer_files":[],"directories":[],"repositories":[],"source_build_markers":[],"errors":[]}
def meta(p):
 p=pathlib.Path(p)
 try:
  s=p.lstat();d={"path":str(p),"mode":oct(stat.S_IMODE(s.st_mode)),"uid":s.st_uid,"bytes":s.st_size,"kind":"symlink" if p.is_symlink() else "directory" if p.is_dir() else "socket" if stat.S_ISSOCK(s.st_mode) else "file"}
  if p.is_symlink():d["link_target"]=os.readlink(p)
  return d
 except OSError as e:return {"path":str(p),"error":type(e).__name__}
roots=[H/".codex",H/"HeptaRuntimeTasks",H/"workspace/hepta-private-ci-kg-converge",H/".local/state/hepta-runtime-operator-host",pathlib.Path("/run/hepta"),pathlib.Path("/run/user/1000")]
for p in [H/"heptabao-product-current",H/"heptabao-acl-wrap-current"]:
 d=meta(p)
 try:
  if p.is_file() and p.stat().st_size<=1024:
   s=p.read_text().strip()
   if re.fullmatch(r"/[A-Za-z0-9_./@+:-]+",s):
    d["target_path"]=s;roots.append(pathlib.Path(s))
   elif re.fullmatch(r"[a-fA-F0-9]{40,64}",s):d["identity_value"]=s
   else:d["content_class"]="unrecognized_not_printed"
 except (OSError,ValueError) as e:d["read_error"]=type(e).__name__
 out["pointer_files"].append(d)
for r in roots:
 d=meta(r)
 if r.is_dir():
  es=[]
  try:
   children=list(os.scandir(r));d["entry_count"]=len(children)
   for e in children[:256]:
    if r==pathlib.Path("/run/user/1000") and not re.search(r"hepta|codex|agent|observer|issuer",e.name,re.I):continue
    if r==H/".codex" and re.search(r"auth|secret|token|credential|key",e.name,re.I):
     es.append({"path":e.path,"sensitive_entry_present":True});continue
    es.append(meta(e.path))
   d["entries"]=es;d["truncated"]=len(children)>256
  except OSError as e:d["error"]=type(e).__name__
 out["directories"].append(d)
 if (r/".git").exists():
  try:
   p=subprocess.run(["git","-C",str(r),"rev-parse","HEAD"],capture_output=True,text=True,timeout=5)
   head=p.stdout.strip();rd={"path":str(r),"head":head if re.fullmatch(r"[0-9a-f]{40}",head) else None,"returncode":p.returncode}
   q=subprocess.run(["git","-C",str(r),"status","--porcelain=v1","--untracked-files=no"],capture_output=True,text=True,timeout=5)
   rd["tracked_modified_count"]=len(q.stdout.splitlines()) if q.returncode==0 else None
   out["repositories"].append(rd)
  except (OSError,subprocess.TimeoutExpired) as e:out["errors"].append({"stage":"git","path":str(r),"error":type(e).__name__})
 for rel in ["Cargo.toml","codex-rs/Cargo.toml","pyproject.toml","package.json","target/release/hepta","target/debug/hepta","codex-rs/target/release/hepta","codex-rs/target/debug/hepta","target/release/hepta-agentd","target/debug/hepta-agentd","codex-rs/target/release/hepta-agentd","codex-rs/target/debug/hepta-agentd","codex-rs/target/release/hepta-infer-worker","codex-rs/target/debug/hepta-infer-worker"]:
  p=r/rel
  if p.exists():
   d=meta(p)
   if p.is_file() and p.stat().st_size<=131072:d["sha256"]=hashlib.sha256(p.read_bytes()).hexdigest()
   out["source_build_markers"].append(d)
out["wall_seconds"]=time.monotonic()-t
print(json.dumps(out,separators=(",",":")))
