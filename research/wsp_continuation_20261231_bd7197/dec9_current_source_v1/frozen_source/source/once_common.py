"""Cloud-specific byte contracts. No numerical import or execution at import."""
from __future__ import annotations
import hashlib,json,os,stat,sys,time
from pathlib import Path
TASK=Path(__file__).resolve().parents[1]
SOURCE=TASK/"source"
TASK_NAME="wsp_dec9_current_source_colab_bd719729_v1"
EXECUTION_ID="wsp-bd719729-dec9-current-source-colab-once-v1"
RESOURCE=json.loads("{\"success_wall_s\":480,\"hard_wall_s\":484,\"provider_wall_s\":600,\"bootstrap_success_wall_s\":90,\"complete_success_wall_s\":590,\"complete_hard_wall_s\":594,\"available_affinity_required\":2,\"physical_memory_hard_cap_claimed\":false,\"worker_rss_success_cap_bytes\":2147483648,\"worker_address_space_bytes\":8589934592,\"owner_address_space_bytes\":536870912,\"worker_cpu_soft_hard_s\":[960,961],\"owner_cpu_soft_hard_s\":[20,21],\"threads\":4,\"output_bytes_max\":134217728,\"log_bytes_max\":1048576,\"artifact_bytes_max\":33554432,\"work_bytes_max\":1073741824}")
EXPECTED_PYTHON="/usr/bin/python3"
EXPECTED_PYTHON_VERSION="3.13.18 (main, Oct 26 2026, 15:28:15) [GCC 13.3.0]"
def need(ok,message):
 if not ok:raise RuntimeError(message)
def wire(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def path(value):
 p=Path(value);need(p.is_absolute() and p.resolve()==p,"absolute canonical path required");return p
def descriptor(p):
 p=path(p);s=p.lstat();need(stat.S_ISREG(s.st_mode),"regular non-symlink file")
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b)
 return {"path":str(p),"bytes":s.st_size,"sha256":h.hexdigest()}
def read_exact(d,retain=True):
 need(type(d["bytes"]) is int and d["bytes"]>=0 and len(d["sha256"])==64,"descriptor domain")
 fd=os.open(path(d["path"]),os.O_RDONLY|os.O_NOFOLLOW);parts=[];h=hashlib.sha256();n=0
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size==d["bytes"],"file extent")
  while True:
   b=os.read(fd,1048576)
   if not b:break
   n+=len(b);need(n<=d["bytes"],"file grew");h.update(b)
   if retain:parts.append(b)
  b=os.fstat(fd);key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
  need(key(a)==key(b),"file mutated during read")
 finally:os.close(fd)
 need(n==d["bytes"] and h.hexdigest()==d["sha256"],"exact file identity")
 return b"".join(parts) if retain else None
def write_new(p,raw):
 p=path(p);need(p.is_relative_to(TASK),"output outside task")
 p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 return {"path":str(p),"bytes":len(raw),"sha256":sha(raw)}
def write_json(p,value):return write_new(p,wire(value))
def load_by_sha(p,h):
 d=descriptor(p);need(d["sha256"]==h,"JSON SHA");return json.loads(read_exact(d)),d
def combine_descriptors(items):
 by={}
 for d in items:
  p=str(path(d["path"]));r={"path":p,"bytes":d["bytes"],"sha256":d["sha256"]}
  need(p not in by or by[p]==r,"conflicting identity");by[p]=r
 return [by[k] for k in sorted(by)]
def verify_descriptors(rows,deadline=None):
 total=0
 for d in rows:
  if deadline is not None:need(time.monotonic()<deadline,"input deadline")
  read_exact(d,retain=False);total+=d["bytes"]
 return {"files":len(rows),"bytes":total}
def source_members(f):
 need(f["schema"]=="hepta.diagnosis-repair.source-freeze.v1","source freeze schema")
 result=[]
 for d in f["files"]:
  p=Path(d["path"])
  need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==d["path"],"source member")
  result.append({"path":str(TASK/p),"bytes":d["bytes"],"sha256":d["sha256"]})
 need(len(result)==len({x["path"] for x in result}),"duplicate source");return result

def check_environment(env,require_isolated=False):
 need(TASK.name==TASK_NAME and TASK.is_absolute() and TASK.resolve()==TASK,"fixed relocated task")
 need(sys.executable==EXPECTED_PYTHON==env["executable"] and sys.version==EXPECTED_PYTHON_VERSION==env["python"],"new exact cloud interpreter")
 need(sys.platform=="linux" and sys.byteorder=="little" and os.uname().machine=="x86_64","platform")
 need(sys.dont_write_bytecode,"no bytecode")
 if require_isolated:need(sys.flags.isolated==1,"isolated scientific child")
 for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
  need(os.environ.get(name)=="4","fixed four-thread numerical environment")
 need(sorted(os.sched_getaffinity(0))==[0,1],"bound two-CPU visible affinity")
def cgroup_identity():
 observed=[]
 for line in Path("/proc/self/cgroup").read_text().splitlines():
  if not line.startswith("0::"):continue
  root=Path("/sys/fs/cgroup")/line.split(":",2)[2].lstrip("/")
  for name in ("cpu.max","memory.max"):
   p=root/name
   observed.append({"path":str(p),"value":p.read_text().strip() if p.exists() else None})
 return {"observed":observed,"cgroup_limit_enforcement_claimed":False,
         "actual_affinity":sorted(os.sched_getaffinity(0)),
         "resource_controls":"per-process wall/CPU/AS/affinity plus provider 600-second contract"}
def rooted_descriptor(d):
 rel=Path(d["path"])
 need(not rel.is_absolute() and rel.as_posix()==d["path"] and ".." not in rel.parts,"fixed relative input")
 return {"path":str(TASK/rel),"bytes":d["bytes"],"sha256":d["sha256"]}
def root_input_plan(pins):
 need(pins["schema"]=="hepta.diagnosis-repair.colab-fixed-public-inputs.v1","cloud public input schema")
 result=dict(pins)
 result["official_source_root"]=str(TASK/pins["official_source_root"])
 result["raw_root"]=str(TASK/pins["raw_root"])
 for key in ("official_files","raw_files"):result[key]=[rooted_descriptor(d) for d in pins[key]]
 result["cases"]=[dict(c,checkpoint=rooted_descriptor(c["checkpoint"]),
    training_metadata=rooted_descriptor(c["training_metadata"])) for c in pins["cases"]]
 result["split_manifest"]=rooted_descriptor(pins["split_manifest"])
 return result
def review_and_admission(review,admission,sf_sha,pins_sha,cloud_sha,review_sha):
 need(review["schema"]=="hepta.diagnosis-repair.colab-current-source-review.v1"
      and review["review_pass"] is True and review["scientific_execution_admitted"] is True
      and review["source_freeze_sha256"]==sf_sha and review["fixed_inputs_sha256"]==pins_sha
      and review["cloud_metadata_sha256"]==cloud_sha
      and review["execution_id"]==EXECUTION_ID,"independent fixed cloud source review")
 need(admission["schema"]=="hepta.diagnosis-repair.colab-root-admission.v1"
      and admission["execution_id"]==EXECUTION_ID and admission["science_key"]==EXECUTION_ID
      and admission["source_freeze_sha256"]==sf_sha
      and admission["independent_review_sha256"]==review_sha
      and admission["scientific_execution_admitted"] is True
      and admission["maximum_cases"]==9 and admission["maximum_Adam_steps_source_inferred"]==72000
      and admission["automatic_retry"] is False and admission["production_adoption_admitted"] is False
      and admission["resources"]==RESOURCE,"root-only fixed scientific admission")
def load_contract(config_path,config_sha,admission_path,admission_sha,deadline):
 need(path(config_path)==TASK/"RUN_CONFIG.json" and path(admission_path)==TASK/"ROOT_ADMISSION.json","fixed admission paths")
 c,cd=load_by_sha(config_path,config_sha);a,ad=load_by_sha(admission_path,admission_sha)
 need(c["schema"]=="hepta.diagnosis-repair.colab-run-config.v1" and c["execution_id"]==EXECUTION_ID
      and c["science_key"]==EXECUTION_ID and c["resources"]==RESOURCE and c["python"]==EXPECTED_PYTHON,"cloud run config")
 for key,wanted in (("source_freeze",TASK/"SOURCE_FREEZE.json"),
                    ("input_freeze",TASK/"preparation_once/INPUT_FREEZE.json"),
                    ("final_review",TASK/"FINAL_EXECUTION_REVIEW.json"),
                    ("fixed_inputs",TASK/"FIXED_INPUTS.json"),
                    ("cloud_metadata",TASK/"CLOUD_METADATA.json")):
  need(path(c[key]["path"])==wanted,"fixed contract path "+key)
 sf=json.loads(read_exact(c["source_freeze"]));inf=json.loads(read_exact(c["input_freeze"]))
 review=json.loads(read_exact(c["final_review"]))
 review_and_admission(review,a,c["source_freeze"]["sha256"],c["fixed_inputs"]["sha256"],
                      c["cloud_metadata"]["sha256"],c["final_review"]["sha256"])
 need(inf["schema"]=="hepta.diagnosis-repair.colab-input-freeze.v1"
      and inf["status"]=="prepared_metadata_only" and inf["model_calls"]==0
      and inf["source_freeze_sha256"]==c["source_freeze"]["sha256"]
      and inf["fixed_input_plan"]==c["fixed_inputs"]
      and inf["cloud_metadata"]==c["cloud_metadata"]
      and inf["independent_review"]==c["final_review"],"actual same-run byte preflight")
 check_environment(inf["actual_environment"])
 rows=combine_descriptors([cd,ad,c["source_freeze"],c["input_freeze"],c["final_review"],
                           *source_members(sf),*inf["files"]])
 checks=verify_descriptors(rows,deadline)
 return c,a,sf,inf,rows,checks
