"""Final endpoint/cost audit only. No graph, candidate, or existing verifier imports."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
import hashlib,json,sys,time
ROOT=Path(__file__).resolve().parents[2]
ANALYSIS=ROOT/"analysis"
BASE=ROOT/"prior/PFT_HCSN_Async_Prepared_Source_V1"
def need(x,msg):
    if not x:raise AssertionError(msg)
def read(p):return json.loads(p.read_text())
def ident(p):
    b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def pair(x):
    need(type(x)is list and len(x)==2 and all(type(v)is str for v in x),"rational pair")
    v=F(int(x[0]),int(x[1]));need([str(v.numerator),str(v.denominator)]==x,"canonical fraction");return v
def iv(x):
    v=tuple(map(pair,x));need(len(v)==2 and v[0]<=v[1],"ordered interval");return v
def enc(x):return [str(x.numerator),str(x.denominator)]
def dec(x):
    with localcontext()as c:c.prec=40;return str(Decimal(x.numerator)/Decimal(x.denominator))
def residual(A,target,values):
    out=[]
    for row in A:
        lo=hi=F(0)
        for a,y,(left,right)in zip(row,target,values):
            x,z=a*(y-right),a*(y-left);lo+=min(x,z);hi+=max(x,z)
        out.append((lo,hi))
    return out
def norm(ivs):return max(max(abs(a),abs(b))for a,b in ivs)

def review(folder,resultname,scriptname,method,expected_sha):
    p=ANALYSIS/folder;data=read(p/"result"/resultname);freeze=read(p/"SOURCE_FREEZE.json");cost=read(p/"result/OPERATOR_COST.json")
    need(ident(p/"result"/resultname)["sha256"]==expected_sha,"fixed result hash")
    for role,name in (("script",scriptname),("protocol","PROTOCOL.md"),("operator","run_once.py")):
        need(ident(p/name)==freeze[role],"source freeze "+role)
    need(data["sources_before"]==data["sources_after"]==freeze["dependencies"],"unchanged dependency binding")
    for name,want in freeze["dependencies"].items():need(ident(Path(name))==want,"dependency identity "+name)
    for name,want in cost["artifact_identities"].items():need(ident(p/"result"/name)==want,"artifact hash "+name)
    need(cost["exit_code"]==0 and cost["timed_out"]is False and cost["automatic_retries"]==0,"complete no-retry exit")
    need(abs(cost["child_cpu_total_seconds"]-cost["child_cpu_user_seconds"]-cost["child_cpu_system_seconds"])<1e-9,"complete CPU sum")
    need(data["source_unchanged"]is True and data["status"]=="passed"and data["goal_success"]is True and not data["errors"],"result success")
    need(data["target"]=="clean_d2"and data["new_graph_q_evaluations"]==data["old_async_runs"]==data["old_inverse_solver_calls"]==data["truth_files_read"]==0,"fixed target/scope")
    design=read(BASE/"fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json")
    A=[[F(x)for x in row]for row in design["preconditioner"]]
    targets=read(BASE/"TARGETS_ORIGINAL.json")["targets"];t=[r for r in targets if r["name"]=="clean_d2"]
    need(len(t)==1,"single target");target=list(map(F,t[0]["target"]))
    qproof=read(ANALYSIS/"q_binary_recheck/result/BINARY_Q_RESULT.json")
    need(pair(qproof["q_exact_upper"])<F(3,10),"common proved q")
    if method=="structured_candidate":
        gate=data["final_gate"];state=list(map(pair,data["candidate"]["stored_grid_point"]))
        values=list(map(iv,gate["observation_intervals"]));saved=pair(gate["root_distance_upper"])
        tolerance=pair(gate["tolerance"]);bits=gate["same_grid_bits"];strict_calls=1
        need(gate["passed"]is gate["same_box"]is True,"structured gate flags")
        need(data["new_strict_point_attempts"]==data["new_strict_point_returns"]==1,"one strict call")
    else:
        state=list(map(pair,data["final_state"]));values=list(map(iv,data["final_observation_intervals"]))
        saved=pair(data["final_root_distance_upper"]);tolerance=pair(data["tolerance"]);bits=data["same_grid_bits"];strict_calls=2
        need(data["strict_point_attempts"]==data["strict_point_returns"]==2 and data["updates_attempted"]==data["updates_completed"]==2,"two sync calls/updates")
        need(state==list(map(pair,data["trace"][-1]["state"])),"final trace state")
    need(len(state)==len(values)==7 and bits==48 and tolerance==F(1,10**10),"common endpoint schema")
    need(max(map(abs,state))<=F(1,10**5),"final stored box")
    need(all((x*2**48).denominator==1 for x in state),"exact 48-bit grid")
    observer=data["strict_observer"];last=observer["points"][-1]
    need(observer["counts"]["point_attempted"]==observer["counts"]["point_returned"]==strict_calls and len(observer["points"])==strict_calls,"observer count binding")
    need(last["status"]=="completed"and last["point_returned"]is True and last["selected_intervals_decoded"]==7,"final observer completed")
    need(state==list(map(F,last["exact_decimal_input"])),"strict observer used exact stored point")
    intervals=residual(A,target,values);r=norm(intervals);posterior=r/(1-F(3,10))
    need(posterior==saved<=tolerance,"exact original-A posterior")
    if method=="structured_candidate":
        need(intervals==list(map(iv,gate["transformed_intervals"]))and r==pair(gate["transformed_residual_upper"]),"structured residual binding")
    else:
        need(intervals==list(map(iv,data["trace"][-1]["transformed_intervals"]))and posterior==pair(data["trace"][-1]["root_distance_upper"]),"sync residual binding")
    return dict(method=method,status="passed",state=[enc(x)for x in state],posterior=enc(posterior),
                posterior_diagnostic=dec(posterior),tolerance=enc(tolerance),strict_calls=strict_calls,
                result_identity=ident(p/"result"/resultname),freeze_identity=ident(p/"SOURCE_FREEZE.json"),
                cost_identity=ident(p/"result/OPERATOR_COST.json"),complete_child_cpu_seconds=cost["child_cpu_total_seconds"],
                complete_child_wall_seconds=cost["wall_seconds"],peak_rss_kib=cost["child_peak_rss_kib"],
                parent_cpu_separate=cost["parent_cpu_seconds_before_receipt"],
                final_box_and_grid_passed=True,dependencies_checked=len(freeze["dependencies"]),final_observations_checked=7)

def run():
    structured=review("structured_inverse","STRUCTURED_RESULT.json","solve_clean_d2.py","structured_candidate",
                      "2e72e9053c6851e1af21751af989502ed3783ed6262dbc6a0c15680723720cb5")
    sync=review("synchronous_inverse","SYNC_RESULT.json","solve_clean_d2_sync.py","synchronous_fixed_A",
                "78c91cef8104cf3749f372b4b1e3f8527fb0d64487c1ff76ce9730be9fd656fe")
    comparison=read(ANALYSIS/"local_method_comparison.json")
    for name,source in comparison["source_identities"].items():
        need(ident(Path(source["path"]))=={k:source[k]for k in("bytes","sha256")},"comparison source "+name)
    methods={x["method"]:x for x in comparison["methods"]}
    for row in (structured,sync):
        m=methods[row["method"]]
        need(m["posterior"]==row["posterior"]and m["strict_point_calls"]==row["strict_calls"],"comparison endpoint")
        need(m["child_cpu_seconds"]==row["complete_child_cpu_seconds"]and m["child_wall_seconds"]==row["complete_child_wall_seconds"]and m["peak_rss_kib"]==row["peak_rss_kib"],"comparison full cost")
    need(structured["complete_child_cpu_seconds"]>sync["complete_child_cpu_seconds"],"synchronous faster in this run")
    ratio=structured["complete_child_cpu_seconds"]/sync["complete_child_cpu_seconds"]
    need(abs(ratio-comparison["structured_to_sync_cpu_ratio_single_observation"])<1e-12,"CPU ratio")
    need(comparison["new_graph_evaluations"]==0 and comparison["cross_hardware_cloud_speed_ratio_computed"]is False,"comparison scope")
    rows={r["method"]:r for r in (structured,sync)}
    trajectory=read(ROOT/"hcsn_local_v2/pft971240_hcsn_async_cells_v1/result/CORE_TRAJECTORY.json")
    rows["asynchronous_local_recheck"]=dict(state=trajectory["final_state"],posterior=trajectory["diagnostics"][-1]["posterior_root_distance_upper"])
    for record in comparison["endpoint_pairwise_consistency"]:
        a,b=(rows[n]for n in record["methods"])
        distance=max(abs(pair(x)-pair(y))for x,y in zip(a["state"],b["state"]))
        bound=pair(a["posterior"])+pair(b["posterior"])
        need(distance==pair(record["exact_stored_distance"])and distance<=bound and record["within_sum_of_root_bounds"]is True,"pairwise endpoint consistency")
    return dict(status="passed",methods=[structured,sync],comparison_identity=ident(ANALYSIS/"local_method_comparison.json"),
                comparison_sources_checked=len(comparison["source_identities"]),
                structured_to_sync_cpu_ratio_single_run=ratio,
                conclusion="Both final endpoints pass. Synchronous fixed-A uses less complete-child CPU in this one run; no overall structured-method superiority.",
                retained_scope="One fixed 7D analytic HCSN target; no general LLM or physical distributed speed claim.",
                new_graph_calls=0,new_candidate_calls=0,old_tests_rerun=0)
start,cpu=time.perf_counter(),time.process_time()
try:report=run()
except Exception as exc:report=dict(status="failed",error_type=type(exc).__name__,error=str(exc))
report.update(schema="hepta.hcsn.method-endpoint-independent-review.v1",reviewer_identity=ident(Path(__file__)),
              wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
Path(__file__).with_name("ENDPOINT_REVIEW.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
print(json.dumps({k:v for k,v in report.items()if k in("status","error","error_type","structured_to_sync_cpu_ratio_single_run")}))
if report["status"]=="passed":
    print(json.dumps([{k:r[k]for k in("method","posterior_diagnostic","complete_child_cpu_seconds","strict_calls")}for r in report["methods"]]))
sys.exit(0 if report["status"]=="passed"else 1)


