"""Exactly24 fixed real saved-value lower/upper graph checks; reused ELF, no build or DP."""
from pathlib import Path
import ctypes, datetime, hashlib, json, mmap, os, platform, resource, stat, struct, sys, time, traceback
START=time.monotonic()
ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
IO_SHA="5d0fa5342ee20e04feefdc7343128314e0524554b299a6e5aa91dee9b0881d98"
if hashlib.sha256((ROOT/"io_support.py").read_bytes()).hexdigest()!=IO_SHA:
 raise RuntimeError("retained I/O source identity before import")
sys.path.insert(0,str(ROOT))
from io_support import PREFIX,SUFFIX,canonical,need,parse,pin_read,sha,stable_read,write_new
KEY="wsp601614-rawmass-saved-potentials-threeworld24-20261220-v1"
TARGET="hia_bellman_rawmass_f64_potential_v1"
PUBLIC_EXPORTS=(TARGET,)
EXPORT_BOUND=1<<20
OUT=None
PROTOCOL=None
WRITTEN_BYTES=0
OUTPUT_LIMIT=24<<20
FINAL_RESERVE=262144
LOG_FAILED=False
ENTRY_COUNTS={}
ENTRY_RETURNS={}
ENTRY_CAPS={}
ENTRY_BINDINGS=[]
STAGES={}
SOURCE_COST={}
COUNTERS={
 "top_level_emit_calls":0,"target_ELF_load_intents":0,"target_ELF_loads_returned":0,
 "target_call_intents":0,"target_calls_returned":0,"condition_pass_returns":0,
 "mathematical_rejection_returns":0,"pre_store_refusal_returns":0,
 "scalar_helper_external_calls":0,"fegetenv_call_intents":0,"fegetenv_calls_returned":0,
 "fesetenv_call_intents":0,"fesetenv_calls_returned":0,"hostile_MXCSR_installations":0,
 "mprotect_readonly_intents":0,"mprotect_readonly_returned":0,"anonymous_mappings":0,
 "process_global_handle_acquisitions":0,"source_admission_intents":0,"source_admission_returns":0,
 "reference_intents":0,"reference_returns":0,"source_generations":0,
 "potential_construction_intents":0,"potential_construction_returns":0,
 "root_finalization_intents":0,"root_finalization_returns":0,
 "old_functional_gates_repeated":0,"model_Actor_DP_RN32_solver_training_calls":0,
 "new_model_candidates":0,"MCP_calls":0,"owner_publications":0,
}
def reserve(raw,terminal=False):
 global WRITTEN_BYTES
 limit=OUTPUT_LIMIT if terminal else OUTPUT_LIMIT-FINAL_RESERVE
 need(type(raw) is bytes and len(raw)<=(131072 if terminal else 1<<20),"bounded output object")
 need(WRITTEN_BYTES+len(raw)<=limit,"tracked worker output and reserved terminal budget")
 WRITTEN_BYTES+=len(raw)
def save(name,value):
 raw=canonical(value)+b"\n";reserve(raw,name=="RESULT.json");write_new(OUT/name,raw)
 return {"path":name,"bytes":len(raw),"sha256":sha(raw)}
def save_bytes(name,raw):
 reserve(raw);write_new(OUT/name,raw)
 return {"path":name,"bytes":len(raw),"sha256":sha(raw)}
def append_exact(path,raw,cap):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
 try:
  s=os.fstat(fd)
  need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size+len(raw)<=cap,"bounded append")
  left=memoryview(raw)
  while left:
   n=os.write(fd,left);need(n>0,"complete append");left=left[n:]
  os.fsync(fd)
 finally:os.close(fd)
def log(value):
 global LOG_FAILED
 need(not LOG_FAILED,"failed event stream cannot be resumed")
 raw=canonical(value)+b"\n"
 try:
  reserve(raw);append_exact(OUT/"ATTEMPTS.jsonl",raw,524288)
  if value.get("phase") in {"before_source_admission","before_potential_construction","before_case_reference",
      "before_unique_ELF_load","before_target_call","after_target_call","before_root_enclosures"}:
   need(PROTOCOL is not None,"protocol before persistent event")
   durable=Path(PROTOCOL["durable_claim_root"])
   need(durable==ROOT.parent/"real_value_potential_execution_claim_v1","fixed independent claim path")
   append_exact(durable/"WORKER_INTENTS_AND_RETURNS.jsonl",raw,524288)
 except BaseException:
  LOG_FAILED=True
  raise
def bound_read(item,maximum=4<<20):
 raw=stable_read(item["path"],maximum)
 need((len(raw),sha(raw))==(item["bytes"],item["sha256"]),"bound file "+item["path"])
 return raw
def check_closure(p):
 for item in p["driver_files"]:pin_read(ROOT,item)
 source=Path(p["source_root"])
 for item in p["source_files"]:pin_read(source,item)
 for item in p["bound_files"]:bound_read(item)
 need(p["compiler_calls"]==0 and p["retained_ELF_only"] is True,"no compiler closure or new build")
 allowed={str(source/i["path"]):i for i in p["source_files"]}
 source_modules={Path(i["path"]).stem for i in p["source_files"] if i["path"].endswith(".py")}
 permitted={"rawmass_layout","rawmass_codec","rawmass_reference","saved_potential_binding",
            "saved_potential_math","saved_potential_graphs"}
 imported=[]
 for name,module in sorted(sys.modules.items()):
  need(not(name in {"numpy","scipy","torch","jax","tensorflow","fractions","frozen_value_core"}
           or name.startswith(("numpy.","scipy.","torch.","jax.","tensorflow.","hepta.")) or name=="hepta"),
       "no model/solver/DP/compiler/rational module")
  if name not in source_modules:continue
  path=str(Path(module.__file__).resolve())
  need(name in permitted and path in allowed,"closed scientific source module "+name)
  item=allowed[path];raw=stable_read(path,item["bytes"])
  need((len(raw),sha(raw))==(item["bytes"],item["sha256"]),"loaded original source bytes "+name)
  imported.append({"module":name,"path":path,"sha256":sha(raw)})
 return imported
def host_check(p):
 need(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86_64")
 need(sys.byteorder=="little" and ctypes.sizeof(ctypes.c_void_p)==ctypes.sizeof(ctypes.c_size_t)==ctypes.sizeof(ctypes.c_long)==8,
      "little endian LP64")
 need(sys.flags.isolated==sys.flags.no_site==1,"isolated no-site Python")
 need(os.sched_getaffinity(0)=={p["cpu"]} and p["nice"]==os.getpriority(os.PRIO_PROCESS,0)==15,"frozen scheduling")
 need(resource.getrlimit(resource.RLIMIT_CPU)==(30,30),"CPU30 per process")
 need(resource.getrlimit(resource.RLIMIT_AS)==(1<<30,1<<30),"AS1GiB")
 need(resource.getrlimit(resource.RLIMIT_FSIZE)==(1<<20,1<<20),"FSIZE1MiB per evidence file")
 need(resource.getrlimit(resource.RLIMIT_CORE)==(0,0),"no core")
 need(not any(k.startswith("HEPTA_HIA_") for k in os.environ),"no implementation override")
 need(str(Path(sys.executable).resolve())==p["host_files"]["python"]["path"],"frozen Python")
 need(str(ROOT)==p["preparation_root"] and p["execution_key"]==KEY,"one preparation and key")
 need(str(OUT)==str(Path(p["execution_root"])/"worker"),"one worker output")
 need(len(p["source_files"])==7 and p["fixed_target_calls"]==p["fixed_reference_calls"]==24,"seven sources24calls")
 need(p["worker_output_limit_bytes"]==OUTPUT_LIMIT and p["complete_output_limit_bytes"]==(32<<20),"new independent evidence budgets")
 need(sys.getprofile() is None,"no global per-event profiler")
 for item in p["host_files"].values():bound_read(item,32<<20)
 return check_closure(p)
def require_numeric_control(raw,mxcsr):
 need(len(raw)==32 and struct.unpack_from("<H",raw,0)[0]==0x37f and (mxcsr & ~63)==0x1f80,
      "original JSON/F64 profile: FE_TONEAREST, x87CW037f, masked exceptions, FTZ/DAZ clear")
def qualified_kernel(p):
 raw=bound_read(p["qualified_kernel"],1<<20)
 need((len(raw),sha(raw))==(75904,"b4583ade25928955507dbbc588dc8e0eb2770d335ba153530d9c91fbf50b4d6a"),
      "exact already-qualified ELF")
 qraw=bound_read(p["qualified_protocol"])
 need(sha(qraw)=="892e5c1c7744b60c2984fe8eb7a27670108ad9a2383708a9a914085508b9d250","original protocol")
 qp=parse(qraw)
 need(qp["all_ELF_public_exports"]==list(PUBLIC_EXPORTS) and qp["fixed_call_numbers"]["target"]==36,
      "retained original export and target qualification")
 result_raw=bound_read(p["qualified_result"]);result=parse(result_raw)
 launch=parse(bound_read(p["qualified_launch"]));completion=parse(bound_read(p["qualified_completion"]))
 need(result["passed"] is True and result["kernel_sha256"]==sha(raw)
      and result["kernel_bytes"]==len(raw) and result["condition_passes"]==15
      and result["mathematical_rejections"]==5 and result["preflight_refusals"]==16
      and result["counters"]["target_calls_returned"]==36
      and result["counters"]["reference_returns"]==36,"retained actual36 result")
 need(launch["passed"] is True and launch["child_returncode"]==0
      and launch["worker_result"]["sha256"]==sha(result_raw)
      and completion["passed"] is True and completion["functional_and_resource_passed"] is True
      and completion["terminal_mirror_passed"] is True,"retained successful qualification terminal")
 return raw,{"old_kernel_sha256":sha(raw),"old_result_sha256":sha(result_raw),
             "old_protocol_sha256":sha(qraw),"old_full_actual_archive_library_file_id":
             "libfile_fde3_f-c812002e22508191bfca910fc7e1bbc1_8da960a3c0b48191a74898256d846263",
             "old_169_artifacts_not_reread_by_this_new_worker":True}
def counted(module,function,label,cap):
 original=getattr(module,function)
 need(str(Path(original.__code__.co_filename).resolve())==str(Path(module.__file__).resolve()),
      "original function source filename")
 need(label not in ENTRY_COUNTS,"unique entry counter")
 ENTRY_COUNTS[label]=0;ENTRY_RETURNS[label]=0;ENTRY_CAPS[label]=cap
 def wrapper(*args,**kwargs):
  need(ENTRY_COUNTS[label]<cap,"fixed function intent cap "+label)
  ENTRY_COUNTS[label]+=1
  result=original(*args,**kwargs)
  ENTRY_RETURNS[label]+=1
  return result
 setattr(module,function,wrapper);ENTRY_BINDINGS.append((module,function,wrapper))
 return wrapper
def install_counters(p):
 import saved_potential_math as math_source
 import saved_potential_binding as binding
 import rawmass_reference
 for module,function,label,cap in (
  (binding,"admit_saved_subset","source.admit",1),
  (math_source,"parse_saved_rational","potential.parse",6484),
  (math_source,"compile_bounds","potential.vector_pair",12),
  (math_source,"exact_dyadic_word","potential.exact_F64",12968),
  (math_source,"stored_json_f64_word","source.original_F64",11090),
  (math_source,"verify_terminal_saved_value","source.terminal_value",4414),
  (math_source,"strict_negative_root_bound","root.compare",6),
  (rawmass_reference,"evaluate","reference.row_condition",24),
  (rawmass_reference,"validate","reference.preflight",24)):
  counted(module,function,label,cap)
 # Install math wrappers BEFORE graphs imports these functions by name.
 import saved_potential_graphs as graphs
 for function,label,cap in (("build_fixed_graphs","potential.all_graphs",1),
                            ("_selected_original_rows","source.selected_policy_law",12),
                            ("finalize_fixed_root_bounds","root.finalize",1)):
  counted(graphs,function,label,cap)
 need(ENTRY_CAPS==p["source_entry_caps"],"complete frozen entry caps")
 return binding,graphs,rawmass_reference
def check_counters(complete=False):
 need(all(getattr(m,f) is w for m,f,w in ENTRY_BINDINGS),"entry wrappers remain installed")
 need(sys.getprofile() is None,"no per-event profiler")
 need(all(0<=ENTRY_RETURNS[k]<=ENTRY_COUNTS[k]<=ENTRY_CAPS[k] for k in ENTRY_COUNTS),"bounded counts")
 if complete:
  for key in ENTRY_COUNTS:
   need(ENTRY_COUNTS[key]==ENTRY_RETURNS[key],"all actual entries returned")
   if key!="root.compare":need(ENTRY_COUNTS[key]==ENTRY_CAPS[key],"complete fixed function count "+key)
def timing():
 own=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
 return {"wall":time.monotonic(),"own_CPU":own.ru_utime+own.ru_stime,
         "reaped_children_CPU":children.ru_utime+children.ru_stime}
def timing_delta(before):
 after=timing()
 return {k+"_seconds":after[k]-before[k] for k in before}
class HostFunctions:
 def __init__(self):
  COUNTERS["process_global_handle_acquisitions"]+=1
  self.handle=ctypes.CDLL(None)
  self.get_fn=self.handle.fegetenv;self.set_fn=self.handle.fesetenv
  for fn in (self.get_fn,self.set_fn):fn.argtypes=[ctypes.c_void_p];fn.restype=ctypes.c_int
  self.protect_fn=self.handle.mprotect
  self.protect_fn.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int];self.protect_fn.restype=ctypes.c_int
 def get(self):
  need(COUNTERS["fegetenv_call_intents"]<73,"73 fenv reads")
  a=(ctypes.c_ubyte*32)();COUNTERS["fegetenv_call_intents"]+=1
  rc=self.get_fn(ctypes.addressof(a));COUNTERS["fegetenv_calls_returned"]+=1
  need(rc==0,"fegetenv succeeded");raw=bytes(a)
  return raw,struct.unpack_from("<I",raw,28)[0]
 def set(self,raw):
  need(len(raw)==32 and COUNTERS["fesetenv_call_intents"]<24,"24 fenv restorations")
  a=(ctypes.c_ubyte*32).from_buffer_copy(raw);COUNTERS["fesetenv_call_intents"]+=1
  rc=self.set_fn(ctypes.addressof(a));COUNTERS["fesetenv_calls_returned"]+=1
  need(rc==0,"fesetenv succeeded")
 def readonly(self,pointer,extent):
  need(COUNTERS["mprotect_readonly_intents"]<48,"48 readonly input mappings")
  COUNTERS["mprotect_readonly_intents"]+=1
  rc=self.protect_fn(pointer,extent,mmap.PROT_READ)
  COUNTERS["mprotect_readonly_returned"]+=1
  need(rc==0,"mprotect input PROT_READ succeeded")

class MappedGuarded:
 def __init__(self,payload,host,readonly):
  self.size=len(payload);self.before=PREFIX+payload+SUFFIX
  pagesize=os.sysconf("SC_PAGE_SIZE");self.extent=((len(self.before)+pagesize-1)//pagesize)*pagesize
  need(COUNTERS["anonymous_mappings"]<72,"72 fixed input/output mappings")
  self.mapping=mmap.mmap(-1,self.extent,flags=mmap.MAP_PRIVATE|mmap.MAP_ANONYMOUS,prot=mmap.PROT_READ|mmap.PROT_WRITE)
  COUNTERS["anonymous_mappings"]+=1
  self.mapping[:len(self.before)]=self.before
  self.array=(ctypes.c_ubyte*self.extent).from_buffer(self.mapping)
  self.base=ctypes.addressof(self.array);self.pointer=self.base+len(PREFIX)
  if readonly:host.readonly(self.base,self.extent)
 def all(self):return bytes(self.array[:len(self.before)])
 def data(self):return self.all()[len(PREFIX):len(PREFIX)+self.size]
 def canaries(self):
  raw=self.all();return raw[:len(PREFIX)]==PREFIX and raw[-len(SUFFIX):]==SUFFIX
 def close(self):
  self.array=None;self.mapping.close()
def prepare_graph(graph,potential,reference_module):
 ordinal=graph["ordinal"];shape=graph["shape"];name=graph["stem"]
 need(0<=ordinal<24 and type(graph["wire"]) is bytes and type(graph["trusted_header"]) is bytes,
      "one fixed literal graph")
 need(len(graph["wire"])==shape["wire_bytes"] and len(graph["trusted_header"])==384
      and graph["output_bytes"]==shape["actual_output_bytes"]<=573216,"source-metadata output extent")
 item={"ordinal":ordinal,"name":name,"entry":TARGET,"output_bytes":graph["output_bytes"],
       "expected_return":0,"expected_all_pass":None,"hostile_MXCSR":False,"pre_store_refusal":False,
       "shape":shape,"binding":graph["binding"],"inputs":[]}
 for label,raw in (("wire",graph["wire"]),("trusted_header",graph["trusted_header"])):
  item["inputs"].append({"label":label,**save_bytes("fixtures/%02d.%s"%(ordinal,label),raw)})
 need(potential["stem"]==name and len(potential["raw"])==shape["states"]*8
      and sha(potential["raw"])==potential["sha256"]==graph["binding"]["potential_sha256"],
      "exact separate potential bytes")
 item["potential"]=save_bytes("potentials/%02d.f64le"%ordinal,potential["raw"])
 need(COUNTERS["reference_intents"]<24,"24 fixed independent references")
 log({"phase":"before_case_reference","ordinal":ordinal,"name":name,"inputs":item["inputs"],
      "next_reference_intent_number":COUNTERS["reference_intents"]+1})
 before=timing();COUNTERS["reference_intents"]+=1
 status,expected=reference_module.evaluate(graph["wire"],graph["trusted_header"],graph["output_bytes"])
 COUNTERS["reference_returns"]+=1
 item["independent_reference_cost"]=timing_delta(before);item["reference_return"]=status
 if status:
  need(expected is None,"reference preflight refusal")
  expected=b"\xa5"*graph["output_bytes"]
 else:
  need(type(expected) is bytes and len(expected)==graph["output_bytes"],"complete independent output")
  item["expected_all_pass"]=struct.unpack_from("<Q",expected,56)[0]==0
  need(struct.unpack_from("<Q",expected,96)[0]==1 and expected[104:136]==bytes(32),
       "independent arithmetic DONE with all four native source/quality flags zero")
 item["expected_output"]=save_bytes("fixtures/%02d.expected_output"%ordinal,expected)
 save("reference_receipts/%02d.json"%ordinal,item)
 need(status==0,"source graph refused by independent preflight; preserve without native or retry")
 check_counters()
 return item

def run_case(function,host,case):
 guarded=[];output=None;report=None;output_pin=None
 try:
  inputs=[pin_read(OUT,i,EXPORT_BOUND) for i in case["inputs"]]
  for value in inputs:guarded.append(MappedGuarded(value,host,True))
  output=MappedGuarded(b"\xa5"*case["output_bytes"],host,False)
  ranges=[(g.base,g.base+g.extent) for g in guarded+[output]]
  need(all(a1<=b0 or b1<=a0 for i,(a0,a1) in enumerate(ranges) for b0,b1 in ranges[i+1:]),
       "three independent mmap ranges")
  need(COUNTERS["target_call_intents"]<24,"24 fixed native target calls")
  argv=[]
  for g in guarded:argv.extend((g.pointer,g.size))
  argv.extend((output.pointer,output.size))
  log({"phase":"before_target_call","ordinal":case["ordinal"],"name":case["name"],"entry":TARGET,
       "inputs":case["inputs"],"expected_full_u64_return":case["expected_return"],
       "next_target_intent_number":COUNTERS["target_call_intents"]+1,
       "scope":"durable intent without return means possibly called; never automatically replay",
       "counters":dict(COUNTERS),"entries":dict(ENTRY_COUNTS)})
  start=time.monotonic()
  original_raw,original_mxcsr=host.get()
  require_numeric_control(original_raw,original_mxcsr)
  before_raw,before_mxcsr=original_raw,original_mxcsr
  status=None;after_raw=None;after_mxcsr=None;native_wall_ns=None;native_CPU_ns=None
  try:
   need(case["hostile_MXCSR"] is False,"no new hostile-environment qualification")
   COUNTERS["target_call_intents"]+=1
   wall0=time.monotonic_ns();cpu0=time.process_time_ns()
   status=int(function(*argv))
   native_CPU_ns=time.process_time_ns()-cpu0;native_wall_ns=time.monotonic_ns()-wall0
   COUNTERS["target_calls_returned"]+=1
   after_raw,after_mxcsr=host.get()
  finally:
   host.set(original_raw)
   restored_raw,restored_mxcsr=host.get()
  raw=output.data()
  output_pin=save_bytes("native_outputs/%02d.bin"%case["ordinal"],raw)
  readonly=all(g.all()==g.before for g in guarded)
  canaries=output.canaries() and all(g.canaries() for g in guarded)
  expected=pin_read(OUT,case["expected_output"],EXPORT_BOUND)
  equal=(raw==expected)
  untouched=(output.all()==output.before) if case["pre_store_refusal"] else None
  report={"ordinal":case["ordinal"],"name":case["name"],"entry":TARGET,
    "full_u64_return":status,"ABI_status_high32":status>>32,"Core_status_low32":status&0xffffffff,
    "expected_full_u64_return":case["expected_return"],"expected_all_pass":case["expected_all_pass"],
    "inputs_physically_readonly":True,"readonly_inputs_unchanged":readonly,"canaries_unchanged":canaries,
    "original_mxcsr":original_mxcsr,"mxcsr_before_target":before_mxcsr,"mxcsr_after_target":after_mxcsr,
    "mxcsr_restored":restored_mxcsr,"hostile_MXCSR_case":case["hostile_MXCSR"],
    "mxcsr_preserved_and_original_restored":before_mxcsr==after_mxcsr and original_mxcsr==restored_mxcsr,
    "x87_control_word_preserved_and_restored":original_raw[:2]==before_raw[:2]==after_raw[:2]==restored_raw[:2],
    "fenv_original_hex":original_raw.hex(),"fenv_before_hex":before_raw.hex(),
    "fenv_after_hex":after_raw.hex(),"fenv_restored_hex":restored_raw.hex(),
    "fenv_claim_scope":"MXCSR and x87 control-word equality; full32B retained without entire-fenv byte equality claim",
    "wall_seconds":time.monotonic()-start,"native_invocation_wall_ns":native_wall_ns,
    "native_invocation_self_CPU_ns":native_CPU_ns,"output":output_pin,
    "input_readback_sha256":[sha(g.data()) for g in guarded],
    "complete_output_equal":equal,"pre_store_refusal_output_unchanged":untouched}
  report["passed"]=bool(status==case["expected_return"] and status>>32==0 and readonly and canaries
    and equal and (untouched is not False) and report["mxcsr_preserved_and_original_restored"]
    and report["x87_control_word_preserved_and_restored"])
  if status==0:
   h=struct.unpack_from("<32Q",raw)
   report["bellman_summary"]={
    "states":h[2],"edges":h[3],"direction":h[4],"attempted_rows":h[5],"completed_rows":h[6],
    "mathematically_refused_rows":h[7],"first_refused_row":h[8],"negative_numerators":h[9],
    "positive_numerators":h[10],"zero_numerators":h[11],"DONE":h[12],
    "source_qualified":h[13],"whole_DAG_qualified":h[14],"NDU_admitted":h[15],"production":h[16],
    "grid_shift":h[17],"magnitude_limbs":h[18],
    "residual_scale":"continuation numerator/2^2148=M*(T(W)-W); terminal=reward-W"}
  if report["passed"]:
   counter=("pre_store_refusal_returns" if status else
            "condition_pass_returns" if case["expected_all_pass"] else "mathematical_rejection_returns")
   COUNTERS[counter]+=1
  log({"phase":"after_target_call","result":report,"counters":dict(COUNTERS)})
  return report,raw
 except BaseException as error:
  if output is not None and output_pin is None:
   output_pin=save_bytes("native_outputs/%02d.exception_snapshot"%case["ordinal"],output.data())
  if not LOG_FAILED:
   log({"phase":"call_exception_snapshot","ordinal":case["ordinal"],"error":repr(error),
        "snapshot":output_pin,"counters":dict(COUNTERS),"already_constructed_report":report})
  raise
 finally:
  for g in guarded+([output] if output is not None else []):g.close()
def main(p,protocol_raw):
 imports_before=host_check(p)
 claim=parse(stable_read(Path(p["durable_claim_root"])/"CLAIM.json",16384))
 need(claim["execution_key"]==KEY and claim["expected_protocol_sha256"]==sha(protocol_raw),"original create-only claim")
 kernel,old_qualification=qualified_kernel(p)
 sys.path.insert(0,p["source_root"])
 binding,graphs,reference_module=install_counters(p)
 check_closure(p)
 host=HostFunctions()
 initial_fenv,initial_mxcsr=host.get()
 require_numeric_control(initial_fenv,initial_mxcsr)
 # This gate precedes the only read/parse of original world JSON numeric words.
 need(sha(canonical(p["numeric_profile_contract"]))==p["numeric_profile_contract_sha256"],
      "noncircular fixed numeric contract digest")
 need(sha(canonical(p["run_contract"]))==p["run_contract_sha256"],"noncircular fixed run contract digest")
 profile=save("NUMERIC_AND_REUSE_PROFILE.json",{
  "numeric_profile_contract":p["numeric_profile_contract"],"numeric_profile_contract_sha256":p["numeric_profile_contract_sha256"],
  "actual_initial_fenv_hex":initial_fenv.hex(),"actual_initial_mxcsr":initial_mxcsr,
  "qualified_kernel":old_qualification,"new_ELF_builds":0,"new_source_or_scalar_helper_qualification":0,
  "full_u64_return":True,"all_native_source_whole_DAG_NDU_production_flags_expected_zero":True})
 log({"phase":"before_source_admission","input_bundle":p["selected_originals"],"metadata":p["selected_metadata"]})
 start=timing();COUNTERS["source_admission_intents"]+=1
 admitted=binding.admit_saved_subset(p["selected_originals"],p["selected_metadata"],SOURCE_COST)
 COUNTERS["source_admission_returns"]+=1;STAGES["original_saved_source_admission"]=timing_delta(start)
 source_receipt=save("SOURCE_ADMISSION.json",{
  "metadata_sha256":admitted["metadata_sha256"],"bundle_sha256":admitted["bundle_sha256"],
  "complete_original_payload_pins":admitted["original_payload_pins"],"totals":admitted["metadata"]["totals"],
  "fixed_laws_are_common_not_candidate_own":True,"all_previous_quality_and_structural_failures_retained":True,
  "prior_parent_and_entry_success_bound":True,"new_DP_or_Actor":0})
 log({"phase":"before_potential_construction","fixed_vectors":12,"fixed_rationals":6484,
      "fixed_eta_power":-45,"source_receipt":source_receipt})
 start=timing();COUNTERS["potential_construction_intents"]+=1
 constructed=graphs.build_fixed_graphs(admitted,sha(protocol_raw),p["run_contract_sha256"],
                                      p["numeric_profile_contract_sha256"],SOURCE_COST)
 COUNTERS["potential_construction_returns"]+=1;STAGES["fixed_potential_construction"]=timing_delta(start)
 need(constructed["input_plus_expected_and_actual_bytes"]==16062944
      and constructed["potential_vector_bytes"]==103744,"fixed raw evidence size")
 for name in ("fixtures","native_outputs","potentials","reference_receipts"):(OUT/name).mkdir(mode=0o700)
 log({"phase":"before_unique_ELF_load","kernel_sha256":sha(kernel),"counters":dict(COUNTERS)})
 COUNTERS["target_ELF_load_intents"]+=1
 handle=ctypes.CDLL(p["qualified_kernel"]["path"],mode=os.RTLD_NOW|os.RTLD_LOCAL)
 COUNTERS["target_ELF_loads_returned"]+=1
 function=getattr(handle,TARGET);function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;function.restype=ctypes.c_uint64
 reports=[];fixtures=[];start=timing()
 try:
  for graph,potential in zip(constructed["graphs"],constructed["potentials"]):
   case=prepare_graph(graph,potential,reference_module);fixtures.append(case)
   report,_raw=run_case(function,host,case)
   report["source_binding_passed"]=True
   report["native_return_zero"]=report["full_u64_return"]==0
   report["all_rows_passed"]=report.get("bellman_summary",{}).get("mathematically_refused_rows") == 0
   report["complete_output_reference_equal"]=report["complete_output_equal"]
   report["readonly_and_canaries_passed"]=report["readonly_inputs_unchanged"] and report["canaries_unchanged"]
   report["host_environment_restored"]=report["mxcsr_preserved_and_original_restored"] and report["x87_control_word_preserved_and_restored"]
   reports.append(report)
   need(report["passed"],"native functional/environment mismatch; retain prefix without replay")
   # A matched mathematical refusal is recorded and does not choose or stop later graphs.
 finally:
  STAGES["all_references_native_calls_and_case_io"]=timing_delta(start)
  calls=save("CALL_RESULTS.json",reports)
  graph_manifest=save("GRAPH_MANIFEST.json",{"graphs":fixtures,"selected_metadata":p["selected_metadata"],
                    "source_function_entries":dict(ENTRY_COUNTS),"source_function_returns":dict(ENTRY_RETURNS)})
 need(COUNTERS["target_call_intents"]==COUNTERS["target_calls_returned"]==24
      and COUNTERS["reference_intents"]==COUNTERS["reference_returns"]==24,"24 actual target/reference returns")
 need(COUNTERS["fegetenv_call_intents"]==COUNTERS["fegetenv_calls_returned"]==73
      and COUNTERS["fesetenv_call_intents"]==COUNTERS["fesetenv_calls_returned"]==24,"73 actual reads24restores")
 need(COUNTERS["mprotect_readonly_intents"]==COUNTERS["mprotect_readonly_returned"]==48
      and COUNTERS["anonymous_mappings"]==72,"48 readonly72 mappings")
 need(COUNTERS["condition_pass_returns"]+COUNTERS["mathematical_rejection_returns"]==24
      and COUNTERS["pre_store_refusal_returns"]==COUNTERS["hostile_MXCSR_installations"]==0,"all24 complete arithmetic outcomes")
 need(sha(bound_read(p["qualified_kernel"],1<<20))==sha(kernel),"executed original ELF unchanged")
 imports_after=host_check(p)
 source_checks=save("IMPORT_AND_SOURCE_CHECKS.json",{"before":imports_before,"after":imports_after})
 log({"phase":"before_root_enclosures","fixed_pairs":6,"no_new_eta_or_candidate":True})
 start=timing();COUNTERS["root_finalization_intents"]+=1
 root_bounds=graphs.finalize_fixed_root_bounds(constructed["root_pairs"],reports,SOURCE_COST)
 COUNTERS["root_finalization_returns"]+=1;STAGES["fixed_root_interval_comparisons"]=timing_delta(start)
 roots_pin=save("ROOT_ENCLOSURES.json",{"fixed_root_bounds":root_bounds,"new_optimization":False})
 check_counters(complete=True)
 need(ENTRY_COUNTS["root.compare"]==SOURCE_COST.get("fixed_root_enclosure_comparisons",0),"actual six-or-fewer root comparisons")
 STAGES["native_invocation_totals"]={"wall_ns":sum(r["native_invocation_wall_ns"] for r in reports),
   "self_CPU_ns":sum(r["native_invocation_self_CPU_ns"] for r in reports)}
 STAGES["independent_reference_totals"]={k:sum(r["independent_reference_cost"][k] for r in fixtures)
    for k in ("wall_seconds","own_CPU_seconds","reaped_children_CPU_seconds")}
 return {"schema":"hepta.rawmass-real-value24.result.v1","passed":True,"scientific_completed":True,
  "execution_key":KEY,"protocol_sha256":sha(protocol_raw),"kernel_sha256":sha(kernel),"kernel_bytes":len(kernel),
  "complete_native_graphs":24,"complete_native_rows":12968,"complete_native_edges":6676,
  "reference_graphs":24,"saved_rational_values":6484,"new_value_DP":0,"new_Actor":0,
  "all_row_inequalities_passed":all(r["all_rows_passed"] for r in reports),
  "mathematically_refused_graphs":sum(not r["all_rows_passed"] for r in reports),
  "all_six_strict_negative_root_bounds":all(r["strict_loss_enclosure"] for r in root_bounds),
  "root_enclosure_results":roots_pin,"graph_manifest":graph_manifest,"calls":calls,
  "profile":profile,"source_checks":source_checks,"source_admission":source_receipt,
  "common_law_not_candidate_own":True,"all_original_46686_and_fixed177_outcomes_unchanged":True,
  "native_source_whole_DAG_NDU_production_flags_all_zero":True,
  "general_Fraction_directly_accepted_by_native":False,"new_model_quality_improvement":False,
  "NDU_quality_admission":False,"production_admission":False,
  "scope":"three fixed already exposed worlds; two saved policies; two common laws; exact dyadic row bounds only"}
def output_inventory():
 rows=[];total=0
 for path in sorted(OUT.rglob("*")):
  need(not path.is_symlink(),"no output symlinks")
  if path.is_dir():continue
  need(path.is_file(),"regular output objects")
  raw=stable_read(path,1<<20)
  rows.append({"path":str(path.relative_to(OUT)),"bytes":len(raw),"sha256":sha(raw)})
  total+=len(raw)
  need(len(rows)<=192 and total<=OUTPUT_LIMIT-FINAL_RESERVE,"actual output and terminal reserve")
 return {"files":rows,"bytes_before_terminal":total,"reserved_worker_bytes":WRITTEN_BYTES}
if __name__=="__main__":
 need(len(sys.argv)==4,"protocol path SHA and unique output")
 protocol_path,protocol_sha256,output_path=sys.argv[1:]
 OUT=Path(output_path);OUT.mkdir(mode=0o700,exist_ok=False);code=1
 try:
  raw=stable_read(protocol_path,131072);need(sha(raw)==protocol_sha256,"frozen protocol SHA")
  PROTOCOL=parse(raw)
  save("WORKER_CLAIM.json",{"execution_key":PROTOCOL["execution_key"],"protocol_sha256":protocol_sha256,
    "pid":os.getpid(),"ppid":os.getppid(),"argv":sys.argv,"start_monotonic":START})
  result=main(PROTOCOL,raw);code=0
 except BaseException as error:
  result={"schema":"hepta.rawmass-real-value24.result.v1","passed":False,"error":repr(error),
    "traceback":traceback.format_exc(),"protocol_sha256":protocol_sha256,
    "NDU_quality_admission":False,"production_admission":False,"automatic_retry":False,"scientific_completed":False}
 if PROTOCOL is not None:
  try:result["final_host_and_source_closure_check"]=host_check(PROTOCOL)
  except BaseException as error:
   result["passed"]=False;result["final_source_closure_error"]=repr(error);code=1
 try:
  check_counters()
  inventory=output_inventory();result["output_inventory"]=save("OUTPUT_INVENTORY.json",inventory)
 except BaseException as error:
  result["passed"]=False;result["output_inventory_error"]=repr(error);code=1
 own,children=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
 result.update(counters=dict(COUNTERS),source_function_entries=dict(ENTRY_COUNTS),
  source_function_returns=dict(ENTRY_RETURNS),source_function_entry_caps=dict(ENTRY_CAPS),
  source_arithmetic_counters=dict(SOURCE_COST),
  stage_costs=STAGES,wall_seconds=time.monotonic()-START,own_CPU_seconds=own.ru_utime+own.ru_stime,
  completed_child_CPU_seconds=children.ru_utime+children.ru_stime,own_maxrss_KiB=own.ru_maxrss,
  completed_child_maxrss_KiB=children.ru_maxrss,memory_scope="separate rusage maxima; no cgroup aggregate peak",
  completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),automatic_retry=False,
  event_stream_poisoned=LOG_FAILED,affinity=sorted(os.sched_getaffinity(0)),
  nice=os.getpriority(os.PRIO_PROCESS,0),rlimit_cpu=resource.getrlimit(resource.RLIMIT_CPU),
  rlimit_as=resource.getrlimit(resource.RLIMIT_AS),rlimit_fsize=resource.getrlimit(resource.RLIMIT_FSIZE),
  reserved_worker_output_bytes_before_result=WRITTEN_BYTES)
 save("RESULT.json",result);print(json.dumps(result,sort_keys=True),flush=True);raise SystemExit(code)

