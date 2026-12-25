"""Original single-proposal AST plus fixed-tape historical rejection.
No peer deduplication, entropy acquisition, model fitting or evaluation occurs here.
"""
import ast,copy,hashlib,json
GENERATOR_SHA256="841aad7bf946dd5485760b1883df2ffb6d3a081e56dff9958584f4e23166c484"
def original_single_proposal(raw):
    if hashlib.sha256(raw).hexdigest()!=GENERATOR_SHA256:raise ValueError("generator source pin")
    tree=ast.parse(raw.decode());fn=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="generate_schedules"]
    if len(fn)!=1:raise ValueError("original generator definition")
    loops=[n for n in ast.walk(fn[0]) if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=="i"]
    if len(loops)!=1:raise ValueError("one original proposal loop")
    assignment,validation=loops[0].body[:2]
    if not (isinstance(assignment,ast.Assign) and len(assignment.targets)==1 and
            isinstance(assignment.targets[0],ast.Name) and assignment.targets[0].id=="public"):raise ValueError("original public assignment")
    expected=("schema","id","deadline","initial_budget","target_tick","duration","drive","reliability","read_price","read_delay","prior_distance","latency_price","repair_price","failure_probability","packets","packet_sha256")
    if not isinstance(assignment.value,ast.Call) or tuple(k.arg for k in assignment.value.keywords)!=expected:raise ValueError("proposal field order")
    if ast.unparse(validation)!="ctx.ns['validate_public'](public)":raise ValueError("original validation statement")
    calls=[n for n in ast.walk(assignment) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=="choice"]
    if len(calls)!=6:raise ValueError("six original choice calls")
    params=["d","ctx","domain","rng","split","i"]
    wrapper=ast.FunctionDef(name="draw_one",args=ast.arguments(posonlyargs=[],args=[ast.arg(arg=k) for k in params],kwonlyargs=[],kw_defaults=[],defaults=[]),
        body=[copy.deepcopy(assignment),copy.deepcopy(validation),ast.Return(value=ast.Name(id="public",ctx=ast.Load()))],decorator_list=[])
    ns={};module=ast.fix_missing_locations(ast.Module(body=[wrapper],type_ignores=[]));exec(compile(module,"pinned_original_single_proposal","exec"),ns)
    sig=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="schedule_signature"]
    if len(sig)!=1 or sig[0].decorator_list:raise ValueError("signature definition")
    sig_ns={"json":json};exec(compile(ast.Module(body=sig,type_ignores=[]),"pinned_original_signature","exec"),sig_ns)
    evidence=dict(generator_sha256=GENERATOR_SHA256,
        proposal_ast_sha256=hashlib.sha256(ast.dump(ast.Module(body=[assignment,validation],type_ignores=[]),include_attributes=False).encode()).hexdigest(),
        choice_call_count=6,original_proposal_statements_executed_unchanged=True,
        original_batch_history_and_seen_logic_not_executed=True)
    return ns["draw_one"],sig_ns["schedule_signature"],evidence

def sample(np,ctx,domain_protocol,tape,blacklist,draw_one,signature,record,budget,namespace):
    if type(tape) is not bytes or len(tape)!=2*4096*16:raise ValueError("fixed entropy tape extent")
    if type(blacklist) is not frozenset or len(blacklist)!=3952:raise ValueError("fixed blacklist")
    d={"namespace":namespace,"prior_distances":domain_protocol["prior_distances"]}
    rows=[];counts={};accepted_unique=set()
    for split_index,split in enumerate(("iid","ood")):
        domain=domain_protocol["train_domain" if split=="iid" else "ood_domain"];accepted=0;proposals=0;rejected=0
        for slot in range(4096):
            budget();offset=(split_index*4096+slot)*16;seed=int.from_bytes(tape[offset:offset+16],"big")
            rng=np.random.default_rng(seed)
            public=draw_one(d,ctx,domain,rng,split,slot)
            key=signature(public);old=key in blacklist;proposals+=1
            record({"split":split,"slot":slot,"accepted":not old,"signature":key,"public":public})
            if old:rejected+=1;continue
            row={"split":split,"index":accepted,"proposal_slot":slot,"public":public,"signature":key}
            rows.append(row);accepted+=1;accepted_unique.add(key)
            if accepted==64:break
        counts[split]={"accepted":accepted,"proposals":proposals,"historical_rejections":rejected,"unique_accepted":len({r["signature"] for r in rows if r["split"]==split})}
        if accepted!=64:raise RuntimeError("fixed proposal tape exhausted: "+split)
    if len(rows)!=128:raise ValueError("complete sample size")
    return rows,{"domains":counts,"unique_new_physical_signatures":len(accepted_unique),
        "duplicates_retained":128-len(accepted_unique),"new_signatures_never_added_to_rejection_set":True,
        "trusted_entropy_assumption":"os.urandom tape blocks are independent uniform 128-bit values; hashes prove identity, not randomness."}

