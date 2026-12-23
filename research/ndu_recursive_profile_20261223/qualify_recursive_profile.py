"""Prospective exact profile/identity checks, never a neural or CE experiment."""
import argparse,dataclasses,hashlib,json,os,sys,traceback
from pathlib import Path
from fractions import Fraction as Q
def encoded(x):
    if type(x) is Q:return [str(x.numerator),str(x.denominator)]
    if dataclasses.is_dataclass(x):return {f.name:encoded(getattr(x,f.name)) for f in dataclasses.fields(x)}
    if type(x) in (tuple,list):return [encoded(a) for a in x]
    if type(x) is dict:return {str(k):encoded(a) for k,a in x.items()}
    return x
def run_cases(record):
    from recursive_profile import ACTIONS,Node,Edge,Profile,classify,validate,implicit_affine,affine_interval,exact_integer_table
    from dataclasses import replace
    seal="0"*64
    def chain(k0=Q(1),k1=Q(1),beta=Q(1),gamma=Q(1),cash=Q()):
        nodes=(Node("a",2,2,k0,gamma,cash),Node("b",1,1,k1,Q(1),Q()))
        edges=tuple(Edge("a",a,None if a=="STOP" else "b",Q(1),Q(),
                         Q() if a=="STOP" else beta,0 if a=="STOP" else 1) for a in ACTIONS)
        edges+=tuple(Edge("b",a,None,Q(1),Q(),Q(),0) for a in ACTIONS)
        return Profile(seal,k0/gamma,(("a",Q(1)),),nodes,edges)
    def done(name,values):record(dict(name=name,passed=True,observations=encoded(values)))
    p=chain();plan=classify(p)
    assert plan.current_eta1_terminal_numerical_profile and plan.physical_terminal_objective_without_reward_augmentation
    assert not plan.original_artifact_admission_performed and not plan.recursive_utility_evaluated
    done("current_terminal_numeric_profile",plan)
    discounted=classify(chain(Q(2),Q(1),Q(1,2)))
    assert discounted.kind=="exponential_clock_compatible" and dict(discounted.risk_clocks)=={"a":Q(1),"b":Q(1,2)}
    assert not discounted.current_eta1_terminal_numerical_profile
    done("discounted_initial_risk_clock",discounted)
    bad_clock=classify(chain(Q(2),Q(2),Q(1,2)))
    assert bad_clock.kind=="nonlinear_child_moment_powers"
    assert all(power==Q(1,2) for _,power in bad_clock.edge_exponents)
    done("constant_risk_with_discount_not_flat_terminal",bad_clock)
    affine=classify(chain(Q(2),Q(2),Q(1),Q(1,2)))
    assert affine.kind=="exponential_clock_compatible" and dict(affine.risk_clocks)["b"]==Q(1,2)
    done("affine_scale_effective_risk",affine)
    cash=classify(chain(Q(2),Q(2),Q(1),Q(1,2),Q(1,4)))
    assert cash.kind=="exponential_clock_compatible" and not cash.physical_terminal_objective_without_reward_augmentation
    done("running_cash_requires_physical_reward_augmentation",cash)

    nodes=(Node("r",3,2,Q(1),Q(1),Q(),("text",)),
        Node("u",2,1,Q(1),Q(1),Q(),("text",)),Node("v",2,1,Q(1,2),Q(1),Q(),("text",)),
        Node("c",1,0,Q(1),Q(1),Q(),("STOP",)))
    edges=(Edge("r","text","u",Q(1,2),Q(),Q(1),1),Edge("r","text","v",Q(1,2),Q(),Q(1,2),1),
        Edge("u","text","c",Q(1),Q(),Q(1),1),Edge("v","text","c",Q(1),Q(),Q(1),1),
        Edge("c","STOP",None,Q(1),Q(),Q(),0))
    merged=Profile(seal,Q(1),(("r",Q(1)),),nodes,edges);merge_plan=classify(merged)
    assert len(merge_plan.clock_conflicts)==1
    split=replace(merged,nodes=nodes+(replace(nodes[-1],key="c2",kappa=Q(1,2)),),
        edges=edges[:3]+(replace(edges[3],successor="c2"),edges[4],replace(edges[4],source="c2")))
    split_plan=classify(split);assert split_plan.kind=="exponential_clock_compatible"
    done("public_clock_merge_conflict_and_explicit_split",dict(before=merge_plan,after=split_plan,
        information_condition="Different public observations or observable clocks; never hidden targets"))
    neutral=classify(chain(Q(),Q()))
    mixed=classify(chain(Q(1),Q()))
    assert neutral.kind=="risk_neutral_affine_requires_different_objective"
    assert mixed.kind=="mixed_zero_positive_risk_not_supported_by_this_transform"
    done("risk_neutral_and_mixed_profiles",dict(neutral=neutral,mixed=mixed))
    gamma,c=implicit_affine(Q(1,2),Q(1),Q(3),Q(2))
    assert (gamma,c)==(Q(2,3),Q(1))
    result=affine_interval(Node("z",1,0,Q(2),gamma,c),(-Q(1,2),Q(3,2)))
    assert result==(Q(2,3),Q(2))
    done("implicit_affine_driver_and_interval_map",dict(gamma=gamma,cash=c,result=result))
    probabilities=(Q(1,16),Q(2,16),Q(3,16))
    moments=tuple(1-x/2+x*x/8 for x in probabilities)
    assert moments==(Q(1985,2048),Q(481,512),Q(1865,2048))
    defect=(moments[0]+moments[2])/2-moments[1];assert defect==Q(1,2048)
    assert tuple((k,13-k,1,1,1) for k in (1,2,3))==((1,12,1,1,1),(2,11,1,1,1),(3,10,1,1,1))
    done("analytic_nonaffinity_and_information_resolution",dict(p=probabilities,moments=moments,defect=defect,
        flat_risk2_at_middle=Q(61,64),recursive_at_middle=Q(481,512),
        reveal_moment=Q(5,8),unresolved_moment=Q(9,16),
        scalar_CE_numerical_kernel_executed=False,
        symbolic_reward="0 or log(2); zero-reward structural fixtures do not evaluate these CE values"))

    two_roots=Profile(seal,Q(1),(("a",Q(1,2)),("b",Q(1,2))),
        tuple(Node(h,1,1,Q(1),Q(1),Q()) for h in ("a","b")),
        tuple(Edge(h,a,None,Q(1),Q(),Q(),0) for h in ("a","b") for a in ACTIONS))
    table=(("a",(Q(29,48),Q(1,16),Q(1,16),Q(1,16),Q(5,24))),
           ("b",(Q(1,16),Q(1,16),Q(1,16),Q(1,16),Q(3,4))))
    integer=exact_integer_table(two_roots,table)
    assert integer.denominator==48 and integer.rows==( ("a",(29,3,3,3,10)), ("b",(3,3,3,3,36)) )
    assert sum(Q(counts[0],2*48) for _,counts in integer.rows)==Q(1,3)
    tiny=Q(1,16*(2**32-5))
    overflow=(("a",(Q(1,16)+tiny,Q(1,16),Q(1,16),Q(1,16),Q(3,4)-tiny)),table[1])
    try:exact_integer_table(two_roots,overflow)
    except ValueError as error:overflow_rejection=dict(type=type(error).__name__,trace=traceback.format_exc())
    else:raise AssertionError("Oversized exact denominator must not be rounded")
    done("exact_common_M48_and_ABI_limit",dict(integer=integer,first_action_mass=Q(1,3),
        oversized_denominator_input=overflow,expected_rejection=overflow_rejection,HIA_executed=False))
    invalid={
        "mutable_nodes":replace(p,nodes=list(p.nodes)),
        "mutable_action_menu":replace(p,nodes=(replace(p.nodes[0],actions=list(ACTIONS)),p.nodes[1])),
        "bool_scale":replace(p,nodes=(replace(p.nodes[0],gamma=True),p.nodes[1])),
        "bool_cost":replace(p,edges=(replace(p.edges[0],physical_cost=True),)+p.edges[1:]),
        "missing_conditional_action":replace(p,edges=p.edges[:-1]),
        "unknown_action":replace(p,edges=(replace(p.edges[0],action="hidden_oracle"),)+p.edges[1:]),
        "unknown_successor":replace(p,edges=(replace(p.edges[0],successor="unknown"),)+p.edges[1:]),
        "nonunit_root":replace(p,roots=(("a",Q(2,3)),)),
        "bad_physical_budget":replace(p,nodes=(p.nodes[0],replace(p.nodes[1],budget=2))),
        "zero_nonterminal_discount":replace(p,edges=(replace(p.edges[0],discount=Q()),)+p.edges[1:])}
    rejected=[]
    for label,value in invalid.items():
        try:validate(value)
        except (ValueError,TypeError) as error:
            rejected.append(dict(name=label,type=type(error).__name__,message=str(error),
                                 input=encoded(value),trace=traceback.format_exc()))
        else:raise AssertionError("Expected rejection: "+label)
    assert len(rejected)==10
    done("immutable_support_and_budget_rejections",rejected)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--preexecution-commit",required=True)
    args=parser.parse_args();root=Path(__file__).resolve().parent;output=args.output.absolute()
    assert sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize
    assert output.resolve()==output and not output.exists() and not output.is_relative_to(root)
    assert len(args.preexecution_commit)==40 and all(c in "0123456789abcdef" for c in args.preexecution_commit)
    def ident(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    manifest_raw=(root/"SOURCE_MANIFEST.json").read_bytes()
    assert ident(manifest_raw)["sha256"]==args.source_manifest_sha256
    manifest=json.loads(manifest_raw)
    expected={"recursive_profile.py","qualify_recursive_profile.py","PROTOCOL.json","DESIGN_ZH.md"}
    assert set(manifest["files"])==expected
    words={"SOURCE_MANIFEST.json":manifest_raw}
    for n,pin in manifest["files"].items():
        assert (root/n).resolve()==root/n
        words[n]=(root/n).read_bytes();assert ident(words[n])==pin
    assert {p.name for p in root.iterdir()}==set(words)
    os.umask(0o077);output.mkdir(mode=0o700)
    def put(n,value):
        raw=(json.dumps(encoded(value),sort_keys=True,allow_nan=False)+"\n").encode()
        assert len(raw)<=262144
        with (output/n).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        return ident(raw)
    for n,w in words.items():
        with (output/("source_"+n)).open("xb") as f:f.write(w)
    before={n:ident(w) for n,w in words.items()};put("SOURCE_BEFORE.json",before)
    rows=[];failures=[]
    def record(row):
        put("CASE_%02d.json"%len(rows),row);rows.append(row)
    sys.path.insert(0,str(root))
    try:
        run_cases(record)
        assert len(rows)==11
    except BaseException as error:
        failures.append(dict(type=type(error).__name__,trace=traceback.format_exc()))
    try:
        after={n:ident((root/n).read_bytes()) for n in words}
        put("SOURCE_AFTER.json",after);assert after==before
    except BaseException as error:
        failures.append(dict(type=type(error).__name__,trace=traceback.format_exc()))
    result=dict(schema="recursive-profile-prospective-qualification-v1",passed=not failures,
        case_count=len(rows),completed_cases=[r["name"] for r in rows],failures=failures,
        source_manifest_sha256=args.source_manifest_sha256,preexecution_commit=args.preexecution_commit,
        model_or_LP_executed=False,recursive_CE_backend_executed=False,
        mathematical_new_theorem_claimed=False,all_first_prefixes_retained=True)
    put("QUALIFICATION.json",result);print(json.dumps(result,sort_keys=True))
    return 0 if result["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
