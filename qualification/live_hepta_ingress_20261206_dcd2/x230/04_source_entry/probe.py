import os,json,pathlib,stat,hashlib,subprocess,time,re,tomllib,shutil
t=time.monotonic();H=pathlib.Path.home();out={"schema":"hepta.runtime-readonly-source-entry.v4","host_label":"x230","source_roots":[],"binaries":[],"configs":[],"resources":{},"errors":[]}
env=dict(os.environ);env["GIT_OPTIONAL_LOCKS"]="0"
roots=[H/"workspace/hepta-private-ci-kg-converge",H/"heptabao-product-20260928-oWRUlTjD/repo"]
def meta(p):
 try:
  s=p.lstat();d={"path":str(p),"bytes":s.st_size,"uid":s.st_uid,"mode":oct(stat.S_IMODE(s.st_mode)),"symlink":p.is_symlink(),"regular":stat.S_ISREG(s.st_mode)}
  if p.is_symlink():d["link_target"]=os.readlink(p)
  return d
 except OSError as e:return {"path":str(p),"error":type(e).__name__}
for root in roots:
 rd={"path":str(root),"exists":root.is_dir()}
 if not root.is_dir():out["source_roots"].append(rd);continue
 if (root/".git").exists():
  for key,args in [("head",["rev-parse","HEAD"]),("tree",["rev-parse","HEAD^{tree}"])]:
   p=subprocess.run(["git","-C",str(root),*args],capture_output=True,text=True,timeout=5,env=env)
   rd[key]=p.stdout.strip() if p.returncode==0 and re.fullmatch(r"[0-9a-f]{40}",p.stdout.strip()) else None
  p=subprocess.run(["git","-C",str(root),"ls-files"],capture_output=True,text=True,timeout=5,env=env)
  names=p.stdout.splitlines()
  rd["tracked_count"]=len(names)
  rd["launcher_paths"]=[n for n in names if re.search(r"(^|/)(start|launch|run|install)[^/]*hepta|hepta[^/]*(start|launch|install)|(^|/)(bin|scripts)/[^/]*(hepta|codex)|\.service$",n,re.I) and not re.search(r"/(tests|qualification|docs)/",n)][:48]
  rd["agentd_and_worker_manifests"]=[n for n in names if n.endswith("Cargo.toml") and ("agentd" in n or "infer-worker" in n)]
  rd["startup_docs"]=[n for n in names if n.startswith("docs/") and re.search(r"start|install|agentd|infer.worker|running|setup",n,re.I)][:24]
 for rel in ["codex-rs/cli/Cargo.toml","codex-rs/hepta-agentd/Cargo.toml","codex-rs/hepta-infer-worker-host/Cargo.toml","codex-rs/hepta-infer-worker/Cargo.toml","Cargo.toml"]:
  p=root/rel
  if p.is_file() and p.stat().st_size<131072:
   try:
    d=tomllib.loads(p.read_text());rd.setdefault("cargo_packages",[]).append({"path":str(p),"package_name":d.get("package",{}).get("name"),"package_version":d.get("package",{}).get("version"),"bins":d.get("bin",[])})
   except Exception as e:out["errors"].append({"path":str(p),"error":type(e).__name__})
 targets=[root/"target",root/"codex-rs/target"]
 for p in [root/".cargo/config.toml",root/"codex-rs/.cargo/config.toml",root/".codex/config.toml"]:
  if p.is_file() and p.stat().st_size<131072:
   try:
    d=tomllib.loads(p.read_text());ci={"path":str(p),"top_level_keys":list(d),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
    v=d.get("build",{}).get("target-dir")
    if isinstance(v,str) and re.fullmatch(r"[/A-Za-z0-9._+-]+",v):
     ci["build_target_dir"]=v;targets.append(pathlib.Path(v) if v.startswith("/") else p.parent.parent/v)
    out["configs"].append(ci)
   except Exception as e:out["errors"].append({"path":str(p),"error":type(e).__name__})
 for target in targets:
  for profile in ["debug","release","x86_64-unknown-linux-gnu/debug","x86_64-unknown-linux-gnu/release"]:
   for name in ["hepta","codex","hepta-agentd","hepta-infer-worker","hepta-supervisor"]:
    p=target/profile/name
    if p.exists():
     m=meta(p)
     if p.is_file():
      with p.open("rb") as f:m["format_magic_hex"]=f.read(4).hex()
     out["binaries"].append(m)
 rd["target_roots"]=[meta(x) for x in targets]
 out["source_roots"].append(rd)
for p in [H/".local/state/hepta-hcsn-1140569-binary"]:
 if p.is_dir():
  out["source_roots"].append({"path":str(p),"kind":"named_binary_artifact_dir","entries":[meta(pathlib.Path(e.path)) for e in list(os.scandir(p))[:16]]})
out["resources"]["cpu_count"]=os.cpu_count()
for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
 k,_,v=line.partition(":")
 if k in ["MemTotal","MemAvailable"]:out["resources"][k]=v.strip()
du=shutil.disk_usage(H);out["resources"]["home_disk_free_bytes"]=du.free;out["resources"]["home_disk_total_bytes"]=du.total
out["wall_seconds"]=time.monotonic()-t
print(json.dumps(out,separators=(",",":")))
