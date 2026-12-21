import os,sys,pathlib,json,subprocess,re,hashlib,stat
os.umask(0o077)
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-null-tail-v1")
source=root/"source"/"run_anchored_restoration.py";inputs=root/"INPUT.json"
def check(p,size,digest):
 s=p.lstat();assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==size
 b=p.read_bytes();t=p.lstat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 assert len(b)==size and hashlib.sha256(b).hexdigest()==digest
 return b
check(source,122333,"4684ca839f143193946876e1b6eb992f26b7f424f7e6d53d9c8dbf0a627712d5");cfg=json.loads(check(inputs,37511,"b5db209b803659d7c11a9b41446afb845fffbdfface5a48950c9c7e4b7770153"))
assert cfg["schema"]=="neural-media-full-theta-phase1-video-null-tail.v1" and cfg["task_root"]==str(root)
assert not (root/"actual_one").exists() and not (root/"ROOT_BOOTSTRAP.json").exists() and not (root/"tmp").exists()
for p in cfg["sources"].values():check(pathlib.Path(p["path"]),p["bytes"],p["sha256"])
rows=[line[3:] for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")];assert len(rows)==1
cg=pathlib.Path("/sys/fs/cgroup")/rows[0].lstrip("/");unit=cg.name
assert unit.startswith("hepta-runtime-job-") and unit.endswith(".service") and re.fullmatch("[0-9a-f]+-[0-9a-f]+-[0-9a-f]+",unit[len("hepta-runtime-job-"):-len(".service")])
assert 5 in os.sched_getaffinity(0)
assert (cg/"memory.max").read_text().strip()=="1073741824" and (cg/"cpu.max").read_text().strip()=="100000 100000"
change=subprocess.run(["/usr/bin/systemctl","--user","set-property","--runtime",unit,"MemorySwapMax=0"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
assert len(change.stdout)<=4096 and len(change.stderr)<=4096
if change.returncode:
 print(json.dumps({"carrier_setup_failure":True,"returncode":change.returncode,"stdout":change.stdout.decode(),"stderr":change.stderr.decode()},sort_keys=True),flush=True)
 raise SystemExit(1)
os.sched_setaffinity(0,{5})
limits={n:(cg/n).read_text().strip() for n in ("memory.max","memory.swap.max","cpu.max")}
assert limits=={"memory.max":"1073741824","memory.swap.max":"0","cpu.max":"100000 100000"}
assert os.sched_getaffinity(0)=={5} and os.getpriority(os.PRIO_PROCESS,0)==15
(root/"tmp").mkdir(exist_ok=False)
for k in ("ATEN_CPU_CAPABILITY","DNNL_DEFAULT_FPMATH_MODE","MKL_CBWR","MKL_DEBUG_CPU_TYPE","ONEDNN_DEFAULT_FPMATH_MODE","LD_LIBRARY_PATH","LD_PRELOAD","PYTHONPATH","PYTHONHOME"):os.environ.pop(k,None)
exe="/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
os.environ.update(TMPDIR=str(root/"tmp"),PATH=str(pathlib.Path(exe).parent)+":/usr/bin:/bin",PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
record={"schema":"root-direct-H-video-null-tail-phaseI-bootstrap-v1","input_sha256":"b5db209b803659d7c11a9b41446afb845fffbdfface5a48950c9c7e4b7770153","source_sha256":"4684ca839f143193946876e1b6eb992f26b7f424f7e6d53d9c8dbf0a627712d5","own_unit":unit,"limits":limits,"affinity":[5],"nice":15,"bootstrap_systemctl_calls":1,"changes_only_own_new_H_unit":True,"H_supervisor_timeout_seconds":255,"systemd_RuntimeMaxSec_set":False,"new_contract_nonce":"bd1b9a458ee559b6b6ecae86657c52b1","prior_jobs_replayed":False,"scientific_child_processes_maximum":1,"scientific_parent_child_same_H_cgroup":True,"whole_unit_CPU_charged_by_science":True,"old_units_modified":False}
with (root/"ROOT_BOOTSTRAP.json").open("x") as f:json.dump(record,f,sort_keys=True)
print(json.dumps(record,sort_keys=True),flush=True)
os.chdir(root)
os.execv(exe,[exe,"-I","-B","-u",str(source),"--input",str(inputs),"--input-sha256","b5db209b803659d7c11a9b41446afb845fffbdfface5a48950c9c7e4b7770153"])
