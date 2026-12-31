"""Read-only Fraction review of the saved whole-box certificate; no graph imports."""
from fractions import Fraction as F
from decimal import Decimal, localcontext
from pathlib import Path
import ast, hashlib, json, sys, time

ROOT=Path(__file__).resolve().parents[1]
Q=ROOT/"q_binary_recheck"
P=ROOT.parent/"prior/PFT_HCSN_Async_Prepared_Source_V1"
OUT=Path(__file__).with_name("FRACTION_PEER_REVIEW.json")
PINS={
"tools/hcsn/feature_centered_inverse_20261230_r2/centered.py":"2b72560e5639040a0dcdc9ba9a47a60f14a3674db6fc3a213f695f6399ddd232",
"tools/hcsn/feature_window_inverse_20261230_r2/interval_ad.py":"2af4792223a24714dd19fa3ec0b625cffd7b0f82e4d40d7e9f7c8b39dbaf5009",
"tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json":"1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7",
"tools/hcsn/feature_identifiability_20261230_r2/model.py":"8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0"}
def need(ok,label):
    if not ok: raise AssertionError(label)
def ident(p):
    b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(p):return json.loads(p.read_text())
def literal(p,name):
    body=ast.parse(p.read_text()).body
    constants={t.id:n.value.value for n in body if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant)
               for t in n.targets if isinstance(t,ast.Name)}
    nodes=[n.value for n in body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
    need(len(nodes)==1,"unique assignment "+name)
    node=nodes[0]
    if isinstance(node,ast.Dict):
        return {constants[k.id] if isinstance(k,ast.Name) else ast.literal_eval(k):ast.literal_eval(v)
                for k,v in zip(node.keys,node.values)}
    return ast.literal_eval(node)
def pair(x):
    need(type(x)is list and len(x)==2 and all(type(v)is str for v in x),"rational pair")
    v=F(int(x[0]),int(x[1]));need([str(v.numerator),str(v.denominator)]==x,"canonical rational")
    return v
def binary(x):
    need(type(x)is list and len(x)==4 and all(type(v)is int for v in x),"binary tuple")
    sign,m,e,bits=x;need(sign in(0,1) and m>=0 and bits==m.bit_length(),"finite binary")
    if not m:
        need((sign,e,bits)==(0,0,0),"canonical zero");return F(0)
    need(m%2==1 and -8192<=e<=8192,"canonical bounded binary")
    return F(-m if sign else m)*F(2)**e
def iv(x):
    need(set(x)=={"binary_endpoints","rational_endpoints"},"interval keys")
    need(len(x["binary_endpoints"])==len(x["rational_endpoints"])==2,"two endpoints")
    b=tuple(map(binary,x["binary_endpoints"]));need(b==tuple(map(pair,x["rational_endpoints"])),"binary/rational identity")
    need(b[0]<=b[1],"ordered interval");return b
def scalar(x):
    b=iv(x);need(b[0]==b[1],"upper singleton");return b[1]
def summ(xs):
    lo,hi=F(0),F(0)
    for a,b in xs:lo+=a;hi+=b
    return lo,hi
def mul(a,x):return min(a*x[0],a*x[1]),max(a*x[0],a*x[1])
def mag(x):return max(abs(x[0]),abs(x[1]))
def enc(x):return [str(x.numerator),str(x.denominator)]
def dec(x):
    with localcontext()as c:c.prec=40;return str(Decimal(x.numerator)/Decimal(x.denominator))

def run():
    path=Q/"result/BINARY_Q_RESULT.json";data=read(path)
    need(ident(path)["sha256"]=="c66e22ede3e225b8c3cf578524d4994b6d1ad0273e7f01014c200c3eceabe507","fixed result hash")
    freeze=read(Q/"SOURCE_FREEZE.json");afreeze=read(P/"SOURCE_FREEZE_V1.json")
    deps=read(P/"FIXED_DEPENDENCIES_V1.json");bindings=literal(P/"actual_bindings.py","PINS")
    dm={r["path"]:{k:r[k]for k in("bytes","sha256")}for r in deps["files"]}
    need(data["source_ref"]==deps["ref"]=="020b83f3208b06d1413e1da5642c6003ea6dd35f","source ref")
    need(literal(Q/"check_binary_q.py","PINS")==PINS,"independent pins")
    ids={}
    for name,h in PINS.items():
        key="fixture_root/"+name;got=ident(P/key);need(got["sha256"]==h,"source hash "+name)
        need(got==dm[key]==bindings[key]==afreeze["files"][key],"original async binding "+name)
        need(got==data["sources_before"][name]==data["sources_after"][name],"before/after source "+name)
        ids[name]=got
    need(set(data["sources_before"])==set(data["sources_after"])==set(PINS),"four sources")
    for name,want in freeze["files"].items():need(ident(Q/name)==want,"recheck freeze "+name)
    need(ident(Q/"check_binary_q.py")==data["script_identity"],"executed script")
    need(ident(P/"actual_bindings.py")==afreeze["files"]["actual_bindings.py"],"async binding freeze")
    cost=read(Q/"result/OPERATOR_COST.json")
    need(ident(path)==cost["artifact_identities"]["BINARY_Q_RESULT.json"],"receipt binding")
    need(cost["exit_code"]==0 and cost["timed_out"]is False,"completed original run")
    dp=P/"fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json";d=read(dp)
    need(ident(dp)==ident(ROOT/"theory_sources/seven/source_snapshots/design/DESIGN.json"),"separate DESIGN snapshot")
    A=[[F(v)for v in row]for row in d["preconditioner"]]
    need(len(A)==7 and all(len(r)==7 for r in A)and all(v!=0 for r in A for v in r),"49 exact coefficients")
    count=0
    def walk(x):
        nonlocal count
        if isinstance(x,dict):
            if "binary_endpoints"in x or "rational_endpoints"in x:iv(x);count+=1
            else:
                for v in x.values():walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    walk(data)
    center,box=data["center_observations"],data["box_observations"]
    need(len(center)==len(box)==7 and all(len(v["derivatives"])==7 and len(v["hessian"])==28 for v in center+box),"jet shapes")
    J=[[iv(x)for x in v["derivatives"]]for v in center]
    H=[[iv(x)for x in v["hessian"]]for v in box]
    pairs=[(j,k)for j in range(7)for k in range(j,7)]
    rho=F(data["radius"]);need(rho==F(1,100000),"normalized radius")
    bound=data["bound"];rows=[]
    for key in("row_bounds","base_row_bounds","hessian_row_absolute_sums","preconditioned_hessian"):
        need(len(bound[key])==7,"bound shape "+key)
    for i in range(7):
        res=[]
        for j in range(7):
            a,b=summ(mul(A[i][l],J[l][j])for l in range(7));v=F(int(i==j));res.append((v-b,v-a))
        base=sum(map(mag,res));hs=[summ(mul(A[i][l],H[l][p])for l in range(7))for p in range(28)]
        saved=[iv(x)for x in bound["preconditioned_hessian"][i]];need(len(saved)==28,"H shape")
        need(all(s[0]<=h[0]<=h[1]<=s[1]for s,h in zip(saved,hs)),"A-H enclosure row "+str(i))
        weights=[1 if j==k else 2 for j,k in pairs]
        hsum=sum(w*mag(h)for w,h in zip(weights,hs))
        save_hsum=sum(w*mag(h)for w,h in zip(weights,saved))
        rb=scalar(bound["base_row_bounds"][i]);rh=scalar(bound["hessian_row_absolute_sums"][i]);rr=scalar(bound["row_bounds"][i])
        need(base<=rb and save_hsum<=rh and rb+rho*rh<=rr,"row bound arithmetic "+str(i))
        computed=base+rho*hsum;need(computed<=rr<F(3,10),"row q "+str(i))
        rows.append(dict(index=i,center_residual_upper=enc(base),hessian_sum_upper=enc(hsum),
                         recomputed_upper=enc(computed),reported_upper=enc(rr),reported_minus_recomputed=enc(rr-computed),
                         diagnostic=dec(rr)))
    q=scalar(bound["q"]);need(q==max(scalar(x)for x in bound["row_bounds"]),"max row q")
    need(q==pair(data["q_exact_upper"]) and pair(data["required_q"])==F(3,10),"q/threshold identity")
    slack=F(3,10)-q;need(slack==pair(data["strict_slack_to_three_tenths"])>0,"exact strict slack")
    need(max(sum(abs(x)for x in r)for r in A)<=scalar(bound["A_norm"]),"A norm")
    checks={"strict_original_parameter_box","strict_stopping_and_ordinary_quotients","raw_continuation_and_positive_equity"}
    need(all(set(data[k])==checks and all(v is True for v in data[k].values())for k in("center_checks","box_checks")),"domain flags")
    need(F(d["fixed_maturity"])==1 and F(d["fixed_coupon"])==F("6.39"),"fixed physical chart")
    c=list(map(F,d["center"]));s=list(map(F,d["coordinate_scales"]))
    need(len(c)==len(s)==7 and min(s)>0,"chart shape/scales")
    chart=[(v-rho*w,v+rho*w)for v,w in zip(c,s)]
    phys=chart[:6]+[(F(1),F(1)),(F("6.39"),F("6.39")),chart[6]]
    low=map(F,(".04",".01",".08","0","0",".0001",".01",".5","20"))
    high=map(F,(".15",".2",".8","1",".6",".1","20","10","100"))
    need(all(a<x[0]<=x[1]<b for a,x,b in zip(low,phys,high)),"independent physical box")
    assets={v["asset"]for v in d["observations"]}
    expected={"positive_boundary","positive_boundary_denominator","principal_stopping","coupon_stopping","local_stopping"}
    expected|={f"{a}_ordinary_{b}"for a in("A","B")for b in("a","minus_a","zt","minus_zt")}
    expected|={f"{a}_{b}"for a in("raw_log_distance","positive_equity")for b in assets}
    need(set(data["box_margins"])==expected,"all domain margin keys")
    margins={k:iv(v)for k,v in data["box_margins"].items()};need(all(v[0]>0 for v in margins.values()),"all exact margins positive")
    boundary=iv(data["boundary"]);need(boundary==margins["positive_boundary"]and boundary[1]<min(map(F,assets)),"boundary/continuation")
    cdf=scalar(data["maximum_cdf_argument_abs"]);need(0<=cdf<6,"CDF domain")
    need(data["status"]=="passed"and data["source_unchanged"]is True and data["error"]is None,"success record")
    need(all(data[k]is True for k in("all_domain_checks","all_margin_lowers_positive","exact_q_below_three_tenths")),"success flags")
    need(data["graph_evaluations_attempted"]==data["graph_evaluations_completed"]==2,"prior two graph evaluations")
    need(data["center_cost"]["radius"]=="0"and data["box_cost"]["radius"]==data["radius"],"evaluation radii")
    need(all(data[k]==0 for k in("old_verify_calls","old_target_solver_calls","trajectory_runs")),"prior call accounting")
    need(data["printed_q_read"]is data["printed_q_guard_used"]is False,"no display guard")
    need(data["environment"]["mpmath"]=="1.3.0"and data["environment"]["iv_dps"]==80,"interval environment")
    return dict(status="passed",result_identity=ident(path),source_identities=ids,original_async_design_identical=True,
                intervals_checked=count,binary_endpoints_checked=2*count,preconditioned_hessian_enclosures_checked=196,
                A_exact_nonzeros=49,rows=rows,q=enc(q),q_diagnostic=dec(q),strict_slack=enc(slack),slack_diagnostic=dec(slack),
                domain_margins_checked=len(margins),cdf_max=enc(cdf),cdf_max_diagnostic=dec(cdf),
                smallest_margin_key=min(margins,key=lambda k:margins[k][0]),physical_box_recomputed=True,
                new_graph_imports=0,new_graph_evaluations=0,old_tests_rerun=0,
                retained_assumptions=["Frozen analytic graph produced the recorded derivative/Hessian enclosures.",
                                      "mpmath 1.3.0 interval operations and constants enclose exact real values.",
                                      "q is local to the specified 7D normalized box; target self-mapping and async execution are separate."])
start,cpu=time.perf_counter(),time.process_time()
try: report=run()
except Exception as e:report=dict(status="failed",error_type=type(e).__name__,error=str(e))
report.update(schema="hepta.hcsn.binary-q-independent-fraction-review.v1",script_identity=ident(Path(__file__)),
              wall_seconds_before_serialization=time.perf_counter()-start,cpu_seconds_before_serialization=time.process_time()-cpu)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:report[k]for k in("status","error","intervals_checked","q_diagnostic","slack_diagnostic","new_graph_evaluations")if k in report}))
sys.exit(0 if report["status"]=="passed"else 1)

