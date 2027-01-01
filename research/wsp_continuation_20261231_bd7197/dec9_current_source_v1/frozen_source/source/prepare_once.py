"""Metadata-only preflight within the one public Colab task; no tensor import."""
from __future__ import annotations
import ast,base64,collections,csv,hashlib,importlib.metadata,io,json,os,stat,sys,time
from pathlib import Path
from once_common import (TASK,EXECUTION_ID,EXPECTED_PYTHON,need,sha,descriptor,read_exact,
 write_json,source_members,root_input_plan,combine_descriptors,verify_descriptors,check_environment)
COUNTS=collections.Counter()
def record_runtime(cloud,deadline):
 """Select code/shared-library entries from the exact previously observed RECORDs."""
 anchor=[cloud["executable_identity"]]
 anchor.extend({k:d[k] for k in ("path","bytes","sha256")} for d in cloud["distribution_metadata_files"])
 need(len(anchor)==13,"13 observed environment anchors")
 verify_descriptors(anchor,deadline)
 runtime=[];seen=set();scope={"selected_records":0,"selected_bytes":0,"unselected_records":0}
 for pkg in ("torch","numpy"):
  records=[d for d in cloud["distribution_metadata_files"] if d["package"]==pkg and d["path"].endswith("/RECORD")]
  need(len(records)==1,"one anchored RECORD")
  root=Path(records[0]["path"]).parent.parent
  for row in csv.reader(io.StringIO(read_exact(records[0]).decode("utf-8"))):
   need(len(row)==3,"wheel RECORD arity")
   relative,encoded,size=row;p=Path(relative)
   selected=(bool(p.parts) and p.parts[0] in (pkg,pkg+".libs") and
             (p.name.endswith(".py") or p.name.endswith(".so") or ".so." in p.name))
   if not selected:scope["unselected_records"]+=1;continue
   need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==relative,"runtime record path")
   need(encoded.startswith("sha256=") and size.isdecimal(),"sha256-sized runtime source")
   digest=base64.urlsafe_b64decode(encoded[7:]+"="*((-len(encoded[7:]))%4))
   need(len(digest)==32,"runtime digest extent")
   d={"path":str(root/p),"bytes":int(size),"sha256":digest.hex()}
   need(d["path"] not in seen,"duplicate runtime source");seen.add(d["path"])
   runtime.append(d);scope["selected_records"]+=1;scope["selected_bytes"]+=d["bytes"]
   need(scope["selected_records"]<=20000 and scope["selected_bytes"]<=2147483648,"record-derived closure bound")
 need(runtime and any("/torch/lib/libtorch_cpu.so" in d["path"] for d in runtime),"Torch CPU engine included")
 need(any("/numpy/_core/_multiarray_umath." in d["path"] for d in runtime),"NumPy engine included")
 return combine_descriptors([*anchor,*runtime]),scope

def prepare(source_freeze_sha,review_descriptor,bootstrap_deadline):
 start=time.monotonic();deadline=min(bootstrap_deadline,start+60)
 need(TASK.name=="wsp_dec9_current_source_colab_bd719729_v1","fixed task")
 need(not any(x in sys.modules for x in ("torch","numpy","scipy","torchvision")),"preflight numerical import forbidden")
 sf_d=descriptor(TASK/"SOURCE_FREEZE.json");need(sf_d["sha256"]==source_freeze_sha,"source freeze identity")
 sf=json.loads(read_exact(sf_d));sources=source_members(sf)
 source_by={d["path"]:d for d in sources}
 def obj(name):
  d=source_by[str(TASK/name)];return json.loads(read_exact(d)),d
 pins,pind=obj("FIXED_INPUTS.json");plan,pland=obj("PLAN.json");cloud,cloudd=obj("CLOUD_METADATA.json")
 need(cloudd["sha256"]=="6cdabee6282e3f96eae5f573032fcd38ce4ac8dd400ff3919fee7bbe9187a332","actual prior Colab metadata")
 need(cloud["status"]=="completed_metadata_only" and cloud["numeric_imports"]==0,"metadata evidence")
 check_environment(cloud)
 need(cloud["distribution_versions_without_import"]=={"torch":"2.14.1+cpu","numpy":"2.4.6","scipy":"1.16.3","torchvision":"0.29.1+cpu"},"frozen new versions")
 versions={name:importlib.metadata.version(name) for name in ("torch","numpy","scipy","torchvision")}
 need(versions==cloud["distribution_versions_without_import"],"same deployed metadata versions")
 out=TASK/"preparation_once";out.mkdir(mode=0o700,exist_ok=False)
 write_json(out/"INTENT.json",{"schema":"hepta.diagnosis-repair.cloud-preflight-intent.v1",
  "execution_id":EXECUTION_ID,"pid":os.getpid(),"source_freeze":sf_d,
  "numerical_imports":0,"automatic_retry":False,"deadline_monotonic_ns":int(deadline*1e9)})
 verify_descriptors(sources,deadline)
 bound=root_input_plan(pins)
 data=[*bound["official_files"],*bound["raw_files"]]
 for case in bound["cases"]:data.extend((case["checkpoint"],case["training_metadata"]))
 need(len(data)==33 and [(c["seed"],c["variant"]) for c in bound["cases"]]==[
  (s,v) for s in (1001,2002,3003) for v in ("BASE","BIAS","US1")],"fixed public panel")
 runtime,runtime_scope=record_runtime(cloud,deadline)
 checks=verify_descriptors(combine_descriptors([*data,*runtime]),deadline)
 for case in bound["cases"]:
  training=json.loads(read_exact(case["training_metadata"]))
  need(training["seed"]==case["seed"] and training["variant"]==case["variant"]
       and training["sha256"]==case["checkpoint"]["sha256"],"published checkpoint identity")
  COUNTS["training_metadata_records_verified"]+=1
 for d in sources:
  if d["path"].endswith(".py"):
   compile(read_exact(d),d["path"],"exec",dont_inherit=True,optimize=0)
   COUNTS["authored_Python_compile_only"]+=1
 # This list is an observed, unchanged loaded-stdlib subset, not a full Python image claim.
 stdlib=[]
 for module in tuple(sys.modules.values()):
  name=getattr(module,"__file__",None)
  if not isinstance(name,str):continue
  p=Path(name).resolve()
  if p.is_relative_to(Path("/usr")) and "dist-packages" not in p.parts and "site-packages" not in p.parts and p.is_file():
   stdlib.append(descriptor(p))
 stdlib=combine_descriptors(stdlib)
 all_inputs=combine_descriptors([*data,*runtime,*stdlib,pind,pland,cloudd])
 verify_descriptors(all_inputs,deadline)
 inf={"schema":"hepta.diagnosis-repair.colab-input-freeze.v1","status":"prepared_metadata_only",
  "execution_id":EXECUTION_ID,"source_freeze_sha256":sf_d["sha256"],"plan":pland,
  "fixed_input_plan":pind,"cloud_metadata":cloudd,"independent_review":review_descriptor,
  "official_source_root":bound["official_source_root"],"raw_root":bound["raw_root"],
  "split_manifest":bound["split_manifest"],"cases":bound["cases"],"files":all_inputs,
  "actual_environment":{"executable":sys.executable,"python":sys.version,"byteorder":sys.byteorder,
   "uname":list(os.uname()),"isolated":bool(sys.flags.isolated),"dont_write_bytecode":sys.dont_write_bytecode,
   "distribution_metadata_versions":versions,"affinity":sorted(os.sched_getaffinity(0))},
  "record_derived_runtime_files":runtime,"record_derived_scope":runtime_scope,
  "loaded_stdlib_files":stdlib,"complete_runtime_image_claimed":False,
  "source_readback":verify_descriptors(sources,deadline),"counts":dict(COUNTS),
  "model_calls":0,"numerical_package_imports":0,"checkpoint_tensor_decodes":0,"IDX_array_decodes":0,
  "new_samples":0,"scientific_execution_admitted":False,"production_adoption_admitted":False,
  "elapsed_before_freeze_fsync_s":time.monotonic()-start,"elapsed_kind":"overlapping_preflight_prefix",
  "missing_historical_panel_status":"Original panel/config/selfcheck remain unavailable."}
 inf_d=write_json(out/"INPUT_FREEZE.json",inf)
 result={"schema":"hepta.diagnosis-repair.colab-preflight-result.v1","status":"completed_metadata_only",
  "input_freeze":inf_d,"source_freeze":sf_d,"counts":dict(COUNTS),"runtime_record_scope":runtime_scope,
  "all_bound_files":len(all_inputs),"all_bound_bytes":sum(d["bytes"] for d in all_inputs),
  "source_files":len(sources),"model_calls":0,"numeric_imports":0,"arrays_decoded":0,
  "elapsed_before_result_fsync_s":time.monotonic()-start,"scientific_execution_admitted":False}
 result_d=write_json(out/"RESULT.json",result)
 need(time.monotonic()<deadline,"metadata final fsync deadline")
 return inf_d,result_d
