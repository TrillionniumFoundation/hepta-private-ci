"""Independent inspection of existing macro artifacts; never launches a solver."""
from pathlib import Path
from fractions import Fraction
from decimal import Decimal as D, localcontext
from itertools import product
from collections import Counter
import hashlib,json,math,os,struct,time

C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
B=C/"rust_progress_tail_ndu_candidate_v1"
G=B/"science_gates_v1"
Q=G/"qualification_v1"
SCALE=10_000_000_000
counts=Counter()
def check(ok,label):
    counts["checks"]+=1
    if not ok:raise AssertionError(label)
def read(path):return json.loads(Path(path).read_text())
def identity(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""):h.update(block)
    return dict(bytes=Path(path).stat().st_size,sha256=h.hexdigest())
def verified(path,expected):
    check(identity(path)==expected,str(path))
def parse_native(case):
    path=Q/case["name"]
    raw=(path/"stdout.tsv").read_bytes()
    check(raw.endswith(b"\n") and b"\r" not in raw and b" " not in raw,"raw framing")
    rows=[x.split("\t") for x in raw.decode("ascii").splitlines()]
    cursor=0
    def take(tag,length):
        nonlocal cursor
        row=rows[cursor];cursor+=1
        check(len(row)==length and row[0]==tag,tag)
        return row[1:]
    def iv(x):
        lo,hi=map(float,x)
        check(math.isfinite(lo) and math.isfinite(hi) and -case["profile"][4]<=lo<=hi<=0,"interval")
        return [lo,hi]
    take("HEPTA_PROGRESS_TAIL_NDU_RESULT_V1",1)
    check(take("BIND",5)==case["bindings"],"binding")
    check(take("INPUT",2)==[identity(path/"input.tsv")["sha256"]],"input echo")
    check(take("PROFILE",7)==[struct.pack(">d",v).hex() for v in case["profile"]],"profile")
    check(list(map(int,take("COUNTS",4)))==[case["layers"],len(case["nodes"]),case["counts"]["edges"]],"counts")
    root=take("ROOT",9)
    root_id,work,precision=int(root[0]),int(root[6]),int(root[7])
    optimal,policy,gap=iv(root[1:3]),iv(root[3:5]),float(root[5])
    check(root_id==case["initial"] and 0<work<=10_000_000 and precision==1 and 0<=gap<=1e-8,"root gate")
    check(gap>=max(0,optimal[1]-policy[0]),"root gap")
    stats=dict(zip(("center_point_calls","linear_backups","cosh_terms","log_terms","geometric_nodes","tail_scalar_steps"),map(int,take("NUMERIC",7))))
    check(take("AUTHORITY",2)==["DENY_ALL"],"authority")
    states=[];selected_services=0;refined_steps=0
    for n in case["nodes"]:
        row=take("STATE",8)
        check(list(map(int,row[:2]))==[n["id"],n["layer"]],"state order")
        choice=row[2] if row[2] in ("-","TAIL") else int(row[2])
        result=dict(choice=choice,optimal=iv(row[3:5]),policy=iv(row[5:7]),actions=[])
        check(result["optimal"][1]>=result["policy"][0],"state consistency")
        remaining=case["layers"]-1-n["layer"]
        if not remaining:
            check(choice=="-" and result["optimal"]==result["policy"],"terminal")
        else:
            for j in range(len(n["actions"])):
                row=take("ACTION",5);check(list(map(int,row[:2]))==[n["id"],j],"action order")
                result["actions"].append(iv(row[2:4]))
            row=take("TAIL",7);check(list(map(int,row[:2]))==[n["id"],remaining],"tail identity")
            tail=iv(row[2:4]);pruned,refined=map(int,row[4:6])
            check(pruned in (0,1) and refined in (0,1) and pruned+refined<=1,"tail flags")
            check(not pruned or (result["actions"] and tail[1]<=max(v[0] for v in result["actions"])),"pruned upper")
            check(refined==int(case["profile"][2]>0 and not pruned),"refinement")
            options=result["actions"]+[tail]
            best=max(range(len(options)),key=lambda j:options[j][0])
            expected="TAIL" if best==len(n["actions"]) else best
            check(choice==expected and result["optimal"]==[options[best][0],max(x[1] for x in options)],"max-lower policy")
            check(choice!="TAIL" or result["policy"]==tail,"fixed tail policy")
            result.update(tail=tail,pruned=pruned,refined=refined)
            selected_services+=int(choice!="TAIL");refined_steps+=remaining*refined
        states.append(result)
    check(cursor==len(rows),"no extra raw output")
    check(states[root_id]["optimal"]==optimal and states[root_id]["policy"]==policy,"root equality")
    services=sum(len(n["actions"]) for n in case["nodes"])
    backups=services+selected_services+refined_steps;nonlinear=case["profile"][2]>0
    geom=(2 if nonlinear else 1)*sum((case["layers"]-1-n["layer"]).bit_length()+1 for n in case["nodes"] if n["layer"]<case["layers"]-1)
    check(stats["center_point_calls"]==(backups if nonlinear else 0),"point count")
    check(stats["linear_backups"]==(0 if nonlinear else backups),"linear count")
    check(stats["tail_scalar_steps"]==refined_steps and stats["geometric_nodes"]==geom,"tail counts")
    check(0<=stats["cosh_terms"]<=32*stats["center_point_calls"] and 0<=stats["log_terms"]<=256*stats["center_point_calls"],"series counts")
    parsed=dict(root_id=root_id,optimal=optimal,policy=policy,gap=gap,work=work,precision=True,stats=stats,states=states)
    check(parsed==read(path/"NATIVE_PARSED.json"),"parsed original matches raw")
    return parsed

def audit_case(case):
    path=Q/case["name"];native=parse_native(case);ref=read(path/"REFERENCE.json")
    exact=case["profile"][2]==0;num=Fraction if exact else D
    convert=Fraction.from_float if exact else D.from_float
    rho,lam=map(convert,case["profile"][1:3])
    a=1+rho;tol=Fraction(0) if exact else D("1e-75")
    ticks=lambda x:num(x)/num(SCALE)
    check(ref["exact"]==exact and num(ref["decimal_comparison_allowance"])==tol,"reference arithmetic")
    ledger={};root_rows=0;max_residual=D(0)
    with (path/"REFERENCE_ROOTS.jsonl").open() as f:
        for line in f:
            row=json.loads(line);rhs,value=num(row["rhs"]),num(row["value"])
            check(rhs not in ledger and row["exact"]==exact,"unique recorded roots")
            check(-convert(case["profile"][4])<=value<=0,"recorded root domain")
            if exact:
                check(a*value==rhs and row["iterations"]==0 and num(row["residual"])==0,"exact recorded root")
            else:
                with localcontext() as ctx:
                    ctx.prec=110
                    residual=(1+D.from_float(case["profile"][1]))*value+D.from_float(case["profile"][2])*((value.exp()+(-value).exp())/2).ln()-rhs
                    check(abs(residual)<=D("1e-85") and abs(D(row["residual"]))<=D("1e-85"),"existing root residual")
                    max_residual=max(max_residual,abs(residual))
                check(0<=row["iterations"]<=80,"recorded iterations")
            ledger[rhs]=value;root_rows+=1
    check(root_rows==ref["scalar_roots"],"recorded root count")
    counts["recorded_roots"]+=root_rows
    def root(rhs):
        if exact:return rhs/a
        check(rhs in ledger,"all needed roots were recorded before this audit")
        return ledger[rhs]
    def close(x,y,label):check(abs(x-y)<=tol,label)
    nodes=case["nodes"];tails=[]
    for n in nodes:
        remaining=case["layers"]-1-n["layer"];terminal,fee=ticks(n["terminal"]),ticks(n["wait_fee"])
        if exact:
            q=1/a;tail=terminal*q**remaining-fee*sum((q**j for j in range(1,remaining+1)),Fraction(0))
        else:
            tail=terminal
            for _ in range(remaining):tail=root(tail-fee)
        tails.append(tail)
    optimum=[None]*len(nodes);selected=[None]*len(nodes);containments=0
    for n in reversed(nodes):
        i=n["id"];actions=[root(optimum[e["next"]]-ticks(e["fee"])) for e in n["actions"]]
        optimum[i]=max([tails[i],*actions])
        choice=native["states"][i]["choice"]
        selected[i]=tails[i] if choice in ("-","TAIL") else root(selected[n["actions"][choice]["next"]]-ticks(n["actions"][choice]["fee"]))
        v=ref["values"][i];check(v["id"]==i,"reference state identity")
        close(optimum[i],num(v["optimal"]),"independent DP")
        close(selected[i],num(v["selected"]),"selected full feedback policy")
        close(tails[i],num(v["tail"]),"independent tail composition")
        check(len(actions)==len(v["actions"]),"reference actions")
        for actual,wanted in zip(actions,v["actions"]):close(actual,num(wanted),"action composition")
        pairs=[(native["states"][i]["optimal"],optimum[i]),(native["states"][i]["policy"],selected[i])]
        if n["layer"]<case["layers"]-1:pairs.extend([(native["states"][i]["tail"],tails[i]),*zip(native["states"][i]["actions"],actions)])
        for endpoints,value in pairs:
            lo,hi=map(convert,endpoints)
            check(lo-tol<=value<=hi+tol,"independent interval containment");containments+=1
    check(containments==ref["containment_checks"],"containment count");counts["containments"]+=containments
    loss=optimum[case["initial"]]-selected[case["initial"]]
    close(loss,num(ref["selected_loss"]),"root reference loss")
    check(-tol<=loss<=convert(native["gap"])+tol,"whole policy loss")
    policy_count=0
    if case["full_enumeration"]:
        decisions=[n for n in nodes if n["layer"]<case["layers"]-1]
        expected=set(product(*(tuple(range(len(n["actions"])))+("TAIL",) for n in decisions)))
        observed=set();global_opt=[None]*len(nodes)
        with (path/"ENUMERATED_POLICIES.jsonl").open() as stream:
            for line in stream:
                row=json.loads(line);choices=row["choices"]
                check(set(choices)=={str(n["id"]) for n in decisions},"all policy coordinates")
                key=tuple(choices[str(n["id"])] for n in decisions)
                check(key in expected and key not in observed,"full policy product")
                observed.add(key);vals=[None]*len(nodes)
                for n in reversed(nodes):
                    i=n["id"]
                    ch="TAIL" if n["layer"]==case["layers"]-1 else choices[str(i)]
                    vals[i]=tails[i] if ch=="TAIL" else root(vals[n["actions"][ch]["next"]]-ticks(n["actions"][ch]["fee"]))
                    close(vals[i],num(row["values"][i]),"independent complete policy")
                    if global_opt[i] is None or vals[i]>global_opt[i]:global_opt[i]=vals[i]
                policy_count+=1
        check(observed==expected and policy_count==ref["policy_enumeration_count"],"enumeration complete")
        for x,y in zip(global_opt,optimum):close(x,y,"DP equals complete policy maximum")
        counts["fraction_policies" if exact else "decimal_policies"]+=policy_count
    else:
        check((path/"ENUMERATED_POLICIES.jsonl").stat().st_size==0 and ref["policy_enumeration_count"] is None,"large DP declared")
    if case["kind"]=="forced":
        check(convert(native["optimal"][1])+tol<root(optimum[case["initial"]]),"no erroneous extra g")
    if case["kind"]=="pruning":
        check(native["states"][0]["pruned"]==1 and native["states"][0]["choice"]==0,"strict pruning")
    counts["states"]+=len(nodes);counts["actions"]+=sum(len(n["actions"]) for n in nodes)
    return dict(name=case["name"],work=native["work"],gap=native["gap"],policy_count=policy_count,
                containment_checks=containments,recorded_roots=root_rows,
                independently_recomputed_reference_residual_max=str(max_residual))

def exact_record(x):
    scale=10**15
    return dict(numerator=str(x.numerator),denominator=str(x.denominator),
                lower_integer=x.numerator*scale//x.denominator,
                upper_integer=-((-x.numerator*scale)//x.denominator),decimal_scale=scale)

def cost_consequences(q):
    p=C/"holding_planning_threshold_review_v1/holding_planning_threshold_v2/SEALED_INPUTS.json"
    check(identity(p)["sha256"]=="771a51f931bd1ded4ea423135bfaf1ce0b6913ccef54e35d688cf0873726d1d1","prior threshold source")
    old=read(p);rho=Fraction.from_float(.02);lam=Fraction.from_float(.005)
    slope_low=1/(1+rho);slope_high=1/(1+rho-lam)
    rows=[]
    for previous in old["rows"]:
        r=next(x for x in q["records"] if x["name"]=="holding_reduction_"+str(previous["budget"]))
        nlo,nhi=map(Fraction.from_float,r["root_policy"])
        blo,bhi=map(Fraction.from_float,previous["baseline_generation"])
        work=r["work"];fee=Fraction(work,SCALE);fixed=Fraction(10_000_000,SCALE)
        check(-4<=nlo-fixed-fee<=nhi-fixed-fee<=0 and -4<=blo-fixed<=bhi-fixed<=0,"negative setup inverse domain")
        dlo,dhi=nlo-bhi-fee,nhi-blo-fee
        result_lo=min(dlo*slope_low,dlo*slope_high)
        result_hi=max(dhi*slope_low,dhi*slope_high)
        verdict="strictly_positive" if result_lo>0 else "strictly_negative" if result_hi<0 else "unresolved"
        rows.append(dict(budget=previous["budget"],baseline=previous["baseline"],old_work=previous["native_work"],
                         new_work=work,pre_setup_difference_bounds=[exact_record(dlo),exact_record(dhi)],
                         complete_declared_setup_utility_difference_bounds=[exact_record(result_lo),exact_record(result_hi)],
                         conclusion=verdict,additional_model_runs=0))
    return dict(schema="hepta.macro-declared-cost-consequence.v1",prior_inputs=identity(p),rows=rows,
                proof="On the negative value domain, 1/(1+rho) <= g' <= 1/(1+rho-lambda). Bound new J minus baseline J minus measured declared work/S, then integrate g'. Fixed setup cost is shared.",
                scope="Exact algebra on existing bound endpoints; declared work tariff; no new physical deployment, no repeated CPU benchmark, no inferred natural-quality benefit.")

def main():
    began=time.perf_counter()
    verified(Q/"QUALIFICATION.json",dict(bytes=54382,sha256="0fbf97580dee967cf070f3ee1c27850df2e3333be8ef8f115c470638d7fa16cb"))
    q=read(Q/"QUALIFICATION.json");check(q["passed"] and [q[k] for k in ("valid_cases","malformed_cases","exact_policies","decimal_policies")]==[39,24,85,87],"original fixed gates")
    ids=read(G/"SCIENTIFIC_ARTIFACT_IDENTITIES.json")
    check(len(ids)==413 and {str(p.relative_to(Q)) for p in Q.rglob("*") if p.is_file()}==set(ids),"exact original artifact tree")
    for name,pin in ids.items():verified(Q/name,pin)
    seal=read(Q/"NATIVE_OUTPUT_SEAL.json")
    check(seal["binary"]==dict(bytes=23773000,sha256="cd732feaf4d8dc832e2da074b73c6af3ab1149eabea8a23882e2dfc8e47768c4"),"binary binding")
    check(not seal["independent_reference_imported"] and not seal["old_numeric_output_parsed"],"declared seal ordering")
    check(len(seal["raw_artifacts"])==252,"63 sealed raw runs")
    for name,pin in seal["raw_artifacts"].items():verified(Q/name,pin)
    executions=[json.loads(line) for line in (Q/"EXECUTIONS.partial.jsonl").read_text().splitlines()]
    check(len(executions)==63 and len({x["name"] for x in executions})==63,"63 single original invocations")
    for entry in executions:
        receipt=read(Q/entry["name"]/"RECEIPT.json")
        check(receipt==entry["receipt"],"partial receipt equality")
        check(receipt["launch_attempts"]==1 and receipt["process_started"] and not receipt["timed_out"] and receipt["failure"] is None,"actual one launch")
        check(receipt["returncode"]==0 if entry["valid"] else receipt["returncode"] not in (None,0),"exit classification")
        for name in ("input.tsv","stdout.tsv","stderr.log"):verified(Q/entry["name"]/name,receipt[name])
    comparisons=[json.loads(line) for line in (Q/"COMPARISONS.partial.jsonl").read_text().splitlines()]
    check(comparisons==q["records"],"all comparison partials retained")
    cases=read(Q/"CASE_DECLARATIONS.json")
    check(len(cases)==39 and {x["name"] for x in cases}=={x["name"] for x in q["records"]},"fixed case catalogue")
    records=[]
    with localcontext() as ctx:
        ctx.prec=100
        for case in cases:
            result=audit_case(case);records.append(result)
            old=next(x for x in q["records"] if x["name"]==case["name"])
            check(old["passed"] and old["precision"] and old["work"]==result["work"] and old["root_gap"]==result["gap"],"primary result matches audit")
    check(counts["fraction_policies"]==85 and counts["decimal_policies"]==87,"fixed total policies")
    import re
    for row in q["rejections"]:
        name=row["name"];raw=(Q/name/"stderr.log").read_text()
        ticks=re.search(r"completed_operations: ([0-9]+)",raw)
        check(row["passed"] and ticks is not None and int(ticks.group(1))==row["attempted_ticks_including_final_rejected_tick"],"exact attempted tick reject")
        check((Q/name/"stdout.tsv").stat().st_size==0,"no partial plan on reject")
    fpath=B/"repo/research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_ndu_v1/SOURCE_FREEZE_V2.json"
    check(identity(fpath)["sha256"]=="c83f28b583e166c15c06148aa7141050a07e82b9ff9772068b3ca66c985acddf","frozen complete source")
    f=read(fpath);sources={}
    for group in ("stage_files","inherited_scientific_sources","build_dependencies"):
        for name,row in f[group].items():
            pin={k:row[k] for k in ("bytes","sha256")}
            check(name not in sources or sources[name]==pin,"source identity consistent");sources[name]=pin
    check(len(sources)==151,"source count")
    for name,pin in sources.items():verified(B/"repo"/name,pin)
    final=read(G/"FINAL_SCIENCE_RECEIPT.json")
    check(final["passed"] and final["scientific_child_exit_code"]==final["stage_wrapper_exit_code"]==0,"actual science success")
    check(final["sources_unchanged"] and final["prior_inputs_unchanged"] and final["binary_before"]==final["binary_after"]==seal["binary"],"actual stable sources")
    check(final["outer_cgroup_observation"]["memory_max"]=="536870912" and final["outer_cgroup_observation"]["cpu_max"]=="100000 100000","actual aggregate limits")
    stage=read(final["stage_receipt"]["path"])
    check(stage["owned_group_cleanup"]["performed_before_artifact_reads"] and stage["owned_group_cleanup"]["live_descendants_after"]==[],"quiescence")
    limits=read(G/"SCIENTIFIC_RESOURCE_LIMITS.json")
    check(len(limits["cpu_affinity"])==1 and limits["address_space_limit_bytes"]==[536870912]*2,"actual per-process limits")
    costs=cost_consequences(q)
    result=dict(schema="hepta.root-progress-tail-actual-review.v1",passed=True,
                original_science_artifacts=413,original_native_calls=63,
                original_qualification=identity(Q/"QUALIFICATION.json"),original_seal=identity(Q/"NATIVE_OUTPUT_SEAL.json"),
                original_source_freeze=identity(fpath),counts=dict(counts),cases=records,
                declared_cost_consequences=costs,additional_native_calls=0,additional_neural_calls=0,
                additional_root_solves=0,training_updates=0,
                numeric_scope="Fraction exact; existing Decimal roots checked at110 digits; recorded roots reused for independent DP/policy checks at100 digits with original nonformal1e-75 allowance.",
                seconds=time.perf_counter()-began)
    folder=B/"root_actual_review_v1"
    folder.mkdir(exist_ok=True)
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (folder/"REVIEW.json").open("xb") as handle:handle.write(raw)
    print(json.dumps(dict(passed=True,path=str(folder/"REVIEW.json"),**identity(folder/"REVIEW.json"),counts=dict(counts),seconds=result["seconds"],cost_rows=costs["rows"]),sort_keys=True))
if __name__=="__main__":
    main()
