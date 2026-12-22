"""ROOT-owned finite terminal-gradient common-theta family and cold verifier."""
import argparse
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import subprocess
import sys
import time
import traceback
import types
START = time.monotonic()
SCHEMA = "terminal-common-theta-three-arm-execution.v1"
ARMS = ("mean","ndu","resource")
SEED = "e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
BUDGETS = {
    "warm": dict(work_cpu=900,work_wall=1200,publish_cpu=930,publish_wall=1260,
                 memory_bytes=2147483648,swap_bytes=0,cpu_quota_percent=100,
                 total_output_bytes=1073741824,single_file_bytes=8388608,
                 total_input_bytes=12884901888,service_seconds=1270),
    "cold": dict(work_cpu=300,work_wall=420,publish_cpu=320,publish_wall=460,
                 memory_bytes=2147483648,swap_bytes=0,cpu_quota_percent=100,
                 total_output_bytes=268435456,single_file_bytes=8388608,
                 total_input_bytes=2147483648,service_seconds=470)}
MENU = {
    "warm": dict(train_contexts=8,heldout_contexts=0,new_native_VJP=0,new_gradient_forward_graphs=0,
                 inherited_terminal_VJP=72,consumed_terminal_vectors=51,new_quality_contractions=2304,
                 new_objective_contractions=144,LP_calls=2,analytic_resource_zero_controls=1,
                 fixed_endpoint_roles=9,actual_trees=72,actual_heads=5472,actual_quality_positions=864,
                 original_protected_words=291920,policy_frozen_words=115,update_free_words=535088,
                 bank_decode_calls=64,total_codec_decode_calls=5536,
                 original_theta0_radius=["1","8"],heldout_or_adoption=False),
    "cold": dict(train_contexts=8,heldout_contexts=0,new_native_VJP=0,new_gradient_forward_graphs=0,
                 inherited_terminal_VJP=72,consumed_terminal_vectors=0,new_quality_contractions=0,
                 new_objective_contractions=0,LP_calls=0,analytic_resource_zero_controls=1,
                 fixed_endpoint_roles=9,actual_trees=72,actual_heads=5472,actual_quality_positions=864,
                 original_protected_words=291920,policy_frozen_words=115,update_free_words=535088,
                 bank_decode_calls=64,total_codec_decode_calls=5536,
                 original_theta0_radius=["1","8"],heldout_or_adoption=False),
}
LOAD_ORDER = (
    "neural_media_codecs","neural_media_model","neural_media_tree",
    "recursive_ndu_adjoint","neural_ndu_bridge","shared_ndu_step","worker_helpers",
    "actual_ndu_assessment","empirical_entropic_interval","primal32_adjoint64",
    "joint_ndu_bundle","anchored_norm_matrix","collect_common_objectives",
    "contract_common_objectives","certify_target_objectives","common_seed_admission",
    "terminal_gradient_admission","common_actual_family","common_selection")

def need(ok,reason):
    if not ok:
        raise ValueError(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def parse(raw):
    def unique(pairs):
        result = {}
        for key,value in pairs:
            need(key not in result,"duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw,object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def regular(path,cap):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts and path.resolve()==path,
         "canonical complete regular file")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
             and 0<=before.st_size<=cap,"bounded ordinary file")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(stamp(before)==stamp(after) and len(raw)==before.st_size,"stable complete file bytes")
    return raw

class Runtime:
    parse = staticmethod(parse)
    canonical = staticmethod(canonical)

    def __init__(self,spec,input_raw):
        self.spec,self.budget = spec,BUDGETS[spec["phase"]]
        self.root = Path(spec["task_root"])
        self.output = self.root/"actual_one"
        self.input_records,self.files,self.progress,self.phases = {},[],{},[]
        self.input_bytes,self.read_calls,self.output_bytes = 0,0,0
        self.publishing=False
        need(self.root.is_absolute() and self.root.resolve()==self.root
             and spec["output_root"]==str(self.output)
             and spec["budget"]==self.budget,"fixed task and finite envelope")
        rows = Path("/proc/self/cgroup").read_text("ascii").splitlines()
        entries = [row[3:] for row in rows if row.startswith("0::")]
        need(len(entries)==1 and ".." not in Path(entries[0]).parts,"one cgroup v2")
        self.cgroup = Path("/sys/fs/cgroup")/entries[0].lstrip("/")
        observed = {name:(self.cgroup/name).read_text("ascii").strip()
                    for name in ("cpu.max","memory.max","memory.swap.max")}
        need(observed=={"cpu.max":"100000 100000","memory.max":"2147483648","memory.swap.max":"0"},
             "existing single-CPU,2GiB,swap0 envelope")
        need(sorted(os.sched_getaffinity(0))==spec["cpu_affinity"]
             and len(spec["cpu_affinity"])==1 and os.getpriority(os.PRIO_PROCESS,0)==15,
             "fixed actual CPU placement")
        self.output.mkdir(exist_ok=False)
        self.progress["cgroup_admission"]=dict(directory=str(self.cgroup),values=observed,
                                               cpu_affinity=sorted(os.sched_getaffinity(0)))
        self.remember(self.root/"INPUT.json",input_raw)
        self.write("INPUT.original.json",input_raw)

    def cpu(self):
        words = dict(line.split() for line in (self.cgroup/"cpu.stat").read_text("ascii").splitlines())
        return int(words["usage_usec"])/1000000

    def check(self):
        phase = "publish" if self.publishing else "work"
        need(self.cpu()<=self.budget[phase+"_cpu"]
             and time.monotonic()-START<=self.budget[phase+"_wall"],"whole parent-child CPU/wall cap")
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<=self.budget["memory_bytes"],
             "finite peak RSS envelope")

    def remember(self,path,raw):
        record = dict(path=str(path),bytes=len(raw),sha256=sha(raw))
        need(self.input_records.setdefault(str(path),record)==record,"unchanged whole input")
        self.input_bytes+=len(raw)
        self.read_calls+=1
        need(self.input_bytes<=self.budget["total_input_bytes"],"finite complete-read work cap")

    def charge_stream_bytes(self,amount):
        need(type(amount) is int and 0<=amount<=32768,"bounded actual stream chunk")
        self.input_bytes+=amount
        self.progress["stream_bytes_read"]=self.progress.get("stream_bytes_read",0)+amount
        self.progress["stream_read_calls"]=self.progress.get("stream_read_calls",0)+1
        need(self.input_bytes<=self.budget["total_input_bytes"],"all streamed input bytes charged")

    def read_pin(self,record):
        self.check()
        need(type(record["bytes"]) is int and 0<=record["bytes"]<=self.budget["single_file_bytes"],
             "fixed whole file cap")
        raw=regular(record["path"],self.budget["single_file_bytes"])
        need(len(raw)==record["bytes"] and sha(raw)==record["sha256"],"complete external pin")
        self.remember(record["path"],raw)
        return raw

    def read_created(self,record):
        need(type(record["name"]) is str and not record["name"].startswith("/")
             and all(p not in ("",".","..") for p in record["name"].split("/")),
             "safe created relative path")
        return self.read_pin(dict(record,path=str(self.output/record["name"])))

    def write(self,name,raw,reserve=False):
        self.check()
        need(type(name) is str and name and not name.startswith("/")
             and all(p not in ("",".","..") for p in name.split("/")),"private artifact name")
        need(type(raw) is bytes and len(raw)<=self.budget["single_file_bytes"],"whole artifact cap")
        ceiling=self.budget["total_output_bytes"]-(0 if self.publishing or reserve else 8 << 20)
        need(self.output_bytes+len(raw)<=ceiling,"aggregate original output cap")
        path=self.output/name
        path.parent.mkdir(parents=True,exist_ok=True)
        need(path.parent.resolve()==path.parent,"private artifact parent")
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        need(regular(path,len(raw))==raw,"complete artifact readback")
        record=dict(name=name,bytes=len(raw),sha256=sha(raw))
        self.files.append(record)
        self.output_bytes+=len(raw)
        return record

    def json(self,name,value):
        return self.write(name,canonical(value))

    def postimages(self):
        for row in tuple(self.input_records.values()):
            self.read_pin(row)

    @contextmanager
    def phase(self,name,label):
        self.check()
        need(len(self.phases)<256,"bounded actual phase observations")
        before=dict(cpu=self.cpu(),wall=time.monotonic()-START,process_cpu=time.process_time())
        status="exception"
        try:
            yield
            status="normal"
        finally:
            after=dict(cpu=self.cpu(),wall=time.monotonic()-START,process_cpu=time.process_time())
            self.phases.append(dict(phase=name,label=label,before=before,after=after,status=status))

def admit_private_tmp(runtime):
    """Verify bootstrap-created private scratch before Torch or SciPy import."""
    path=runtime.root/"tmp"
    need(os.environ.get("TMPDIR")==str(path), "bootstrap selected current task TMPDIR")
    info=path.lstat()
    need(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode)==0o700
         and info.st_uid==os.geteuid() and path.resolve()==path,
         "private current-task TMPDIR owner and mode")
    os.environ["TMPDIR"]=str(path)
    import tempfile
    tempfile.tempdir=None
    need(Path(tempfile.gettempdir())==path, "temporary library resolves to task-private directory")
    runtime.progress["private_tmp"]=dict(path=str(path),uid=info.st_uid,
        mode="0700",created_by_bootstrap=True,verified_before_torch_import=True,
        inherited_by_solver_child=True,global_tmp_modified=False)


def admit_with_decode_cost(spec,runtime,modules):
    """Count actual bank decodes once; preserve the original function and values."""
    codec=modules["neural_media_codecs"]
    original=codec.decode
    counts=dict(entered=0,returned=0,by_modality_entered=[0]*4,
                by_modality_returned=[0]*4,raw_bytes_forwarded=0,calls=[])
    def counted_decode(mode,raw):
        index=counts["entered"]
        need(type(mode) is int and 0<=mode<4 and mode==index%4 and index<64
             and type(raw) is bytes,"original8context target4/input4 decode schedule")
        counts["entered"]+=1
        counts["by_modality_entered"][mode]+=1
        counts["raw_bytes_forwarded"]+=len(raw)
        row=dict(ordinal=index,context=index//8,role="target" if index%8<4 else "input",
                 mode=mode,bytes=len(raw),returned=False)
        counts["calls"].append(row)
        result=original(mode,raw)
        counts["returned"]+=1
        counts["by_modality_returned"][mode]+=1
        row["returned"]=True
        return result
    codec.decode=counted_decode
    try:
        with runtime.phase("seed_admission","complete_originals_thetaF_and64_bank_decodes"):
            seed=modules["common_seed_admission"].admit(spec,runtime,modules)
    finally:
        codec.decode=original
        runtime.progress["bank_admission_decode_counts"]=counts
        runtime.progress["original_decode_function_restored"]=True
    need(counts["entered"]==counts["returned"]==64
         and counts["by_modality_entered"]==counts["by_modality_returned"]==[16]*4
         and codec.decode is original,"all64real bank decodes and exact function restoration")
    pin=runtime.json("BANK_ADMISSION_CODEC_COUNTS.json",dict(
        schema="terminal-bank-admission-codec-counts.v1",counts=counts,
        original_decode_function_restored=True,raw_encoder_forwards=0,
        additional_decode_replays=0,original_decode_inputs_and_results_unchanged=True))
    return seed,pin

def load_modules(spec,runtime):
    need(sys.version_info[:3]==(3,12,3) and sys.byteorder=="little"
         and sys.implementation.name=="cpython","fixed CPU Python")
    interpreter=Path(spec["python"]["path"]).resolve(strict=True)
    need(Path(sys.executable).resolve(strict=True)==interpreter,"actual interpreter")
    runtime.read_pin(dict(spec["python"],path=str(interpreter)))
    bodies={}
    expected=set(name+".py" for name in LOAD_ORDER)|{"run_common_theta.py","solve_common_targets.py"}
    need(set(spec["sources"])==expected,"closed complete source module list")
    for name,pin in spec["sources"].items():
        need(Path(pin["path"])==runtime.root/"source"/name,"all source paths in this task")
        bodies[name]=runtime.read_pin(pin)
    need(Path(__file__).absolute()==runtime.root/"source"/"run_common_theta.py","actual entrypoint")
    import torch
    need(torch.__version__=="2.14.1+cpu","fixed Torch build")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    modules={"torch":torch}
    for name in LOAD_ORDER:
        need(name not in sys.modules,"no preimported numerical helper")
        module=types.ModuleType(name)
        module.__file__=str(runtime.root/"source"/(name+".py"))
        sys.modules[name]=module
        exec(compile(bodies[name+".py"],module.__file__,"exec"),module.__dict__)
        modules[name]=module
    return modules,bodies

def build_target_model(seed,unique,objectives,provenance,modules):
    norm=modules["anchored_norm_matrix"]
    rows,matrix=[],[]
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        for context in range(8):
            for mode in range(4):
                item=seed["assessment"]["laws"][law]["quality"][4*context+mode]
                q=F(int(item["expected"][0]),int(item["expected"][1]))
                token=seed["floors"][context][mode]
                k=F(int(token[0]),int(token[1]))
                deficit=k-q
                need(-1<=deficit<=0,"feasible common signed RHS")
                index=None if mode==0 else 6*context+2*(mode-1)+int(law=="legacy_hamilton16")
                values=[0.0]*48 if index is None else unique[index].tolist()
                matrix.append([float(x).hex() for x in values])
                rows.append(dict(law=law,context=context,mode=mode,quality=item["expected"],kappa=token,
                                 signed_deficit=[str(deficit.numerator),str(deficit.denominator)],
                                 upper_deficit_f64=norm.upper_float(deficit).hex()))
    need(len(rows)==96 and tuple(objectives.shape)==(3,48),"whole common target model")
    return dict(schema="terminal-common-theta-target-linear-system.v1",seed_checkpoint_sha256=SEED,
                terminal_collection_sha256=modules["terminal_gradient_admission"].COLLECTION_SHA256,
                policy_frozen_to_thetaF=True,update_free_words=535088,
                legacy_quality_family="legacy_fixed_mass_terminal",
                fine64_rows_are_continuous_proposals_only=True,
                actual_96_counts_membership_gates_required=True,
                original_theta0_sha256=ORIGIN,elastic_variable_present=False,
                global_objective_average_divisor=8,quality_rows_averaged=False,
                quality_rows=rows,matrix_f64=matrix,provenance=provenance,
                arms=[dict(arm=arm,objective_f64=[float(x).hex() for x in objectives[i].tolist()])
                      for i,arm in enumerate(ARMS)])

def isolated_targets(spec,model_pin,runtime,modules):
    request=dict(schema="terminal-common-theta-target-child-input.v1",task_root=str(runtime.root),
                 private_tmp=str(runtime.root/"tmp"),
                 source=spec["sources"]["solve_common_targets.py"],
                 model=dict(model_pin,path=str(runtime.output/model_pin["name"])),
                 parent_cgroup_directory=str(runtime.cgroup),cpu_affinity=spec["cpu_affinity"])
    request_pin=runtime.json("target_lp_request/INPUT.json",request)
    source=runtime.root/"source"/"solve_common_targets.py"
    interpreter=Path(spec["lp_python"]["path"]).resolve(strict=True)
    runtime.read_pin(dict(spec["lp_python"],path=str(interpreter)))
    command=[spec["lp_python"]["path"],"-I","-B",str(source),"--input",
             str(runtime.output/request_pin["name"]),"--input-sha256",request_pin["sha256"]]
    env=dict(os.environ)
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        env[name]="1"
    stdout_path,stderr_path=runtime.output/"target_lp.stdout.log",runtime.output/"target_lp.stderr.log"
    started=time.monotonic()
    with stdout_path.open("xb") as out,stderr_path.open("xb") as err:
        child=subprocess.Popen(command,cwd=runtime.root/"source",env=env,stdin=subprocess.DEVNULL,
                               stdout=out,stderr=err,close_fds=True)
        try:
            child.wait(timeout=65)
        except BaseException:
            child.kill()
            child.wait(timeout=5)
            raise
    logs=[]
    for path in (stdout_path,stderr_path):
        raw=regular(path,1 << 20)
        row=dict(name=path.name,bytes=len(raw),sha256=sha(raw))
        runtime.files.append(row)
        runtime.output_bytes+=len(raw)
        logs.append(row)
    exit_pin=runtime.json("target_lp_EXIT.json",dict(returncode=child.returncode,
        wall_seconds=time.monotonic()-started,command=command,logs=logs,request=request_pin,
        child_cgroup_same_as_parent=True,maximum_child_processes=1))
    need(child.returncode==0,"retain child original failure; do not restart target LPs")
    root=runtime.output/"target_lp_child"
    manifest_raw=regular(root/"MANIFEST.json",2 << 20)
    manifest=parse(manifest_raw)
    need(manifest["exit_code"]==0 and manifest["progress"]["solver_calls"]==2
         and manifest["progress"]["completed_arm_records"]==3,
         "two original LP calls and analytic resource record complete")
    child_files={}
    for item in manifest["files"]:
        need("/" not in item["name"] and item["bytes"]<=2 << 20,"closed child filename")
        full=dict(item,path=str(root/item["name"]))
        body=runtime.read_pin(full)
        child_files[item["name"]]=parse(body)
        record=dict(item,name="target_lp_child/"+item["name"])
        runtime.files.append(record)
        runtime.output_bytes+=item["bytes"]
    manifest_pin=dict(name="target_lp_child/MANIFEST.json",bytes=len(manifest_raw),sha256=sha(manifest_raw))
    runtime.files.append(manifest_pin)
    runtime.output_bytes+=len(manifest_raw)
    need(runtime.output_bytes<=runtime.budget["total_output_bytes"]-(8 << 20),
         "all child artifacts included in parent aggregate cap")
    result=child_files["RESULT.json"]
    final=child_files["FINAL_LINEAR_SYSTEM.json"]
    need(result["status"]=="complete" and result["seed_checkpoint_sha256"]==SEED,
         "complete current child result")
    original=parse(runtime.read_created(model_pin))
    for key in ("schema","seed_checkpoint_sha256","original_theta0_sha256","elastic_variable_present",
                "global_objective_average_divisor","quality_rows_averaged","quality_rows","matrix_f64","provenance",
                "terminal_collection_sha256","policy_frozen_to_thetaF","update_free_words",
                "legacy_quality_family","fine64_rows_are_continuous_proposals_only",
                "actual_96_counts_membership_gates_required"):
        need(final[key]==original[key],"same original model field returned from child: "+key)
    need([c["objective_f64"] for c in final["arms"]]==[c["objective_f64"] for c in original["arms"]],
         "all three same original objective contractions")
    independent=modules["certify_target_objectives"].certify_three(final,runtime.check)
    need(independent==child_files["PRIMAL_DUAL.json"],"parent exact primal/dual recomputation")
    runtime.json("PARENT_TARGET_EXACT_CHECK.json",independent)
    return final,dict(result=result,manifest=manifest_pin,native_process_exit=exit_pin)

def warm(spec,runtime,modules,bodies,seed,bank_codec_pin):
    family=modules["common_actual_family"]
    family.configure(runtime)
    with runtime.phase("terminal_gradient_admission","complete_original51_vectors_no_new_VJP"):
        collection,read_gradient,gradient_root,admission_pin=modules["terminal_gradient_admission"].admit(
            spec,runtime,seed)
        collection_pin=spec["terminal_evidence"]["files"]["collection"]
    norm=modules["anchored_norm_matrix"]
    with runtime.phase("shared_norm_fixtures","8_fixed_cases"):
        fixtures=norm.fixed_norm_functional_contract(runtime.check,runtime)
        runtime.json("NORM_FUNCTIONAL_CASES.json",fixtures)
        projection=norm.fixed_projection_contract(seed["layout"],runtime.check)
        runtime.json("PROJECTION_FUNCTIONAL_CASES.json",projection)
    unique,scales,basis=norm.build_coefficients(
        seed["seed_raw"],collection["native_quality"],read_gradient,str(gradient_root),
        runtime.check,runtime.progress,runtime,seed["rho_numerator"])
    basis_pin=runtime.json("COMMON_BASIS_AND_MATRIX.json",dict(report=basis,scales=scales))
    with runtime.phase("shared_objective_contraction","144_fresh_entries"):
        objectives,contraction=modules["contract_common_objectives"].contract_objectives(
            seed["seed_raw"],collection,basis,scales,str(gradient_root),runtime.check,
            bodies["anchored_norm_matrix.py"],runtime.charge_stream_bytes)
        objective_pin=runtime.json("COMMON_OBJECTIVE_CONTRACTIONS.json",contraction)
    provenance=dict(qualified_seed=spec["qualified_seed"],collection=collection_pin,
                    terminal_gradient_admission=admission_pin,
                    basis=basis_pin,objectives=objective_pin,original_theta0=spec["original_theta0"],
                    common_original_radius_squared=["1","64"],nominal_rho=[str(seed["rho_numerator"]),"1024"])
    target=build_target_model(seed,unique,objectives,provenance,modules)
    target_pin=runtime.json("TARGET_LINEAR_SYSTEM.json",target)
    with runtime.phase("two_target_LPs","one_child_two_calls_and_analytic_resource_zero"):
        final,child=isolated_targets(spec,target_pin,runtime,modules)
    directions,direction_records={},[]
    for case in final["arms"]:
        arm=case["arm"]
        with runtime.phase("direction_composition",arm):
            if case["analytic_zero_reference"]:
                need(arm=="resource" and not case["candidate_available"], "only resource is analytic zero")
                direction=modules["torch"].zeros(827123,dtype=modules["torch"].float64)
                receipt=dict(schema="terminal-analytic-resource-direction.v1",arm=arm,
                             parameter_words=827123,numerical_nonzero_words=0,
                             gradient_composition_calls=0,actual_LP_calls=0,
                             fixed_at_thetaF=True,structural_zero_not_solver_fallback=True)
            else:
                coefficients=(list(struct.unpack("<48d",bytes.fromhex(case["coefficient_f64le_hex"])))
                              if case["candidate_available"] else [0.0]*48)
                direction,receipt=norm.compose_direction(
                    seed["seed_raw"],collection["native_quality"],scales,coefficients,
                    read_gradient,runtime.check,runtime.progress,seed["rho_numerator"])
            pin=runtime.write("directions/"+arm+".f64le",direction.numpy().tobytes())
            proof=runtime.json("directions/"+arm+".json",receipt)
            directions[arm]=direction
            direction_records.append(dict(arm=arm,vector=pin,composition=proof,
                                          zero_reference=not case["candidate_available"],
                                           analytic_zero_reference=case["analytic_zero_reference"]))
    with runtime.phase("nine_endpoint_freeze","same_seed_all_arms"):
        frozen=family.freeze(seed,directions,modules)
    freeze_pin=runtime.json("FROZEN_CANDIDATES.json",dict(
        schema="terminal-common-theta-nine-frozen-candidates.v1",seed_sha256=SEED,
        directions=direction_records,candidates=frozen,child=child,
        same_source_collection=collection_pin,all_candidates_frozen_before_hard_scores=True))
    results=[]
    for row in frozen:
        with runtime.phase("actual_candidate",row["label"]):
            results.append(family.evaluate_candidate(row,seed,modules))
    count=family.complete_family()
    return dict(schema="terminal-common-theta-warm-result.v1",status="complete",
                seed_sha256=SEED,frozen=freeze_pin,directions=direction_records,candidates=results,
                terminal_gradient_admission=admission_pin,bank_admission_codec_receipt=bank_codec_pin,
                 exact_work=dict(native_VJP=0,native_F64_bytes=0,forward_graphs=0,
                                 inherited_terminal_VJP=72,consumed_terminal_vectors=51,
                                quality_contractions=2304,objective_contractions=144,
                                LP_calls=2,analytic_resource_zero_controls=1,checkpoints=9,warm_trees=72,
                                 bank_admission_decode_calls=64,generated_codec_decode_calls=5472,
                                 total_codec_decode_calls=5536,total_codec_routine_calls=21952),
                actual_family=count,selection=None,complete_cold_required_before_selection=True,
                shared_common_cost_accounted_once=True,heldout_contexts=0,
                foundation_encoder_forwards=0,automatic_adoption=False)

def cold(spec,runtime,modules,seed,bank_codec_pin):
    external=spec["warm_run"]
    terminal=parse(runtime.read_pin(external["native_terminal"]))
    need(terminal["job_id"]==external["native_job_id"]
         and terminal["launch_nonce"]==external["native_launch_nonce"]
         and terminal["exit_code"]==0 and not terminal["timed_out"] and not terminal["cancelled"]
         and terminal["output_complete"] and terminal["output_durable"]
         and not any(terminal["log_truncated"].values()),"complete original warm native terminal")
    manifest=parse(runtime.read_pin(external["manifest"]))
    outcome=parse(runtime.read_pin(external["result"]))
    warm_input_raw=runtime.read_pin(external["input"])
    warm_input=parse(warm_input_raw)
    need(outcome["status"]=="complete" and outcome["input_sha256"]==sha(warm_input_raw)
         and warm_input["phase"]=="warm" and manifest["functional_complete"] is True,
         "same complete originally dispatched warm task")
    need(set(warm_input["sources"])==set(spec["sources"])
         and all((pin["bytes"],pin["sha256"])==
                 (spec["sources"][name]["bytes"],spec["sources"][name]["sha256"])
                 for name,pin in warm_input["sources"].items()),"same numerical source closure")
    root=Path(external["output_root"])
    need(root==Path(warm_input["output_root"]) and root.is_absolute() and root.resolve()==root,
         "canonical producer root")
    indexed={row["name"]:row for row in manifest["files"]}
    need(len(indexed)==len(manifest["files"]),"unique complete producer artifact names")
    def take(record):
        need(type(record["name"]) is str and record["name"] in indexed
             and record==indexed[record["name"]]
             and all(p not in ("",".","..") for p in record["name"].split("/")),
             "whole original artifact membership")
        return runtime.read_pin(dict(record,path=str(root/record["name"])))
    warm=outcome["result"]
    need(warm["status"]=="complete" and warm["seed_sha256"]==SEED
         and warm["exact_work"]["LP_calls"]==2
         and warm["exact_work"]["native_VJP"]==0
         and warm["exact_work"]["analytic_resource_zero_controls"]==1 and len(warm["candidates"])==9,
         "whole fixed warm family")
    frozen=parse(take(warm["frozen"]))
    need(frozen["seed_sha256"]==SEED and len(frozen["directions"])==3
         and len(frozen["candidates"])==9,"same complete original frozen menu")
    directions={}
    for record,arm in zip(frozen["directions"],ARMS):
        need(record["arm"]==arm,"fixed original direction order")
        directions[arm]=modules["anchored_norm_matrix"].f64_vector(take(record["vector"]))
    family=modules["common_actual_family"]
    family.configure(runtime)
    regenerated=family.freeze(seed,directions,modules)
    need(regenerated==frozen["candidates"],"all nine writebacks including full norm records")
    comparisons,results=[],[]
    for new,warm_row in zip(regenerated,warm["candidates"]):
        label=new["label"]
        need(label==warm_row["summary"]["label"],"same original candidate order")
        comparison=dict(label=label,archives=[])
        for key,flag in (("checkpoint","whole_checkpoint_equal"),
                         ("layout","whole_layout_equal"),("edit_file","whole_edit_equal")):
            expected=warm_row["summary"]["candidate"][key]
            need(runtime.read_created(new[key])==take(expected),"whole original "+key)
            comparison[flag]=True
        with runtime.phase("cold_actual_candidate",label):
            current=family.evaluate_candidate(new,seed,modules)
        for new_record,old_record,flag in (
            (current["endpoint"],warm_row["endpoint"],"whole_endpoint_equal"),
            (current["summary"]["assessment"],warm_row["summary"]["assessment"],"whole_assessment_equal"),
            (current["summary"]["structure"],warm_row["summary"]["structure"],"whole_structure_equal")):
            need(runtime.read_created(new_record)==take(old_record),"whole original "+flag)
            comparison[flag]=True
        for context,(new_record,old_record) in enumerate(zip(
                current["summary"]["archives"],warm_row["summary"]["archives"])):
            need(runtime.read_created(new_record)==take(old_record),"whole actual cold archive")
            comparison["archives"].append(dict(context=context,archive=old_record,whole_bytes_equal=True))
        results.append(current)
        comparisons.append(comparison)
    counts=family.complete_family()
    receipt=dict(schema="terminal-common-theta-complete-cold-family.v1",status="complete",
                 seed_sha256=SEED,all_nine_byte_equal=True,comparisons=comparisons,
                 whole_warm_native_terminal=external["native_terminal"],warm_result=external["result"],
                 physical_counts=counts,new_native_VJP=0,new_LP_calls=0,
                 same_numerical_algorithms_clean_process=True,
                 independent_derivative_Gram_or_global_optimum_proof=False)
    cold_pin=runtime.json("COMPLETE_COLD_RECEIPT.json",receipt)
    selected=modules["common_selection"].select(seed,results,receipt)
    selection_pin=runtime.json("TRAIN_SELECTION_FROZEN.json",selected)
    return dict(schema="terminal-common-theta-cold-result.v1",status="complete",seed_sha256=SEED,
                cold_receipt=cold_pin,selection=selection_pin if selected["status"]=="complete" else None,
                 selection_diagnostic=selection_pin,selection_status=selected["status"],
                 selected=selected["selected"],bank_admission_codec_receipt=bank_codec_pin,
                 total_codec_decode_calls=5536,total_codec_routine_calls=21952,
                strict_ndu_advantage_over_entire_mean_family=
                    selected["strict_ndu_advantage_over_entire_mean_family"],
                actual_family=counts,all_nine_complete_candidates_replayed=True,
                ROOT_full_data_reception_still_required=True,heldout_contexts=0,
                foundation_encoder_forwards=0,automatic_adoption=False)

def publish(runtime,result,status,error,input_sha,code):
    runtime.publishing=True
    signal.setitimer(signal.ITIMER_REAL,max(0.01,runtime.budget["publish_wall"]-(time.monotonic()-START)))
    observations=dict(schema="terminal-common-theta-runtime.v1",phase=runtime.spec["phase"],
                      whole_cgroup_CPU_seconds=runtime.cpu(),
                      wall_seconds_since_entry=time.monotonic()-START,
                      process_CPU_seconds=time.process_time(),
                      child_rusage_CPU_seconds=(resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
                                                resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime),
                      peak_parent_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                      budget=runtime.budget,full_file_read_calls=runtime.read_calls,
                      full_file_bytes_read=runtime.input_bytes,phases=runtime.phases,
                      progress=runtime.progress,shared_compute_not_multiplied_per_arm=True,
                      raw_clock_is_not_requested_session_duration=True)
    runtime_pin=runtime.json("RUNTIME.json",observations)
    result_pin=runtime.json("RESULT.json",dict(schema=SCHEMA+".result",status=status,
                      input_sha256=input_sha,exit_code=code,error=error,result=result,runtime=runtime_pin))
    manifest=runtime.json("MANIFEST.json",dict(schema=SCHEMA+".manifest",
                      functional_complete=status=="complete",original_exit_code=code,
                       all_candidates_passed_claimed=False,global_optimum_claimed=False,
                      files=list(runtime.files),payload_bytes=runtime.output_bytes,
                      result=result_pin,all_actual_prefixes_retained=True,
                      complete_fixed_experiment_is_separate_from_publication=True))
    print(canonical(dict(status=status,result=result_pin,manifest=manifest)).decode().strip(),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--input-sha256",required=True)
    args=parser.parse_args()
    runtime,result,error,status,code=None,None,None,"failed",1
    def alarm(_sig,_frame):
        raise RuntimeError("fixed common-theta CPU/wall boundary")
    signal.signal(signal.SIGALRM,alarm)
    signal.signal(signal.SIGXCPU,alarm)
    try:
        path=Path(args.input)
        raw=regular(path,262144)
        need(sha(raw)==args.input_sha256,"whole frozen INPUT identity")
        spec=parse(raw)
        need(spec["schema"]==SCHEMA and spec["phase"] in BUDGETS
             and path==Path(spec["task_root"])/"INPUT.json"
             and spec["menu"]==MENU[spec["phase"]],"current versioned execution and fixed menu")
        budget=BUDGETS[spec["phase"]]
        signal.setitimer(signal.ITIMER_REAL,budget["work_wall"])
        resource.setrlimit(resource.RLIMIT_CPU,(budget["publish_cpu"],budget["publish_cpu"]+1))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        runtime=Runtime(spec,raw)
        admit_private_tmp(runtime)
        modules,bodies=load_modules(spec,runtime)
        seed,bank_codec_pin=admit_with_decode_cost(spec,runtime,modules)
        if spec["phase"]=="warm":
            result=warm(spec,runtime,modules,bodies,seed,bank_codec_pin)
        else:
            result=cold(spec,runtime,modules,seed,bank_codec_pin)
        with runtime.phase("postimages","all_complete_source_input_and_consumed_created_files"):
            runtime.postimages()
        status,code="complete",0
    except Exception as failure:
        error=dict(type=type(failure).__name__,message=str(failure),
                   traceback=traceback.format_exc()[-16000:])
    finally:
        if runtime is not None:
            try:
                publish(runtime,result,status,error,args.input_sha256,code)
            except Exception as failure:
                print(json.dumps(dict(publication_failed=str(failure),original_exit=code,
                                      actual_prefix_must_be_retained=True)),flush=True)
                code=code or 1
        else:
            print(json.dumps(dict(status="admission_failed_before_output",error=error)),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code

if __name__=="__main__":
    raise SystemExit(main())
