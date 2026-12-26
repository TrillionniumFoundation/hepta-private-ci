"""One analytic Farkas arm and at most one bounded numerical proposal.
Exact original-matrix columns decide; no policy/PMF/model work.
"""
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,importlib.util,io,json,math,os,resource,signal,sys,time,traceback,warnings

START_WALL,START_CPU=time.monotonic(),time.process_time()
COUNTS=Counter();PHASES=[];ARTIFACTS={};CTX={};R={}


class ResourceStop(BaseException):
    pass


def count(name,n=1):
    COUNTS[name]+=n


def raw_pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    h=hashlib.sha256();total=0
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""):
            h.update(block);total+=len(block)
    return {"bytes":total,"sha256":h.hexdigest()}


def require(ok,reason):
    if not ok:raise ValueError(reason)


def check_time():
    if time.monotonic()-START_WALL>CTX["protocol"]["resources"]["alarm_seconds"]:
        raise ResourceStop("cooperative wall deadline")


def timeout(signum,frame):
    R["resource_signal"]=signum
    raise ResourceStop("resource signal "+str(signum))


def write_blob(name,body,compressed=False):
    require(Path(name).name==name and name not in ARTIFACTS,"unique artifact name")
    limit=CTX["protocol"]["resources"]
    identity=raw_pin(body)
    require(len(body)<=limit["max_uncompressed_bytes"],"uncompressed artifact extent")
    if compressed:body=gzip.compress(body,compresslevel=6,mtime=0)
    require(len(body)<=limit["max_file_bytes"],"artifact file extent")
    require(sum(q.stat().st_size for q in CTX["out"].iterdir() if q.is_file())+len(body)
            <=limit["max_total_output_bytes"],"artifact total extent")
    path=CTX["out"]/name
    with path.open("xb") as f:f.write(body);f.flush();os.fsync(f.fileno())
    fd=os.open(CTX["out"],os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    obj={"stored":raw_pin(body),"uncompressed":identity,"gzip":compressed}
    ARTIFACTS[name]=obj
    count("artifact_writes");count("stored_artifact_bytes",len(body))
    return {"file":name,**obj}


def write_json(name,value,compressed=False):
    return write_blob(name,CTX["core"].json_bytes(value),compressed)


def append_event(name,value):
    body=CTX["core"].json_bytes(value)
    path=CTX["out"]/name
    limit=CTX["protocol"]["resources"]
    require((path.stat().st_size if path.exists() else 0)+len(body)<=limit["max_file_bytes"],
            "ledger file extent")
    require(sum(q.stat().st_size for q in CTX["out"].iterdir() if q.is_file())+len(body)
            <=limit["max_total_output_bytes"],"ledger total extent")
    with path.open("ab") as f:f.write(body);f.flush();os.fsync(f.fileno())
    # Only the bounded timing/input ledger uses append; final manifest pins it.


@contextmanager
def phase(label):
    check_time();wall,cpu=time.monotonic(),time.process_time();ok=False
    try:
        yield
        ok=True
    finally:
        row={"phase":label,"completed":ok,"wall_seconds":time.monotonic()-wall,
             "CPU_seconds":time.process_time()-cpu}
        PHASES.append(row)
        append_event("PHASES.jsonl",row)


def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


def verify_sources():
    p=CTX["protocol"];root=CTX["root"]
    require(raw_pin(CTX["protocol_path"].read_bytes())==CTX["protocol_identity"],
            "protocol original bytes unchanged")
    results=[]
    for name,identity in p["sources"].items():
        path=root/name
        require(path.is_file() and not path.is_symlink(),"regular frozen source")
        actual=file_pin(path);require(actual==identity,"source identity: "+name)
        results.append({"name":name,**actual,"verified":True})
    return results


def read_inputs():
    raw={}
    for name,identity in CTX["protocol"]["inputs"].items():
        path=CTX["input"]/name
        require(path.is_file() and not path.is_symlink(),"regular input")
        body=path.read_bytes();require(raw_pin(body)==identity,"input pin: "+name)
        raw[name]=body
        append_event("INPUTS_BEFORE.jsonl",{"name":name,"identity":identity,"verified":True})
    return raw


def after_inputs():
    results=[]
    for name,identity in CTX["protocol"]["inputs"].items():
        path=CTX["input"]/name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size==identity["bytes"],
                "after regular input/extent")
        actual=file_pin(path)
        item={"name":name,"actual":actual,"expected":identity,"verified":actual==identity}
        append_event("INPUTS_AFTER.jsonl",item);results.append(item)
    sources=verify_sources()
    require(all(row["verified"] for row in results),"after input identity failure")
    write_json("SOURCES_AFTER.json",sources)
    return results



def bind_saved_evidence(raw):
    core=CTX["core"];p=CTX["protocol"]
    old=json.loads(raw["INTERVAL_RESULT.json"])
    lower=json.loads(raw["LOW_RESULT.json"])
    glob=json.loads(raw["GLOBAL_UPPER.json"])
    high=json.loads(raw["HIGH_DUAL_CERTIFICATE.json"])
    original=json.loads(raw["INTERVAL_PROTOCOL.json"])
    ledger=json.loads(raw["INTERVAL_ARTIFACTS.json"])
    collection=json.loads(raw["INTERVAL_COLLECTION_MANIFEST.json"])
    outer=json.loads(raw["INTERVAL_OUTER_TERMINAL.json"])
    cover=json.loads(raw["SUPPORT_COVERAGE.json"])
    env=json.loads(raw["INTERVAL_ENVIRONMENT.json"])
    require(env["versions"]==p["environment_versions"] and
            env["module_file_pins"]==p["environment_module_pins"],"saved environment lineage")
    require(old["status"]=="completed_exact_upper_with_full_cover" and
            old["inputs_after_verified"] and old["science"]["new_LP_limit"]==2,
            "previous experiment completed with after gate")
    require(old["protocol"]==p["inputs"]["INTERVAL_PROTOCOL.json"] and
            old["source"]==original["sources"],"original source/protocol linkage")
    require(outer["exit_code"]==0 and outer["protocol_sha256"]==
            p["inputs"]["INTERVAL_PROTOCOL.json"]["sha256"],"original outer exit")
    after=[json.loads(line) for line in raw["INTERVAL_INPUTS_AFTER.jsonl"].splitlines()]
    require(len(after)==10 and {x["name"] for x in after}==set(original["inputs"]),
            "complete previous input after receipt")
    for item in after:
        require(item["verified"] and item["actual"]==item["expected"]==
                original["inputs"][item["name"]],"previous input after identity")
    source_after=json.loads(raw["INTERVAL_SOURCES_AFTER.json"])
    require({x["name"] for x in source_after}==set(original["sources"]),
            "complete previous source after receipt")
    for item in source_after:
        require(item["verified"] and {k:item[k] for k in ("bytes","sha256")}==
                original["sources"][item["name"]],"previous source after identity")
    expected_cover={"high_count":7,"low_count":184,"point_count":1,
      "saved_support_records_checked":192,"new_eta_objective_or_dual_evaluations":0}
    require(cover==expected_cover,"inherited complete support cover")
    by_name={q["name"]:q for q in old["branches"]}
    require(set(by_name)=={"secondary_below1","secondary_above1"} and
            by_name["secondary_below1"]==lower,"original low result linkage")
    require(not lower["dual"]["verified"] and lower["numerical"]["status"]==2 and
            lower["source"]=="inherited_primary_fallback","original low remains uncertified")
    P=core.decoded(old["inherited_primary_upper"])
    center=core.decoded(old["center_upper"])
    high_bound=core.decoded(high["bound"])
    require(high["verified"] and by_name["secondary_above1"]["dual"]==high and
            high_bound<0,"inherited exact high interval certificate")
    high_used=core.decoded(by_name["secondary_above1"]["upper"])
    require(high_used==min(P,high_bound),"original high bound capped by P")
    require(P>=center>=0 and core.decoded(lower["upper"])==P and
            core.decoded(old["new_global_upper"])==core.decoded(glob["upper"])==P and
            core.decoded(glob["center_upper"])==center and glob["all_inputs_after_verified"],
            "original P and center exact values")
    for name,source_rel in p["input_original_members"].items():
        require(collection["members"][source_rel]==p["inputs"][name],
                "original collection member binding: "+name)
    identity=ledger["artifacts"]["secondary_below1_MATRIX.private.bin.gz"]
    require(identity=={k:lower["matrix"][k] for k in ("gzip","stored","uncompressed")} and
            identity["stored"]==p["inputs"]["MATRIX.private.bin.gz"] and
            identity["uncompressed"]==p["matrix_uncompressed"] and identity["gzip"],
            "original compressed and canonical matrix identity")
    raw_matrix=gzip.decompress(raw["MATRIX.private.bin.gz"])
    require(raw_pin(raw_matrix)==p["matrix_uncompressed"],"canonical matrix bytes")
    problem=CTX["builder"].read_interval_matrix(raw_matrix,core)
    count("original_interval_matrices_decoded")
    require(core.matrix_bytes(problem)==raw_matrix,"canonical matrix roundtrip")
    del raw_matrix
    return problem,{"primary_upper":P,"center_upper":center,"high_upper":high_used,
      "previous_global_upper":P,"inherited_support_cover":cover,
      "previous_dual_validity_inherited_not_recomputed":True,
      "original_input_after_receipt_verified_without_reopening_old_worlds":True}


def certify(problem,y,w,note,name):
    core,builder=CTX["core"],CTX["builder"]
    normalized=write_json(name+"_NORMALIZED.private.json",
                         {"y":y,"w":w,"proposal":note,"gain_weights_fixed_zero":True})
    with phase(name+"/original_columns_before"):
        before,rhs_before=core.columns(problem,y,w,count)
        before_pin=write_blob(name+"_COLUMNS_BEFORE.private.bin.gz",core.vector_bytes(before),True)
    with phase(name+"/mass_repair"):
        fixed,repair=builder.repair_data(problem,y,w,before,rhs_before,core)
        repaired=write_json(name+"_REPAIRED.private.json",{"y":y,"w":fixed,**repair})
    with phase(name+"/original_columns_after"):
        after,rhs_after=core.columns(problem,y,fixed,count)
        after_pin=write_blob(name+"_COLUMNS_AFTER.private.bin.gz",core.vector_bytes(after),True)
    with phase(name+"/exact_certificate_comparison"):
        certificate=builder.validate_certificate(problem,y,fixed,before,after,
                         rhs_before,rhs_after,repair["repair"],core)
        certificate.update(normalized=normalized,repaired=repaired,columns_before=before_pin,
                           columns_after=after_pin,mass_repair=repair["repair"],arm=name)
        count("complete_exact_combinations")
        if certificate["contradiction"]:count("strict_negative_certificates")
        write_json(name+"_CERTIFICATE.json",certificate)
    return certificate


def solver_arrays(answer,np):
    data={}
    if getattr(answer,"x",None) is not None:data["x"]=np.asarray(answer.x,dtype=np.float64)
    for group in ("eqlin","ineqlin","lower","upper"):
        obj=getattr(answer,group,None)
        for key in ("marginals","residual"):
            v=getattr(obj,key,None)
            if v is not None:data[group+"_"+key]=np.asarray(v,dtype=np.float64)
    return data


def import_numerics():
    import numpy as np
    import scipy
    from scipy import sparse
    from scipy.optimize import linprog
    from scipy.optimize._highspy import _core
    highs=".".join(str(getattr(_core,"HIGHS_VERSION_"+part)) for part in ("MAJOR","MINOR","PATCH"))
    versions={"python":".".join(map(str,sys.version_info[:3])),"numpy":np.__version__,
              "scipy":scipy.__version__,"highs":highs}
    require(versions==CTX["protocol"]["environment_versions"],"frozen numerical versions")
    actual={"numpy":file_pin(np.__file__),"scipy":file_pin(scipy.__file__),
            "highs":file_pin(_core.__file__)}
    require(actual==CTX["protocol"]["environment_module_pins"],"frozen numerical module files")
    result={"versions":versions,"module_file_pins":actual,"installation_performed":False,
            "python_executable":sys.executable,
            "source_of_expected_pins":"previous completed interval experiment"}
    write_json("ENVIRONMENT.json",result)
    return np,sparse,linprog

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--protocol",required=True);parser.add_argument("--protocol-sha256",required=True)
    parser.add_argument("--input-directory",required=True);parser.add_argument("--output",required=True)
    a=parser.parse_args();root=Path(__file__).resolve().parent;pp=Path(a.protocol).absolute()
    raw=pp.read_bytes();require(hashlib.sha256(raw).hexdigest()==a.protocol_sha256,"initial protocol pin")
    p=json.loads(raw)
    require(p["schema"]=="hepta.low-var-farkas-run.v1" and p["status"]=="frozen","frozen protocol")
    require(pp==root/"PROTOCOL.json","owned protocol path")
    inp,out=Path(a.input_directory).absolute(),Path(a.output).absolute()
    require(inp==root/"input" and out==root/"results_q1" and not out.exists(),"owned I/O")
    require(root.resolve()==root and inp.resolve()==inp,"no symlink root/input")
    CTX.update(protocol=p,protocol_path=pp,protocol_identity=raw_pin(raw),root=root,input=inp,out=out)
    source_before=verify_sources();out.mkdir(mode=0o700)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[k]="1"
    os.environ["PYTHONDONTWRITEBYTECODE"]="1";sys.dont_write_bytecode=True
    limits=p["resources"]
    resource.setrlimit(resource.RLIMIT_CPU,tuple(limits["CPU_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS,(limits["address_space_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(limits["max_file_bytes"],)*2)
    signal.signal(signal.SIGXCPU,timeout);signal.signal(signal.SIGALRM,timeout)
    signal.alarm(limits["alarm_seconds"])
    core=load_module("hepta_low_farkas_exact",root/"reference/INPUTS_AND_CERTIFICATES.py")
    builder=load_module("hepta_low_farkas_builder",root/"FARKAS_BUILDERS.py")
    CTX["core"],CTX["builder"]=core,builder
    R.update(schema="hepta.low-var-farkas-result.v1",status="running",
       source=p["sources"],protocol=CTX["protocol_identity"],arms=[],
       inputs_after_verified=False,new_global_upper=None,low_exactly_empty=False,
       science={"maximum_new_LP":1,"new_original_primal_LP":0,"new_eta_scan":0,"new_PMF":0,
                "new_DP":0,"new_policy":0,"model_calls":0,"backward_steps":0,"weight_edits":0},
       scope="post-hoc fixed-source low-eta outer-matrix infeasibility; no new laws or information")
    write_json("SOURCES_BEFORE.json",source_before);write_blob("PROTOCOL.json",raw)
    resources={"CPU":resource.getrlimit(resource.RLIMIT_CPU),"AS":resource.getrlimit(resource.RLIMIT_AS),
      "FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE),"nice":os.getpriority(os.PRIO_PROCESS,0),
      "affinity":sorted(os.sched_getaffinity(0)),"outer_requests":p["outer_requests"],
      "outer_cgroup_enforcement_independently_proved":False}
    require(resources["CPU"]==tuple(limits["CPU_seconds"]) and
            resources["AS"]==(limits["address_space_bytes"],)*2,"actual resource readback")
    R["resource_readback"]=resources;write_json("RESOURCES_BEFORE.json",resources)
    code=1
    try:
        require(".".join(map(str,sys.version_info[:3]))==p["environment_versions"]["python"],
                "fixed Python version")
        write_json("PYTHON_ENVIRONMENT.json",{"version":sys.version,"executable":sys.executable,
            "numerical_import_deferred_until_needed":True,
            "threads":{k:os.environ[k] for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}})
        with phase("input_bytes_before"):
            saved=read_inputs()
        with phase("saved_evidence_and_original_matrix"):
            problem,inherited=bind_saved_evidence(saved)
            R["inherited"]=inherited
            write_json("ORIGINAL_MATRIX_IDENTITY.json",
                {"compressed":p["inputs"]["MATRIX.private.bin.gz"],
                 "canonical":p["matrix_uncompressed"],"n":problem["n"],"tau":problem["tau"],
                 "equalities":len(problem["eq"]),"inequalities":len(problem["ub"]),
                 "gain_rows":problem["gain_rows"],"mass_row":problem["mass_row"],
                 "nonzero_terms":sum(len(row) for _,row,_ in problem["eq"]+problem["ub"])})
            write_json("INHERITED_BOUNDS.json",inherited)
            del saved
        certified=False
        with phase("analytic_mean_tail_proposal"):
            y,w,note=builder.analytic_proposal(problem,core)
            write_json("ANALYTIC_PROPOSAL.private.json",note)
            count("analytic_x_ratio_columns",1453)
            if y is not None:count("analytic_defect_pairs_cancelled",15)
        if y is None:
            R["arms"].append({"arm":"analytic","available":False,"reason":note["reason"],
                              "contradiction":False})
        else:
            certificate=certify(problem,y,w,note,"analytic")
            R["arms"].append(certificate);certified=certificate["contradiction"]
        if not certified:
            with phase("frozen_numerical_environment"):
                np,sparse,linprog=import_numerics()
            with phase("normalized_proposal_matrix"):
                proposal,meta=builder.proposal_lp(problem,np,sparse)
                mat=proposal["A_ub"]
                upper=np.full(len(proposal["c"]),np.inf,dtype=np.float64)
                for k,(_,u) in enumerate(proposal["bounds"]):
                    if u is not None:upper[k]=u
                buf=io.BytesIO()
                np.savez_compressed(buf,A_data=mat.data,A_indices=mat.indices,A_indptr=mat.indptr,
                     A_shape=np.asarray(mat.shape,dtype=np.int64),c=proposal["c"],b_ub=proposal["b_ub"],
                     lower=np.zeros(len(upper),dtype=np.float64),upper=upper)
                matrix_pin=write_blob("FARKAS_NUMERICAL_DATA.private.npz",buf.getvalue())
                write_json("FARKAS_PROPOSAL_SCHEMA.json",{**meta,"data":matrix_pin,
                    "original_matrix":p["matrix_uncompressed"],"objective":"min original RHS",
                    "arithmetic_scope":"binary64 proposal; exact original matrix accepts"})
            write_json("DISPATCH_INTENT.json",{"ordinal":1,"matrix":matrix_pin,
                    "method":p["solver"]["method"],"options":p["solver"]["options"]})
            answer=None;failure=None
            with phase("one_numerical_Farkas_proposal"):
                count("LP_dispatches");require(COUNTS["LP_dispatches"]==1,"one-dispatch limit")
                wall,cpu=time.monotonic(),time.process_time()
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    try:
                        answer=linprog(**proposal,method=p["solver"]["method"],options=p["solver"]["options"])
                        count("LP_returns")
                    except (ValueError,RuntimeError) as exc:
                        failure={"type":type(exc).__name__,"message":str(exc)}
                elapsed={"wall_seconds":time.monotonic()-wall,"CPU_seconds":time.process_time()-cpu}
            with phase("raw_solver_return_serialization"):
                num={"returned":answer is not None,"error":failure,**elapsed,
                     "warnings":[str(x.message) for x in caught],
                     "numerical_status_not_certificate":True}
                if answer is not None:
                    value=getattr(answer,"fun",None)
                    num.update(status=int(answer.status),success=bool(answer.success),
                        message=str(answer.message),iterations=(None if getattr(answer,"nit",None) is None else int(answer.nit)),
                        objective=(float(value) if value is not None and math.isfinite(float(value)) else None))
                    buffer=io.BytesIO();np.savez_compressed(buffer,**solver_arrays(answer,np))
                    num["raw"]=write_blob("SOLVER_RAW.private.npz",buffer.getvalue())
                write_json("SOLVER.json",num);R["numerical"]=num
            if answer is not None:
                converted=None
                with phase("binary64_vector_to_exact_proposal"):
                    try:
                        converted=builder.exact_proposal_from_vector(problem,getattr(answer,"x",None),core)
                    except (ValueError,TypeError,OverflowError) as exc:
                        rejection={"arm":"numerical","contradiction":False,"rejected":True,
                                   "type":type(exc).__name__,"message":str(exc),
                                   "traceback":traceback.format_exc(),"fallback":"inherited P"}
                if converted is None:
                    write_json("NUMERICAL_REJECTION.json",rejection);R["arms"].append(rejection)
                else:
                    y,w,note=converted
                    write_json("NUMERICAL_EXACT_PROPOSAL.private.json",note)
                    certificate=certify(problem,y,w,note,"numerical")
                    R["arms"].append(certificate);certified=certificate["contradiction"]
            else:
                R["arms"].append({"arm":"numerical","contradiction":False,"reason":"no solver return"})
        else:
            write_json("NUMERICAL_SKIPPED.json",
                       {"reason":"fixed analytic arm already strictly certified","LP_dispatches":0})

        require(COUNTS["original_interval_matrices_decoded"]==1 and
                COUNTS["LP_dispatches"]<=1 and COUNTS["dual_columns"]<=5876,
                "frozen operation limits")
        with phase("inputs_sources_protocol_after"):
            R["after_input_results"]=after_inputs();R["inputs_after_verified"]=True
        with phase("complete_conclusion"):
            R["low_exactly_empty"]=certified
            R["new_global_upper"]=(max(F(0),inherited["center_upper"],inherited["high_upper"])
                                  if certified else inherited["primary_upper"])
            require(F(0)<=R["new_global_upper"]<=inherited["primary_upper"],
                    "inherited outer-bound ordering")
            R["status"]=("completed_exact_low_infeasibility" if certified
                         else "completed_unresolved_inherited_P")
            write_json("GLOBAL_BOUND.json",{"upper":R["new_global_upper"],
                "low_exactly_empty":certified,"inherited_center":inherited["center_upper"],
                "inherited_high":inherited["high_upper"],"all_after_gates_passed":True,
                "true_optimum_zero_claim":False,"old_world_or_policy_recomputed":False})
        code=0
    except BaseException as exc:
        R.update(status="failed_or_partial_preserved",error={"type":type(exc).__name__,
          "message":str(exc),"traceback":traceback.format_exc()},new_global_upper=None,
          low_exactly_empty=False)
    finally:
        signal.alarm(0)
        R["counts"]=dict(COUNTS);R["phases"]=PHASES
        R["final_resources"]={"CPU":resource.getrlimit(resource.RLIMIT_CPU),
          "AS":resource.getrlimit(resource.RLIMIT_AS),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE),
          "max_RSS_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        R["timing_before_final_result_write"]={"wall_seconds":time.monotonic()-START_WALL,
          "CPU_seconds":time.process_time()-START_CPU,
          "scope":"after initial standard-library imports; before final serialization"}
        if not R["inputs_after_verified"]:
            try:
                R["failure_after_input_results"]=after_inputs();R["failure_after_verified"]=True
            except BaseException as exc:
                R["failure_after_verified"]=False
                R["failure_after_error"]={"type":type(exc).__name__,"message":str(exc)}
        write_json("RESULT.json",R)
        write_json("TERMINAL_RECEIPT.json",{"status":R["status"],"exit_code":code,
            "wall_seconds_through_RESULT":time.monotonic()-START_WALL,
            "CPU_seconds_through_RESULT":time.process_time()-START_CPU,
            "counts":dict(COUNTS),"automatic_retry":False})
        ledgers={}
        for name in ("PHASES.jsonl","INPUTS_BEFORE.jsonl","INPUTS_AFTER.jsonl"):
            if (out/name).is_file():ledgers[name]=file_pin(out/name)
        write_json("ARTIFACTS.json",{"artifacts":ARTIFACTS.copy(),"append_ledgers":ledgers,
            "new_conclusion_valid":R["status"] in
               ("completed_exact_low_infeasibility","completed_unresolved_inherited_P")})
        print(json.dumps({"status":R["status"],"exit_code":code,"RESULT":ARTIFACTS["RESULT.json"]["stored"],
           "wall_seconds_including_final_manifest":time.monotonic()-START_WALL,
           "CPU_seconds_including_final_manifest":time.process_time()-START_CPU,
           "counts":dict(COUNTS)},sort_keys=True),flush=True)
    return code


if __name__=="__main__":
    raise SystemExit(main())
