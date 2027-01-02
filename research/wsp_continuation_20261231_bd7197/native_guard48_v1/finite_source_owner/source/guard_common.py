"""Fixed NDU arithmetic task boundary. Source only until separate Root admission."""
from __future__ import annotations
import hashlib, importlib, json, os, platform, shutil, stat, sys, time
from pathlib import Path

TASKS = Path("/home/qian-qi/HeptaRuntimeTasks")
ROOT = TASKS / "wsp-guard48-finite-bd719729-v1"
COMPILER = TASKS / "wsp-pocket768-isolated-sdk-bd719729-v3/compiler_329f"
PYTHON = "/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
COMMIT = "329f2fa161091262ae6f24bff91256a66047e4f5"
OLD_CORE_SHA = "bf363eb7326bf4539264d692232a25ea76f539b378c01e14a0cf4adbf0850b49"
AUTHOR_SHA = "89c8365897aa6ab575d2a4e119924d217ea42de0c4801959cc4068e00b7512c3"
CASE_COUNT = 48
SOURCE_SCHEMA = "hepta.guard48-finite.source-freeze.v1"
CF = {"path": str(COMPILER.parent/"COMPILER_SOURCE_FREEZE.json"), "bytes": 382780,
      "sha256": "f5393ea9b18305606dde82af70cbd2310ddebb7edc012df7ae95c971b11e2aee"}
SUPPLEMENT = {"path": str(TASKS/"wsp-pocket768-sdk-route-bd719729-v4/source/COMPILER_RESOURCE_SUPPLEMENT.json"),
              "bytes": 64045, "sha256": "52874888062453912b66378f78dcf7616e5902632a72d2ccae0be86999849c33"}
RUNTIME = {"path": str(TASKS/"wsp-pocket768-binding-bd719729-20261231-v2/ACTUAL_INPUT_ENVIRONMENT_BINDING.json"),
           "bytes": 404726, "sha256": "b5c47132632d6005628d2ee559e8cad89ab9c016ba6f0556405cac2954e8cc0a"}
LD = {"path": "/usr/bin/x86_64-linux-gnu-ld.bfd", "bytes": 1890472,
      "sha256": "0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad"}
MAX_READ = 2 * 1024**3
def need(value, code):
    if not value: raise ValueError(code)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def wire(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
def canonical(path):
    p=Path(path)
    need(p.is_absolute() and str(p)==os.path.normpath(str(p)) and p.resolve()==p,
         "ABSOLUTE_CANONICAL_NO_SYMLINK")
    return p
def regular_identity(st):
    need(stat.S_ISREG(st.st_mode), "REGULAR_FILE")
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read_exact(d, counts, retain=True):
    p=canonical(d["path"])
    need(type(d["bytes"]) is int and 0<=d["bytes"]<=1024**3, "BOUND_INPUT_EXTENT")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    parts=[];h=hashlib.sha256();n=0
    try:
        a=os.fstat(fd);need(regular_identity(a)[2]==d["bytes"],"EXACT_INPUT_EXTENT")
        while True:
            x=os.read(fd,1024*1024)
            if not x:break
            n+=len(x);counts["explicit_bound_read_bytes"]+=len(x)
            need(n<=d["bytes"] and counts["explicit_bound_read_bytes"]<=MAX_READ,"BOUND_READ_CAP")
            h.update(x)
            if retain:
                need(d["bytes"]<=8*1024**2,"RETAINED_INPUT_CAP")
                parts.append(x)
        z=os.fstat(fd);need(regular_identity(a)==regular_identity(z),"INPUT_CHANGED_DURING_READ")
    finally:os.close(fd)
    need(n==d["bytes"] and h.hexdigest()==d["sha256"],"EXACT_INPUT_SHA")
    counts["explicit_bound_reads_completed"]+=1
    return b"".join(parts) if retain else None
def describe(path):
    p=canonical(path);a=p.stat(follow_symlinks=False);regular_identity(a)
    return {"path":str(p),"bytes":a.st_size}
def create(path, raw):
    p=canonical(path);need(type(raw) is bytes and len(raw)<=8*1024**2,"BOUNDED_OUTPUT_BYTES")
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"path":str(p),"bytes":len(raw),"sha256":sha(raw)}
def rel(value):
    need(type(value) is str and value and "\\" not in value,"RELATIVE_PATH_STRING")
    p=Path(value);need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==value,
                       "RELATIVE_PATH_CANONICAL")
    return p
def basic_environment():
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.executable==PYTHON,
         "EXACT_ISOLATED_BOUND_PYTHON")
    need(sys.version_info[:3]==(3,12,3) and sys.byteorder=="little" and
         platform.system()=="Linux" and platform.machine()=="x86_64","EXACT_RUNTIME_PLATFORM")
    need(not [k for k,v in os.environ.items()
              if k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST") and v],
         "NO_INHERITED_HEPTA_MANIFEST_SELECTORS")
    need(not any(n=="hepta" or n.startswith("hepta.") for n in sys.modules),
         "NO_PRELOADED_SDK")
    need(Path(shutil.which("ld") or "/missing").resolve()==Path(LD["path"]),"EXACT_GNU_LINKER_PATH")
    return {"python":sys.version,"executable":sys.executable,"byteorder":sys.byteorder,
            "machine":platform.machine(),"runtime_key_scope":"92 original key files; not full image"}
def cgroup_observation():
    rows=Path("/proc/self/cgroup").read_text().splitlines()
    unified=[x.split(":",2)[2] for x in rows if x.startswith("0::")]
    need(len(unified)==1,"ONE_UNIFIED_CGROUP")
    p=Path("/sys/fs/cgroup")/unified[0].lstrip("/")
    cpu=(p/"cpu.max").read_text().strip().split()
    memory=(p/"memory.max").read_text().strip()
    need(len(cpu)==2 and cpu[0]!="max" and int(cpu[0])>0 and int(cpu[1])>0
         and int(cpu[0])<=int(cpu[1]),"ACTUAL_AT_MOST_ONE_CPU")
    need(memory!="max" and 0<int(memory)<=1073741824,"ACTUAL_MEMORY_MAX_1GIB")
    nice=os.getpriority(os.PRIO_PROCESS,0);need(nice>=15,"ACTUAL_NICE")
    return {"path":str(p),"cpu_max":cpu,"memory_max":memory,"nice":nice,
            "physical_limit_distinct_from_virtual_AS":True}

class Inputs:
    def __init__(self, freeze_sha, deadline_ns, generation_binding_sha):
        self.deadline_ns=deadline_ns;self.frozen={}
        self.counts={"explicit_bound_read_bytes":0,"explicit_bound_reads_completed":0}
        self.source_root=ROOT;self.compiler=COMPILER
        self.environment=basic_environment()
        sf=describe(ROOT/"SOURCE_FREEZE.json");sf["sha256"]=freeze_sha
        self.add(sf);self.source_freeze=sf
        f=json.loads(self.bytes(sf["path"]))
        need(f["schema"]==SOURCE_SCHEMA and f["scientific_execution_admitted"] is False
             and 1<=len(f["files"])<=160 and len({r["path"] for r in f["files"]})==len(f["files"]),
             "FIXED_SOURCE_FREEZE")
        for row in f["files"]:
            self.add({"path":str(ROOT/rel(row["path"])),"bytes":row["bytes"],"sha256":row["sha256"]})
        for d in (CF,SUPPLEMENT,RUNTIME,LD):self.add(d)
        cf=json.loads(self.bytes(CF["path"]));sup=json.loads(self.bytes(SUPPLEMENT["path"]))
        need(cf["source_commit"]==COMMIT and cf["compiler_root"]==str(COMPILER)
             and cf["selected_files"]==492 and cf["selected_bytes"]==30163227
             and len(cf["files"])==492,"EXACT_ORIGINAL_COMPILER_CLOSURE")
        for d in cf["files"]:
            need(d["absolute_path"]==str(COMPILER/rel(d["path"])),"EXACT_COMPILER_PATH")
            self.add({"path":d["absolute_path"],"bytes":d["bytes"],"sha256":d["sha256"]})
        need(sup["source_commit"]==COMMIT and sup["required_resources_count"]==198
             and sup["required_resources_missing_from_original_freeze"]==[],"ORIGINAL_RESOURCE_SUPPLEMENT")
        for d in sup["required_resources"]:
            p=str(COMPILER/rel(d["path"])) if not Path(d["path"]).is_absolute() else d["path"]
            need(p in self.frozen and self.frozen[p]["bytes"]==d["bytes"]
                 and self.frozen[p]["sha256"]==d["sha256"],"RESOURCE_ORIGINAL_MEMBERSHIP")
        marker=sup["marker"]
        need(marker["path"]==str(COMPILER/"pyproject.toml") and marker["bytes"]==426 and
             marker["sha256"]=="97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e",
             "ACTUAL_FIXED_MARKER")
        self.add({k:marker[k] for k in ("path","bytes","sha256")})
        runtime=json.loads(self.bytes(RUNTIME["path"]))
        need(runtime["actual_environment"]["executable"]==PYTHON and
             len(runtime["runtime_key_files"])==92,"ORIGINAL_RUNTIME_KEY_IDENTITY")
        for d in runtime["runtime_key_files"]:
            need(d["path"]==d["resolved_path"],"ORIGINAL_RUNTIME_REGULAR_PATH")
            self.add({k:d[k] for k in ("path","bytes","sha256")})
        self.add_generation(generation_binding_sha)
        self.verify_all()
    def add_generation(self, expected_sha):
        desc=describe(ROOT/"GENERATION_BINDING.json");desc["sha256"]=expected_sha
        need(desc["bytes"]<=131072,"SMALL_ROOT_GENERATION_BINDING")
        self.add(desc);binding=json.loads(self.bytes(desc["path"]))
        need(binding.get("schema")=="hepta.guard48-finite.generation-binding.v1" and
             binding["source_freeze_sha256"]==self.source_freeze["sha256"] and
             binding["author_sha256"]==AUTHOR_SHA and binding["old_core_sha256"]==OLD_CORE_SHA,
             "ORIGINAL_AUTHOR_AND_HELPERS_BOUND")
        for key in ("core","generation_result","generation_external","derived_review"):
            d=binding[key];need(type(d) is dict and set(d)=={"path","bytes","sha256"},"EXACT_GENERATED_DESCRIPTOR")
            self.add(d)
        core=binding["core"]
        need(core["path"]==str(ROOT/"generated_once/guard48.core.json") and
             0<core["bytes"]<=1048576,"GENERATED_CORE_EXACT_LOCATION_AND_LIMIT")
        result=json.loads(self.bytes(binding["generation_result"]["path"]))
        external=json.loads(self.bytes(binding["generation_external"]["path"]))
        review=json.loads(self.bytes(binding["derived_review"]["path"]))
        need(result.get("schema")=="hepta.guard48-finite.generation-result.v1" and
             result["status"]=="generated_once" and result["author_attempts"]==result["author_completed"]==1
             and result["core"]==core and result["source_freeze_sha256"]==self.source_freeze["sha256"]
             and result["SDK_calls"]==result["VM_calls"]==result["native_calls"]==0,
             "REAL_ONCE_GENERATION_RESULT")
        need(external.get("schema")=="hepta.guard48-finite.generation-external.v1" and
             external["exit_code"]==0 and external["output_complete"] is True and
             external["durable"] is True and external["terminal_confirmed"] is True and
             external["generation_result_sha256"]==binding["generation_result"]["sha256"],
             "ROOT_BOUND_GENERATION_EXTERNAL_EXIT")
        need(review.get("schema")=="hepta.guard48-finite.derived-core-review.v1" and
             review["review_pass"] is True and review["source_freeze_sha256"]==self.source_freeze["sha256"]
             and review["generated_core_sha256"]==core["sha256"] and
             review["old_helpers_first_nine_identity"] is True and
             review["public_exports_absent"] is True,"ACTUAL_DERIVED_CORE_STATIC_REVIEW")
        program=json.loads(self.bytes(core["path"]))
        names=("zero_words","set_u64","copy512","get32","put32","add512","sub512","cmp512","mul_u64",
          "normalise_dyadic","decode_f64_bounded","decode_f32_bounded","load_f32_word",
          "shl512_bounded","centered_pair","accumulate_signed_product","guard48_row_dyadic_u512_v1",
          "accumulate_parent_cost","guard48_parent_budget_u512_v1")
        need(program.get("schema")=="hepta.hia.program.v9" and
             program.get("module")=="protected_guard48_dyadic_u512_v1" and "exports" not in program and
             tuple(f["name"] for f in program["functions"])==names,"DERIVED_CORE_STRUCTURE_ONLY")
        old=json.loads(self.bytes(ROOT/"upstream_guard48/original_ndu.core.json"))
        need(program["functions"][:9]==old["functions"][:9],"ORIGINAL_NINE_HELPERS_UNCHANGED")
        self.generation_binding=desc;self.generation=binding;self.core_descriptor=core
    def due(self, reserve=0):
        need(time.monotonic_ns()+int(reserve*1e9)<self.deadline_ns,"ABSOLUTE_TASK_DEADLINE")
    def add(self,d):
        p=str(canonical(d["path"]));x={"path":p,"bytes":d["bytes"],"sha256":d["sha256"]}
        need(type(x["bytes"]) is int and type(x["sha256"]) is str and len(x["sha256"])==64,"DESCRIPTOR")
        need(p not in self.frozen or self.frozen[p]==x,"NO_CONFLICTING_BINDINGS")
        self.frozen[p]=x
    def bytes(self,path):
        self.due();p=str(canonical(path));need(p in self.frozen,"BOUND_INPUT_ONLY")
        return read_exact(self.frozen[p],self.counts,True)
    def verify_all(self):
        for d in tuple(self.frozen.values()):self.due();read_exact(d,self.counts,False)
    def write_json(self,name,value):
        self.due();return create(self.out/name,wire(value))

class Boundary(Inputs):
    def __init__(self,config_path,config_sha,admission_path,admission_sha,deadline_ns):
        self.service=None;self.service_closed=False;self.journal=None;self.active_frames={}
        self.access_audit={"unbound_task_refusals":0,"frozen_write_refusals":0,"absent_bytecode_probes":0}
        self.target_counts={k:0 for k in ("service_constructor_attempts","service_constructor_completed",
           "compile_entries","compile_returned_tuples","native_runner_entries","reference_runner_entries",
           "native_planned_cases_at_entry","VM_planned_cases_at_entry","native_calls_reported","VM_cases_reported",
           "native_runner_terminal_returns","reference_runner_terminal_returns")}
        self.unknown=False
        initial={"explicit_bound_read_bytes":0,"explicit_bound_reads_completed":0}
        cd=describe(config_path);cd["sha256"]=config_sha;c=json.loads(read_exact(cd,initial))
        ad=describe(admission_path);ad["sha256"]=admission_sha;a=json.loads(read_exact(ad,initial))
        need(c["schema"]=="hepta.guard48-finite.run-config.v1" and c["source_root"]==str(ROOT)
             and c["run_root"]==str(ROOT)+".qualification_once" and c["phase"]=="qualification",
             "FIXED_NEW_CONFIG")
        need(a["schema"]=="hepta.guard48-finite.root-admission.v1" and a["phase"]=="qualification" and
             a["scientific_execution_admitted"] is True and a["production_adoption_admitted"] is False and
             a["run_config_sha256"]==config_sha and a["source_freeze_sha256"]==c["source_freeze"]["sha256"]
             and a["actual_metadata_sha256"]==c["actual_metadata"]["sha256"],"ROOT_ADMISSION_BINDING")
        need(a["generation_binding_sha256"]==c["generation_binding"]["sha256"],"ROOT_GENERATION_BINDING")
        super().__init__(c["source_freeze"]["sha256"],deadline_ns,c["generation_binding"]["sha256"])
        need(c["generation_binding"]==self.generation_binding,"CONFIG_GENERATION_DESCRIPTOR")
        self.counts["explicit_bound_read_bytes"]+=initial["explicit_bound_read_bytes"]
        self.counts["explicit_bound_reads_completed"]+=initial["explicit_bound_reads_completed"]
        self.config=c;self.config_descriptor=cd;self.admission_descriptor=ad;self.admission=a
        for d in (cd,ad,c["actual_metadata"],c["source_review"]):self.add(d)
        meta=json.loads(self.bytes(c["actual_metadata"]["path"]))
        review=json.loads(self.bytes(c["source_review"]["path"]))
        need(review.get("schema")=="hepta.guard48-finite.independent-source-review.v1" and
             review.get("review_pass") is True and review.get("source_freeze_sha256")==c["source_freeze"]["sha256"],
             "INDEPENDENT_SOURCE_REVIEW")
        need(meta.get("schema")=="hepta.guard48-finite.actual-metadata.v1" and meta["metadata_pass"] is True and
             meta["source_freeze_sha256"]==c["source_freeze"]["sha256"] and
             meta["environment"]==self.environment and meta["compiler_freeze"]==CF and
             meta["runtime_basis"]==RUNTIME and meta["linker"]==LD and
             meta["generation_binding"]==self.generation_binding and
             meta["generated_core"]==self.core_descriptor,"ACTUAL_METADATA_BINDING")
        required=dict(meta["verified_inputs"])
        for p,d in required.items():
            need(p in self.frozen and self.frozen[p]==d,"ALL_METADATA_INPUTS_MATCH")
        self.run_root=canonical(c["run_root"]);self.out=self.run_root/"phase"
        need(self.run_root.is_dir() and not self.out.exists(),"OWNER_CREATED_FRESH_RUN_ROOT")
        self.out.mkdir(mode=0o700);self.artifact_root=self.out/"artifact_inputs"
        self.artifact_root.mkdir(mode=0o700);self.service_root=self.out/"isolated_sdk_store"
        self.journal=(self.out/"SDK_JOURNAL.private.jsonl").open("xb")
        self.cgroup=cgroup_observation()
        self.write_json("CGROUP_OBSERVATION.json",self.cgroup)
    def record(self,value):
        self.due();raw=wire(value)
        need(self.journal is not None and self.journal.tell()+len(raw)<=8*1024**2,"JOURNAL_CAP")
        self.journal.write(raw);self.journal.flush();os.fsync(self.journal.fileno())
    def prepare_artifact(self,name,raw):
        need(name in ("GUARD48.core.json","GUARD48.WORKLOAD.json"),"TWO_EXACT_PATH_ARTIFACTS")
        d=create(self.artifact_root/name,raw);self.add(d);return d
    def make_service(self):
        self.due(15)
        need(not any(n=="hepta" or n.startswith("hepta.") for n in sys.modules),"NO_PREIMPORTED_SDK")
        sys.path[:0]=[str(COMPILER),str(COMPILER/"tools")]
        from task_open_guard import install
        install(self,TASKS)
        specs=(("hia_compiler_producer","selected_compiler_producer"),
          ("hia_scalar_call_execution_scope","selected_scalar_call_execution"),
          ("hia_hosted_scalar_producer","selected_hosted_scalar_producer"),
          ("hia_typed_workspace_producer","selected_typed_workspace_producer"),
          ("hia_complete_pipeline_producer","selected_complete_pipeline_producer"),
          ("hia_candidate_budget_native","selected_candidate_budget"),
          ("hia_slot_ledger_native","selected_slot_ledger"),
          ("hia_slot_result_native","selected_slot_result"))
        selected={name:getattr(importlib.import_module("hepta."+mod),name)() is None for mod,name in specs}
        from hepta.hia_native_helpers import native_helpers_identity,_selectors
        need(all(selected.values()) and _selectors()=={} and native_helpers_identity()=={},"NORMAL_UNSELECTED_SDK")
        from hepta.hia_agent_service import HIAAgentService
        from hepta.hia_agent_contract import ROOT as SDK_ROOT,CATALOG_PATH
        need(SDK_ROOT==COMPILER and CATALOG_PATH==COMPILER/"docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json",
             "ACTUAL_SOURCE_RESOURCE_RESOLUTION")
        need(not self.service_root.exists(),"NEW_PRIVATE_SERVICE_STORE")
        self.target_counts["service_constructor_attempts"]+=1
        self.service=HIAAgentService.__new__(HIAAgentService)
        HIAAgentService.__init__(self.service,self.service_root,artifact_roots=(self.artifact_root,))
        self.target_counts["service_constructor_completed"]+=1
        s=self.service
        need(all(getattr(s,n) is None for n in ("producer","hosted_scalar","typed_workspace",
             "complete_pipeline_source","scalar_call_execution","_slot_result","_candidate_budget","_slot_ledger")),
             "ORIGINAL_DIRECT_SERVICE_ONLY")
        s._reject_hosted_execution();need(not s._scalar_delivery() and not s._checked_execution(),"NO_EXECUTION_PROFILE_BYPASS")
        bodies={k:json.loads(s.store.get(v)[0]) for k,v in s.profile_artifacts.items()}
        need(bodies["compiler"]["backend"]=="hia-direct" and bodies["backend"]["self_hosted"] is False
             and "hepta.hia.program.v9" in bodies["backend"]["core_schemas"] and
             bodies["backend"]["shared_linker"]=="GNU ld only","ACTUAL_DIRECT_PROFILE")
        self.installation={"identities":s.identities,"profiles":s.profiles,"profile_artifacts":s.profile_artifacts,
                           "profile_bodies":bodies,"selectors_none":selected}
        self.write_json("INSTALLATION.private.json",self.installation)
        sys.setprofile(self.profile)
        return s
    def profile(self,frame,event,arg):
        if event not in ("call","return"):return
        fn=frame.f_code.co_name
        if fn not in ("_compile","run_native_batch"):return
        file=frame.f_code.co_filename
        compile_call=file==str(COMPILER/"hepta/hia_agent_service.py") and fn=="_compile"
        runner_call=file==str(COMPILER/"hepta/hia_agent_runner.py") and fn=="run_native_batch"
        if not compile_call and not runner_call:return
        key=id(frame);c=self.target_counts
        if event=="call":
            if compile_call:
                c["compile_entries"]+=1;need(c["compile_entries"]<=2,"TWO_TARGET_COMPILES_ONLY")
                self.active_frames[key]={"kind":"compile"};self.record({"event":"COMPILE_ENTRY","ordinal":c["compile_entries"]});return
            mode=frame.f_locals.get("_mode","native");cases=frame.f_locals["cases"]
            need(mode in ("reference","native") and len(cases)==CASE_COUNT and
                 tuple(v["function"] for v in cases)==
                 ("guard48_row_dyadic_u512_v1",)*28+("guard48_parent_budget_u512_v1",)*20 and
                 cases==self.planned_cases and
                 frame.f_locals.get("warmup")==0 and frame.f_locals.get("repetitions")==1,"FORTY_EIGHT_FIXED_CALLS")
            native=mode=="native";ck="native_runner_entries" if native else "reference_runner_entries"
            pk="native_planned_cases_at_entry" if native else "VM_planned_cases_at_entry"
            c[ck]+=1;c[pk]+=CASE_COUNT;need(c[ck]<=2 and c[pk]<=2*CASE_COUNT,"TWO_FIXED_ROLES")
            self.active_frames[key]={"kind":mode};self.record({"event":"RUNNER_ENTRY","kind":mode,"planned_cases":CASE_COUNT});return
        active=self.active_frames.pop(key,None)
        if active is None:return
        if active["kind"]=="compile":
            if type(arg) is tuple and len(arg)==2:c["compile_returned_tuples"]+=1
            self.record({"event":"COMPILE_RETURN","tuple_returned":type(arg) is tuple});return
        native=active["kind"]=="native";terminal=type(arg) is dict and arg.get("termination_confirmed") is True
        if terminal:c["native_runner_terminal_returns" if native else "reference_runner_terminal_returns"]+=1
        report=arg.get("report") if type(arg) is dict else None
        observed=report.get("measured_calls" if native else "completed_cases") if type(report) is dict else None
        if observed is not None:
            need(type(observed) is int and 0<=observed<=CASE_COUNT,"ACTUAL_BOUNDED_CALL_REPORT")
            c["native_calls_reported" if native else "VM_cases_reported"]+=observed
        if not terminal:self.unknown=True
        self.record({"event":"RUNNER_RETURN","kind":active["kind"],"termination_confirmed":terminal,
          "reported_calls":observed,"unknown_work_not_assigned_zero":observed is None})
    def close(self):
        sys.setprofile(None)
        try:
            s=getattr(self,"service",None)
            if s is not None and not getattr(self,"service_closed",False):
                store=getattr(s,"store",None)
                budget=getattr(s,"_candidate_budget",None)
                try:
                    if budget is not None:budget.close()
                finally:
                    if store is not None:store.close()
                self.service_closed=True
        finally:
            j=getattr(self,"journal",None)
            if j is not None and not j.closed:j.flush();os.fsync(j.fileno());j.close()

class StrictRecordedClient:
    ALLOWED=frozenset(("hia_describe","hia_read","hia_artifact","hia_context","hia_candidate",
                       "hia_verify","hia_emit","hia_evaluate"))
    def __init__(self,b):self.b=b
    def result(self,tool,arguments):
        need(tool in self.ALLOWED,"NO_ADOPT_LEASE_OR_EXTRA_TOOL")
        self.b.due();args=json.loads(wire(arguments))
        self.b.record({"event":"TOOL_INTENT","tool":tool,"arguments":args})
        result=self.b.service.call(tool,args)
        self.b.record({"event":"TOOL_RETURN","tool":tool,"answer":result})
        need(type(result) is dict and result.get("status")=="completed","SDK_TOOL_REJECTED_"+tool)
        return result["result"]
