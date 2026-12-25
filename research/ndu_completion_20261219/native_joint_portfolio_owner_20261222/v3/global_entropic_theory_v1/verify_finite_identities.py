import hashlib,json,os,pathlib,resource,sys,time
from fractions import Fraction as F
BASE=pathlib.Path(sys.argv[1]);START=time.perf_counter_ns();CPU=time.process_time_ns()
def stamp():return (time.perf_counter_ns(),time.process_time_ns())
def cost(s):return dict(wall_ns=time.perf_counter_ns()-s[0],process_cpu_ns=time.process_time_ns()-s[1],max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
def enc(x):
    if isinstance(x,F):return dict(numerator_hex=hex(x.numerator),denominator_hex=hex(x.denominator))
    if isinstance(x,dict):return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [enc(v) for v in x]
    return x
def need(v,msg):
    if not v:raise AssertionError(msg)
def read(name):return (BASE/name).read_bytes()
def emit(name,value):
    raw=(json.dumps(enc(value),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<1048576,"bounded_result")
    with open(BASE/name,"xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return dict(name=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
binding=json.loads(read("FREEZE_BINDING.json"))
for v in binding["files"]:
    raw=read(v["name"]);need(len(raw)==v["bytes"] and hashlib.sha256(raw).hexdigest()==v["sha256"],"frozen_bytes")
sources=json.loads(read("SOURCE_READBACK.json"))["sources"]
def sourcecheck():
    for s in sources:
        raw=s["content"].encode()
        need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==s["git_blob"],"commit_blob_binding")
        if s["local_read"]:
            actual=pathlib.Path(s["local_read"]["path"]).read_bytes()
            need(actual==raw and hashlib.sha256(actual).hexdigest()==s["local_read"]["sha256"],"original_ROG_source_bytes")
sourcecheck();results=[]
def run(name,fn):
    start=stamp()
    try:value=enc(fn());entry=dict(name=name,passed=True,details=value)
    except Exception as ex:entry=dict(name=name,passed=False,error=type(ex).__name__+":"+str(ex))
    entry["cost"]=cost(start);results.append(entry)
def budget():
    rows=[dict(depth=d,remaining=351232-3584-8704*d,rank=3-d) for d in range(3)]
    need([v["remaining"] for v in rows]==[347648,338944,330240],"registered_budget_layers")
    for v in rows:need(v["remaining"]>=330240 and (v["depth"]<2)==(v["remaining"]>=338944),"paid_emit_reserve")
    legal=F(-1,2);need(max([legal])==legal and max([legal,F(0)])==0,"free_stop_changes_problem")
    return dict(rows=rows,remaining_after_emit=[v["remaining"]-330240 for v in rows],paid_only_value=legal,illegal_free_stop_value=F(0))
def frozen_zero():
    stop,late=F(1,4),F(1);frozen=max(stop,F(0));solved=max(stop,late)
    need(frozen==F(1,4) and solved==1 and solved-frozen==F(3,4),"frozen_myopia_counterexample")
    return dict(scope="abstract deterministic sub-DAG; not an execution of MP1",frozen_choice="Emit",solved_choice="Refine",frozen_policy_value=frozen,optimal_value=solved,regret=solved-frozen)
def actual_fixture():
    rewards=[F(-1,2),F(1,2)];frozen=[F(5,4),F(1,4)];true=[F(1,4),F(1,4)]
    combined=[r+v for r,v in zip(rewards,frozen)];correct=[r+v for r,v in zip(rewards,true)]
    need(combined==[F(3,4)]*2 and correct==[F(-1,4),F(3,4)] and sum(correct)/2==F(1,4),"fixture_rational_terms")
    return dict(frozen_combined=combined,true_combined=correct,eta_in_fixture=1,true_Q_text="1/4-log(cosh(1/2))",strict_sign_proof="cosh(x)-1=(exp(x)-1)^2/(2*exp(x))>0 for x>0",transcendental_numerics_executed=False)
def joint_marginals():
    pairs=[(-1,-1),(-1,1),(1,-1),(1,1)];p={x:(F(1,2) if x[0]+x[1]==0 else F(0)) for x in pairs};q={x:F(1,4) for x in pairs}
    marg=lambda law,i: {x:sum(v for pair,v in law.items() if pair[i]==x) for x in [-1,1]}
    need(marg(p,0)==marg(q,0) and marg(p,1)==marg(q,1),"identical_marginals")
    zp=sum(v*F(2)**(-sum(pair)) for pair,v in p.items());zq=sum(v*F(2)**(-sum(pair)) for pair,v in q.items())
    tv=sum(abs(p[x]-q[x]) for x in pairs)/2;need(zp==1 and zq==F(25,16) and tv==F(1,2),"joint_partition_difference")
    return dict(u_exp_eta=2,scope="abstract algebra at eta=log(2); no claim of Native numeric replay",anticorrelated_partition=zp,independent_partition=zq,joint_TV=tv,marginals_equal=True,CE_independent_less_than_anticorrelated=True)
def no_contraction():
    v,w=F(3,8),F(5,8);ratio=abs(v-w)/abs(v-w);need(ratio==1,"noncontractive_witness")
    return dict(deterministic_zero_reward=True,continuations=[v,w],backup_values=[v,w],distance_ratio=ratio,cycle_fixed_points="all finite constants")
def residual_chain():
    values=[F(h,8) for h in range(4)];res=[values[h]-values[h-1] for h in range(1,4)]
    need(res==[F(1,8)]*3 and values[3]==sum(res),"finite_residual_accumulation")
    return dict(horizon=3,true_values=[F(0)]*4,approximate_values=values,residuals=res,root_error=values[3])
def path_tv():
    ds=[F(1,100),F(1,50),F(1,25)];same=F(1)
    for d in ds:same*=1-d
    path=1-same;need(max(ds)<=path<=sum(ds),"coupling_union_bound")
    return dict(per_step_upper=ds,path_coupling_upper=path,union_upper=sum(ds),actual_model_law_error_claimed=False)
def tolerance():
    vals=[0.0,2.0**-42,0.0,0.0,0.0];best=None;selected=None;tau=1e-12
    for i,v in enumerate(vals):
        if best is None or v>best+tau:best=v;selected=i
    need(selected==0 and 0<vals[1]<tau,"positive_gap_can_be_skipped")
    return dict(scope="scalar comparison only; not a Rust test",selected_index=selected,score_hex=[v.hex() for v in vals],threshold_hex=tau.hex(),observed_gap=F.from_float(max(vals)-best))
def nonmonotone():
    children=[F(0),F(1)];greedy=max(children);achieved=-greedy;opt=max(-v for v in children)
    need(achieved==-1 and opt==0,"nonmonotone_recursive_counterexample")
    return dict(child_utilities=children,child_greedy=greedy,root_after_child_greedy=achieved,root_global_optimum=opt)
for name,fn in [("paid_budget",budget),("zero_continuation",frozen_zero),("existing_fixture",actual_fixture),("joint_not_marginals",joint_marginals),("not_a_contraction",no_contraction),("finite_residual_sum",residual_chain),("path_TV_accumulation",path_tv),("selection_tolerance",tolerance),("general_NDU_nonmonotone",nonmonotone)]:run(name,fn)
sourcecheck();need(len(results)==9,"all_predeclared_cases_retained")
out=dict(schema="hepta.native-v3.global-entropic.algebra-checks.v1",source_commit="ca4bf923d0be4ce3679f4a067134b1d0a81513c3",cases=results,all_passed=all(v["passed"] for v in results),original_sources_unchanged=True,new_Rust_tests=0,new_model_calls=0,new_backend_calls=0,new_NPZ_or_USPS_reads=0,scope="Exact finite identities and symbolic counterexample ingredients; not a numerical proof of Rust exp/log error")
meta=emit("ALGEBRA_CHECKS.json",out)
receipt=dict(schema="hepta.native-v3.global-entropic.execution.v1",checks_file=meta,cost_through_checks_write=cost((START,CPU)),cost_scope="per case includes result conversion; total includes source hashes and checks write; excludes H/SSH and later archive",case_count=9,all_passed=out["all_passed"],new_Rust_tests=0,new_model_calls=0,new_backend_calls=0,new_NPZ_or_USPS_reads=0)
exe=emit("EXECUTION.json",receipt)
print(json.dumps(dict(all_passed=out["all_passed"],case_count=9,cost=receipt["cost_through_checks_write"],outputs=[meta,exe],original_sources_unchanged=True,new_Rust_tests=0,new_model_calls=0,new_backend_calls=0),sort_keys=True))
