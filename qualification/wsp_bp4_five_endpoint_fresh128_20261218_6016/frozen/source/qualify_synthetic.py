"""Data-free controls: no original Actor, original world draw or entropy call."""
from pathlib import Path
import ast,builtins,hashlib,json,symtable,time,types
from fractions import Fraction as F
import run_fresh128 as r
from proposal_adapter import original_single_proposal,sample
from stats_descriptive import summarize,unpack_fraction
from fixed_value_core import evaluate
ROOT=Path(__file__).resolve().parents[1]

def main():
    checks=[]
    def ok(name,test):
        if not test:raise AssertionError(name)
        checks.append({"name":name,"passed":True})
    ok("five immutable endpoints and fixed evaluation order", r.EXPECTED_ARMS == ["parent","robust_f32","matched_bp4_f32","new_direct_f32","new_autograd_f32"])
    ok("three primary comparisons fixed before entropy", r.PAIRWISE[:3] == (("direct_minus_autograd","new_direct_f32","new_autograd_f32"),("direct_minus_BP4","new_direct_f32","matched_bp4_f32"),("autograd_minus_BP4","new_autograd_f32","matched_bp4_f32")))
    arr=r.np.array([0.,-0.,.1,r.np.nextafter(0.,1.),1e308],dtype=float)
    decoded=json.loads(r.canonical({"posterior":arr,"nested":arr.reshape(1,-1)}))
    ok("binary64 JSON word roundtrip",r.np.array_equal(r.np.asarray(decoded["posterior"]).view(r.np.uint64),arr.view(r.np.uint64)))
    rejected=False
    try:r.canonical({"x":r.np.array([float("nan")])})
    except ValueError:rejected=True
    ok("nonfinite JSON rejected",rejected)
    values={"a":[F(0),F(-1,3),F(2,5),F(1,10**5000+1)],"b":[F(2,5),F(0)]}
    table,idx=r.exact_value_table(values)
    ok("lossless rational interning",all([unpack_fraction(table["table"][int(i)]) for i in idx[k]]==v for k,v in values.items()))
    stat=summarize([F(-1),F(0),F(1)],F(2))
    ok("descriptive moments and no confidence claim",unpack_fraction(stat["mean_exact"])==0 and unpack_fraction(stat["sample_variance_exact"])==1 and stat["negative_roots"]==stat["positive_roots"]==1 and stat["alpha_allocated"]=="0" and not stat["statistical_test"])
    _,_,evidence=original_single_proposal((ROOT/"inputs/original_sources/run_kaggle_holdout.py").read_bytes())
    ok("original proposal AST compiles without drawing",evidence["choice_call_count"]==6)
    fake_np=types.SimpleNamespace(random=types.SimpleNamespace(default_rng=lambda seed:seed))
    blacklist=frozenset(["old"]+["excluded_"+str(i) for i in range(3951)])
    domain={"prior_distances":["synthetic"],"train_domain":{},"ood_domain":{}}
    one=(1).to_bytes(16,"big");block=bytes(16)+one*4095;tape=block+block;logs=[]
    draw=lambda d,c,dm,rng,split,i:{"label":"old" if rng==0 else "new"}
    rows,receipt=sample(fake_np,None,domain,tape,blacklist,draw,lambda p:p["label"],logs.append,lambda:None,"SYNTHETIC_NOT_A_WORLD")
    ok("fixed3952 rejection and retained duplicates",len(rows)==128 and receipt["unique_new_physical_signatures"]==1 and receipt["duplicates_retained"]==127 and len(logs)==130)
    ok("domain acceptance order",all(receipt["domains"][s]["accepted"]==64 and receipt["domains"][s]["historical_rejections"]==1 for s in ("iid","ood")) and rows[0]["proposal_slot"]==rows[64]["proposal_slot"]==1)
    rejected=False
    try:sample(fake_np,None,domain,bytes(131072),blacklist,draw,lambda p:p["label"],lambda _:None,lambda:None,"SYNTHETIC_NOT_A_WORLD")
    except RuntimeError:rejected=True
    ok("fixed tape exhaustion aborts",rejected)
    masks=((False,True,True,False,False,False),(False,False,False,False,True,True))
    rewards=((F(0),)*6,(F(0),F(0),F(0),F(0),F(0),F(1)))
    def law(fee):
        return {"n":2,"masks":masks,"rewards":rewards,"edges":(
            (None,((F(1),1,F(0)),),((F(1),1,F(fee)),),None,None,None),(None,)*6)}
    laws={"independent":law(0),"learned":law(2)}
    count={}
    ok("complete backward exact values",evaluate(laws["independent"],[1,5],count,2,4)==[F(1),F(1)] and evaluate(laws["learned"],[2,5],count,2,4)==[F(-1),F(1)])
    tree=ast.parse((ROOT/"source/run_fresh128.py").read_text())
    loops=[x for x in ast.walk(tree) if isinstance(x,ast.For) and isinstance(x.target,ast.Name) and x.target.id=="arm" and x.body and isinstance(x.body[0],ast.Assign) and any(isinstance(t,ast.Name) and t.id=="current_arm" for t in x.body[0].targets)]
    ok("one production Actor initialization block",len(loops)==1)
    init=[]
    for statement in loops[0].body:
        if isinstance(statement,ast.For):break
        init.append(statement)
    class SyntheticConstructorFailure(Exception):pass
    def fail(_):raise SyntheticConstructorFailure()
    ns={"arm":"synthetic_new","models":{"synthetic_new":{}},"Actor":fail,"time":time}
    ns.update({k:["OLD_ARM_SENTINEL"] for k in ("q","belief","logits","mass","bank")})
    try:exec(compile(ast.Module(body=init,type_ignores=[]),"production_init_failure_fixture","exec"),ns)
    except SyntheticConstructorFailure:pass
    ok("constructor failure cannot relabel old arrays",ns["current_arm"]=="synthetic_new" and all(ns[k]==[] for k in ("q","belief","logits","mass","bank")))
    unresolved=[]
    for path in sorted((ROOT/"source").glob("*.py")):
        symbols=symtable.symtable(path.read_text(),str(path),"exec")
        allowed=set(dir(builtins))|{s.get_name() for s in symbols.get_symbols() if s.is_assigned() or s.is_imported()}|{"__file__","__name__"}
        def walk(node):
            for symbol in node.get_symbols():
                if symbol.is_global() and symbol.is_referenced() and symbol.get_name() not in allowed:
                    unresolved.append([path.name,node.get_name(),symbol.get_name()])
            for child in node.get_children():walk(child)
        walk(symbols)
    ok("static referenced global names resolved",not unresolved)
    guard=r.RoundingGuard();profile=r.observe(r.np,r.scipy,guard)
    if r.canonical(profile)!=r.canonical(json.loads((ROOT/"NUMERIC_PROFILE_FROZEN.json").read_bytes())):raise RuntimeError("observed profile drift")
    result={"schema":"prospective128-data-free-qualification-v1","checks":checks,"original_proposal_ast":evidence,
        "actor_calls":0,"original_proposal_calls":0,"real_worlds_generated":0,"entropy_calls":0,
        "synthetic_stub_records_only":128,"synthetic_value_state_updates":count["fresh_value_updates"],
        "source_sha256":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/"source").glob("*.py"))},
        "observed_numeric_profile_sha256":hashlib.sha256((ROOT/"NUMERIC_PROFILE_FROZEN.json").read_bytes()).hexdigest()}
    r.save(ROOT/"QUALIFICATION.json",result)
    print(json.dumps({"checks":len(checks),"passed":True,"actor_calls":0,"worlds":0,"entropy":0}))

if __name__=="__main__":main()
