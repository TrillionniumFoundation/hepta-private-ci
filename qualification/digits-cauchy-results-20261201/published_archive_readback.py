import hashlib,json,os,resource,subprocess,time
from pathlib import Path
root=Path("/tmp/hepta-kernel-evidence-git-readback-d965");root.mkdir(exist_ok=False)
start=time.perf_counter();steps=[]
commands=[
 ["git","init","--bare",str(root/"repo.git")],
 ["git","-C",str(root/"repo.git"),"remote","add","origin","https://github.com/TrillionniumFoundation/hepta-private-ci.git"],
 ["git","-C",str(root/"repo.git"),"-c","protocol.version=2","fetch","--no-tags","--depth=1","--filter=blob:none","origin","ff0bd1f9e671caf560e0c92c694f83592f3414ab"]
]
env=dict(os.environ);env["GIT_TERMINAL_PROMPT"]="0"
for index,argv in enumerate(commands):
 t=time.perf_counter()
 completed=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=120)
 (root/("step-%d.log"%index)).write_bytes(completed.stdout)
 steps.append(dict(argv=argv,exit_code=completed.returncode,wall_seconds=time.perf_counter()-t))
 if completed.returncode: raise RuntimeError("git readback step "+str(index))
t=time.perf_counter()
argv=["git","-C",str(root/"repo.git"),"show","ff0bd1f9e671caf560e0c92c694f83592f3414ab:qualification/digits-cauchy-results-20261201/complete-kernel-router-evidence.tar.xz"]
completed=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=120)
(root/"git-show.stderr").write_bytes(completed.stderr)
if completed.returncode: raise RuntimeError("git show archive")
raw=completed.stdout
hash=hashlib.sha256(raw).hexdigest()
if len(raw)!=3170924 or hash!="bc5dcff3d1933ca6b22327bae5ec2bf0624d49dd1b7fc7abde4c9393369e8442": raise ValueError("published archive byte identity")
(root/"complete-kernel-router-evidence.tar.xz").write_bytes(raw)
steps.append(dict(argv=argv,exit_code=completed.returncode,wall_seconds=time.perf_counter()-t))
result=dict(schema="hepta.kernel-router.published-archive-readback.v1",status="passed",commit="ff0bd1f9e671caf560e0c92c694f83592f3414ab",archive_bytes=len(raw),archive_sha256=hash,steps=steps,wall_seconds=time.perf_counter()-start,models_executed=False,final_source_read=False)
(root/"RESULT.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result),flush=True)
