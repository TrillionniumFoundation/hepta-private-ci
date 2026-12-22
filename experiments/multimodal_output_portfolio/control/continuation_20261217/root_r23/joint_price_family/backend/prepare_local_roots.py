"""Prepare fresh, private dependency and exact-input recovery directories."""
import os,sys,stat,json,hashlib,venv,time
start=time.monotonic()
if sys.version_info[:2]!=(3,12): raise RuntimeError("Python3.12 required")
with open(os.path.realpath(sys.executable),"rb") as f: binary=f.read(8020929)
if len(binary)!=8020928 or hashlib.sha256(binary).hexdigest()!="e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f": raise RuntimeError("base Python identity")
os.umask(0o077)
parent="/home/qian-qi/HeptaRuntimeTasks"
roots=["ndu-j1-cpu-env-r23-v1","ndu-j1-local-input-recovery-v1"]
fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:
    info=os.fstat(fd)
    if info.st_uid!=os.getuid(): raise RuntimeError("private owner")
    for name in roots:
        try: os.stat(name,dir_fd=fd,follow_symlinks=False)
        except FileNotFoundError: pass
        else: raise RuntimeError("fresh directory required")
    for name in roots: os.mkdir(name,0o700,dir_fd=fd)
    os.fsync(fd)
finally: os.close(fd)
venv.EnvBuilder(with_pip=True,symlinks=False,clear=False,upgrade_deps=False).create(parent+"/"+roots[0]+"/venv")
print(json.dumps({"schema":"hepta.j1.private-preparation-roots.v1","python":sys.version.split()[0],"environment_root":parent+"/"+roots[0],"recovery_root":parent+"/"+roots[1],"scientific_calls":0,"system_packages_changed":False,"installed_scientific_packages":[],"wall_seconds":time.monotonic()-start},sort_keys=True),flush=True)
