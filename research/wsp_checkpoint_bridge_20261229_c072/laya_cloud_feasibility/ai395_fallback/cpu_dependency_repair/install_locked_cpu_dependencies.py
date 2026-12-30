import hashlib,importlib.metadata,json,os,pathlib,subprocess,sys,time
ROOT=pathlib.Path("/home/qq/c072-wsp-laya-cpu-20261229-v1")
LOCK_SHA="ed756f84df6a3a5079c7c8b56f57a8cd500971fb4132645d7bcf9811522217b2"
REQ_SHA="957556704d7f3a0fbb8b224dbe7e3a305ef71d8649eaf7821e0b6bdac7b81a0d"
def sha(raw):return hashlib.sha256(raw).hexdigest()
def memory():
 for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines():
  if line.startswith("0::"):
   p=pathlib.Path("/sys/fs/cgroup")/line[3:].lstrip("/")
   return {k:(p/k).read_text().strip() for k in ("memory.max","memory.peak","memory.events","cpu.max")}
 raise RuntimeError("MISSING_SELF_CGROUP")
before=memory();assert before["memory.max"]==str(2**31)
assert pathlib.Path(sys.prefix)==ROOT/"venv"
lock_raw=(ROOT/"dependency_lock_v2/LOCK.json").read_bytes();assert sha(lock_raw)==LOCK_SHA
lock=json.loads(lock_raw)
req=ROOT/"dependency_lock_v2/requirements.lock";assert sha(req.read_bytes())==REQ_SHA
assert set(d.metadata["Name"].lower() for d in importlib.metadata.distributions())=={"pip"}
dst=ROOT/"dependency_install_v2";dst.mkdir(mode=0o700,exist_ok=False)
cmd=[sys.executable,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","--no-cache-dir","install","--no-index","--no-deps","--only-binary=:all:","--require-hashes","--report",str(dst/"pip-install-report.json"),"-r",str(req)]
start=time.monotonic()
env={**os.environ,"PIP_CONFIG_FILE":os.devnull,"TOKENIZERS_PARALLELISM":"false","CUDA_VISIBLE_DEVICES":"-1","HIP_VISIBLE_DEVICES":"-1","ROCR_VISIBLE_DEVICES":"-1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"}
with (dst/"stdout.log").open("xb") as out,(dst/"stderr.log").open("xb") as err:
 p=subprocess.run(cmd,stdout=out,stderr=err,timeout=240,env=env)
result={"schema":"hepta.wsp.cpu-dependency-install.v2","returncode":p.returncode,"lock_sha256":LOCK_SHA,"requirements_sha256":REQ_SHA,"before_cgroup":before,"after_cgroup":memory(),"wall_seconds":time.monotonic()-start,"model_downloads":0,"model_forwards":0,"old_environment_modified":False}
result["stderr_tail"]=(dst/"stderr.log").read_text()[-4096:]
if (dst/"pip-install-report.json").exists():result["pip_install_report_sha256"]=sha((dst/"pip-install-report.json").read_bytes())
if p.returncode==0:
 versions={x["name"]:importlib.metadata.version(x["name"]) for x in lock["packages"]}
 result["versions"]=versions
 assert all(versions[x["name"]]==x["version"] for x in lock["packages"])
 check=subprocess.run([sys.executable,"-I","-B","-m","pip","--isolated","--disable-pip-version-check","check"],capture_output=True,text=True,timeout=30,env=env)
 result["pip_check"]={"returncode":check.returncode,"stdout":check.stdout,"stderr":check.stderr}
 result["status"]="INSTALLED_LOCKED_PACKAGES" if check.returncode==0 else "DEPENDENCY_CHECK_FAILED"
else:result["status"]="INSTALL_FAILED_RETAINED_NO_AUTOMATIC_RETRY"
raw=(json.dumps(result,sort_keys=True)+"\n").encode()
(dst/"RESULT.json").write_bytes(raw);sys.stdout.buffer.write(raw)
raise SystemExit(p.returncode or result.get("pip_check",{}).get("returncode",0))
