"""Fixed synthetic accounting and multiprocess contention cases."""
import copy
from pathlib import Path

from contract import ContractError
from ledger import Bank
from test_support import (admission, cell, finish, identities, plan, plan_hash,
                          processes)


def fresh(root, name, budget="1/1", eta="1/10"):
    directory = Path(root) / name
    directory.mkdir()
    return Bank.create(directory/"bank.sqlite", identities(), 2, budget, eta), directory


def reservation_race(root, a):
    bank, directory = fresh(root, "reservation_race")
    c1, b1 = cell("a", 0, "3/5", "1/50")
    c2, b2 = cell("b", 4, "3/5", "1/50")
    p1, p2 = plan(bank, "reserve_a", [c1]), plan(bank, "reserve_b", [c2])
    rs = processes(bank.path, [{"action":"register","plan":p} for p in (p1,p2)], directory)
    a.processes.extend(rs)
    a.check("reservation race:two actual processes", len(rs)==2 and all(r["exit_code"]==0 and r["ok"] for r in rs))
    accepted = [i for i,r in enumerate(rs) if r["result"]["accepted"]]
    a.check("reservation race:one budget winner", len(accepted)==1
            and rs[1-accepted[0]]["result"]["reason"]=="GLOBAL_RISK_RESERVATION")
    i = accepted[0]
    outcome = finish(bank, (p1,p2)[i], ({c1["coefficients_sha256"]:b1}, {c2["coefficients_sha256"]:b2})[i])
    a.check("reservation race:one commit", outcome["state"]=="COMMITTED")
    a.inspect("reservation_race", bank)


def cas_race(root, a):
    bank, directory = fresh(root, "cas_race")
    c1,b1 = cell("a",0,"2/5","1/50")
    c2,b2 = cell("b",4,"2/5","1/50")
    p1,p2 = plan(bank,"cas_a",[c1]),plan(bank,"cas_b",[c2])
    a.check("CAS:both preallocated", all(bank.register(p)["accepted"] for p in (p1,p2)))
    rs = processes(bank.path, [
        {"action":"commit","plan":p1,"payloads":{c1["coefficients_sha256"]:b1}},
        {"action":"commit","plan":p2,"payloads":{c2["coefficients_sha256"]:b2}}], directory)
    a.processes.extend(rs)
    a.check("CAS:both returned", all(r["exit_code"]==0 and r["ok"] for r in rs))
    a.check("CAS:one successor", sorted(r["result"]["state"] for r in rs)==["COMMITTED","REJECTED"])
    loser = next(r for r in rs if r["result"]["state"]=="REJECTED")
    a.check("CAS:stale rejected",loser["result"]["reason"]=="STALE_REVISION")
    state = a.inspect("cas_race",bank)
    a.check("CAS:failure no refunds",state["head"]["spent"]=="2/5"
            and state["budget"]["reserved_risk"]=="4/5"
            and state["budget"]["allocated_eta"]=="1/25")
    c3,_=cell("c",8,"2/5")
    rejected=bank.register(plan(bank,"rebased_c",[c3]))
    a.check("CAS:rebased cannot spend remainder twice",rejected["reason"]=="GLOBAL_RISK_RESERVATION")
    a.inspect("cas_race_final",bank)


def duplicate_race(root,a):
    bank,directory=fresh(root,"duplicate_race")
    c,b=cell("a",0,"3/10","1/100")
    p=plan(bank,"same_operation",[c])
    rs=processes(bank.path,[{"action":"register","plan":p}]*2,directory)
    a.processes.extend(rs)
    a.check("same plan:one reservation",all(r["ok"] for r in rs)
            and rs[0]["result"]==rs[1]["result"])
    directory2=directory/"finish"
    directory2.mkdir()
    jobs=[{"action":"commit","plan":p,"payloads":{c["coefficients_sha256"]:b}}]*2
    rs=processes(bank.path,jobs,directory2)
    a.processes.extend(rs)
    a.check("same plan:identical commit receipt",all(r["ok"] for r in rs)
            and rs[0]["result"]==rs[1]["result"])
    data=a.inspect("duplicate_race",bank)
    a.check("same plan:one charge and bank transition",data["budget"]["reservation_revision"]==1
            and data["head"]["revision"]==1 and data["budget"]["reserved_risk"]=="3/10")
    changed=copy.deepcopy(p)
    changed["cells"][0]["risk_bound"]="1/10"
    a.raises("same id:changed plan","OPERATION_IDENTITY_CONFLICT",lambda:bank.register(changed))
    evidence,payloads=admission(p,{c["coefficients_sha256"]:b})
    evidence["assessment_sha256"]="a"*64
    a.raises("same id:changed assessment","FINISH_IDENTITY_CONFLICT",
             lambda:bank.finish(p["operation_id"],plan_hash(p),"commit",evidence,payloads))


def exact_and_identity(root,a):
    bank,_=fresh(root,"exact","3/10","3/1000")
    for i,risk,eta in ((0,"1/10","1/1000"),(1,"1/5","1/500")):
        c,b=cell(str(i),i*4,risk,eta)
        p=plan(bank,"exact_"+str(i),[c])
        a.check("exact:reserve:"+str(i),bank.register(p)["accepted"])
        a.check("exact:commit:"+str(i),finish(bank,p,{c["coefficients_sha256"]:b})["state"]=="COMMITTED")
    tiny="1/"+str(10**100)
    c,_=cell("tiny_risk",8,tiny,"0/1")
    a.check("exact:sub-float risk refused",
            bank.register(plan(bank,"tiny_risk",[c]))["reason"]=="GLOBAL_RISK_RESERVATION")
    c,_=cell("tiny_eta",8,"0/1",tiny)
    a.check("exact:sub-float eta refused",
            bank.register(plan(bank,"tiny_eta",[c]))["reason"]=="GLOBAL_ETA_RESERVATION")
    data=a.inspect("exact",bank)
    a.check("exact:full budget exact",data["budget"]["reserved_risk"]=="3/10"
            and data["budget"]["allocated_eta"]=="3/1000")
    other,_=fresh(root,"identity")
    c,_=cell("valid",0)
    good=plan(other,"good",[c])
    for k in identities():
        bad=copy.deepcopy(good)
        bad["operation_id"]="bad_"+k
        bad["binding"][k]="a"*64
        a.check("identity:"+k,other.register(bad)["reason"]=="STALE_BINDING")
    for key,reason in (("bank_sha256","STALE_BANK"),("support_sha256","STALE_SUPPORT")):
        bad=copy.deepcopy(good)
        bad["operation_id"]="bad_"+key
        bad["expected"][key]="a"*64
        a.check("expected:"+key,other.register(bad)["reason"]==reason)
    for field,value,code in (("risk_bound","-1/10","NONNEGATIVE_BUDGET_REQUIRED"),
                             ("eta","-1/100","NONNEGATIVE_BUDGET_REQUIRED"),
                             ("risk_bound",0.1,"RATIONAL_STRING_REQUIRED"),
                             ("eta",0.01,"RATIONAL_STRING_REQUIRED")):
        bad=copy.deepcopy(good)
        bad["cells"][0][field]=value
        a.raises("invalid "+field+str(value),code,lambda bad=bad:other.register(bad))
    state=a.inspect("identity",other)
    a.check("invalid identity:unspent",state["budget"]["reservation_revision"]==0)
    wrong=identities()
    wrong["backbone_sha256"]="b"*64
    a.raises("reader stale backbone","READER_BINDING",lambda:other.view(wrong))


def rejection_and_payload(root,a):
    bank,_=fresh(root,"rejections")
    c,b=cell("a",0)
    d,_=cell("b",0)
    p=plan(bank,"overlap_batch",[c,d])
    a.check("whole batch overlap rejected",bank.register(p)["reason"]=="SUPPORT_OVERLAP")
    p=plan(bank,"failed_assessment",[c])
    a.check("failed assessment was preallocated",bank.register(p)["accepted"])
    a.check("failed assessment rejected",finish(bank,p,{},False)["reason"]=="ASSESSMENT_FAILED")
    p=plan(bank,"bad_payload",[c])
    a.check("payload plan accepted",bank.register(p)["accepted"])
    evidence,payloads=admission(p,{c["coefficients_sha256"]:"YmFk"})
    a.raises("wrong payload identity","PAYLOAD_IDENTITY",
             lambda:bank.finish(p["operation_id"],plan_hash(p),"commit",evidence,payloads))
    a.check("payload failure leaves queryable pending",
            bank.lookup(p["operation_id"],plan_hash(p))["state"]=="PENDING")
    stopped=bank.finish(p["operation_id"],plan_hash(p),"abort")
    delayed=finish(bank,p,{c["coefficients_sha256"]:b})
    a.check("explicit abort fences delayed commit",stopped==delayed and delayed["state"]=="ABORTED")
    state=a.inspect("rejections",bank)
    a.check("assessment/abort cannot refund risk or eta",
            state["head"]["revision"]==0 and state["budget"]["reserved_risk"]=="1/5"
            and state["budget"]["allocated_eta"]=="1/500")
    c1,b1=cell("batch_a",0,"1/10","1/1000")
    c2,b2=cell("batch_b",4,"1/5","1/500")
    p=plan(bank,"whole_batch",[c1,c2])
    a.check("two-cell batch:one reservation",bank.register(p)["accepted"])
    outcome=finish(bank,p,{c1["coefficients_sha256"]:b1,c2["coefficients_sha256"]:b2})
    a.check("two-cell batch:one complete revision",outcome["state"]=="COMMITTED"
            and outcome["revision"]==1 and outcome["cell_count"]==2 and outcome["spent"]=="3/10")
    state=a.inspect("rejections_and_batch",bank)
    a.check("two-cell batch:global reserved includes failures",
            state["budget"]["reserved_risk"]=="1/2" and state["budget"]["allocated_eta"]=="1/200")


def eta_reservation_race(root,a):
    bank,directory=fresh(root,"eta_reservation_race")
    c1,_=cell("a",0,"1/10","3/50")
    c2,_=cell("b",4,"1/10","3/50")
    ps=[plan(bank,"eta_a",[c1]),plan(bank,"eta_b",[c2])]
    rs=processes(bank.path,[{"action":"register","plan":p} for p in ps],directory)
    a.processes.extend(rs)
    a.check("eta race:both actual processes",all(r["ok"] and r["exit_code"]==0 for r in rs))
    accepted=[i for i,r in enumerate(rs) if r["result"]["accepted"]]
    a.check("eta race:one confidence winner",len(accepted)==1
            and rs[1-accepted[0]]["result"]["reason"]=="GLOBAL_ETA_RESERVATION")
    winner=ps[accepted[0]]
    bank.finish(winner["operation_id"],plan_hash(winner),"abort")
    data=a.inspect("eta_reservation_race",bank)
    a.check("eta race:aborted test does not refund",data["budget"]["allocated_eta"]=="3/50"
            and data["head"]["revision"]==0)
