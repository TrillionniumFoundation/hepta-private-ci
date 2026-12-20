"""Fixed H2 public-event recursive utility evaluation; saved data only."""
from fractions import Fraction as F
from pathlib import Path
import hashlib, json, os, resource, signal, sys, time
CHECKS, START = 0, None
BITS, MAX_OUTPUT = 80, 4 << 20

def need(ok, reason):
    global CHECKS
    CHECKS += 1
    if START is not None and time.monotonic()-START > 100:
        raise TimeoutError("work_deadline")
    if not ok:
        raise ValueError(reason)

def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def ident(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}

def unique(rows):
    out={}
    for k,v in rows:
        need(k not in out,"duplicate_key")
        out[k]=v
    return out

def parse(b):
    return json.loads(b,object_pairs_hook=unique,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def rat(p):
    need(type(p) is list and len(p)==2 and all(type(v) is str and len(v)<=2500 for v in p),"rational_pair")
    n,d=map(int,p)
    need(d>0 and max(abs(n).bit_length(),d.bit_length())<=8192,"rational_domain")
    q=F(n,d)
    need(str(q.numerator)==p[0] and str(q.denominator)==p[1],"canonical_rational")
    return q

def pair(x):
    need(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=8192,"result_bits")
    return [str(x.numerator),str(x.denominator)]

def read_pin(pin):
    p=Path(pin["path"]); before=p.lstat()
    need(p.is_file() and not p.is_symlink() and before.st_size==pin["bytes"]<=2<<20,"input_size")
    b=p.read_bytes(); after=p.lstat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable_read")
    need(ident(b)=={k:pin[k] for k in ("bytes","sha256","git_blob")},"input_identity")
    return b

def occupancy(counts):
    need(len(counts)==9,"nine_nodes")
    u=[]
    for n,row in enumerate(counts):
        need(len(row)==5 and all(type(k) is int and k>0 for k in row) and sum(row)==16,"counts")
        reach=F(1) if n==0 else F(counts[0][(n-1)//2],32)
        u.extend(reach*F(k,16) for k in row)
    return u

def leaf_law(counts,leaves,c):
    u=occupancy(counts)
    law=[rat(x["chance"])*u[x["variable"]-45*c] for x in leaves]
    need(len(law)==73 and sum(law,F())==1 and all(x>0 for x in law),"complete_leaf_law")
    return law,u

def hvalue(y,p):
    return (1+p["dt"]*p["beta"])*y+p["dt"]*p["cubic"]*y*y*y

def inverse_interval(rhs,p):
    need(0<=rhs<=1,"rhs_domain")
    if p["beta"]==p["cubic"]==0:
        return rhs,rhs
    lo,hi=F(),F(1)
    for _ in range(BITS):
        mid=(lo+hi)/2
        if hvalue(mid,p)<rhs:
            lo=mid
        else:
            hi=mid
    need(hvalue(lo,p)<=rhs<=hvalue(hi,p) and hi-lo==F(1,1<<BITS),"inverse_enclosure")
    return lo,hi

def aggregate(rows,p):
    need(rows and sum((w for w,_,_ in rows),F())==1,"conditional_mass")
    need(all(w>0 and 0<=lo<=hi<=1 for w,lo,hi in rows),"closed_domain")
    need(0<=p["alpha"]<=F(1,2) and p["beta"]>=0 and p["cubic"]>=0 and p["dt"]>=0,"monotone_profile")
    bounds=[]
    for index in (1,2):
        mean=sum((item[0]*item[index] for item in rows),F())
        second=sum((item[0]*item[index]*item[index] for item in rows),F())
        variance=second-mean*mean
        rhs=mean-p["alpha"]*variance
        need(0<=variance<=mean*(1-mean) and 0<=rhs<=1,"mean_variance_invariant")
        bounds.append(inverse_interval(rhs,p))
    result=bounds[0][0],bounds[1][1]
    need(0<=result[0]<=result[1]<=1 and result[1]-result[0]<=F(1,1<<77),"recursive_enclosure")
    return result

def graph_for(columns,weights,public_keys,leaves,c,reveal):
    # Hidden ordinal binds saved evidence only; runtime uses full public bytes.
    need(len(columns)==len(weights) and 1<=len(columns)<=2 and len(public_keys)==9 and len(leaves)==73,"graph_shape")
    root_stop=[]; groups={}
    total=expected=F(); quality=[F() for _ in range(4)]; mixed=[F() for _ in range(45)]
    for j,(counts,wj) in enumerate(zip(columns,weights)):
        if wj==0:
            continue
        need(wj>0,"active_column")
        law,u=leaf_law(counts,leaves,c)
        mixed=[a+wj*b for a,b in zip(mixed,u)]
        for i,(leaf,prob) in enumerate(zip(leaves,law)):
            need(leaf["context"]==c and leaf["leaf"]==i,"leaf_order")
            payoff=F(leaf["reward_q32_raw"],1<<32)
            need(0<=payoff<=1,"payoff_domain")
            q=[rat(x) for x in leaf["quality"]]
            need(len(q)==4 and all(0<=x<=1 for x in q),"quality_domain")
            joint=wj*prob; total+=joint; expected+=joint*payoff
            quality=[a+joint*b for a,b in zip(quality,q)]
            if i==0:
                need(leaf["path"]==["STOP"],"root_stop")
                root_stop.append((joint,payoff,payoff))
            else:
                n=1+(i-1)//9
                need(leaf["path"][0]==(n-1)//2 and leaf["path"][1]==(-1 if (n-1)%2==0 else 1),"first_path")
                key=(public_keys[n],j if reveal else None)
                groups.setdefault(key,[]).append((joint,payoff,payoff))
    need(total==1 and sum(weights,F())==1,"joint_mass")
    need(sum((x[0] for x in root_stop),F())+
         sum((sum((x[0] for x in rows),F()) for rows in groups.values()),F())==1,"graph_mass")
    return root_stop,groups,expected,quality,mixed

def value_graph(graph,p):
    root_stop,groups,expected,quality,mixed=graph
    root_rows=list(root_stop); nodes=[]
    for key,rows in sorted(groups.items(),key=lambda x:(x[0][0],-1 if x[0][1] is None else x[0][1])):
        reach=sum((x[0] for x in rows),F())
        value=aggregate([(w/reach,lo,hi) for w,lo,hi in rows],p)
        root_rows.append((reach,*value))
        nodes.append({"public_key_sha256":hashlib.sha256(bytes.fromhex(key[0])).hexdigest(),
                      "revealed_column":key[1],"reach":pair(reach),"value":[pair(x) for x in value]})
    return aggregate(root_rows,p),nodes

def fixtures():
    mean={"alpha":F(),"beta":F(),"cubic":F(),"dt":F(1,8)}
    mv={**mean,"alpha":F(1,4)}
    late_child=aggregate([(F(1,2),F(),F()),(F(1,2),F(1),F(1))],mv)
    late=aggregate([(F(1),*late_child)],mean)
    early=aggregate([(F(1,2),F(),F()),(F(1,2),F(1),F(1))],mean)
    need(early==(F(1,2),F(1,2)) and late==(F(7,16),F(7,16)),"filtration_counterexample")
    return {"early":[pair(x) for x in early],"late":[pair(x) for x in late],
            "same_terminal_law":True,"root_aggregator":"mean",
            "continuation_aggregator":"mean_minus_variance_over_4"}

def main():
    global START
    START=time.monotonic(); cpu=time.process_time()
    for kind,soft,hard in ((resource.RLIMIT_AS,256<<20,256<<20),(resource.RLIMIT_CPU,60,61),
                           (resource.RLIMIT_FSIZE,MAX_OUTPUT,MAX_OUTPUT),(resource.RLIMIT_CORE,0,0)):
        old_s,old_h=resource.getrlimit(kind)
        hh=hard if old_h==resource.RLIM_INFINITY else min(hard,old_h)
        ss=min(soft,hh) if old_s==resource.RLIM_INFINITY else min(soft,hh,old_s)
        resource.setrlimit(kind,(ss,hh))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError("alarm")))
    signal.alarm(110)
    need(sys.version_info[:3]==(3,12,16),"frozen_interpreter")
    source=Path(__file__).read_bytes()
    inp=Path(__file__).with_name("INPUT.json").read_bytes()
    need(len(sys.argv)==4 and hashlib.sha256(source).hexdigest()==sys.argv[1] and
         hashlib.sha256(inp).hexdigest()==sys.argv[2],"frozen_source_input")
    spec=parse(inp); out=Path(sys.argv[3])
    need(spec["schema"]=="hepta.recursive-public-event-ndu.input.v1" and spec["output_path"]==str(out),"input_contract")
    need(not out.exists() and out.parent.resolve()==Path(__file__).resolve().parent,"fresh_output")
    raw={k:read_pin(v) for k,v in spec["files"].items()}
    need(set(raw)=={"controller","audit","mapping",*(f"tree_{i:02}" for i in range(8))},"exact_inputs")
    controller=parse(raw["controller"]); audit=parse(raw["audit"]); mapping=parse(raw["mapping"])
    need(controller["generator_checkpoint_sha256"]==spec["current_checkpoint"] and
         controller["original_floor_checkpoint_sha256"]==spec["floor_checkpoint"],"fixed_kernel")
    cid=controller["controller_id"]; without=dict(controller); without.pop("controller_id")
    need(hashlib.sha256(canonical(without)).hexdigest()==cid,"controller_identity")
    need(audit["status"]=="VERIFIED_DYADIC64_SAVED_LAWS" and audit["deployment"] is False,"actual_saved_audit")
    roots={(r["domain"],r["context_for_audit_only"]):r for r in audit["roots"]}
    need(len(roots)==16 and len(mapping["leaves"])==584,"complete_roots")
    profiles={
        "mean":{"alpha":F(),"beta":F(),"cubic":F(),"dt":F(1,8)},
        "recursive_mean_variance":{"alpha":F(1,4),"beta":F(),"cubic":F(),"dt":F(1,8)},
        "implicit_cubic_q8over9":{"alpha":F(1,4),"beta":F(1),"cubic":F(1,8),"dt":F(1,8)}}
    need(spec["profiles"]=={k:{kk:pair(vv) for kk,vv in p.items()} for k,p in profiles.items()},"frozen_profiles")
    records=[]; cohort={}
    for domain in ("public_history","actor_feature"):
        for c in range(8):
            a=roots[domain,c]; key=a["root_public_key"]
            row=controller["domains"][domain][key]
            public=controller["domains"]["public_history"][key]["observations"]
            tree=parse(raw[f"tree_{c:02}"]); leaves=mapping["leaves"][73*c:73*(c+1)]
            need(tree["all_canonical_paths_constructed"] is True and tree["failure_probability_count"]==0 and
                 len(tree["policy_nodes"])==9,"saved_complete_tree")
            need(hashlib.sha256(bytes.fromhex(public[0])).hexdigest()==tree["initial_public_sha256"],"tree_root_binding")
            for n,node in enumerate(tree["policy_nodes"]):
                need(hashlib.sha256(bytes.fromhex(public[n])).hexdigest()==node["public_history_sha256"],"public_information_binding")
            for i,leaf in enumerate(leaves):
                need(leaf["path"]==tree["leaves"][i]["path"] and
                     leaf["reward_q32_raw"]==tree["leaves"][i]["reward_q32_raw"],"terminal_payoff_identity")
            baseline=[n["integer_counts"] for n in tree["policy_nodes"]]
            base_law,base_u=leaf_law(baseline,leaves,c)
            need(all(base_law[i]==F(tree["leaves"][i]["count"],1024) for i in range(73)),"baseline_actual_law")
            configs={"incumbent":([baseline],[F(1)]),
                     "successful_uniform_word":([x["counts"] for x in row["columns"]],[rat(row["success_probability_A"])]),
                     "all_preaction_errors_A":([x["counts"] for x in row["columns"]],[F(1)])}
            for scenario,(columns,weights) in configs.items():
                if len(columns)==2:
                    weights.append(1-weights[0])
                for visibility in ("hidden_J","J_visible_at_first_continuation"):
                    graph=graph_for(columns,weights,public,leaves,c,visibility!="hidden_J")
                    floors=list(map(rat,a["original_kappa"]))
                    need(all(q>=f for q,f in zip(graph[3],floors)),"original_quality_floors")
                    if scenario!="incumbent":
                        audit_scenario="arbitrary_preaction_reported_errors" if scenario=="all_preaction_errors_A" else scenario
                        actual=a["laws"][audit_scenario]
                        need([pair(q) for q in graph[3]]==actual["quality"] and
                             [pair(u) for u in graph[4]]==actual["occupancy"],"actual_endpoint_binding")
                    for name,p in profiles.items():
                        val,continuations=value_graph(graph,p)
                        if name=="mean":
                            need(val==(graph[2],graph[2]),"mean_tower_equals_flat_law")
                        index=(domain,scenario,visibility,name)
                        old=cohort.get(index,(F(),F()))
                        cohort[index]=(old[0]+val[0]/8,old[1]+val[1]/8)
                        records.append({"domain":domain,"context_for_audit_only":c,"scenario":scenario,
                            "evaluator_information":visibility,"profile":name,"value":[pair(x) for x in val],
                            "physical_quality":[pair(x) for x in graph[3]],"continuations":continuations})
    totals=[]
    for (d,s,v,p),val in sorted(cohort.items()):
        base=cohort[d,"incumbent",v,p]
        delta=(val[0]-base[1],val[1]-base[0])
        totals.append({"domain":d,"scenario":s,"evaluator_information":v,"profile":p,
            "mean_of_eight_input_conditional_values":[pair(x) for x in val],
            "difference_from_same_profile_incumbent":[pair(x) for x in delta]})
    fixture=fixtures()
    for k,pin in spec["files"].items():
        need(read_pin(pin)==raw[k],"inputs_unchanged")
    need(Path(__file__).read_bytes()==source and Path(__file__).with_name("INPUT.json").read_bytes()==inp,"source_input_unchanged")
    result={"schema":"hepta.recursive-public-event-ndu.result.v1","complete":True,"records":records,"cohort":totals,
        "profiles":{k:{kk:pair(vv) for kk,vv in p.items()} for k,p in profiles.items()},
        "fixed_checkpoint":spec["current_checkpoint"],"controller_id":cid,"record_count":len(records),
        "global_objective":"1/8 mean of input-conditional recursive values; no extra utility layer at data mixing",
        "costs":"Original net Q32 terminal payoff; no additional subtraction",
        "filtration":"Full legal first public history; J visibility explicit; no aggregate for bookkeeping phases",
        "new_generator_or_training_calls":0,"new_optimizer_calls":0,"new_exp_log_or_random_calls":0,
        "all_error_endpoint_only_not_all_error_rates_for_recursive_R":True,
        "new_general_NDU_optimum_claimed":False,"live_T_caller_executed":False,"fixture":fixture}
    out.mkdir(mode=0o700)
    outputs={"SOURCE.original.py":source,"INPUT.original.json":inp,"RESULT.json":canonical(result)}
    receipt={"schema":"hepta.recursive-public-event-ndu.receipt.v1","complete":True,"checks":CHECKS,
        "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-START,
        "source":ident(source),"input":ident(inp),"files":{k:ident(v) for k,v in outputs.items()},
        "new_model_training_solver_exp_log_random_calls":0}
    outputs["RECEIPT.json"]=canonical(receipt)
    manifest={"schema":"hepta.recursive-public-event-ndu.manifest.v1","complete":True,
              "files":[{"name":k,**ident(v)} for k,v in sorted(outputs.items())]}
    outputs["ARTIFACT_MANIFEST.json"]=canonical(manifest)
    need(sum(map(len,outputs.values()))<=MAX_OUTPUT,"total_output_cap")
    for name,b in outputs.items():
        with (out/name).open("xb") as f:
            need(f.write(b)==len(b),"write")
        need((out/name).read_bytes()==b,"readback")
    need({x.name for x in out.iterdir()}==set(outputs),"output_namespace")
    print(json.dumps({"complete":True,"records":len(records),"files":5,"checks":CHECKS}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())

