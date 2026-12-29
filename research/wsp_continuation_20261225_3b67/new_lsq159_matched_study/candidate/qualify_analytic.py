"""Synthetic/component qualification. No real checkpoint, world or endpoint is fitted."""
from pathlib import Path
from fractions import Fraction as F
import ast,hashlib,json,math,os,resource,signal,sys,time,traceback

def need(ok,code):
    if not ok:
        raise ValueError(code)

def ident(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def read_pin(path,pin):
    p=Path(path)
    need(not p.is_symlink() and p.is_file(),"QUAL_INPUT_REGULAR")
    b=p.read_bytes()
    need(ident(b)==pin,"QUAL_INPUT_PIN:"+p.name)
    return b

def synthetic_record(module,index,split):
    m=F(index+1,16) if split=="iid" else F(index+9,32)
    q=F(index+3,24) if split=="iid" else F(index+5,24)
    def binary(p):
        return {"payoff":[["-1",str(p)],["1",str(1-p)]],
                "mean":str(1-2*p),"calls":"1","fees":"0","completion":"1"}
    zero={"payoff":[["0","1"]],"mean":"0","calls":"1","fees":"0","completion":"0"}
    return {"split":split,"index":index,"name":f"synthetic/{split}/{index}",
            "laws":{law:{"e6":binary(F(1,4)),"zero159":zero,
                         module.D:binary(m),module.A:binary(q)}
                    for law in module.LAWS}}

def exact_functional(source,eta):
    return eta+20*sum((F(p)*max(-F(r)-eta,F()) for r,p in source["payoff"]),F())

def exact_coordinates(module,subject,record,cohort):
    result=[]
    for law,candidate,parent in module.GROUPS:
        source=record["laws"][law]
        eta=subject.etas[cohort,law,candidate]
        candidate_value=exact_functional(source[candidate],eta)
        result.extend(exact_functional(source[parent],t)-candidate_value
                      for t in subject.grid[cohort])
        result.extend((F(source[candidate]["mean"])-F(source[parent]["mean"]),
                       F(source[parent]["calls"])-F(source[candidate]["calls"])))
    return result

def qualify_solvers(np,out):
    from common import require,exact_norm2,write_json
    from solve import direct,adam,exact_spd_certificate,solution_certificate
    cases=[]
    reserve=F((1<<40)-1,1<<40)
    specifications=[
        ("interior",(1,1,1),(F(1,8),F(1,4),F(3,8)),F(2)),
        ("common_lambda_boundary",(1,1,1),(F(1),F(2),F(2)),F(1,2)),
        ("zero_rhs",(1,1,1),(F(),F(),F()),F(1)),
        ("distinct_blocks",(2,3,4),(F(1,8),F(1,4),F(3,8)),F(2)),
    ]
    for name,diagonal,values,radius in specifications:
        G=np.stack([np.eye(53,dtype="<f8")*g for g in diagonal])
        b=np.zeros((3,53),dtype="<f8")
        for a,value in enumerate(values):
            b[a,0]=float(value)
        m=F(1,2)
        spd=exact_spd_certificate(np,G,m)
        optimum=F(-11,4) if name=="common_lambda_boundary" else -sum(
            (v*v/F(g) for v,g in zip(values,diagonal,strict=True)),F())
        d,lam,dc=direct(np,G,b,radius,reserve)
        direct_cert=solution_certificate(np,G,b,0.,d,radius,m,lam)
        direct_gap=F(direct_cert["objective_on_f64_compiled_matrix"])-optimum
        require(0<=direct_gap<=F(direct_cert["certified_suboptimality_upper"])
                and F(direct_cert["certified_suboptimality_upper"])<F(1,1<<25),
                "DIRECT_ANALYTIC_OPTIMUM_AND_CERTIFICATE")
        a,zero,history,ac=adam(np,G,b,radius,reserve)
        adam_cert=solution_certificate(np,G,b,0.,a,radius,m,zero)
        adam_gap=F(adam_cert["objective_on_f64_compiled_matrix"])-optimum
        require(0<=adam_gap<=F(adam_cert["certified_suboptimality_upper"]),"ADAM_ANALYTIC_BOUND")
        expected=min([(0.,0)]+[(float(row[1]),int(row[0])) for row in history])
        require(ac["selected_step"]==expected[1] and len(history)==4096
                and ac["optimization_gradient_updates"]==4096,"FIXED_ADAM_STEPS_AND_BEST_ITERATE")
        require(exact_norm2(np,d)<=radius**2 and exact_norm2(np,a)<=radius**2,"BOTH_SAME_EXACT_BALL")
        row={"name":name,"analytic_optimum":str(optimum),"direct":direct_cert,
             "adam":adam_cert,"direct_counts":dc,"adam_counts":ac,
             "direct_actual_gap":str(direct_gap),"adam_actual_gap":str(adam_gap),
             "SPD_minimum_pivots":spd["minimum_pivot_by_block"]}
        write_json(out/(name+".json"),row)
        cases.append(row)
    return cases

def qualify_gram(np,out):
    from common import read,identity,require
    from gram import StreamingGram,load_gram
    ridge=F(1,65536)
    builder=StreamingGram(np,2,ridge)
    expected_b=np.zeros((3,53),dtype="<f8")
    for factor in (1,2):
        X=np.zeros((8,53),dtype="<f8")
        X[np.arange(8),np.arange(8)]=1.
        y=np.full((8,3),np.nan,dtype="<f8")
        mask=np.zeros((8,3),dtype="u1")
        for i in range(8):
            y[i,0],y[i,1]=float(F(factor*i,8)),float(-F(factor*i,16))
            mask[i,:2]=1
        builder.update(X,y,mask)
    builder.finish(out/"GRAM",{"synthetic_fixture":True})
    G,b,c,manifest,_=load_gram(np,out/"GRAM",identity(read(out/"GRAM/GRAM.json")))
    expected_G=np.stack([np.eye(53,dtype="<f8")*float(ridge) for _ in range(3)])
    for a in (0,1):
        for i in range(8):
            expected_G[a,i,i]+=1/16
    for i in range(8):
        expected_b[0,i]=float(F(3*i,256))
        expected_b[1,i]=float(-F(3*i,512))
    require(np.array_equal(G.view("u8"),expected_G.view("u8"))
            and np.array_equal(b.view("u8"),expected_b.view("u8"))
            and F(c)==F(875,2048),"EXACT_DYADIC_STREAMING_GRAM")
    require(manifest["legal_row_action_pairs"]==32 and manifest["worlds"]==2,
            "SHARED_GRAM_COUNTS")
    return {"world_shaped_synthetic_batches":2,"legal_target_words":32,
            "all_8427_Gram_and_159_RHS_words_equal":True,"c_exact":str(F(c))}

def qualify_teacher(np):
    from collections import Counter
    from common import require
    from exact import features,restricted_teacher
    hidden=np.zeros((2,49),dtype="<f8");hidden[:,48]=1
    parent=np.zeros((2,4),dtype="<f8")
    states=[{"tick":0},{"tick":1}]
    masks=[[True,True,False,False,True,True],[True,False,False,False,True,True]]
    law={"masks":masks}
    aug={"keys":[(0,F()),(1,F())],"edges":[[None,[(F(1),1,F())],None,None,None,None],[None]*6],"eta":F(1)}
    _,phi=features(np,hidden,states,aug["keys"],F(1))
    count=Counter()
    target,mask,actions,diag=restricted_teacher(np,law,[F(1,2),F(1)],aug,phi,parent,count,capture_values=True)
    require(actions==bytes((1,5)) and F(diag["restricted_root_value"])==F(98,100)
            and target[0,0]==float(F(99,100)) and mask.sum()==1,"CURRENT_CALL_CANCELLATION")
    need(diag["already_computed_teacher_snapshot"]["restricted_V"]==["49/50","99/100"],
         "ALREADY_COMPUTED_V_PURE_SAVE")
    fee=F(float.fromhex("0x1.9999999999999p-2"))
    terminal_aug={"keys":[(0,fee)],"edges":[[None]*6],"eta":F(1)}
    _,terminal_phi=features(np,hidden[:1],[{"tick":6}],terminal_aug["keys"],F(1))
    terminal_law={"masks":[masks[1]]}
    _,_,choice,rounding=restricted_teacher(np,terminal_law,[F(3,4)],terminal_aug,
                                          terminal_phi,parent[:1],Counter())
    require(choice==bytes((0,)) and rounding["unrestricted_actions_hex"]=="05"
            and F(rounding["lost_terminal_freedom_root_gap"])>0,"ACTUAL_F64_TERMINAL_RESTRICTION_GAP")
    return {"two_node_call_fixture":diag,"terminal_F64_tie_fixture":rounding,
            "scope":"abstract exact decoder components, not generated task worlds"}

def qualify_pairs(np,package,pins):
    import pair_gate as module
    subject=module.PairedPopulationStatistics(package/"statistics_assets",
        expected_pairs=8,evidence_scope="synthetic-component-qualification",
        candidate_eta="1",candidate_bindings=pins)
    from describe import EmpiricalMixtures
    empirical=EmpiricalMixtures(subject,8)
    records={"iid":[],"ood":[]}
    exact_by_cohort={k:[] for k in module.COHORTS}
    interval_checks=0
    for i in range(8):
        iid,ood=synthetic_record(module,i,"iid"),synthetic_record(module,i,"ood")
        bounds=subject.accumulate_pair(i,iid,ood)
        for record in (iid,ood):
            empirical.update(record)
            records[record["split"]].append(record)
        values={"iid":exact_coordinates(module,subject,iid,"iid"),
                "ood":exact_coordinates(module,subject,ood,"ood")}
        left=exact_coordinates(module,subject,iid,"pooled")
        right=exact_coordinates(module,subject,ood,"pooled")
        values["pooled"]=[(a+b)/2 for a,b in zip(left,right,strict=True)]
        for cohort in module.COHORTS:
            for j,value in enumerate(values[cohort]):
                need(F(float(bounds[cohort][0][j]))<=value<=F(float(bounds[cohort][1][j])),
                     "PAIR_FUNCTIONAL_ENCLOSURE")
                interval_checks+=1
            exact_by_cohort[cohort].append(values[cohort])
    for cohort,moment in subject.moments.items():
        for j in range(len(subject.widths[cohort])):
            vals=[row[j] for row in exact_by_cohort[cohort]]
            lower,variance=moment.scalar(j)
            mean=sum(vals,F())/8
            actual_variance=sum(((v-mean)**2 for v in vals),F())/7
            squares=(int(moment.square_high[j])<<64)+int(moment.square_low[j])
            need(lower<=mean and variance>=actual_variance
                 and F(squares,1<<64)>=sum((v*v for v in vals),F()),
                 "TRUE_PAIRED_SQUARE_AND_VARIANCE")
    report=subject.report()
    need(interval_checks==121200 and len(report["summaries"])==30
         and report["interval_coordinates"]==15150,"PAIR_COUNTS")
    description=empirical.report()
    metric_checks=0
    for row in description["rows"]:
        cohort,law,policy=row["cohort"],row["law"],row["policy"]
        sample=records["iid"]+records["ood"] if cohort=="pooled" else records[cohort]
        atoms={}
        mean=calls=F()
        for record in sample:
            source=record["laws"][law][policy]
            mean+=F(source["mean"])/len(sample)
            calls+=F(source["calls"])/len(sample)
            for reward,mass in source["payoff"]:
                loss=-F(reward)
                atoms[loss]=atoms.get(loss,F())+F(mass)/len(sample)
        need(sum(atoms.values(),F())==1,"INDEPENDENT_EMPIRICAL_PMF_MASS")
        remaining=F(1,20)
        tail=F()
        for loss,mass in sorted(atoms.items(),reverse=True):
            taken=min(mass,remaining)
            tail+=loss*taken
            remaining-=taken
        need(remaining==0,"INDEPENDENT_SORTED_TAIL")
        risk=tail*20
        values={"mean":mean,"risk":risk,"calls":calls,"J":mean-risk/4-calls/100}
        for metric,value in values.items():
            lo,hi=map(F,row["intervals"][metric])
            need(lo<=value<=hi,"EMPIRICAL_MIXTURE_INTERVAL")
            metric_checks+=1
    need(len(description["rows"])==24 and metric_checks==96,"EMPIRICAL_DESCRIPTION_COUNTS")
    return {"functional_interval_checks":interval_checks,"moment_coordinates":15150,
            "actual_pair_cross_terms_checked":True,"report":report,
            "empirical_mixture_rows":24,"empirical_metric_enclosures":metric_checks}

def qualify_selection(np,package,pins):
    from selection import SelectionStatistics
    from common import DIRECT,ADAM
    def atom(reward,calls=1):
        return {"payoff":{F(reward):F(1)},"mean":F(reward),"calls":F(calls),
                "fees":F(),"completion":F(reward!=0)}
    results=[]
    for scenario in ("improvement","fallback","equal"):
        subject=SelectionStatistics(package/"statistics_assets",64,pins)
        if scenario=="improvement":
            ds={label:atom(-1,2) for label in subject.labels}
            ds["zero159"]=atom(0)
            for label in subject.labels:
                if label.startswith(DIRECT):
                    ds[label]=atom(1)
        elif scenario=="fallback":
            ds={label:atom(0) for label in subject.labels}
            ds["e6"]=atom(1)
        else:
            ds={label:atom(0) for label in subject.labels}
        for _ in range(64):
            subject.update(ds)
        report=subject.report()
        if scenario=="improvement":
            need(report["choices"][DIRECT]["index"]==1
                 and report["choices"][ADAM]["index"]==0
                 and not report["choices"][DIRECT]["fallback_to_zero159"]
                 and not report["choices"][ADAM]["fallback_to_zero159"],
                 "FIXED_MENU_EARLIEST_TIE")
        else:
            need(all(c["index"]==0 and c["fallback_to_zero159"]
                     for c in report["choices"].values()),"EXPLICIT_ZERO_FALLBACK")
        for label,d in ds.items():
            expected={"mean":d["mean"],"risk":-next(iter(d["payoff"])),"calls":d["calls"],
                      "J":d["mean"]+next(iter(d["payoff"]))/4-d["calls"]/100}
            for metric,value in expected.items():
                lo,hi=map(F,report["metric_intervals"][label][metric])
                need(lo<=value<=hi,"POOLED_SELECTION_METRIC_ENCLOSURE")
        results.append({"scenario":scenario,"report":report})
    return results

def qualify_loader_and_guards(np,package,out,pins,assets):
    import loader
    from common import require,read
    from solve import exact_spd_certificate,solution_certificate,direct
    from exact import restricted_teacher
    from collections import Counter
    import pair_gate as pair
    guard_results=[]
    def reject(name,fn,fragment):
        try:
            fn()
        except (ValueError,ArithmeticError,OverflowError) as exc:
            need(fragment in str(exc),"EXPECTED_GUARD:"+name)
            guard_results.append({"name":name,"error":str(exc)})
        else:
            raise AssertionError("guard accepted: "+name)
    reads=[]
    original_read=loader.read
    def tracking(path,*args,**kwargs):
        reads.append(str(path))
        return original_read(path,*args,**kwargs)
    loader.read=tracking
    try:
        interfaces=loader.load_learned(np,package/"assets/learned",
                     assets["learned_sources"],assets["generator"])
        need("Owner" not in interfaces.ctx.ns and not hasattr(interfaces.ctx,"law")
             and interfaces.truth_numeric_files_opened==0
             and not any("evaluation" in name or "checkpoint" in name or "truth_transitions" in name for name in reads),
             "LEARNED_ONLY_DEFINITION_LOADING")
        forbidden=dict(assets["learned_sources"])
        forbidden["truth_transitions.npz"]={"bytes":0,"sha256":"0"*64}
        reject("learned_truth_filename",lambda:loader.load_learned(
            np,package/"assets/learned",forbidden,assets["generator"]),"LEARNED_SOURCE_MANIFEST")
        reject("independent_requires_candidate_pin",lambda:loader.load_independent_tables(
            np,interfaces,None,package/"assets/evaluation",assets["evaluation_sources"],
            b"{}",{"bytes":2,"sha256":"0"*64}),"FINAL_CANDIDATES_BEFORE")
    finally:
        loader.read=original_read
    G=np.stack([np.eye(53,dtype="<f8") for _ in range(3)])
    b=np.zeros((3,53),dtype="<f8")
    d=np.zeros((3,53),dtype="<f8");d[0,0]=2.
    reject("exact_ball",lambda:solution_certificate(np,G,b,0.,d,F(1),F(1,2),F()),"EXACT_BALL")
    bad=G.copy();bad[0,0,0]=0.
    reject("exact_spd",lambda:exact_spd_certificate(np,bad,F(1,2)),"EXACT_POSITIVE")
    reject("numeric_spectral",lambda:direct(np,bad,b,F(1),F(1)),"POSITIVE_NUMERIC")
    law={"masks":[[False,False,False,False,True,True]]}
    aug={"keys":[(0,F())],"edges":[[None]*6],"eta":F(1)}
    reject("terminal_legal_mask",lambda:restricted_teacher(
        np,law,[F(1,2)],aug,np.zeros((1,53)),np.zeros((1,4)),Counter()),"ALL_FIXED_TERMINALS")
    oversized=out/"oversized.guard"
    oversized.write_bytes(b"x"*262145)
    reject("raw_size_before_JSON",lambda:read(oversized,maximum=262144),"BOUNDED_SINGLE_LINK")
    def new_pair():
        return pair.PairedPopulationStatistics(package/"statistics_assets",expected_pairs=2,
            evidence_scope="synthetic-component-qualification",candidate_eta="1",candidate_bindings=pins)
    subject=new_pair()
    iid,ood=synthetic_record(pair,0,"iid"),synthetic_record(pair,0,"ood")
    subject.accumulate_pair(0,iid,ood)
    reject("duplicate_pair",lambda:subject.accumulate_pair(0,iid,ood),"PAIR_ID")
    reject("poisoned_after_failure",subject.report,"POISONED_STATISTICS")
    incomplete=new_pair()
    reject("incomplete_pairs",incomplete.report,"COMPLETE_PAIR_IDS")
    need(len(guard_results)==10,"TEN_NECESSARY_GUARDS")
    return {"definition_loads":1,"checkpoint_loads":0,"Actor_predict_calls":0,
            "Oracle_instances":0,"truth_numeric_file_reads":0,"guards":guard_results,
            "definition_file_reads":len(reads)}

def main():
    need(len(sys.argv)==3,"QUALIFICATION_PROTOCOL_AND_NEW_OUTPUT")
    protocol_path,out=Path(sys.argv[1]),Path(sys.argv[2])
    package=Path(__file__).resolve().parents[1]
    protocol_raw=protocol_path.read_bytes()
    protocol=json.loads(protocol_raw)
    need(protocol["schema"]=="hepta.new-lsq159.analytic-qualification.v1"
         and protocol["real_worlds"]==protocol["real_model_calls"]==protocol["real_candidate_fits"]==0,
         "SYNTHETIC_SCOPE")
    inputs={name:read_pin(package/name,pin) for name,pin in protocol["inputs"].items()}
    need("candidate/qualify_analytic.py" in inputs and Path(__file__).read_bytes()
         ==inputs["candidate/qualify_analytic.py"],"ACTUAL_QUALIFIER_SOURCE")
    out.mkdir(exist_ok=False)
    limits=protocol["resources"]
    resource.setrlimit(resource.RLIMIT_CPU,(limits["CPU_soft"],limits["CPU_hard"]))
    resource.setrlimit(resource.RLIMIT_AS,(limits["AS"],limits["AS"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(limits["FSIZE"],limits["FSIZE"]))
    def timeout(signum,frame):
        raise TimeoutError("fixed synthetic qualification deadline")
    signal.signal(signal.SIGXCPU,timeout)
    signal.signal(signal.SIGALRM,timeout)
    signal.alarm(limits["alarm"])
    sys.path.insert(0,str(package/"candidate"))
    from common import write_json,numeric_profile,wire
    started=time.monotonic(),time.process_time()
    result={"schema":"hepta.new-lsq159.analytic-qualification.result.v1","completed":False,
            "protocol":ident(protocol_raw),"real_worlds":0,"real_model_calls":0,
            "real_candidate_fits":0,"real_policy_PMFs":0,"fresh_entropy":0}
    try:
        import numpy as np
        profile=numeric_profile(np)
        need(profile["python"]=="3.11.15" and profile["numpy"]=="2.3.5",
             "FIXED_EXISTING_NUMERIC_ENVIRONMENT")
        need("torch" not in sys.modules,"NO_TORCH_IMPORT")
        pins={"spectral_lsq159":ident(bytes(1272)),
              "adam_lsq159":ident(bytes(1264)+b"\x00\x00\x00\x00\x00\x00\xf0\x3f")}
        result["numeric_profile"]=profile
        result["synthetic_parameter_identity_only_not_policy_execution"]=pins
        result["shared_Gram"]=qualify_gram(np,out)
        result["teacher"]=qualify_teacher(np)
        result["solver_cases"]=qualify_solvers(np,out)
        pairs=qualify_pairs(np,package,pins)
        write_json(out/"PAIRED_COMPONENT_REPORT.json",pairs.pop("report"))
        result["paired"]=pairs
        selection=qualify_selection(np,package,pins)
        write_json(out/"SELECTION_COMPONENT_REPORT.json",selection)
        result["selection_scenarios"]=[x["scenario"] for x in selection]
        result["loader_and_guards"]=qualify_loader_and_guards(np,package,out,pins,
                                                           json.loads(inputs["ASSETS.json"]))
        for name,pin in protocol["inputs"].items():
            need(read_pin(package/name,pin)==inputs[name],"QUAL_INPUT_CHANGED_AFTER")
        need(protocol_path.read_bytes()==protocol_raw,"QUAL_PROTOCOL_CHANGED_AFTER")
        need("torch" not in sys.modules,"NO_TORCH_IMPORT_AFTER")
        result.update(completed=True,inputs_rechecked=len(inputs),
            synthetic_spectral_solver_calls=4,synthetic_Adam_solver_calls=4,
            synthetic_same_matrix_gradient_updates=16384,synthetic_teacher_DPs=4,
            no_real_science_completed_by_this_component_qualification=True)
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),
                         "traceback":traceback.format_exc()}
    finally:
        signal.alarm(0)
        result["wall_seconds_before_result"]=time.monotonic()-started[0]
        result["process_CPU_seconds_before_result"]=time.process_time()-started[1]
        result["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["observed_limits"]={k:list(resource.getrlimit(v)) for k,v in
            (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),("FSIZE",resource.RLIMIT_FSIZE))}
        write_json(out/"RESULT.json",result)
    print(json.dumps({"completed":result["completed"],"real_worlds":0,"real_model_calls":0,
                      "real_candidate_fits":0,"error":result.get("error")},sort_keys=True))
    return 0 if result["completed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
