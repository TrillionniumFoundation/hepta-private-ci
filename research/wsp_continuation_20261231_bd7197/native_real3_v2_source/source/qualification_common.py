"""Fresh real-field guard qualification and original isolated parameter owner."""
from __future__ import annotations
import hashlib, importlib, json, os, platform, shutil, stat, sys, time
from pathlib import Path

TASKS = Path("/home/qian-qi/HeptaRuntimeTasks")
ROOT = TASKS / "wsp-original379-real3-owner-bd719729-v2"
COMPILER = TASKS / "wsp-pocket768-isolated-sdk-bd719729-v3/compiler_329f"
PYTHON = "/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
COMMIT = "329f2fa161091262ae6f24bff91256a66047e4f5"
OLD_CORE_SHA = "671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8"
AUTHOR_SHA = "c1b121bdc074b03185f15119ee0660d898270b068af72c22db950dc9280289c1"
GENERATION_ROOT = TASKS / "wsp-original379-fuel-bd719729-v1"
GENERATION_FREEZE = {"path":str(GENERATION_ROOT/"SOURCE_FREEZE.json"),"bytes":10849,
    "sha256":"464933ddea54a3b156aa9de7a1e8d36ab4bbfb47ac09e789d9501d3391fff77b"}
CASE_COUNT = 3
SOURCE_SCHEMA = "hepta.original379-real3.source-freeze.v1"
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
WRITE_IO={"create_attempts":0,"write_syscalls_returned":0,"bytes_written":0,
          "readback_bytes":0,"files_readback_fsynced":0,"scope":"explicit_task_outputs_not_SDK_internal_IO"}
def create(path, raw):
    p=canonical(path);need(type(raw) is bytes and len(raw)<=8*1024**2,"BOUNDED_OUTPUT_BYTES")
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    WRITE_IO["create_attempts"]+=1
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    try:
        original=os.fstat(fd);need(stat.S_ISREG(original.st_mode) and original.st_nlink==1,"NEW_REGULAR_SINGLE_LINK")
        offset=0
        while offset<len(raw):
            n=os.write(fd,raw[offset:offset+65536]);need(n>0,"OUTPUT_WRITE_PROGRESS")
            WRITE_IO["write_syscalls_returned"]+=1;WRITE_IO["bytes_written"]+=n;offset+=n
        os.fsync(fd);written=os.fstat(fd)
        need(written.st_nlink==1 and written.st_size==len(raw),"FULL_OUTPUT_WRITTEN")
    finally:os.close(fd)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        a=os.fstat(fd);need(regular_identity(a)==regular_identity(written) and a.st_nlink==1,"OUTPUT_READBACK_IDENTITY")
        offset=0
        while True:
            part=os.read(fd,65536)
            if not part:break
            need(part==raw[offset:offset+len(part)],"OUTPUT_EXACT_READBACK_BYTES")
            offset+=len(part);WRITE_IO["readback_bytes"]+=len(part)
        z=os.fstat(fd)
        need(offset==len(raw) and regular_identity(a)==regular_identity(z) and z.st_nlink==1,"FULL_OUTPUT_READBACK")
    finally:os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:os.fsync(fd)
    finally:os.close(fd)
    WRITE_IO["files_readback_fsynced"]+=1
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
        self.add_real_inputs()
        self.verify_all()

    def add_real_inputs(self):
        d=describe(ROOT/"INPUT_BINDINGS.json")
        need(d["path"] in self.frozen,"INPUT_BINDINGS_ALREADY_FROZEN")
        value=json.loads(self.bytes(d["path"]))
        required={
          "stage_a":(748086,"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e","ORIGINAL_STAGE_A.zip"),
          "DIRECT":(384,"94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf","DIRECT_FINAL.f32le"),
          "BP":(384,"45f7fc9d9c900193e0d15f38dfe9d84dba60e2c7e555ef10a804ffb55292fea6","BP_FINAL.f32le"),
          "SELECTED":(384,"7bf6f2e60462b968fec60f287e8fa0006353f5cf2fa8647264ea6d676afc588b","SELECTED_FINAL.f32le"),
          "parameter_archive":(13671012,"2599fd4a29c06d5a09c52ed0023f6f2f74a7f7407f2223e02c109971c6b1d67e","OWNER587_V3_COMPLETE_ORIGINALS.private.zip")}
        need(value.get("schema")=="hepta.original379-real3.input-bindings.v1" and
             value.get("scientific_execution_admitted") is False and
             type(value.get("files")) is dict and set(value["files"])==set(required),
             "EXACT_FIVE_ORIGINAL_PRIVATE_INPUTS")
        self.input_bindings=value["files"]
        for name,(size,digest,leaf) in required.items():
            item=self.input_bindings[name]
            need(type(item) is dict and set(item)=={"path","bytes","sha256"} and
                 item=={"path":str(ROOT/"private_inputs"/leaf),"bytes":size,"sha256":digest},
                 "FROZEN_REAL_INPUT_IDENTITY_"+name)
            self.add(item)
    def input_bytes(self,name):
        need(name in self.input_bindings and name!="parameter_archive",
             "ONLY_SMALL_REAL_INPUTS_RETAINED")
        return self.bytes(self.input_bindings[name]["path"])
    def add_generation(self, expected_sha):
        desc=describe(ROOT/"GENERATION_BINDING.json");desc["sha256"]=expected_sha
        need(desc["bytes"]<=131072,"SMALL_ROOT_GENERATION_BINDING")
        self.add(desc);binding=json.loads(self.bytes(desc["path"]))
        need(binding.get("schema")=="hepta.original379-real3.generation-binding.v1" and
             binding["qualification_source_freeze_sha256"]==self.source_freeze["sha256"] and
             binding["generation_source_freeze"]==GENERATION_FREEZE and
             binding["optimizer_sha256"]==AUTHOR_SHA and binding["original_core_sha256"]==OLD_CORE_SHA,
             "SEPARATE_QUALIFICATION_AND_GENERATION_BINDINGS")
        self.add(GENERATION_FREEZE)
        generation_freeze=json.loads(self.bytes(GENERATION_FREEZE["path"]))
        need(generation_freeze["schema"]=="hepta.original379.fuel-optimization-source-freeze.v1" and
             len(generation_freeze["files"])==43,"EXACT_43_OPTIMIZATION_SOURCE_MEMBERS")
        for row in generation_freeze["files"]:
            self.add({"path":str(GENERATION_ROOT/rel(row["path"])),"bytes":row["bytes"],"sha256":row["sha256"]})
        for key in ("core","generation_result","generation_external","derived_review","static_shape"):
            d=binding[key];need(type(d) is dict and set(d)=={"path","bytes","sha256"},"EXACT_GENERATED_DESCRIPTOR")
            self.add(d)
        core=binding["core"]
        need(core["path"]==str(GENERATION_ROOT/"generated_once/guard379.core.json") and
             core["bytes"]==585692 and
             core["sha256"]=="08b38cda3be5ed105db70e87a699a9030a3362ca0f29617d1a56cb711daadafe","NEW_ACTUAL_OPTIMIZED_CORE")
        need(binding["generation_result"]["path"]==str(GENERATION_ROOT/"generated_once/GENERATION_RESULT.json") and
             binding["static_shape"]["path"]==str(GENERATION_ROOT/"generated_once/STATIC_FUEL_SHAPE.json"),
             "EXACT_ONCE_GENERATION_PRODUCT_PATHS")
        result=json.loads(self.bytes(binding["generation_result"]["path"]))
        external=json.loads(self.bytes(binding["generation_external"]["path"]))
        review=json.loads(self.bytes(binding["derived_review"]["path"]))
        shape=json.loads(self.bytes(binding["static_shape"]["path"]))
        need(result.get("schema")=="hepta.original379.fuel-generation-result.v1" and
             result["status"]=="generated_once" and
             binding["generation_result"]["bytes"]==3692 and
             binding["generation_result"]["sha256"]=="e3802ac42da7e51e3b7dbe01116c5073447dcf76f0edc7af504c9aed4b2666aa" and
             binding["static_shape"]["bytes"]==14319 and
             binding["static_shape"]["sha256"]=="355fc1045904b883f6dacedf51fe45c7e607c5d88995b1f67451b236b1ac64b9" and
             result["transform_attempts"]==result["transform_entered"]==result["transform_completed"]==1 and
             result["shape_metadata_attempts"]==result["shape_metadata_completed"]==1 and
             result["original_author_calls"]==0 and result["source_postcheck"] is True and
             result["core"]==core and result["static_shape"]==binding["static_shape"] and
             result["source_freeze_sha256"]==GENERATION_FREEZE["sha256"] and
             result["optimizer_sha256"]==AUTHOR_SHA and result["old_core_sha256"]==OLD_CORE_SHA and
             result["SDK_calls"]==result["VM_calls"]==result["native_calls"]==0,
             "ACTUAL_GENERATION_RESULT_NOT_AUTHOR_REPLAY")
        need(external.get("schema")=="hepta.original379.fuel-generation-external.v1" and
             external["exit_code"]==0 and external["output_complete"] is True and
             external["durable"] is True and external["terminal_confirmed"] is True and
             external["generation_result_sha256"]==binding["generation_result"]["sha256"],
             "ROOT_BOUND_AUTHORITATIVE_GENERATION_EXIT")
        need(review.get("schema")=="hepta.original379.fuel-derived-core-review.v1" and
             review["review_pass"] is True and
             review["source_freeze_sha256"]==GENERATION_FREEZE["sha256"] and
             review["generated_core_sha256"]==core["sha256"] and review["generated_core_bytes"]==core["bytes"] and
             review["original_core_sha256"]==OLD_CORE_SHA and review["full_Core_read"] is True and
             review["original_17_objects_identical"] is True and review["exact_24_functions"] is True and
             review["Core_exports_absent"] is True and review["original21_cases_unchanged"] is True and
             review["static_shape_sha256"]==binding["static_shape"]["sha256"] and
             review["cap_composed_upper"]==8396239 and review["declared_upper"]==9250000 and
             review["official_fuel"]==10000000,"INDEPENDENT_ACTUAL_DERIVED_CORE_REVIEW")
        need(shape["structure_pass"] is True and shape["original_functions_unchanged"]==17 and
             shape["replaced_functions"]==3 and shape["added_functions"]==4 and
             shape["cap_composed_whole_entry_upper"]==8396239 and shape["source_bound_upper"]==9218350 and
             shape["declared_single_case_fuel_upper"]==9250000 and
             shape["official_single_case_fuel"]==10000000,"ACTUAL_MECHANICAL_COST_REPORT")
        program=json.loads(self.bytes(core["path"]))
        old=json.loads(self.bytes(ROOT/"upstream/original379.core.json"))
        replaced={"protected_row2432","parent_budget2432","guard379_field_u2432_v1"}
        added=("add3_bins2432","add5_bins2432","normalize_bins2432","prepare_coefficients379")
        names=tuple(fn["name"] for fn in old["functions"])+added
        need(len(old["functions"])==20 and program.get("schema")=="hepta.hia.program.v9" and
             program.get("module")=="protected_original379_u2432_fuel_v2" and "exports" not in program and
             tuple(fn["name"] for fn in program["functions"])==names,"EXACT_24_FUNCTION_STRUCTURE")
        unchanged=[left==right for left,right in zip(old["functions"],program["functions"][:20])
                   if left["name"] not in replaced]
        need(len(unchanged)==17 and all(unchanged),"ORIGINAL_SEVENTEEN_FUNCTION_OBJECTS")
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
        self.due();return create(self.out/rel(name),wire(value))
    def write_bytes(self,name,value):
        self.due();return create(self.out/rel(name),value)

class Boundary(Inputs):
    def __init__(self,config_path,config_sha,admission_path,admission_sha,deadline_ns):
        self.service=None;self.service_closed=False;self.journal=None;self.active_frames={}
        self.runner_custody=None
        self.parameter_service=None;self.parameter_service_closed=False;self.parameter_clone=None
        self.parameter_before=None;self.parameter_leases={};self.guard_lease=None
        self.guard_slot="original379-real3-bd719729-v2/private-guard"
        self.owners=[];self.owner_states=[];self.acquired=[];self.release_blocked=False
        self.lease_custody=None
        self.parameter_counts={"constructor_attempts":0,"constructor_completed":0}
        self.lease_counts={k:0 for k in ("acquire_attempts","acquire_completed",
                                      "release_attempts","release_completed")}
        self.adopt_counts={"attempts":0,"completed":0}
        self.access_audit={"unbound_task_refusals":0,"frozen_write_refusals":0,"absent_bytecode_probes":0}
        self.target_counts={k:0 for k in ("service_constructor_attempts","service_constructor_completed",
           "compile_entries","compile_returned_tuples","native_runner_entries","reference_runner_entries",
           "native_planned_cases_at_entry","VM_planned_cases_at_entry","native_calls_reported","VM_cases_reported",
           "native_runner_terminal_returns","reference_runner_terminal_returns")}
        self.unknown=False
        initial={"explicit_bound_read_bytes":0,"explicit_bound_reads_completed":0}
        cd=describe(config_path);cd["sha256"]=config_sha;c=json.loads(read_exact(cd,initial))
        ad=describe(admission_path);ad["sha256"]=admission_sha;a=json.loads(read_exact(ad,initial))
        need(c["schema"]=="hepta.original379-real3.run-config.v1" and c["source_root"]==str(ROOT)
             and c["run_root"]==str(ROOT)+".qualification_once" and c["phase"]=="qualification",
             "FIXED_NEW_CONFIG")
        need(a["schema"]=="hepta.original379-real3.root-admission.v1" and a["phase"]=="qualification" and
             a["scientific_execution_admitted"] is True and a["production_adoption_admitted"] is False and
             a["run_config_sha256"]==config_sha and a["source_freeze_sha256"]==c["source_freeze"]["sha256"]
             and a["actual_metadata_sha256"]==c["actual_metadata"]["sha256"] and
             a["actual_metadata_external_sha256"]==c["actual_metadata_external"]["sha256"],"ROOT_ADMISSION_BINDING")
        need(a["generation_binding_sha256"]==c["generation_binding"]["sha256"],"ROOT_GENERATION_BINDING")
        super().__init__(c["source_freeze"]["sha256"],deadline_ns,c["generation_binding"]["sha256"])
        need(c["generation_binding"]==self.generation_binding,"CONFIG_GENERATION_DESCRIPTOR")
        self.counts["explicit_bound_read_bytes"]+=initial["explicit_bound_read_bytes"]
        self.counts["explicit_bound_reads_completed"]+=initial["explicit_bound_reads_completed"]
        self.config=c;self.config_descriptor=cd;self.admission_descriptor=ad;self.admission=a
        for d in (cd,ad,c["actual_metadata"],c["actual_metadata_external"],c["source_review"]):self.add(d)
        meta=json.loads(self.bytes(c["actual_metadata"]["path"]))
        external_meta=json.loads(self.bytes(c["actual_metadata_external"]["path"]))
        need(external_meta.get("schema")=="hepta.original379-real3.metadata-external.v1" and
             external_meta["exit_code"]==0 and external_meta["output_complete"] is True and
             external_meta["durable"] is True and external_meta["terminal_confirmed"] is True and
             external_meta["metadata_result_sha256"]==c["actual_metadata"]["sha256"],
             "ACTUAL_METADATA_EXTERNAL_TERMINAL_BINDING")
        review=json.loads(self.bytes(c["source_review"]["path"]))
        need(review.get("schema")=="hepta.original379-real3.independent-source-review.v1" and
             review.get("review_pass") is True and review.get("source_freeze_sha256")==c["source_freeze"]["sha256"],
             "INDEPENDENT_SOURCE_REVIEW")
        need(meta.get("schema")=="hepta.original379-real3.actual-metadata.v1" and meta["metadata_pass"] is True and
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
        need(name in ("GUARD379.core.json","GUARD379.WORKLOAD.json"),"TWO_EXACT_PATH_ARTIFACTS")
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
        from hepta.hia_agent_service import HIAAgentService, _value_observation
        need(self.runner_custody is not None,"RUNNER_CUSTODY_READY_BEFORE_SERVICE")
        self.runner_custody.bind_official_projection(_value_observation)
        from hepta.hia_agent_runner import run_native_batch
        from hepta.hia_agent_store import stable_read
        self.runner_custody.bind_original_functions(run_native_batch,stable_read)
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
             bodies["backend"]["shared_linker"]=="GNU ld only" and
             bodies["artifact"]["max_path_bytes"]==8*1024**2 and
             bodies["backend"]["borrowed_byte_snapshots"]["max_buffer_bytes"]==1048576 and
             bodies["backend"]["borrowed_byte_snapshots"]["max_workload_buffer_bytes"]==33554432 and
             bodies["backend"]["borrowed_byte_snapshots"]["reference_limits"]["max_steps"]==10000000,
             "ACTUAL_UNCHANGED_DIRECT_PROFILE_AND_LIMITS")
        self.installation={"identities":s.identities,"profiles":s.profiles,"profile_artifacts":s.profile_artifacts,
                           "profile_bodies":bodies,"selectors_none":selected}
        self.write_json("INSTALLATION.private.json",self.installation)
        sys.setprofile(self.profile)
        return s
    def profile(self,frame,event,arg):
        if event not in ("call","return"):return
        fn=frame.f_code.co_name
        if fn not in ("_compile","run_native_batch","stable_read"):return
        if fn=="stable_read":
            if self.runner_custody is not None:self.runner_custody.observe_read(frame,event,arg)
            return
        file=frame.f_code.co_filename
        compile_call=file==str(COMPILER/"hepta/hia_agent_service.py") and fn=="_compile"
        runner_call=file==str(COMPILER/"hepta/hia_agent_runner.py") and fn=="run_native_batch"
        if not compile_call and not runner_call:return
        key=id(frame);c=self.target_counts
        if event=="call":
            if compile_call:
                c["compile_entries"]+=1;need(c["compile_entries"]<=2,"TWO_TARGET_COMPILES_ONLY")
                self.active_frames[key]={"kind":"compile"};self.record({"event":"COMPILE_ENTRY","ordinal":c["compile_entries"]});return
            need(self.runner_custody is not None,"FIXED_RUNNER_CUSTODY_BOUND")
            self.runner_custody.enter(frame);return
        active=self.active_frames.get(key)
        if active is None:return
        if active["kind"]=="compile":
            self.active_frames.pop(key)
            if type(arg) is tuple and len(arg)==2:c["compile_returned_tuples"]+=1
            self.record({"event":"COMPILE_RETURN","tuple_returned":type(arg) is tuple});return
        self.runner_custody.returned(frame,arg)
    def close(self):
        sys.setprofile(None)
        errors=[]
        # Close handles only. Release requires explicit quiescent/native-owner
        # proof in the controller; close never fabricates that proof.
        for owner in reversed(getattr(self,"owners",[])):
            try:
                db=getattr(owner,"db",None)
                if db is not None:db.close()
            except BaseException as exc:errors.append(("owner",type(exc).__name__,str(exc)))
        for key,closed_key in (("parameter_service","parameter_service_closed"),
                               ("service","service_closed")):
            s=getattr(self,key,None)
            if s is None or getattr(self,closed_key,False):continue
            store_obj=getattr(s,"store",None);budget=getattr(s,"_candidate_budget",None)
            try:
                try:
                    if budget is not None:budget.close()
                finally:
                    if store_obj is not None:store_obj.close()
                setattr(self,closed_key,True)
            except BaseException as exc:errors.append((key,type(exc).__name__,str(exc)))
        j=getattr(self,"journal",None)
        if j is not None and not j.closed:
            try:
                j.flush();os.fsync(j.fileno())
            except BaseException as exc:errors.append(("journal",type(exc).__name__,str(exc)))
            finally:j.close()
        if errors:raise RuntimeError("PARTIAL_CLOSE_FAILURE "+json.dumps(errors))


class StrictRecordedClient:
    ALLOWED=frozenset(("hia_describe","hia_read","hia_artifact","hia_context","hia_candidate",
                       "hia_verify","hia_emit","hia_evaluate","hia_adopt"))
    def __init__(self,b):self.b=b
    def result(self,tool,arguments):
        need(tool in self.ALLOWED,"ONLY_DECLARED_NORMAL_SDK_TOOLS")
        self.b.due();args=json.loads(wire(arguments))
        if tool=="hia_adopt":
            need(self.b.adopt_counts["attempts"]==0 and
                 args.get("target_slot")==self.b.guard_slot and
                 args.get("expected_current")=={"generation":"0","epoch":"0"},
                 "ONE_NEW_ISOLATED_GUARD_SLOT_ONLY")
            self.b.adopt_counts["attempts"]+=1
        self.b.record({"event":"TOOL_INTENT","tool":tool,"arguments":args})
        result=self.b.service.call(tool,args)
        self.b.record({"event":"TOOL_RETURN","tool":tool,"answer":result})
        need(type(result) is dict and result.get("status")=="completed","SDK_TOOL_REJECTED_"+tool)
        if tool=="hia_adopt":self.b.adopt_counts["completed"]+=1
        return result["result"]
