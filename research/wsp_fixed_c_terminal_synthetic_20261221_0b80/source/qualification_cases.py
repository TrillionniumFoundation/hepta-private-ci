"""Frozen synthetic checks; called only by the separately bounded entry."""
from fractions import Fraction as F
import copy


def need(ok,text):
    if not ok:raise ValueError(text)


def new_counts():
    return dict(terminal_requested=0,terminal_completed=0,path_requested=0,path_completed=0,
        primary_forward_requested=0,primary_forward_completed=0,reference_forward_requested=0,
        reference_forward_completed=0,solve_requested=0,solve_completed=0,
        eta_requested=0,eta_completed=0,exhaustive_reference_requested=0,exhaustive_reference_completed=0,
        deterministic_reference_policies=0,pair_eta_checks=0,rejections_requested=0,rejections_confirmed=0,
        incomplete_cases=0,actual305_reads=0,Actor=0,Bellman_DP=0,cloud_requests=0)


def run(data,box,path,refpath,brute,budget,emit,counts,passed):
    results={}
    def solve(rows,alpha,cap,limit=81):
        budget();counts["solve_requested"]+=1
        def one(item):counts["eta_completed"]+=1;budget()
        atoms={r["fee"]+d for r in rows for d in ((F(-1),F(0),F(1)) if r["can_commit"] else (F(0),))}
        counts["eta_requested"]+=min(limit,len(atoms))
        result=box.solve(rows,alpha,cap,emit=one,eta_limit=limit)
        counts["solve_completed"]+=1;return result
    def reference(rows,alpha,cap):
        counts["exhaustive_reference_requested"]+=1
        r=brute.enumerate_reference(rows,alpha,cap,budget)
        counts["exhaustive_reference_completed"]+=1
        counts["deterministic_reference_policies"]+=r["deterministic_policies"]
        counts["pair_eta_checks"]+=r["pair_eta_checks"];return r
    def compare(primary,other):
        need(primary["status"]==other["status"],"reference status")
        need(primary["exact_minimum_family_CVaR"]==other["exact_minimum_family_CVaR"],"exact risk floor")
        if primary["best"] is not None:need(primary["best"]["mean"]==other["best"]["mean"],"exact global optimum")
    def primary_forward(f,law):
        counts["primary_forward_requested"]+=1
        r=path.collect(f["world"],law,f["actions"],budget)
        counts["primary_forward_completed"]+=1;return r
    def reference_forward(f,law):
        counts["reference_forward_requested"]+=1
        r=refpath.enumerate_fixed(f["world"],law,f["actions"],budget)
        counts["reference_forward_completed"]+=1;return r
    for c in data["terminal_cases"]:
        counts["terminal_requested"]+=1
        rows=[{**r,**{k:F(r[k]) for k in ("mass","fee","correct")}} for r in c["rows"]]
        alpha,cap=F(c["alpha"]),F(c["cap"])
        a=solve(rows,alpha,cap);b=reference(rows,alpha,cap);compare(a,b)
        results[c["id"]]=(rows,alpha,cap,a,b)
        counts["terminal_completed"]+=1
        emit("terminal",dict(id=c["id"],primary=a,reference=b));passed.append(c["id"])
    for c in data["incomplete_cases"]:
        rows,alpha,cap,full,ref=results[c["source"]]
        a=solve(rows,alpha,cap,c["eta_limit"])
        need(a["status"]=="INCOMPLETE" and a["exact_minimum_family_CVaR"] is None,"incomplete honest status")
        if a["best"] is not None:
            need(a["feasible_lower_bound"]<=ref["best"]["mean"]<=a["upper_bound"],"incomplete enclosure")
            need(a["upper_bound"]>a["feasible_lower_bound"],"nonzero retained uncertainty")
        counts["incomplete_cases"]+=1;emit("incomplete",dict(id=c["id"],primary=a));passed.append(c["id"])
    for f in data["path_cases"]:
        counts["path_requested"]+=1
        a=primary_forward(f,f["own"]);b=reference_forward(f,f["own"]);c=reference_forward(f,f["audit"])
        path.bind_audit_collection(a,b);path.bind_audit_collection(a,c)
        need(a["rows"]==b["rows"],"independent arrival rows")
        for k in ("calls","continuation","task_fees"):need(a[k]==b[k],"independent "+k)
        need(len(a["rows"])==f["expected_cells"] and a["formal_terminal_histories"]==f["expected_histories"],"frozen terminal counts")
        need(a["decisions_visited"]==f["expected_primary_nodes"] and b["explicit_history_nodes"]==f["expected_tree_nodes"],"frozen prefix counts")
        alpha,cap=F(19,20),F(f["cap"])
        solved=solve(a["rows"],alpha,cap);reference_result=reference(a["rows"],alpha,cap);compare(solved,reference_result)
        need(solved["best"] is not None,"synthetic path feasible")
        decisions=dict(zip((r["key"] for r in a["rows"]),solved["best"]["decisions"]))
        need(all(decisions[r["key"]]==0 for r in a["rows"] if r["mass"]==0),"nominal-zero fixed STOP")
        evaluated={}
        for name,collection in (("own",b),("audit",c)):
            e=refpath.audit_policy(collection["rows"],decisions,alpha)
            pmf=box.payoff_pmf(collection["rows"],[decisions[r["key"]] for r in collection["rows"]])
            need(e["payoff"]==pmf and e["mean"]==box.mean(pmf) and e["cvar"]==box.cvar(pmf,alpha),"independent complete payoff")
            evaluated[name]=e
        if f["id"]=="owner_canonical_residual_one":need(set(a["terminal_fee_residuals"].values())=={F(1)},"Owner canonical counterexample")
        counts["path_completed"]+=1
        emit("path",dict(id=f["id"],collection=a,reference_own=b,reference_audit=c,solution=solved,reference=reference_result,evaluation=evaluated));passed.append(f["id"])
    def reject(name,fn):
        counts["rejections_requested"]+=1
        try:fn()
        except (ValueError,TypeError) as exc:
            counts["rejections_confirmed"]+=1;emit("rejection",dict(id=name,type=type(exc).__name__,message=str(exc)));passed.append(name);return
        raise AssertionError("unexpected acceptance: "+name)
    rows,alpha,cap,a,_=results["one_fractional"]
    for name,kind in (("short_witness","short"),("long_witness","long"),("float_witness","float"),("integer_witness","integer"),("non_bool_feasibility","flag")):
        w=copy.deepcopy(a["best"])
        if kind=="short":w["decisions"]=[]
        elif kind=="long":w["decisions"].append(F(0))
        elif kind=="float":w["decisions"][0]=float(w["decisions"][0])
        elif kind=="integer":w["decisions"][0]=0
        else:w["feasible"]=1
        reject(name,lambda w=w:box.verify_eta(rows,alpha,cap,w))
    rr,aa,cc,aaresult,_=results["ratio_tie"]
    w=copy.deepcopy(aaresult["best"]);w["decisions"]=[F(1,10),F(1,10)];w["fractional_cells"]=[0,1]
    reject("two_fractional_tie_witness",lambda:box.verify_eta(rr,aa,cc,w))
    decisions={r["key"]:x for r,x in zip(rows,a["best"]["decisions"])}
    reject("float_reference_alpha",lambda:refpath.audit_policy(rows,decisions,float(alpha)))
    bad=copy.deepcopy(decisions);bad[rows[0]["key"]]=0.1
    reject("float_reference_decision",lambda:refpath.audit_policy(rows,bad,alpha))
    badrows=copy.deepcopy(rows);badrows[0]["mass"]=1.0
    reject("float_reference_row",lambda:refpath.audit_policy(badrows,decisions,alpha))
    f=data["path_cases"][0];original=reference_forward(f,f["own"])
    badlaw=copy.deepcopy(f["audit"]);badlaw["edges"][0][1][0][2]=.5
    changed=reference_forward(f,badlaw)
    reject("alternate_fee_structure",lambda:path.bind_audit_collection(original,changed))
    badlaw=copy.deepcopy(f["own"]);badlaw["edges"][0][1].pop(1)
    reject("missing_zero_branch",lambda:primary_forward(f,badlaw))
    badrows=copy.deepcopy(rows);badrows[0]["fee"]=F(1<<16384)
    reject("oversized_fraction",lambda:box.validate(badrows,alpha))
    need(counts["rejections_confirmed"]==len(data["rejection_cases"]),"all frozen rejection cases")
    expected=dict(terminal_requested=20,terminal_completed=20,path_requested=6,path_completed=6,
        primary_forward_requested=7,primary_forward_completed=6,reference_forward_requested=14,
        reference_forward_completed=14,solve_requested=28,solve_completed=28,
        exhaustive_reference_requested=26,exhaustive_reference_completed=26,
        rejections_requested=12,rejections_confirmed=12,incomplete_cases=2)
    need(all(counts[k]==v for k,v in expected.items()),"complete frozen qualification counts")
    need(counts["eta_requested"]==counts["eta_completed"]<=28*81,"complete eta accounting")
    need(len(passed)==40 and len(set(passed))==40,"all forty distinct cases")
    budget()
