"""Post-result saved-word review, no candidate imports and no optimizer rerun."""
import argparse,hashlib,json,os,stat,sys,traceback,zipfile
from pathlib import Path
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lp_read_audit_arithmetic import *
from lp_read_audit_flow import flow,decoded
PIN="e9e60b887d892a6dc7864f3a14dd15476aec01449a9088f745775e6183d652dd"
CASES=("shared_public_child_path_mass","globally_coupled_noncount16_optimum",
"conflicting_globals_farkas","positive_stop_hard_completion_infeasible",
"unconstrained_floor_vertex_count16","resource_limit_is_not_proof",
"seal_actor_and_type_rejections","complete_matrix_binding_rejections",
"witness_and_flow_mutation_rejections","positive_lower_and_epsilon_width")
def identity(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def encode(x):
    if isinstance(x,F):return [str(x.numerator),str(x.denominator)]
    if type(x) is dict:return {str(k):encode(a) for k,a in x.items()}
    if type(x) in (tuple,list):return [encode(a) for a in x]
    return x
def save(root,name,obj):
    raw=(json.dumps(encode(obj),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (root/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(raw)
def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    out=args.output.absolute();need(out.resolve()==out and not out.exists(),"New canonical output")
    need(args.archive.resolve()==args.archive and not out.is_relative_to(args.archive.parent),"Output separate")
    os.umask(0o077);out.mkdir(mode=0o700)
    source={n:Path(__file__).with_name(n).read_bytes() for n in
            ("lp_read_audit_main.py","lp_read_audit_flow.py","lp_read_audit_arithmetic.py")}
    for n,raw in source.items():
        with (out/n).open("xb") as f:f.write(raw)
    record=dict(schema="constrained-LP-saved-mathematical-review-v1",passed=False,
        source_written_after_producer_outcome=True,solver_imported_or_executed=False,
        candidate_guard_rejections_reexecuted=False,neural_media_or_real_graphs_read=False,
        source_before={n:identity(r) for n,r in source.items()},cases=[],reads={})
    try:
        raw=args.archive.read_bytes();need(identity(raw)==dict(bytes=956089,sha256=PIN),"Exact original archive")
        record["archive"]=identity(raw)
        import io
        z=zipfile.ZipFile(io.BytesIO(raw));need(len(z.namelist())==len(set(z.namelist()))==368,"Original member count")
        words={n.removeprefix("CHILD_OUTPUT/"):z.read(n) for n in z.namelist() if n.startswith("CHILD_OUTPUT/")}
        need(len(words)==230,"Full230 child originals")
        manifest=json.loads(words["OUTPUT_MANIFEST.json"])
        need(manifest["files"]=={n:identity(w) for n,w in words.items() if n not in ("OUTPUT_MANIFEST.json","TERMINAL.json")},
             "Whole child manifest and hashes")
        need(manifest["bytes"]==sum(i["bytes"] for i in manifest["files"].values()),"Child byte total")
        def get(n):
            record["reads"][n]=identity(words[n]);return json.loads(words[n])
        before=get("SOURCE_IDENTITIES_BEFORE.json");after=get("SOURCE_IDENTITIES_AFTER.json")
        need(before==after and len(before)==117,"Source identities before and after")
        for n,item in before.items():
            need(identity(words["source_before/"+n])=={k:item[k] for k in ("bytes","sha256")},"Saved exact source word")
        summaries={};ends={};baselines={}
        for i,name in enumerate(CASES):
            prefix="cases/%02d_%s/"%(i,name)
            complete=get(prefix+"COMPLETE.json");need(complete["passed"] is True and complete["name"]==name,"Case complete")
            row=dict(case=name,index=i,recorded_complete=complete["result"]);record["cases"].append(row)
            if i==0:
                model=get(prefix+"model.json");saved=get(prefix+"full_path_projection.json")
                row["flow"]=flow(model,saved,identity(words[prefix+"model.json"])["sha256"])
                need(row["flow"]["paths"]==41 and row["flow"]["terminals"]==21,"Shared path counts")
            if i not in (1,2,3,4,5):continue
            model=get(prefix+"model.json");typed=get(prefix+"typed_lp.json");result=get(prefix+"result.json")
            seal=identity(words[prefix+"model.json"])["sha256"]
            need(typed["model_identity"]==seal==result["model_identity"],"Model bindings")
            coefs=coefficient_check(model,typed);row["coefficient_count"]=len(coefs)
            baseline=flow(model,get(prefix+"baseline.json"),seal);baselines[i]=baseline
            need(decoded(result["baseline_metrics"])==baseline["metrics"],"Baseline result metrics")
            bLo=sum(p*coefs[k][0] for k,p in baseline["mass"].items())
            bHi=sum(p*coefs[k][1] for k,p in baseline["mass"].items())
            row["baseline_ce"]=ce_bounds(result["baseline_ce_interval"],bLo,bHi)
            row["endpoints"]={}
            for j,end in enumerate(("lower","upper")):
                original=matrix_check(model,typed,coefs,j)
                reduction=get(prefix+end+"_reduction.json");solver=get(prefix+end+"_solver_original.json")
                lifted=get(prefix+end+"_lift.json")
                answer=reduced_check(original,reduction,solver,lifted)
                need(solver["status"]=={1:"optimal",2:"infeasible",3:"infeasible",4:"optimal",5:"resource_limit"}[i],"Expected endpoint")
                row["endpoints"][end]=answer;ends[i,j]=answer
                if solver["status"]!="optimal":continue
                policy=get(prefix+end+"_continuous_policy.json")
                projected=flow(model,policy["flow"],seal)
                x=v(lifted["original_result"]["primal"])
                for h,ps in projected["occupancy"].items():
                    for a,u in zip(ACTIONS,ps):need(x[typed["variables"].index("x:"+h+":"+a)]==u,"Lifted physical occupancy")
                lo=sum(p*coefs[k][0] for k,p in projected["mass"].items())
                hi=sum(p*coefs[k][1] for k,p in projected["mass"].items())
                need(q(policy["moment"]["lower"])==lo and q(policy["moment"]["upper"])==hi,"Policy moment exact")
                width=max(b-a for a,b in coefs.values())
                need(0<=hi-lo<=width==q(policy["moment"]["coefficient_width"]),"Unit terminal epsilon bound")
                answer["ce"]=ce_bounds(policy["ce_interval"],lo,hi)
                answer["physical"]=projected["metrics"];answer["rows"]=policy["policy"]["rows"]
            summaries[i]=result
            need(result["endpoint_statuses"]==[row["endpoints"][x]["status"] for x in ("lower","upper")],"Summary endpoints")
            if i==5:
                need(result["proof_available"] is False and result["certified_bounds_available"] is False,"Limit not proof")
            if i in (1,4):
                L=max(ends[i,0]["value"],min(a for a,b in coefs.values()));U=ends[i,1]["value"]
                need(L==q(result["moment_lower"]) and U==q(result["moment_upper"]) and L>0,"Positive exact bounds")
                gap=ends[i,1]["value"]-ends[i,0]["value"]
                need(gap==q(result["endpoint_optimum_gap"])<=max(b-a for a,b in coefs.values()),"Optimum endpoint width")
                row["optimum_ce"]=ce_bounds(result["optimum_ce_interval"],L,U)
                need(q(result["regret_upper"])>=negative_log(L)[1]-negative_log(U)[0],"Regret outward bound")

        expected=[[F(29,48),F(1,16),F(1,16),F(1,16),F(5,24)],
                  [F(1,16)]*4+[F(3,4)]]
        need([v(ps) for h,ps in summaries[1]["feasible_policy"]["rows"]]==expected,"Prior hand policy")
        hand=get("cases/01_globally_coupled_noncount16_optimum/hand_expectation.json")
        metrics=decoded(summaries[1]["feasible_policy_metrics"])
        expected_metrics=dict(modal_means=[F(1,3),F(23,48),F(25,32),F(25,32)],
            joint_quality=F(19,64),fee=F(205,768),reward=F(23,768),failure_mass=F(1,3),
            depth_masses=[F(),F(23,48),F(25,48)],explicit_stop_mass=F(23,48),phase_compute_in_fee=False)
        need(metrics==decoded(hand["metrics"])==expected_metrics,"All prior hand metrics")
        need((F(1,3)*32).denominator!=1,"No count16 table can meet text=failure=1/3")
        for j in (0,1):
            need(ends[2,j]["original_witness"]["contradiction"]==F(-1,12),"Hand global Farkas contradiction")
            need(ends[3,j]["original_witness"]["contradiction"]==F(-11),"Positive STOP Farkas contradiction")
            need([v(ps) for h,ps in summaries[4]["feasible_policy"]["rows"]]==[[F(1,16)]*4+[F(3,4)]]*2,"Free floor vertices")
            dp=get("cases/04_unconstrained_floor_vertex_count16/"+("lower" if j==0 else "upper")+"_existing_floor_DP_crosscheck.json")
            need(q(dp["optimum"])==ends[4,j]["value"] and all(ps==[1,1,1,1,12] for h,ps in dp["policy"]["rows"]),
                 "Saved DP endpoint and policy agree; DP not rerun")
        bridge=get("cases/09_positive_lower_and_epsilon_width/positive_bridge.json")
        need(q(bridge["zero_dual_lower"])==0 and q(bridge["minimum_terminal_lower"])>0,"Positive min-leaf bridge")
        policy_m=bridge["policy_moment"]
        need(q(policy_m["upper"])-q(policy_m["lower"])<=q(policy_m["coefficient_width"])==F(1,2**256),
             "Terminal mass epsilon, not horizon epsilon")
        ce_bounds(bridge["coarse_optimum_ce"],q(bridge["minimum_terminal_lower"]),q(policy_m["upper"]))
        rejected=[]
        for name in sorted(words):
            if not name.startswith("cases/"):continue
            item=get(name)
            if name.endswith("_rejection.json"):
                need(item["rejected"] is True and item["type"] in ("ValueError","TypeError")
                     and type(item["trace"]) is str and bool(item["trace"]),"Saved negative-case trace")
                need(name.replace("_rejection.json","_input.json") in words,"Original rejected input retained")
                rejected.append(name)
        need(len(rejected)==18,"Eighteen saved rejection observations")
        record.update(passed=False,groups=10,child_files=230,case_files=sum(n.startswith("cases/") for n in words),
            endpoint_results=10,original_and_reduced_witnesses_checked=16,
            resource_limit_endpoints=2,rejection_observations=18,
            rejection_runtime_behavior_inherited_not_reexecuted=True,
            every_saved_case_JSON_read=True,global_hand_policy=expected,
            global_hand_metrics=expected_metrics,independent_exponential="Taylor201/200 exact bounds",
            independent_logarithm="192 atanh terms plus exact geometric upper remainder",
            full_original_matrix_rebuilt_from_kernels=True,
            pivot_choice_or_iteration_replayed=False,neural_policy_realizability_claimed=False,
            archive_full_outer_verification_separately_owned_by_root=True)
        need(identity(args.archive.read_bytes())==record["archive"],"Original archive unchanged after read")
        record["source_after"]={n:identity(Path(__file__).with_name(n).read_bytes()) for n in source}
        need(record["source_after"]==record["source_before"],"Independent reader source unchanged")
        record["passed"]=True
    except BaseException as error:
        record["passed"]=False
        trace="".join(traceback.TracebackException.from_exception(error,capture_locals=False,
                      max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        with (out/"FIRST_FAILURE.original.txt").open("x") as f:f.write(trace)
        record["failure"]=dict(type=type(error).__name__,trace=trace)
    save(out,"MATHEMATICAL_READ_REVIEW.private.json",record)
    print(json.dumps(dict(passed=record["passed"],groups=len(record["cases"]),
        solver_reexecuted=False,case_files=record.get("case_files"),failure=record.get("failure",{}).get("type")),sort_keys=True))
    return 0 if record["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
