"""Qualification of a new current-episode binary signal. Design only until approved.
No source-DAG policy, world, model, LP, native component or real signal is run.
"""
import argparse, gzip, hashlib, json, math, os, resource, signal, stat, struct
import sys, time, traceback
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ZERO, ONE, TAIL = F(0), F(1), F(1,20)
MAX_BITS, MAX_FILE, MAX_TOTAL = 4096, 1048576, 4194304
COUNT=Counter()
FILES={}
OUT=None
TOTAL=0

def need(ok,label):
    if not ok: raise ValueError(label)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def bounded(value):
    need(type(value) is F and max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=MAX_BITS,
         "bounded exact rational")
    return value

def rbytes(value):
    bounded(value)
    n,d=abs(value.numerator),value.denominator
    a=n.to_bytes(max(1,(n.bit_length()+7)//8),"big")
    b=d.to_bytes(max(1,(d.bit_length()+7)//8),"big")
    return struct.pack(">BII",int(value<0),len(a),len(b))+a+b

def rec(value):
    bounded(value); n=value.numerator<<64; d=value.denominator
    return {"negative":value<0,"numerator_hex":format(abs(value.numerator),"x"),
            "denominator_hex":format(d,"x"),"sha256":hashlib.sha256(rbytes(value)).hexdigest(),
            "Q64":[str(n//d),str(-((-n)//d))]}

def dec(record):
    need(type(record) is dict and type(record.get("negative")) is bool,"record type")
    n,d=int(record["numerator_hex"],16),int(record["denominator_hex"],16)
    need(n>=0 and d>0 and math.gcd(n,d)==1 and not(n==0 and record["negative"]),"canonical rational")
    need(format(n,"x")==record["numerator_hex"] and format(d,"x")==record["denominator_hex"],"canonical hex")
    value=bounded(F(-n if record["negative"] else n,d))
    need(rec(value)==record,"full rational encoding")
    COUNT["source_rational_records_checked"]+=1
    return value

def serial(value):
    if type(value) is F:return rec(value)
    if isinstance(value,dict):return {str(k):serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serial(x) for x in value]
    return value

def encoded(value):
    return (json.dumps(serial(value),sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()

def read_regular(path,identity=None):
    fd=os.open(Path(path),os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=MAX_FILE,"bounded regular input")
        with os.fdopen(fd,"rb",closefd=False) as stream:raw=stream.read(MAX_FILE+1)
        b=os.fstat(fd)
        keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        need(tuple(getattr(a,k) for k in keys)==tuple(getattr(b,k) for k in keys) and len(raw)==a.st_size,
             "complete stable descriptor read")
    finally:os.close(fd)
    if identity is not None:need(pin(raw)=={k:identity[k] for k in ("bytes","sha256")},"input pin "+str(path))
    return raw

def save(name,value):
    global TOTAL
    raw=encoded(value)
    need(len(raw)<=MAX_FILE and TOTAL+len(raw)<=MAX_TOTAL,"output byte limit")
    fd=os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(read_regular(OUT/name)==raw,"output readback")
    TOTAL+=len(raw);FILES[name]=pin(raw)
    return FILES[name]

def phase(label,detail):
    raw=encoded({"phase":label,"detail":detail})
    need(len(raw)<=16384,"phase line bounded")
    fd=os.open(OUT/"PHASES.jsonl",os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
    with os.fdopen(fd,"ab") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())

def decimal_interval(value,places=18):
    scale=10**places
    lo=value.numerator*scale//value.denominator
    hi=-((-value.numerator*scale)//value.denominator)
    def fmt(n):
        return ("-" if n<0 else "")+str(abs(n)//scale)+"."+str(abs(n)%scale).zfill(places)
    return [fmt(lo),fmt(hi)]

def metrics_oracle(atoms,calls,source=False):
    """Two independent CVaR definitions on a finite synthetic distribution."""
    need(type(calls) is int and calls>=1,"deterministic positive integer calls")
    merged={}
    for reward,probability in atoms:
        bounded(reward);bounded(probability)
        need(probability>=0,"probability nonnegative")
        merged[reward]=bounded(merged.get(reward,ZERO)+probability)
    need(sum(merged.values(),ZERO)==ONE,"unit distribution")
    live=[(r,p) for r,p in merged.items() if p>0]
    mean=sum((r*p for r,p in live),ZERO)
    loss_atoms=sorted([(-r,p) for r,p in live],reverse=True)
    remaining=TAIL;tail_sum=ZERO;tail_steps=[]
    for loss,p in loss_atoms:
        take=min(remaining,p)
        tail_sum+=take*loss;remaining-=take
        tail_steps.append({"loss":loss,"probability":p,"tail_mass":take})
        if remaining==0:break
    need(remaining==0,"complete worst tail")
    cvar=bounded(tail_sum/TAIL)
    hinge_records=[]
    for eta in sorted({loss for loss,p in loss_atoms}):
        h=bounded(eta+sum((p*max(loss-eta,ZERO) for loss,p in loss_atoms),ZERO)/TAIL)
        hinge_records.append({"eta":eta,"H":h})
    need(min(x["H"] for x in hinge_records)==cvar,"tail equals support hinge minimum")
    COUNT["source_root_atom_evaluations" if source else "synthetic_distribution_evaluations"]+=1
    COUNT["source_root_hinge_candidates" if source else "synthetic_hinge_candidates"]+=len(hinge_records)
    return {"mean":bounded(mean),"CVaR":cvar,"calls":F(calls),"J":bounded(mean-cvar/4-F(calls,100)),
            "tail_steps":tail_steps,"hinge_candidates":hinge_records}

def bind_source(raws):
    graph_raw=gzip.decompress(raws["source_graph"])
    need(len(graph_raw)<=MAX_FILE,"decompressed graph bound")
    graph=json.loads(graph_raw)
    B=json.loads(raws["source_baselines"])
    Z=json.loads(raws["zero_capacity_result"])
    A=json.loads(raws["all_eta_result"])
    ZP=json.loads(raws["zero_capacity_protocol"])
    need(graph["schema"]=="hepta-secondary-Bellman-source-graph-v1" and len(graph["nodes"])==396,"source graph")
    for name,body in (("BOUND_GRAPH.private.json.gz",raws["source_graph"]),
                      ("BASELINES_AND_SOURCE_BINDING.json",raws["source_baselines"])):
        item=A["artifacts_before_result"][name]
        need(pin(body)=={k:item[k] for k in ("bytes","sha256")},"inherited graph/baseline binding")
    need(pin(graph_raw)==A["artifacts_before_result"]["BOUND_GRAPH.private.json.gz"]["uncompressed"],
         "uncompressed graph identity")
    need(Z["status"]=="completed_exact_qualification" and Z["all_input_and_control_after_pins_passed"] is True and
         Z["source_capacity_zero_verified"] is True,"completed zero capacity context")
    need(all(dec(v)==0 for v in Z["global_capacity_gain_interval"].values()),"exact zero interval")
    need(Z["source"]==pin(raws["zero_capacity_source"]) and Z["protocol"]==pin(raws["zero_capacity_protocol"]),
         "zero source/protocol binding")
    need(Z["inherited_all_eta_result"]==pin(raws["all_eta_result"]),"zero all-eta binding")
    need({k:ZP["inputs"]["common_history_proof"][k] for k in ("bytes","sha256")}==
         pin(raws["history_contract"]),"history contract binding")
    need(B["law"]==Z["law"]==A["law"]=="archived_independent","same secondary law")
    need(B["own_root_SUBMIT0"]==Z["own_root_SUBMIT0"]==A["own_root_SUBMIT0"],"same own-root reference")
    need(B["original_E6_budgets"]==Z["original_E6_budgets"]==A["original_E6_budgets"],"same budgets")
    node=graph["nodes"][0]
    need(node["node"]==0 and node["tick"]==0 and dec(node["fee"])==0,"root identity and zero original fee")
    need(4 in node["legal"] and 5 in node["legal"],"both source terminal actions legal")
    q=dec(node["positive"]);need(TAIL<q<F(1,2),"source q regime")
    atoms=B["own_root_terminal_atoms"]
    need(len(atoms)==2 and all(x["calls"]==1 for x in atoms),"saved root two atoms")
    decoded=[(dec(x["reward"]),dec(x["probability"])) for x in atoms]
    need(dict(decoded)=={F(-1):q,F(1):ONE-q},"q equals source wrong-label root atom")
    root_metrics=metrics_oracle(decoded,1,source=True)
    for key in ("mean","CVaR","calls","J"):
        need(root_metrics[key]==dec(B["own_root_SUBMIT0"][key]),"root metric "+key)
    need(root_metrics["J"]==F(3,4)-2*q-F(1,100),"root closed form")
    budgets={key:dec(B["original_E6_budgets"][key]) for key in ("mean","CVaR","calls")}
    need(budgets["calls"]==7 and budgets["CVaR"]>1,"source budget regime")
    need(root_metrics["mean"]>=budgets["mean"] and root_metrics["CVaR"]<=budgets["CVaR"],"root budgets")
    COUNT["source_graph_JSON_decodes"]+=1;COUNT["source_root_record_inspections"]+=1
    return q,budgets,root_metrics,{"source_graph":pin(raws["source_graph"]),
        "source_baselines":pin(raws["source_baselines"]),"zero_capacity_result":pin(raws["zero_capacity_result"]),
        "zero_capacity_witness_or_dual_recomputed":False,
        "T_K_full_history_contract_inherited":True,
        "source_root_state":node["state"],"q":q,"budgets":budgets,"own_root_metrics":root_metrics}

def frozen_fixtures(q,budgets):
    eps=F(1,1<<20)
    fstar=(budgets["CVaR"]-1)/2
    dstar=5*fstar/8+F(1,200)
    return [
      ("original_root",ZERO,ZERO,ZERO,0,0,True),
      ("independent_bit",F(1,2),F(1,2),ZERO,0,-1,False),
      ("regime_join",ZERO,ONE-TAIL/q,ZERO,0,1,True),
      ("idealized_perfect",ZERO,ONE,ZERO,0,1,True),
      ("strict_gain_boundary",ZERO,dstar/q,fstar,1,0,True),
      ("strict_gain_above",ZERO,(dstar+eps)/q,fstar,1,1,True),
      ("strict_gain_below",ZERO,(dstar-eps)/q,fstar,1,-1,True),
      ("risk_failure",ZERO,F(1,5),budgets["CVaR"]-1+eps,1,1,False)
    ]

def qualify_case(item,q,budgets,root):
    name,a,b,f,k,expected_sign,expected_budget=item
    need(all(type(v) is F for v in (a,b,f)) and 0<=a<=1 and 0<=b<=1 and f>=0 and
         type(k) is int and k>=0,"channel domain")
    e=bounded((1-q)*a+q*(1-b))
    joint=[(0,0,(1-q)*(1-a)),(0,1,(1-q)*a),(1,0,q*(1-b)),(1,1,q*b)]
    need(all(p>=0 for z,s,p in joint) and sum((p for z,s,p in joint),ZERO)==1,"joint distribution")
    need(sum((p for z,s,p in joint if z!=s),ZERO)==e,"independent error aggregation")
    reward_atoms={}
    joint_records=[]
    for z,s,p in joint:
        reward=(ONE if z==s else -ONE)-f
        reward_atoms[reward]=reward_atoms.get(reward,ZERO)+p
        joint_records.append({"Z":z,"S":s,"probability":p,"action":4+s,"reward":reward,"calls":1+k})
    need(reward_atoms=={ONE-f:ONE-e,-ONE-f:e},"two reward aggregation")
    oracle=metrics_oracle(list(reward_atoms.items()),1+k)
    mean=bounded(ONE-2*e-f)
    low_cvar=bounded(f-1+40*e)
    high_cvar=bounded(f+1)
    low_J=bounded(F(5,4)-12*e-5*f/4-F(1+k,100))
    high_J=bounded(F(3,4)-2*e-5*f/4-F(1+k,100))
    low_gain=bounded(F(1,2)+2*q-12*e-5*f/4-F(k,100))
    high_gain=bounded(2*(q-e)-5*f/4-F(k,100))
    active=[]
    if e<=TAIL:active.append(("low",low_cvar,low_J,low_gain))
    if e>=TAIL:active.append(("high",high_cvar,high_J,high_gain))
    need(bool(active),"complete regimes")
    gain=bounded(oracle["J"]-root["J"])
    for label,cvar,j,delta in active:
        need(oracle["mean"]==mean and oracle["CVaR"]==cvar and oracle["J"]==j and gain==delta,
             "piecewise formula "+label)
    M,C,N=budgets["mean"],budgets["CVaR"],budgets["calls"]
    gates={"mean":oracle["mean"]>=M,"CVaR":oracle["CVaR"]<=C,"calls":oracle["calls"]<=N}
    feasible=all(gates.values())
    high_budget=(e>=TAIL and e<=(1-M-f)/2 and f<=C-1 and 0<=k<=6)
    low_budget=(e<=TAIL and e<=(1-M-f)/2 and e<=(C+1-f)/40 and 0<=k<=6)
    high_positive=(e>=TAIL and e<q-5*f/8-F(k,200))
    low_positive=(e<=TAIL and e<(F(1,2)+2*q-5*f/4-F(k,100))/12)
    need(feasible==(high_budget or low_budget),"budget polyhedron equivalence")
    need((gain>0)==(high_positive or low_positive),"strict-gain region equivalence")
    sign=(gain>0)-(gain<0)
    need(sign==expected_sign and feasible==expected_budget,"frozen fixture expected result")
    s=(1-q)*a+q*b
    posterior={"S0":bounded(q*(1-b)/(1-s)) if s<1 else None,
               "S1":bounded(q*b/s) if s>0 else None}
    delta=abs(b-a);improvement=q-e
    need(improvement==q*(b-a)+(2*q-1)*a and improvement<=q*delta,"label-conditional TV identity")
    if gain>0:
        need(e<q and b>a and q*b>(1-q)*a,"positive-gain direction")
        if e>=TAIL:need(delta>(5*f/8+F(k,200))/q,"high regime TV necessity")
    if e<=TAIL:need(delta>=1-TAIL/q,"low regime TV necessity")
    if a==0:need(e==q*(1-delta),"one-sided construction")
    if name=="regime_join":
        need(e==TAIL and low_cvar==high_cvar and low_J==high_J and low_gain==high_gain,"regime join")
    if name=="idealized_perfect":
        need(e==0 and oracle["CVaR"]==-1 and oracle["J"]==F(31,25),"negative CVaR retained")
    if name=="independent_bit":
        need(a==b and e==q+(1-2*q)*a and e>=q,"independent bit cannot improve")
    if name=="risk_failure":
        need(gates=={"mean":True,"CVaR":False,"calls":True},"gain does not replace risk gate")
    COUNT["synthetic_joint_atom_positions"]+=4
    COUNT["synthetic_reward_atom_positions"]+=2
    COUNT["completed_fixtures"]+=1
    return {"name":name,"parameters":{"q":q,"a":a,"b":b,"f":f,"k":k},"error":e,
      "joint_atoms":joint_records,"reward_atoms":[{"reward":r,"probability":p} for r,p in sorted(reward_atoms.items())],
      "oracle_metrics":oracle,"gain_vs_own_root":gain,"gain_sign":sign,"budget_gates":gates,
      "all_budgets_pass":feasible,"strict_gain_pass":gain>0,"both_budget_and_gain_pass":feasible and gain>0,
      "active_regimes":[row[0] for row in active],"posterior_if_supported":posterior,
      "label_conditional_signal_TV":delta,"not_law_or_path_TV":True,
      "high_regime_TV_necessary_strict_threshold":(5*f/8+F(k,200))/q,
      "low_regime_TV_necessary_threshold":1-TAIL/q,
      "display":{"error":decimal_interval(e),"mean":decimal_interval(oracle["mean"]),
                 "CVaR":decimal_interval(oracle["CVaR"]),"J":decimal_interval(oracle["J"]),
                 "gain":decimal_interval(gain)},
      "observed_real_signal":False,"old_contract_policy_or_weight_success":False}

def timeout_handler(signum,frame):
    raise TimeoutError("fixed resource deadline")

def run(args):
    global OUT
    started=time.perf_counter();cpu_started=time.process_time()
    protocol_raw=read_regular(args.protocol)
    P=json.loads(protocol_raw)
    need(P["schema"]=="hepta-current-episode-binary-signal-v1" and
         P["status"]=="frozen_pre_execution_review" and P["execution_authorized"] is False,
         "frozen design protocol")
    need(str(Path(args.output))==P["output_directory"] and str(Path(args.approval))==P["approval_path"],
         "fixed output and approval path")
    controls={"protocol":{"path":str(args.protocol),**pin(protocol_raw)}}
    for role in ("source","proof"):
        raw=read_regular(P[role]["path"],P[role])
        controls[role]={"path":P[role]["path"],**pin(raw)}
    need(str(Path(__file__).resolve())==str(Path(P["source"]["path"]).resolve()),"actual scientific source path")
    approval_raw=read_regular(args.approval)
    approval=json.loads(approval_raw)
    need(approval["execution_authorized"] is True and approval["one_execution_only"] is True and
         approval["request_id"]==P["request_id"],"separate one-run approval required")
    for role in ("source","proof","protocol"):
        need(approval[role]=={k:controls[role][k] for k in ("bytes","sha256")},"approval identity "+role)
    controls["approval"]={"path":str(args.approval),**pin(approval_raw)}
    need(P["resources"]=={"CPU_soft":3,"CPU_hard":5,"AS_bytes":134217728,"alarm_seconds":8,
          "H_timeout_seconds":12,"H_memory_bytes":134217728,"H_CPU_percent":100,"nice":19},"fixed resource plan")
    signal.signal(signal.SIGXCPU,timeout_handler);signal.signal(signal.SIGALRM,timeout_handler)
    resource.setrlimit(resource.RLIMIT_CPU,(3,5))
    resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<19:os.nice(19-os.getpriority(os.PRIO_PROCESS,0))
    signal.alarm(8)
    OUT=Path(args.output);OUT.mkdir(mode=0o700)
    save("ENVIRONMENT.json",{"python":sys.version,"executable":sys.executable,"argv":sys.argv,
        "RLIMIT_CPU":resource.getrlimit(resource.RLIMIT_CPU),"RLIMIT_AS":resource.getrlimit(resource.RLIMIT_AS),
        "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
        "claimed_independent_cgroup_enforcement_audit":False})
    raws={}
    for role,item in P["inputs"].items():raws[role]=read_regular(item["path"],item)
    before={role:pin(raw) for role,raw in raws.items()}
    save("INPUTS_BEFORE.json",before);save("CONTROLS_BEFORE.json",controls)
    phase("source_inputs_bound",{"roles":len(before),"controls":len(controls)})
    q,budgets,root,binding=bind_source(raws)
    save("SOURCE_BINDING.private.json",binding)
    items=frozen_fixtures(q,budgets)
    need([x[0] for x in items]==P["fixture_names"] and len(items)==8,"fixed fixture list")
    rows=[]
    for index,item in enumerate(items):
        row=qualify_case(item,q,budgets,root)
        identity=save("CASE_%02d_%s.json"%(index,item[0]),row)
        rows.append({"name":row["name"],"identity":identity,"parameters":row["parameters"],"error":row["error"],
          "gain":row["gain_vs_own_root"],"budget_gates":row["budget_gates"],"display":row["display"],
          "both_budget_and_gain_pass":row["both_budget_and_gain_pass"]})
        phase("synthetic_fixture_complete",{"index":index,"name":item[0],"identity":identity})
    need(COUNT["completed_fixtures"]==8 and COUNT["synthetic_joint_atom_positions"]==32 and
         COUNT["synthetic_reward_atom_positions"]==16 and COUNT["synthetic_distribution_evaluations"]==8 and
         COUNT["source_root_atom_evaluations"]==1,"fixed work count")
    after={}
    for role,item in P["inputs"].items():after[role]=pin(read_regular(item["path"],item))
    need(after==before,"all input after")
    controls_after={}
    for role,item in controls.items():
        controls_after[role]={"path":item["path"],**pin(read_regular(item["path"],item))}
    need(controls_after==controls,"all control after")
    save("INPUTS_AFTER.json",after);save("CONTROLS_AFTER.json",controls_after)
    phase("all_after_passed",{"inputs":len(after),"controls":len(controls_after)})
    save("ARTIFACTS_BEFORE_RESULT.json",dict(FILES))
    elapsed=time.perf_counter()-started;cpu=time.process_time()-cpu_started
    result={"schema":"hepta-current-episode-binary-signal-result-v1",
      "status":"completed_exact_signal_formula_qualification",
      "source":controls["source"],"protocol":controls["protocol"],"proof":controls["proof"],
      "inherited_zero_capacity_result":pin(raws["zero_capacity_result"]),
      "old_zero_capacity_result_recomputed":False,"law":"archived_independent",
      "q":q,"original_budgets":budgets,"own_root_J":root["J"],"cases":rows,
      "counts":dict(COUNT),"all_input_and_control_after_pins_passed":True,
      "mathematical_synthetic_distributions_only":True,"observed_real_signal":False,
      "actual_signal_provenance_or_cost_verified":False,"old_contract_weight_or_policy_success":False,
      "two_law_common_positive_gain_proved":False,
      "new_source_graph_PMF_propagations":0,"new_source_graph_policy_proposals":0,"new_LPs":0,
      "new_Bellman_passes":0,"new_worlds":0,"new_model_forwards":0,"new_backward_calls":0,"new_native_calls":0,
      "production_changes":False,"new_data_acquisitions":0,
      "wall_seconds_before_result_serialization":elapsed,"CPU_seconds_before_result_serialization":cpu,
      "max_RSS_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      "artifacts_before_result":dict(FILES),"phase_log":pin(read_regular(OUT/"PHASES.jsonl"))}
    identity=save("RESULT.json",result)
    print(json.dumps({"status":result["status"],"RESULT":identity,"counts":dict(COUNT),
        "wall_seconds_through_serialization":time.perf_counter()-started,
        "CPU_seconds_through_serialization":time.process_time()-cpu_started},sort_keys=True),flush=True)
    signal.alarm(0)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--protocol",required=True,type=Path)
    p.add_argument("--approval",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    try:run(args)
    except BaseException as error:
        failure={"schema":"hepta-current-episode-binary-signal-failure-v1","status":"failed",
          "calculation":None,"error_type":type(error).__name__,"error":str(error)[:2048],
          "counts":dict(COUNT),"all_input_and_control_after_pins_passed":False,
          "partial_artifacts":dict(FILES),"automatic_retry":False}
        if OUT is not None and OUT.exists():
            try:save("FAILURE.json",failure)
            except BaseException:pass
        print(json.dumps(failure,sort_keys=True),flush=True)
        traceback.print_exc(limit=8)
        return 1
    return 0

if __name__=="__main__":sys.exit(main())
