"""Data-free qualification: no Actor, original world draw, or entropy calls."""
from pathlib import Path
import hashlib,json,sys,types
from fractions import Fraction as F
import run_fresh128 as r
from proposal_adapter import original_single_proposal,sample
from stats_exact import cp_upper,paired_summary,unpack_fraction,display_lower,display_upper
ROOT=Path(__file__).resolve().parents[1]
def main():
    checks=[]
    def ok(name,test):
        if not test:raise AssertionError(name)
        checks.append({"name":name,"passed":True})
    arr=r.np.array([0.,-0.,.1,r.np.nextafter(0.,1.),1e308],dtype=float)
    decoded=json.loads(r.canonical({"posterior":arr,"terminal_rewards":arr.reshape(1,-1),"scalar":r.np.int64(3)}))
    ok("ndarray JSON binary64 words",r.np.array_equal(r.np.asarray(decoded["posterior"]).view(r.np.uint64),arr.view(r.np.uint64)))
    ok("nested ndarray extent",r.np.asarray(decoded["terminal_rewards"]).shape==(1,5) and decoded["scalar"]==3)
    rejected=False
    try:r.canonical({"x":r.np.array([float("nan")])})
    except ValueError:rejected=True
    ok("nonfinite JSON rejected",rejected)
    values={"a":[F(0),F(-1,3),F(2,5),F(1,10**5000+1)],"b":[F(2,5),F(0),F(-1,3)]}
    table,idx=r.exact_value_table(values)
    ok("lossless rational interning including huge denominator",all([unpack_fraction(table["table"][int(i)]) for i in idx[k]]==v for k,v in values.items()))
    cp=cp_upper(0,64)
    ok("CP zero-failure outer bound",(1-cp)**64<=F(1,20) and (1-(cp-F(1,2**48)))**64>F(1,20))
    cp=cp_upper(3,8)
    from math import comb
    cdf=lambda p:sum((F(comb(8,j))*p**j*(1-p)**(8-j) for j in range(4)),F(0))
    ok("CP nonzero-failure outer bound",cdf(cp)<=F(1,20) and cdf(cp-F(1,2**48))>F(1,20))
    ok("CP all failures upper one",cp_upper(64,64)==1)
    span=F(101,40)+F(1,2**48)
    ok("exact mean gate zero and negative reject",not paired_summary([F(0)]*64,span,True)["exact_hoeffding_positive"] and not paired_summary([-span]*64,span,True)["exact_hoeffding_positive"])
    ok("exact mean gate declared maximal positive accepts",paired_summary([span]*64,span,True)["exact_hoeffding_positive"])
    rejected=False
    try:paired_summary([F(0)]*63,span,True)
    except ValueError:rejected=True
    ok("primary incomplete n rejected",rejected)
    draw,signature,evidence=original_single_proposal((ROOT/"inputs/original_sources/run_kaggle_holdout.py").read_bytes())
    ok("original six-choice AST compiles without drawing",evidence["choice_call_count"]==6)
    # This invokes the sampling CONTROL FLOW with a string-alphabet stub.
    # It never calls the original proposal, any real RNG, or task validation.
    fake_np=types.SimpleNamespace(random=types.SimpleNamespace(default_rng=lambda seed:seed))
    blacklist=frozenset(["old"]+["excluded_"+str(i) for i in range(3439)])
    domain={"prior_distances":["synthetic"],"train_domain":{},"ood_domain":{}}
    one=(1).to_bytes(16,"big");block=bytes(16)+one*4095;tape=block+block;logs=[]
    synthetic_draw=lambda d,c,dm,rng,split,i:{"label":"old" if rng==0 else "new"}
    rows,receipt=sample(fake_np,None,domain,tape,blacklist,synthetic_draw,lambda p:p["label"],logs.append,lambda:None,"SYNTHETIC_NOT_A_WORLD")
    ok("fixed blacklist rejection and retained new duplicates",len(rows)==128 and receipt["unique_new_physical_signatures"]==1 and receipt["duplicates_retained"]==127 and len(logs)==130)
    ok("per-domain fixed budget and order",all(receipt["domains"][s]["accepted"]==64 and receipt["domains"][s]["historical_rejections"]==1 for s in ("iid","ood")) and rows[0]["proposal_slot"]==1 and rows[64]["proposal_slot"]==1)
    rejected=False
    try:sample(fake_np,None,domain,bytes(131072),blacklist,synthetic_draw,lambda p:p["label"],lambda _:None,lambda:None,"SYNTHETIC_NOT_A_WORLD")
    except RuntimeError:rejected=True
    ok("fixed tape exhaustion aborts without replenishment",rejected)
    ok("displayed confidence bounds rounded outward",F(display_lower(F(1,3)))<=F(1,3) and F(display_upper(F(1,3)))>=F(1,3) and display_upper(F(1))==1.)
    # Execute the actual production initialization AST with a constructor
    # that raises; an old arm's arrays must not be relabelled as the new arm.
    import ast,time
    tree=ast.parse((ROOT/"source/run_fresh128.py").read_text())
    loops=[x for x in ast.walk(tree) if isinstance(x,ast.For) and isinstance(x.target,ast.Name) and x.target.id=="arm" and
        x.body and isinstance(x.body[0],ast.Assign) and any(isinstance(t,ast.Name) and t.id=="current_arm" for t in x.body[0].targets)]
    ok("one production actual-Actor initialization block",len(loops)==1)
    init=[]
    for statement in loops[0].body:
        if isinstance(statement,ast.For):break
        init.append(statement)
    class SyntheticConstructorFailure(Exception):pass
    def rejected_constructor(_):raise SyntheticConstructorFailure()
    ns={"arm":"synthetic_new","models":{"synthetic_new":{}},"Actor":rejected_constructor,"time":time}
    ns.update({k:["OLD_ARM_SENTINEL"] for k in ("q","belief","logits","mass","bank")})
    try:exec(compile(ast.Module(body=init,type_ignores=[]),"real_actor_init_failure_fixture","exec"),ns)
    except SyntheticConstructorFailure:pass
    ok("constructor failure cannot misattribute previous-arm arrays",ns["current_arm"]=="synthetic_new" and all(ns[k]==[] for k in ("q","belief","logits","mass","bank")))
    guard=r.RoundingGuard();profile=r.observe(r.np,r.scipy,guard)
    if r.canonical(profile)!=r.canonical(json.loads((ROOT/"NUMERIC_PROFILE_FROZEN.json").read_text())):raise RuntimeError("profile changed since initial data-free qualification")
    result={"schema":"fresh128-data-free-qualification-v1","checks":checks,"original_proposal_ast":evidence,
        "actor_calls":0,"original_proposal_calls":0,"real_worlds_generated":0,"entropy_calls":0,
        "synthetic_stub_records_only":128,"source_sha256":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/"source").glob("*.py"))},
        "observed_numeric_profile_sha256":hashlib.sha256((ROOT/"NUMERIC_PROFILE_FROZEN.json").read_bytes()).hexdigest()}
    r.save(ROOT/"QUALIFICATION_FINAL_V2.json",result)
    print(json.dumps({"checks":len(checks),"passed":True,"actor_calls":0,"worlds":0,"entropy":0,"profile_sha256":result["observed_numeric_profile_sha256"]}))
if __name__=="__main__":main()

