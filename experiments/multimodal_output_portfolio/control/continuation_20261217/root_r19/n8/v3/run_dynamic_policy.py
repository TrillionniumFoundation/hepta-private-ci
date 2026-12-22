"""One bounded N8 current-zero plus four shared-policy event attempts.
Original N7 generator/runtime/96 floors are retained. Dynamic law is explicit.
No model, solver or filesystem work runs on import beyond ordinary imports/time.
"""
import argparse,gc,hashlib,io,json,math,os,resource,signal,stat,struct
import subprocess,sys,time,traceback,types,zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-policy-family-v1")
OLD_ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-v1")
ANCHOR_ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-v1/actual_one")
SCHEMA="dynamic-policy-family-execution.v1"
LABELS=("joint_catalog_winner","mean_preferred_witness","ndu_preferred_witness","resource_catalog_tie_reference")
PATH_CAPS={"model_initial":360,"model_advance":320,"model_policy":680,"model_head":1920,
           "codec_emit":1920,"codec_decode":1920,"codec_feedback":1920,"codec_quality":0}
PATH_COUNTS={}
PATH_RECORDS=[]
CHILD_PROGRESS={}
PLAN=dict(train_contexts=8,heldout_contexts=0,raw_encoder_forwards=0,new_VJP=0,
    target_labels=list(LABELS),new_solver_calls_maximum=4,solver_children_maximum=1,
    per_target_iterations=64,per_target_chart_calls=2048,full_endpoint_maximum=5,
    cached_candidate_actor_calls_maximum=288,full_trees_maximum=40,
    target_free_paths_per_context=9,target_free_paths_maximum=360,
    primary_physical_law="legacy_hamilton16",actual_wrapper="I100",
    original_quality_gates=96,original_theta0_radius=["1","8"],
    same_N7_seed_for_all_targets=True,generator_words_frozen=827008,
    policy_words_allowed=115,old_fixed_law_gate_claimed=False,
    no_retry_or_step_rescan=True,automatic_adoption=False)
class BudgetStop(RuntimeError):
    pass

def need(ok,why):
    if not ok: raise ValueError(why)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def parse(raw):
    def unique(items):
        out={}
        for k,v in items:
            need(k not in out,"duplicate JSON key");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def pair(x): return [str(x.numerator),str(x.denominator)]

def fraction(x): return F(int(x[0]),int(x[1]))

def regular(path,cap):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path and ".." not in path.parts,"canonical ordinary file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded complete regular file")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size,"stable full bytes")
    return raw

def pin_read(pin,cap=8388608):
    raw=regular(pin["path"],cap)
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"full frozen input pin")
    return raw

def library(name,raw,path):
    need(name not in sys.modules,"fresh imported library "+name)
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    return m

def same_wrapper(model,media,torch):
    need(model.training is True and not model.static and
         all(p.requires_grad==(name not in media.POLICY_NAMES) for name,p in model.weights.items()),
         "same actual I/E/F100 wrapper; parameter byte freeze does not alter requires_grad")
    need(torch.is_inference_mode_enabled(),"same actual inference-mode evaluation")

def load_originals(spec,runtime,R):
    need(sys.version_info[:3]==(3,12,3) and sys.implementation.name=="cpython" and sys.byteorder=="little","fixed Python")
    executable=Path(spec["python"]["path"]).resolve(strict=True)
    need(Path(sys.executable).resolve(strict=True)==executable,"actual fixed interpreter")
    runtime.read_pin(dict(spec["python"],path=str(executable)))
    expected=set(n+".py" for n in R.LOAD_ORDER)|{"run_common_theta.py","solve_common_targets.py"}
    need(set(spec["sources"])==expected,"all21 original sources closed")
    bodies={}
    for name,pin in spec["sources"].items():
        need(Path(pin["path"])==OLD_ROOT/"source"/name,"unaltered original source location")
        bodies[name]=runtime.read_pin(pin)
    import torch
    need(torch.__version__=="2.14.1+cpu","same Torch CPU build")
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    modules={"torch":torch}
    for name in R.LOAD_ORDER:
        modules[name]=library(name,bodies[name+".py"],spec["sources"][name+".py"]["path"])
    return modules

def unpack_archive(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        need(len(names)==len(set(names))==78 and sum(x.file_size for x in infos)<=2<<20
             and all(x.compress_type==zipfile.ZIP_STORED and 0<=x.file_size<=2<<20 for x in infos),
             "complete bounded original78-member canonical ZIP")
        record=parse(z.read("TREE.json"))
        need(record["schema"]=="neural-media-actual-tree-text-initial-memory-v1" and
             record["payloads_fully_saved"] is True and len(record["payloads"])==76
             and len(record["payload_storage"])==76,"original complete actual tree")
        members={}
        for i,(payload,pin) in enumerate(zip(record["payloads"],record["payload_storage"])):
            mode=("text","image","audio","video").index(payload["mode"])
            name="media/"+format(i,"03d")+"."+("txt","png","wav","avi")[mode]
            body=z.read(name)
            need(pin["name"]==name and pin["bytes"]==payload["bytes"]==len(body)
                 and pin["sha256"]==payload["sha256"]==sha(body),"every original media member pin and CRC")
            members[i]=body
        parse(z.read("CALLS.json"))
        need(set(names)=={"TREE.json","CALLS.json"}|
             {r["name"] for r in record["payload_storage"]},"whole archive exact member set")
    return record,members


def current_anchor(spec,runtime,seed,core):
    pins=spec["anchor"]
    need(set(pins)=={"result","manifest","checkpoint","layout","assessment","archives","wrapper_source"},
         "complete exact current N7 anchor fields")
    raw={name:runtime.read_pin(pins[name]) for name in ("result","manifest","checkpoint","layout","assessment","wrapper_source")}
    result,manifest=parse(raw["result"]),parse(raw["manifest"])
    need(result["status"]=="complete" and result["exit_code"]==0 and result["error"] is None and
         manifest["functional_complete"] and manifest["original_exit_code"]==0,
         "actual completed N7 warm anchor")
    actual=result["result"]
    need(actual["warm_scientific_accepted"] and actual["actual"]["summary"]["all_original_96_pass"] and
         actual["frozen_single_endpoint"]["checkpoint"]["sha256"]==core.BASE and
         actual["original_theta0_sha256"]==core.ORIGIN and len(pins["archives"])==8,
         "same received N7 scientific checkpoint, not original thetaF relabelled")
    index={p["name"]:p for p in manifest["files"]}
    need(len(index)==len(manifest["files"]),"whole unique N7 manifest")
    for name in ("result","checkpoint","layout","assessment"):
        pin=pins[name]
        need(Path(pin["path"])==ANCHOR_ROOT/pin["name"] and
             (index[pin["name"]]["bytes"],index[pin["name"]]["sha256"])==(pin["bytes"],pin["sha256"]),
             "whole actual N7 artifact path and manifest binding")
    need((manifest["result"]["bytes"],manifest["result"]["sha256"])==
         (pins["result"]["bytes"],pins["result"]["sha256"]),"actual result pin")
    layout=parse(raw["layout"])
    need(sha(raw["checkpoint"])==core.BASE and layout["sha256"]==core.BASE,"whole current N7 checkpoint")
    remaining,squared=core.admit_origin_budget(raw["checkpoint"],seed["origin_raw"],layout,runtime.check)
    records,media,tree_pins=[],[],[]
    for c,pin in enumerate(pins["archives"]):
        need(Path(pin["path"])==ANCHOR_ROOT/pin["name"] and
             (index[pin["name"]]["bytes"],index[pin["name"]]["sha256"])==(pin["bytes"],pin["sha256"]),
             "every pinned whole current N7 archive")
        record,body=unpack_archive(runtime.read_pin(pin))
        need(record["checkpoint_sha256"]==core.BASE and record["video_id"]==seed["packets"][c]["video_id"],
             "current N7 catalog cohort order")
        records.append(record)
        media.append({record["payload_storage"][i]["name"]:b for i,b in body.items()})
        tree_pins.append(runtime.json("anchor_metadata/"+format(c,"02d")+"_TREE.json",record))
    nodes=core.frozen_nodes(records)
    saved=runtime.json("CURRENT_N7_ANCHOR.json",dict(schema="N8.actual-current-N7-anchor.v1",
        source=pins,checkpoint_sha256=core.BASE,original_theta0_sha256=core.ORIGIN,
        whole_original_radius_squared=pair(squared),remaining_policy_ball_squared=pair(remaining),
        actual_policy_nodes=72,all8_current_archives_full_hash_and_CRC=True,
        prior_N7_cold_status_not_inferred_here=True,own_current_zero_reproduction_still_required=True))
    return dict(raw=raw["checkpoint"],layout=layout,records=records,media=media,nodes=nodes,
        radius=remaining,squared=squared,assessment_raw=raw["assessment"],
        summary=actual["actual"]["summary"],tree_pins=tree_pins,admission=saved)

def path_capture_class(family,runtime):
    class PathCapture(family.Capture):
        def enter(self,kind,method):
            runtime.check()
            key=kind+"_"+method
            self.counts[key+"_entered"]=self.counts.get(key+"_entered",0)+1
            PATH_COUNTS[key+"_entered"]=PATH_COUNTS.get(key+"_entered",0)+1
            need(PATH_COUNTS[key+"_entered"]<=PATH_CAPS[key],"fixed selected-path call cap:"+key)
            runtime.progress["path_operation"]=key
            runtime.progress["path_entered_returned"]=PATH_COUNTS
        def returned(self,kind,method):
            key=kind+"_"+method
            self.counts[key+"_returned"]=self.counts.get(key+"_returned",0)+1
            PATH_COUNTS[key+"_returned"]=PATH_COUNTS.get(key+"_returned",0)+1
    return PathCapture

def path_cases(record):
    # Frozen nine action/sign routes: rootSTOP, four firstSTOP, four same-mode
    # second refinements. Word selection uses only counts, never quality/payoff.
    menu=[("root_STOP",4,None,None,None)]
    menu += [("first_"+str(a),a,-1 if a%2==0 else 1,4,None) for a in range(4)]
    menu += [("second_"+str(a),a,1 if a%2==0 else -1,a,-1 if a<2 else 1) for a in range(4)]
    out=[]
    for label,a,s,b,t in menu:
        root=record["policy_nodes"][0]["integer_counts"]
        words=[sum(root[:a]),0,0,0]
        if a!=4:
            words[1]=int(s==1)
            branch=2*a+int(s==1)
            child=record["policy_nodes"][1+branch]["integer_counts"]
            words[2]=sum(child[:b]);words[3]=int(t==1)
        out.append((label,words))
    need(len(out)==9,"one frozen path menu")
    return out

def verify_paths(label,model,packet,context,record,members,modules,path_api,runtime,PathCapture):
    torch,media,codec,family=(modules[k] for k in
        ("torch","neural_media_model","neural_media_codecs","common_actual_family"))
    records=[]
    for case,words in path_cases(record):
        runtime.check()
        capture=PathCapture(model,media,codec)
        try:
            started=dict(cpu=runtime.cpu(),wall=time.monotonic(),process_cpu=time.process_time())
            with torch.inference_mode(),capture:
                same_wrapper(model,media,torch)
                trace=path_api.generate_path(capture,packet["embedding"],packet["mask"],words,
                    torch,media,codec,record["checkpoint_sha256"],law="legacy_hamilton16")
            finished=dict(cpu=runtime.cpu(),wall=time.monotonic(),process_cpu=time.process_time())
            proof=path_api.verify_against_full_tree(trace,record,members)
            need(capture.counts.get("codec_quality_entered",0)==0 and
                 capture.counts=={k+s:v for k,v in trace["actual_calls"].items() if v
                                 for s in ("_entered","_returned")},"path actual counts and zero targets")
            serial={k:v for k,v in trace.items() if k not in ("current_payloads","emissions","fee")}
            serial["fee"]=pair(trace["fee"])
            serial["emissions"]=[{k:v for k,v in item.items() if k!="raw"}|
                                  dict(bytes=len(item["raw"]),sha256=sha(item["raw"])) for item in trace["emissions"]]
            serial["current_payload_emission_indices"]=[next(i for i,other in enumerate(trace["emissions"]) if other is item) for item in trace["current_payloads"]]
            saved=family.zip_bytes([("TRACE.json",canonical(serial)),("EQUIVALENCE.json",canonical(proof)),
                ("CALLS.json",canonical(dict(calls=capture.calls,counts=capture.counts)))] + capture.members())
            pin=runtime.write("paths/"+label+"/"+format(context,"02d")+"-"+case+".zip",saved)
            records.append(dict(context=context,case=case,deterministic_words=words,
                original_leaf=trace["canonical_leaf_index"],depth=trace["depth"],
                proof=proof,archive=pin,actual_calls=trace["actual_calls"],
                instrumented_path_observation=dict(before=started,after=finished,
                    whole_cgroup_cpu_seconds=finished["cpu"]-started["cpu"],
                    wall_seconds=finished["wall"]-started["wall"],
                    process_cpu_seconds=finished["process_cpu"]-started["process_cpu"],
                    scope="actual path including transparent per-call instrumentation; excludes comparison/archive"),
                no_random_distribution_or_speed_claim=True))
        except BaseException as failure:
            try:
                runtime.write("failure/path-"+label+"-"+format(context,"02d")+"-"+case+".zip",
                    family.zip_bytes([("FAILURE.json",canonical(dict(error=str(failure),calls=capture.calls,
                       counts=capture.counts,complete=False)))] + capture.members()),reserve=True)
            except Exception as publication_error:
                runtime.progress["path_prefix_publication_error"]=str(publication_error)
            raise
    need(len(records)==9,"all nine actual target-free paths verified")
    PATH_RECORDS.extend(records)
    return records


def isolated_proposals(spec,runtime,anchor,core):
    global CHILD_PROGRESS
    child_source=spec["event_sources"]["solve_policy_events.py"]
    request=dict(schema="N8.fixed-four-policy-child-input.v1",task_root=str(ROOT),
        private_tmp=str(ROOT/"tmp"),source=child_source,core=spec["event_sources"]["dynamic_policy_event_core.py"],
        python=spec["lp_python"],checkpoint=spec["anchor"]["checkpoint"],layout=spec["anchor"]["layout"],
        origin=spec["original_theta0"],
        trees=[dict(p,path=str(runtime.output/p["name"])) for p in anchor["tree_pins"]],
        remaining_policy_ball_squared=pair(anchor["radius"]),target_labels=list(LABELS),
        parent_cgroup_directory=str(runtime.cgroup),parent_start_monotonic=START,cpu_affinity=[5])
    request_pin=runtime.json("solver_request/INPUT.json",request)
    interpreter=Path(spec["lp_python"]["path"]).resolve(strict=True)
    runtime.read_pin(dict(spec["lp_python"],path=str(interpreter)))
    command=[spec["lp_python"]["path"],"-I","-B","-u",child_source["path"],
             "--input",str(runtime.output/request_pin["name"]),"--input-sha256",request_pin["sha256"]]
    env=dict(os.environ)
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        env[name]="1"
    CHILD_PROGRESS=dict(child_started=False,child_returncode=None,request=request_pin,maximum_children=1)
    runtime.progress["fixed_solver_child"]=CHILD_PROGRESS
    stdout_path,stderr_path=runtime.output/"solver.stdout.log",runtime.output/"solver.stderr.log"
    child=None
    try:
        with stdout_path.open("xb") as stdout,stderr_path.open("xb") as stderr:
            child=subprocess.Popen(command,cwd=ROOT/"source",env=env,stdin=subprocess.DEVNULL,
                stdout=stdout,stderr=stderr,close_fds=True)
            CHILD_PROGRESS["child_started"]=True
            try:
                child.wait(timeout=min(465,max(0.01,runtime.budget["work_wall"]-(time.monotonic()-START))))
            except BaseException:
                child.kill();child.wait(timeout=5)
                raise
    finally:
        if child is not None:
            CHILD_PROGRESS["child_returncode"]=child.returncode
        for path in (stdout_path,stderr_path):
            if path.exists():
                raw=regular(path,1<<20);row=dict(name=path.name,bytes=len(raw),sha256=sha(raw))
                runtime.files.append(row);runtime.output_bytes+=len(raw)
    exit_pin=runtime.json("SOLVER_CHILD_EXIT.json",dict(CHILD_PROGRESS,command=command,
        same_parent_cgroup=True,no_child_retry=True))
    root=runtime.output/"solver_child"
    manifest_raw=regular(root/"MANIFEST.json",2<<20)
    manifest=parse(manifest_raw);child_files={}
    for pin in manifest["files"]:
        need(type(pin["name"]) is str and "/" not in pin["name"] and pin["bytes"]<=2<<20,"bounded child leaf artifact")
        body=runtime.read_pin(dict(pin,path=str(root/pin["name"])))
        child_files[pin["name"]]=parse(body)
        runtime.files.append(dict(pin,name="solver_child/"+pin["name"]));runtime.output_bytes+=len(body)
    runtime.files.append(dict(name="solver_child/MANIFEST.json",bytes=len(manifest_raw),sha256=sha(manifest_raw)))
    runtime.output_bytes+=len(manifest_raw)
    need(runtime.output_bytes<=runtime.budget["total_output_bytes"]-(8<<20),"include every child output")
    result=child_files["RESULT.json"]
    runtime.input_bytes+=result["explicit_input_bytes_read"]
    runtime.read_calls+=result["explicit_input_read_calls"]
    need(runtime.input_bytes<=runtime.budget["total_input_bytes"],"explicit parent and child input reads combined")
    CHILD_PROGRESS.update(result["progress"])
    CHILD_PROGRESS["explicit_input_bytes_read"]=result["explicit_input_bytes_read"]
    CHILD_PROGRESS["explicit_input_read_calls"]=result["explicit_input_read_calls"]
    need(child.returncode==0 and result["status"]==manifest["status"]=="complete" and
         result["exit_code"]==manifest["exit_code"]==0 and
         [p["label"] for p in result["targets"]]==list(LABELS) and
         result["progress"]["targets_completed"]==4 and
         0<=result["progress"]["solver_calls_returned"]<=result["progress"]["solver_calls_entered"]<=4,
         "one completed numerical child with all fixed attempts retained")
    rows=[]
    for item in result["targets"]:
        row=child_files[item["result"]["name"]]
        need(row["label"]==item["label"] and row["status"]==item["status"],"whole per-target child binding")
        rows.append(dict(row=row,plan=child_files.get(row.get("target_plan",{}).get("name")),
            source=dict(item["result"],name="solver_child/"+item["result"]["name"])))
    return rows,exit_pin

def cached_actor(model,anchor,target,modules,runtime,core,label):
    family,media,torch=(modules[k] for k in ("common_actual_family","neural_media_model","torch"))
    capture=family.Capture(model,media,modules["neural_media_codecs"])
    observed=[]
    with torch.inference_mode():
        same_wrapper(model,media,torch)
        for node in anchor["nodes"]:
            runtime.check()
            h=torch.tensor(node["features"][:16],dtype=torch.float32,device="cpu")
            mask=torch.ones(4,dtype=torch.float32,device="cpu")
            p=capture.policy(h,node["remaining"],mask)
            observed.append(media.tensor_words(p))
    need(capture.counts=={"model_policy_entered":72,"model_policy_returned":72},
         "all72 actual cached-state policy calls")
    proof=core.validate_actual_policy_words(anchor["nodes"],target,observed)
    pin=runtime.json("cached_actor/"+label+".json",dict(proof=proof,calls=capture.calls,counts=capture.counts,
        checkpoint_policy_words_are_actual=True,whole_generation_and96_still_required=True))
    return proof,pin

def expected_fees(assessment):
    out={}
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        data=assessment["laws"][law]
        need(data["available"] and len(data["leaf_probabilities"])==8,"all complete actual laws")
        value=F(0)
        for masses in data["leaf_probabilities"]:
            need(len(masses)==73 and sum(map(fraction,masses))==1,"whole actual path measure")
            for i,mass in enumerate(masses):
                depth=0 if i==0 else 1 if (i-1)%9==0 else 2
                value+=fraction(mass)*F((10,15,19)[depth],64)/8
        out[law]=pair(value)
    return out

def physical_work(report,records):
    dims=(16448,3072,16000,12288)
    out={}
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        heads=mac=byte_total=F(0)
        for c,record in enumerate(records):
            for leaf,mass in zip(record["leaves"],report["laws"][law]["leaf_probabilities"][c]):
                depth,path=leaf["depth"],leaf["path"]
                indices=list(range(4));work=12288+16*sum(dims)+110
                if depth:
                    branch=2*path[0]+int(path[1]==1)
                    indices.append(4+9*branch);work+=16*dims[path[0]]+1920+110
                    if depth==2:
                        indices.append(5+9*branch+2*path[2]+int(path[3]==1))
                        work+=16*dims[path[2]]
                probability=fraction(mass)/8
                heads+=probability*(4+depth);mac+=probability*work
                byte_total+=probability*sum(record["payload_storage"][i]["bytes"] for i in indices)
        out[law]=dict(expected_head_calls=pair(heads),expected_linear_MAC=pair(mac),
            expected_cumulative_emitted_bytes=pair(byte_total),
            measured_wall_time_equivalence_claimed=False,
            new_physical_cost_gate_not_silently_enabled=True)
    return out

def actual_endpoint(label,model,checkpoint_pin,layout_pin,edit,seed,anchor,modules,core,path_api,runtime,
                    PathCapture,policy_proof=None):
    family,tree_api,assessment=(modules[k] for k in ("common_actual_family","neural_media_tree","actual_ndu_assessment"))
    torch,media,codec=(modules[k] for k in ("torch","neural_media_model","neural_media_codecs"))
    cohort,archives,records,media_bytes,path_proofs,shared=[],[],[],[],[],{}
    scope=family.fresh_scope()
    for context,packet in enumerate(seed["packets"]):
        runtime.check();runtime.progress.update(stage="actual_full_tree",label=label,context=context)
        capture=family.Capture(model,media,codec)
        try:
            with torch.inference_mode(),capture:
                same_wrapper(model,media,torch)
                actual=tree_api.build_tree_text_memory(capture,packet["embedding"],packet["mask"],shared)
                tree_api.evaluate_tree(actual,packet["targets"])
            raw,record=family.archive_tree(actual,capture,tree_api,packet,checkpoint_pin["sha256"])
            need(len(raw)<=2<<20,"original whole context archive bound")
            pin=runtime.write("trees/"+label+"/train/"+format(context,"02d")+".zip",raw)
            archives.append(pin);records.append(record)
            members=dict(capture.members());media_bytes.append(members)
            reduced=assessment.snapshot(actual,packet["video_id"],runtime.check,scope)
            cohort.append(reduced)
            if label=="zero":
                expected=runtime.spec["anchor"]["archives"][context]
                need((len(raw),sha(raw))==(expected["bytes"],expected["sha256"]),
                     "fresh current-zero entire archive equals actual N7")
            path_proofs.extend(verify_paths(label,model,packet,context,record,members,modules,path_api,runtime,PathCapture))
            del actual,raw
        except BaseException as failure:
            try:
                runtime.write("failure/full-"+label+"-"+format(context,"02d")+".zip",
                    family.zip_bytes([("FAILURE.json",canonical(dict(error=str(failure),calls=capture.calls,
                        counts=capture.counts,complete=False)))] + capture.members()),reserve=True)
            except Exception as publication_error:
                runtime.progress["full_tree_prefix_publication_error"]=str(publication_error)
            raise
        del capture;gc.collect()
    need(len(path_proofs)==72,"all fixed target-free path validations")
    floors=[[fraction(p) for p in row] for row in seed["floors"]]
    report=assessment.assess(cohort,modules["empirical_entropic_interval"],runtime.check,scope,floors)
    need(scope["snapshot_count"]==8 and scope["reconstructed_node_laws"]==72 and
         scope["cohort_assessments"]==scope["legacy_enclosures"]==1 and
         scope["exact_quality_rows"]==96 and scope["inverse_calls"]<=240 and
         scope["inverse_comparisons"]==80*scope["inverse_calls"],"same bounded full assessment")
    report_pin=runtime.json("assessments/"+label+".json",report)
    paths_pin=runtime.json("paths/"+label+"/SUMMARY.json",dict(schema="N8.current-target-free-path-family.v1",
        cases=path_proofs,complete=True,all_emissions_byte_equal=True,
        no_targets_inside_path_calls=True,deterministic_route_coverage_not_random_sampling=True))
    if label=="zero":
        need(canonical(report)==anchor["assessment_raw"],"fresh zero entire actual assessment equals N7")
        all96=all(report["laws"][law]["all_original32_quality_floors_pass"] for law in report["laws"])
        need(all96 and not report["incomplete_paths"] and not report["domain_failures"],"current eligible zero")
        guard=dict(schema="N8.current-zero-whole-archive-guard.v1",passed=True,
            all8_archives_byte_equal=True,all608_raw_payloads_byte_equal=True,
            all584_Q32_exact=True,all_states_laws_public_graph_equal=True)
        gate=dict(schema="N8.current-zero-eligibility.v1",scientific_eligible=True,
            original96_pass=True,expected_fees=expected_fees(report),
            objectives={p:report["laws"]["legacy_hamilton16"]["profiles"][p]["interval"] for p in
                        ("mean","recursive_mean_variance","implicit_cubic_q8over9")},
            actual_current_zero=True,original_theta0_radius_unchanged=True,
            new_count_event_claimed=False)
    else:
        guard=core.validate_full_generator(anchor["records"],records,anchor["media"],media_bytes,
                                          policy_proof,checkpoint_pin["sha256"])
        gate=core.actual_dynamic_gate(report,seed["floors"],anchor["summary"]["expected_fees"],
                                      guard,edit,policy_proof)
    guard_pin=runtime.json("guards/"+label+".json",guard)
    endpoint=dict(schema="N8.actual-shared-policy-endpoint.v1",label=label,checkpoint=checkpoint_pin,
        layout=layout_pin,edit=edit,gate=gate,assessment=report_pin,paths=paths_pin,guard=guard_pin,
        archives=archives,actual_wrapper="I100",assessment_counters=scope,
        expected_physical_work_by_law=physical_work(report,records),
        no_test_time_targets=True,strict_gain_claimed_by_eligibility=False,independent_cold_pending=True)
    pin=runtime.json("endpoints/"+label+".json",endpoint)
    del cohort,records,media_bytes;gc.collect()
    return dict(endpoint=endpoint,pin=pin)


def select_common_pool(candidates):
    eligible=[r for r in candidates if r.get("actual") and r["actual"]["endpoint"]["gate"]["scientific_eligible"]]
    need(any(r["label"]=="zero" for r in eligible),"fresh actually admissible zero is in the common pool")
    gate=lambda r:r["actual"]["endpoint"]["gate"]
    interval=lambda r,p:tuple(fraction(v) for v in gate(r)["objectives"][p])
    for row in eligible:
        need(interval(row,"mean")[0]==interval(row,"mean")[1],"same exact arithmetic mean objective")
    best_mean=max(interval(r,"mean")[0] for r in eligible)
    mean_ties=[r for r in eligible if interval(r,"mean")[0]==best_mean]
    mean=sorted(mean_ties,key=lambda r:r["label"])[0]
    ndu=sorted(eligible,key=lambda r:(-interval(r,"implicit_cubic_q8over9")[0],r["label"]))[0]
    resource_choice=sorted(eligible,key=lambda r:(fraction(gate(r)["expected_fees"]["legacy_hamilton16"]),r["label"]))[0]
    zero=next(r for r in eligible if r["label"]=="zero")
    nb=interval(ndu,"implicit_cubic_q8over9")
    zb=interval(zero,"implicit_cubic_q8over9")
    advantage=nb[0]-max(interval(r,"implicit_cubic_q8over9")[1] for r in mean_ties)
    all_realized=all(r.get("status")=="evaluated" for r in candidates if r["label"]!="zero")
    selected={"mean":mean["label"],"ndu":ndu["label"],"resource":resource_choice["label"]}
    # Equality of a checkpoint is an exact tie; otherwise require disjoint enclosures.
    ck=lambda r:r["actual"]["endpoint"]["checkpoint"]["sha256"]
    certified=all(ck(r)==ck(ndu) or nb[0]>interval(r,"implicit_cubic_q8over9")[1]
                  for r in eligible)
    return dict(schema="N8.frozen-observed-common-pool-selection.v1",selected=selected,
        eligible_labels=[r["label"] for r in eligible],whole_mean_maximizer_set=[r["label"] for r in mean_ties],
        all_fixed_target_shared_F32_realizations_completed=all_realized,
        NDU_selected_global_within_observed_pool_interval_certified=certified,
        selected_NDU_minus_current_zero_interval=[pair(nb[0]-zb[1]),pair(nb[1]-zb[0])],
        strict_current_NDU_quantized_improvement=nb[0]>zb[1],
        strict_current_NDU_more_than_original_Q32_step=nb[0]-zb[1]>F(1,1<<32),
        NDU_over_entire_observed_mean_maximizer_set_lower=pair(advantage),
        observed_finite_pool_strict_NDU_preference=advantage>0,
        complete_realized_menu_strict_NDU_advantage=all_realized and advantage>F(1,1<<32),
        absent_strong_target_failure_must_not_be_hidden=True,
        successful_global_mean_optimizer_or_all_theta_optimality_claimed=False,
        resource_objective_is_original_expected_fee=True,independent_cold_required=True,
        heldout_or_adoption=False)

def warm(spec,runtime,modules,core,path_api,seed,bank_pin):
    family,media,torch=(modules[k] for k in ("common_actual_family","neural_media_model","torch"))
    family.configure(runtime)
    PathCapture=path_capture_class(family,runtime)
    with runtime.phase("current_anchor","complete actual N7 and exact original-radius remainder"):
        anchor=current_anchor(spec,runtime,seed,core)
    candidates=[]
    zero_checkpoint=runtime.write("checkpoints/zero.f32le",anchor["raw"])
    zero_layout=runtime.json("checkpoints/zero.layout.json",anchor["layout"])
    zero_edit=dict(schema="N8.actual-current-zero-edit.v1",actual_original_L2_squared=pair(anchor["squared"]),
        original_radius_pass=anchor["squared"]<=F(1,64),all_generator_words_byte_exact=True,
        checkpoint_sha256=core.BASE,original_theta0_sha256=core.ORIGIN,changed_words=0)
    zero_model=media.from_checkpoint(anchor["raw"],anchor["layout"])
    with runtime.phase("current_zero_and_target_free","current8 full trees plus all72 fixed target-free paths"):
        actual=actual_endpoint("zero",zero_model,zero_checkpoint,zero_layout,zero_edit,seed,anchor,
                               modules,core,path_api,runtime,PathCapture)
    candidates.append(dict(label="zero",status="evaluated",actual=actual,known_current_control=True))
    del zero_model;gc.collect()
    with runtime.phase("fixed_shared_policy_proposals","one isolated child; fixedJ/A/B/R once each"):
        numeric,child_exit=isolated_proposals(spec,runtime,anchor,core)
    for item in numeric:
        row=item["row"];label=row["label"]
        attempt=dict(label=label,numerical_source=item["source"],status=row["status"],
                     actual=None,actual_original96_pass_claimed=False)
        model=None
        try:
            report=row.get("solver_report")
            if report is None or not report["success"]:
                attempt["reason"]="fixed numerical target not realized; no zero substitute and no retry"
            else:
                plan=item["plan"]
                expected=next(x for x in core.FROZEN_TARGETS if x[0]==label)
                need(plan is not None and plan["label"]==label and
                     plan["root_event"]==list(expected[1]) and plan["child_event"]==list(expected[2]),
                     "exact frozen child target plan")
                cells=[]
                for n,node in enumerate(anchor["nodes"]):
                    event=expected[1] if node["node"]==0 else expected[2]
                    wanted=core.count_transfer(node["anchor_counts"],event)
                    need(tuple(row["target_counts"][n])==tuple(plan["cells"][n]["counts"])==wanted,
                         "all72 target counts exactly match frozen original event menu")
                    cells.append(dict(counts=wanted))
                target=dict(label=label,cells=cells)
                with runtime.phase("F32_"+label,"one real original-policy-word write, no backoff"):
                    candidate_raw,edit=core.write_policy_checkpoint(anchor["raw"],seed["origin_raw"],
                        anchor["layout"],report["policy"],runtime.check)
                    layout=dict(anchor["layout"],sha256=sha(candidate_raw))
                    checkpoint_pin=runtime.write("checkpoints/"+label+".f32le",candidate_raw)
                    layout_pin=runtime.json("checkpoints/"+label+".layout.json",layout)
                    edit_pin=runtime.json("checkpoints/"+label+".edit.json",edit)
                    attempt["proposed_checkpoint"]=checkpoint_pin
                    attempt["proposed_layout"]=layout_pin;attempt["proposed_edit"]=edit_pin
                    model=media.from_checkpoint(candidate_raw,layout)
                with runtime.phase("actual_actor_"+label,"all72 original-state native F32 actor calls"):
                    observed,actor_pin=cached_actor(model,anchor,target,modules,runtime,core,label)
                attempt["actual_actor"]=actor_pin
                if not observed["passed"]:
                    attempt.update(status="actual_count_target_rejected",
                        reason="the once-rounded actual F32 checkpoint did not realize every frozen count target")
                else:
                    with runtime.phase("actual96_and_paths_"+label,"all8 fresh full trees, original96 and72 target-free paths"):
                        actual=actual_endpoint(label,model,checkpoint_pin,layout_pin,edit,seed,anchor,
                            modules,core,path_api,runtime,PathCapture,observed)
                    attempt.update(status="evaluated",actual=actual,
                        actual_original96_pass_claimed=actual["endpoint"]["gate"]["original96_pass"],
                        reason="complete actual fixed proposal retained whether eligible or rejected")
        except BudgetStop:
            raise
        except Exception as failure:
            attempt.update(status="actual_proposal_exception",error=dict(type=type(failure).__name__,
                message=str(failure),traceback=traceback.format_exc()[-16000:]),
                reason="fixed proposal failed; original checkpoint/artifact/call prefix retained; no replacement")
        finally:
            if model is not None:
                del model
            gc.collect()
        attempt_pin=runtime.json("attempts/"+label+".json",attempt)
        candidates.append(dict(attempt,attempt_file=attempt_pin))
    need([r["label"] for r in candidates]==["zero"]+list(LABELS),"complete common pool including every failed target")
    selection=select_common_pool(candidates)
    selection_pin=runtime.json("TRAIN_SELECTION_FROZEN.json",selection)
    return dict(schema="N8.actual-dynamic-policy-family.v1",status="complete_fixed_family_pending_independent_cold",
        current_anchor=anchor["admission"],same_seed_checkpoint_sha256=core.BASE,
        original_theta0_sha256=core.ORIGIN,bank_admission=bank_pin,candidates=candidates,
        solver_child=child_exit,selection=selection,selection_file=selection_pin,
        original96_and_radius_unchanged=True,old_fixed_policy_count_gate_claimed=False,
        target_free_path_native_checks_completed=len(PATH_RECORDS),
        no_targets_inside_path_generation=True,prior_quality_used_only_for_supervised_proposal_and_evaluation=True,
        exact_physical_law="legacy_hamilton16",new_VJP=0,new_raw_encoder_forward=0,
        heldout_contexts=0,training_contexts=8,automatic_adoption=False,global_optimum_claimed=False,
        successful_strong_mean_optimization_not_assumed_when_target_failed=True,
        new_task_utility_or_fee_rescaling_performed=False,independent_cold_pass_claimed=False)


def publish(runtime,modules,result,status,error,input_sha,code):
    runtime.publishing=True
    signal.setitimer(signal.ITIMER_REAL,max(0.01,runtime.budget["publish_wall"]-(time.monotonic()-START)))
    actual=modules["common_actual_family"].COUNTS if modules else {}
    bank=runtime.progress.get("bank_admission_decode_counts",{})
    full_caps=dict(model_initial=40,model_advance=320,model_policy=648,model_head=3040,
        codec_emit=3040,codec_decode=3040,codec_feedback=3040,codec_quality=3040)
    for key,limit in full_caps.items():
        need(0<=actual.get(key+"_returned",0)<=actual.get(key+"_entered",0)<=limit,
             "whole bounded full-tree plus cached-actor count:"+key)
    for key,limit in PATH_CAPS.items():
        need(0<=PATH_COUNTS.get(key+"_returned",0)<=PATH_COUNTS.get(key+"_entered",0)<=limit,
             "whole bounded target-free path count:"+key)
    heads=actual.get("model_head_entered",0)+PATH_COUNTS.get("model_head_entered",0)
    decodes=bank.get("entered",0)+actual.get("codec_decode_entered",0)+PATH_COUNTS.get("codec_decode_entered",0)
    need(heads<=4960 and decodes<=5024 and PATH_COUNTS.get("codec_quality_entered",0)==0,
         "all whole-family model and codec work caps, including bank admission")
    counts=runtime.json("ACTUAL_OPERATION_COUNTS.json",dict(schema="N8.actual-whole-job-operation-counts.v1",
        full_tree_and_cached_actor=actual,target_free_paths=PATH_COUNTS,bank_admission_decode=bank,
        solver_child=CHILD_PROGRESS,total_model_head_entered=heads,total_codec_decode_entered=decodes,
        total_model_head_returned=actual.get("model_head_returned",0)+PATH_COUNTS.get("model_head_returned",0),
        total_codec_decode_returned=bank.get("returned",0)+actual.get("codec_decode_returned",0)+PATH_COUNTS.get("codec_decode_returned",0),
        completed_target_free_paths=len(PATH_RECORDS),all_entered_returned_include_failed_prefix=True,
        all_solver_and_constructor_and_verification_CPU_in_same_cgroup=True,
        model_parameter_loads_not_mislabeled_as_head_forwards=True,raw_encoder_forwards=0,new_VJP=0,
        exact_physical_law="legacy_hamilton16",heldout_contexts=0))
    timing=runtime.json("RUNTIME.json",dict(schema="N8.dynamic-policy-native-runtime.v1",
        whole_cgroup_CPU_seconds=runtime.cpu(),wall_seconds_since_bootstrap_entry=time.monotonic()-START,
        process_CPU_seconds=time.process_time(),
        child_rusage_CPU_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
                                resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        peak_parent_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        full_explicit_input_read_calls=runtime.read_calls,full_explicit_input_bytes_read=runtime.input_bytes,
        budget=runtime.budget,phases=runtime.phases,progress=runtime.progress,
        observation_time="before final RESULT/MANIFEST; not final H terminal cost",
        final_native_CPU_seconds=None,final_native_wall_seconds=None,
        final_unexposed_cost_numbers_must_not_be_invented=True))
    r=runtime.json("RESULT.json",dict(schema=SCHEMA+".result",status=status,exit_code=code,
        input_sha256=input_sha,error=error,result=result,operation_counts=counts,runtime=timing))
    m=runtime.json("MANIFEST.json",dict(schema=SCHEMA+".manifest",functional_complete=status=="complete",
        original_exit_code=code,files=list(runtime.files),payload_bytes=runtime.output_bytes,result=r,
        failed_original_prefix_retention_attempted=True,forced_process_termination_may_prevent_publication=True,
        scientific_success_requires_actual_guards_and_separate_cold=True,
        complete_profile_comparison_is_not_global_mean_or_NDU_optimality=True,automatic_adoption=False))
    print(canonical(dict(status=status,result=r,manifest=m)).decode().strip(),flush=True)

def main():
    global START
    parser=argparse.ArgumentParser();parser.add_argument("--input",required=True);parser.add_argument("--input-sha256",required=True)
    args=parser.parse_args();runtime=None;modules={};result=None;error=None;status="failed";code=1
    def alarm(_signal,_frame): raise BudgetStop("fixed original whole warm CPU/wall boundary")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    try:
        need(Path(args.input)==ROOT/"INPUT.json" and Path(__file__).resolve()==ROOT/"source"/"run_dynamic_policy.py",
             "one new fixed dynamic-policy task and entrypoint")
        raw=regular(args.input,262144);need(sha(raw)==args.input_sha256,"whole frozen INPUT")
        spec=parse(raw)
        need(spec["schema"]==SCHEMA and spec["phase"]=="warm" and spec["task_root"]==str(ROOT) and
             spec["output_root"]==str(ROOT/"actual_one") and spec["cpu_affinity"]==[5] and spec["event_plan"]==PLAN,
             "fixed once-only N8 qualification contract")
        boot_raw=regular(ROOT/"ROOT_BOOTSTRAP.json",262144);boot=parse(boot_raw)
        need(boot["input_sha256"]==args.input_sha256 and boot["source_pins"]==spec["event_sources"] and
             boot["new_files"]==5 and boot["syntax_only_compiles"]==26 and
             type(boot["bootstrap_start_monotonic"]) is float and math.isfinite(boot["bootstrap_start_monotonic"]) and
             0<boot["bootstrap_start_monotonic"]<=START,
             "actual metadata/syntax/clock admission, not an anticipated receipt")
        START=boot["bootstrap_start_monotonic"]
        old_pin=spec["sources"]["run_common_theta.py"]
        need(Path(old_pin["path"])==OLD_ROOT/"source"/"run_common_theta.py","unchanged original runtime source")
        original=pin_read(old_pin)
        R=library("N8_original_runtime_library",original,old_pin["path"]);R.START=START
        need(spec["budget"]==R.BUDGETS["warm"],"original warm900CPU1200wall, no increase")
        signal.setitimer(signal.ITIMER_REAL,max(0.01,1200-(time.monotonic()-START)))
        resource.setrlimit(resource.RLIMIT_CPU,(930,931));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        class NativeRuntime(R.Runtime):
            def check(self):
                try:
                    super().check()
                except ValueError as failure:
                    raise BudgetStop(str(failure)) from failure
        runtime=NativeRuntime(spec,raw)
        need(runtime.cgroup.name==boot["own_unit"],"same real metadata/native H unit")
        runtime.remember(old_pin["path"],original);runtime.remember(ROOT/"ROOT_BOOTSTRAP.json",boot_raw)
        R.admit_private_tmp(runtime)
        need(set(spec["event_sources"])=={"dynamic_policy_event_core.py","target_free_path_runtime.py",
             "solve_policy_events.py","run_dynamic_policy.py"},"four closed new source modules")
        bodies={}
        for name,pin in spec["event_sources"].items():
            need(Path(pin["path"])==ROOT/"source"/name,"new private module path")
            bodies[name]=runtime.read_pin(pin)
        core=library("dynamic_policy_event_core",bodies["dynamic_policy_event_core.py"],ROOT/"source"/"dynamic_policy_event_core.py")
        path_api=library("target_free_path_runtime",bodies["target_free_path_runtime.py"],ROOT/"source"/"target_free_path_runtime.py")
        need(tuple(x[0] for x in core.FROZEN_TARGETS)==LABELS,"same reviewed J/A/B/R proposal menu")
        modules=load_originals(spec,runtime,R)
        seed,bank_pin=R.admit_with_decode_cost(spec,runtime,modules)
        need(seed["rho_numerator"]==84,"same original thetaF qualification; N7 original-radius budget checked separately")
        result=warm(spec,runtime,modules,core,path_api,seed,bank_pin)
        with runtime.phase("postimages","all complete original input and created evidence identities"):
            runtime.postimages()
        status,code="complete",0
    except BaseException as failure:
        error=dict(type=type(failure).__name__,message=str(failure),traceback=traceback.format_exc()[-16000:])
    finally:
        if runtime is not None:
            try:
                publish(runtime,modules,result,status,error,args.input_sha256,code)
            except BaseException as failure:
                print(json.dumps(dict(publication_failed=str(failure),original_exit=code,
                    original_failed_prefix_must_be_retained=True)),flush=True);code=code or 1
        else:
            print(json.dumps(dict(admission_failed_before_output=True,error=error)),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code

if __name__=="__main__":
    raise SystemExit(main())
