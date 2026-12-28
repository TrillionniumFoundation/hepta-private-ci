"""Complete two saved ROOT_TERMINAL shortcuts: new Boolean DP, no value DP."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,heapq,io,json,math,os,runpy,sys,tarfile,time
LAWS=("independent","learned")
TERMINAL=(0,4,5)
COUNTS={k:0 for k in (
"worlds_decoded","states_decoded","inner_files_verified","saved_advantage_sign_checks",
"saved_fixed_terminal_argmax","support_comparisons","positive_support_records",
"support_difference_rows","Boolean_passes","Boolean_state_updates",
"Boolean_action_tests","Boolean_successor_tests","policy_vectors_constructed",
"policy_words_constructed","union_closure_traversals","union_state_visits",
"union_edge_visits","fixed_law_closure_traversals","fixed_law_state_visits",
"fixed_law_edge_visits","closure_edge_checks","saved_closure_advantage_lookups",
"new_Actor","new_head","new_native","new_value_DP","new_solver","new_backward",
"new_weights","new_worlds","new_entropy","new_H")}
CORE={}
OUTPUTS=[]
def need(ok,label):
    if not ok:raise ValueError(label)
def add(name,n=1,cap=None):
    COUNTS[name]+=n
    if cap is not None:need(COUNTS[name]<=cap,"cap:"+name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def fr(x):
    need(type(x)is dict and set(x)=={"numerator","denominator"},"canonical rational keys")
    n,d=int(x["numerator"]),int(x["denominator"]);need(d>0,"positive denominator")
    v=F(n,d);need(str(v.numerator)==x["numerator"] and str(v.denominator)==x["denominator"],"canonical rational")
    return v
def pack(x):
    if isinstance(x,F):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    if isinstance(x,dict):return {str(k):pack(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [pack(v) for v in x]
    return x
def actions(mask):return [a for a in range(6) if mask&(1<<a)]
def bitmask(aa):return sum(1<<a for a in aa)
def stamp(p):
    s=p.stat();return(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read_pin(pin):
    p=Path(pin["path"]);need(p.is_file() and not p.is_symlink(),"regular pinned input")
    a=stamp(p);raw=p.read_bytes();need(a==stamp(p),"stable input")
    need((len(raw),sha(raw))==(pin["bytes"],pin["sha256"]),"input SHA:"+pin["role"])
    return raw
def save_blob(name,raw):
    rel=Path(name);need(not rel.is_absolute() and ".." not in rel.parts,"contained output")
    need(len(raw)<=8<<20 and sum(x["bytes"] for x in OUTPUTS)+len(raw)<=16<<20,"output cap")
    p=OUT/rel;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    pin={"path":name,"bytes":len(raw),"sha256":sha(raw)};OUTPUTS.append(pin);return pin
def save(name,obj,compressed=False):
    raw=(json.dumps(pack(obj),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    return save_blob(name,gzip.compress(raw,mtime=0) if compressed else raw)
def decode(item,cache,prepare_law):
    raw=cache[item["archive_role"]]
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
        members=t.getmembers();names=[x.name for x in members]
        need(len(names)==len(set(names))==6 and all(x.isfile() for x in members),"six regular original members")
        pins=json.loads(t.extractfile("WORLD_CONTENT_MANIFEST.json").read())["files"]
        need(len(pins)==5 and {x["path"] for x in pins}|{"WORLD_CONTENT_MANIFEST.json"}==set(names),"complete inner manifest")
        selected={}
        for pin in pins:
            b=t.extractfile(pin["path"]).read()
            need((len(b),sha(b))==(pin["bytes"],pin["sha256"]),"inner original SHA")
            add("inner_files_verified",cap=10)
            if pin["path"] in ("INPUTS.private.json.gz","WORLD_RESULT.private.json"):selected[pin["path"]]=b
    world=json.loads(gzip.decompress(selected["INPUTS.private.json.gz"]))
    old=json.loads(selected["WORLD_RESULT.private.json"])
    env=json.loads(gzip.decompress(cache[item["envelope_role"]]))
    prior=json.loads(gzip.decompress(cache[item["prior_plan_role"]]))
    prior_policy=cache[item["prior_policy_role"]]
    n=item["states"];rows=env["states_complete"]
    need(set(world)=={"masks","public","raw_laws","root","states"},"original world schema")
    need(n==len(world["states"])==len(world["masks"])==len(rows)==env["states"]==old["states"]==len(prior_policy),"complete extent")
    need(world["root"]==env["root"]==old["root"]==item["root"]==0,"same root")
    need(old["index"]==item["index"] and old["split"]=="iid","original split-local index")
    need(old["signature_sha256"]==env["signature_sha256"]==item["signature_sha256"],"same physical world")
    need(env["world"]==prior["world"]==item["world"] and set(world["raw_laws"])==set(LAWS),"world/laws")
    need(prior["branch"]=="ROOT_TERMINAL" and prior["K_full"] is None and prior["eligible_masks_full"] is None,"only missing K shortcut")
    need(prior["union_closure"]==[0] and prior["root_viable"] and prior["mode"]=="SQ","same earlier root witness")
    need((len(prior_policy),sha(prior_policy))==(prior["policy_file"]["bytes"],prior["policy_file"]["sha256"]),"same earlier policy")
    bp4=[];allowed=[];classes={k:0 for k in item["prior_class_counts"]}
    for i,row in enumerate(rows):
        legal=bitmask([a for a,v in enumerate(world["masks"][i]) if v])
        need(row["state"]==i and row["tick"]==world["states"][i]["tick"] and row["legal_mask"]==legal,"state identity")
        need(set(row["safe_masks"])==set(LAWS) and set(row["one_step_advantages"])==set(LAWS),"saved two-law evidence")
        for law in LAWS:
            adv=row["one_step_advantages"][law]
            need(set(adv)=={str(a) for a in actions(legal)},"complete saved legal advantages")
            recovered=0
            for a in actions(legal):
                good=fr(adv[str(a)])>=0;add("saved_advantage_sign_checks",cap=12120)
                if good:recovered|=1<<a
            need(recovered==row["safe_masks"][law],"saved safe mask exact signs")
        joint=row["safe_masks"][LAWS[0]]&row["safe_masks"][LAWS[1]]
        fixed=[a for a in TERMINAL if legal&(1<<a)]
        score_words=row["fixed_scores_binary64_hex"]
        need(set(score_words)=={"0","4","5"},"saved three fixed scores")
        scores={a:float.fromhex(score_words[str(a)]) for a in TERMINAL}
        need(all(math.isfinite(v) for v in scores.values()),"finite fixed score words")
        winner=min(fixed,key=lambda a:(-scores[a],a)) if fixed else None
        add("saved_fixed_terminal_argmax",cap=1010)
        qmask=bitmask([a for a in (1,2,3) if legal&(1<<a)])|(0 if winner is None else 1<<winner)
        need(row["fixed_first_legal_winner"]==winner and row["Q_only_pointwise_mask"]==qmask,"fixed B Q-only domain")
        need(row["joint_safe_mask"]==joint and row["joint_Q_safe_mask"]==joint&qmask,"same allowed intersections")
        cat="two_law_safe_empty" if not joint else "fixed_terminal_blocks_envelope" if not joint&qmask else "pointwise_Q_permitted"
        need(row["classification"]==cat,"same class");classes[cat]+=1
        a=row["BP4_action"];need(type(a)is int and legal&(1<<a),"legal saved BP4")
        bp4.append(a);allowed.append(joint&qmask)
    need(classes==item["prior_class_counts"],"same saved class counts")
    need(prior_policy[0]==item["prior_root_action"] and bytes(bp4)[1:]==prior_policy[1:],"only earlier root shortcut changed")
    laws={l:prepare_law(world["raw_laws"][l],world["states"],world["masks"],CORE) for l in LAWS}
    need(CORE["law_graphs_validated"]<=4 and CORE["all_action_edges_validated"]<=16104,"graph budgets")
    support={l:[] for l in LAWS};union=[];differences=[]
    for i in range(n):
        per={l:{} for l in LAWS};both={}
        for a in actions(rows[i]["legal_mask"]):
            for law in LAWS:
                edge=laws[law]["edges"][i][a]
                if a in TERMINAL:need(edge is None,"terminal no successors");succ=()
                else:
                    need(edge,"legal continuation successors")
                    succ=tuple(sorted({ch for p,ch,fee in edge if p>0}))
                    add("positive_support_records",sum(p>0 for p,ch,fee in edge),cap=16104)
                per[law][a]=succ
            left,right=(per[l][a] for l in LAWS)
            add("support_comparisons",cap=6060)
            if left!=right:
                differences.append({"state":i,"action":a,LAWS[0]:left,LAWS[1]:right})
                add("support_difference_rows",cap=6060)
            both[a]=tuple(sorted(set(left)|set(right)))
        for law in LAWS:support[law].append(per[law])
        union.append(both)
    add("worlds_decoded",cap=2);add("states_decoded",n,cap=1010)
    return dict(item=item,rows=rows,BP4=bytes(bp4),prior_policy=prior_policy,allowed=allowed,
                support=support,union=union,differences=differences)
def boolean(data):
    n=data["item"]["states"];K=[False]*n;eligible=[0]*n;excluded=[];add("Boolean_passes",cap=2)
    for i in range(n-1,-1,-1):
        add("Boolean_state_updates",cap=1010);miss=[]
        for a in actions(data["allowed"][i]):
            add("Boolean_action_tests",cap=6060);succ=data["union"][i][a]
            add("Boolean_successor_tests",len(succ),cap=16104)
            bad=[j for j in succ if not K[j]]
            if not bad:eligible[i]|=1<<a
            else:
                child=min(bad);miss.append({"action":a,"bad_successor":child,
                    "positive_in_laws":[l for l in LAWS if child in data["support"][l][i][a]]})
        K[i]=bool(eligible[i])
        if not K[i]:
            need(len(miss)==len(actions(data["allowed"][i])),"complete excluded-action witness")
            excluded.append({"state":i,"allowed_mask":data["allowed"][i],"excluded_actions":miss})
    need(K[0],"saved safe terminal must remain a viable root")
    return K,eligible,excluded
def separate_closure(data,policy,law):
    seen=set();pending=[0];add("fixed_law_closure_traversals",cap=4)
    while pending:
        i=pending.pop()
        if i in seen:continue
        seen.add(i);add("fixed_law_state_visits",cap=2020)
        succ=data["support"][law][i][policy[i]]
        add("fixed_law_edge_visits",len(succ),cap=32208);pending.extend(succ)
    return sorted(seen)
def construct(data,K,eligible,available):
    policy=bytearray(data["BP4"]);closure=set();pending=[0]
    add("union_closure_traversals",cap=2)
    while pending:
        i=heapq.heappop(pending)
        if i in closure:continue
        need(K[i] and eligible[i],"stay in complete K")
        closure.add(i);add("union_state_visits",cap=1010)
        a=policy[i] if eligible[i]&(1<<policy[i]) else min(actions(eligible[i]))
        policy[i]=a;succ=data["union"][i][a]
        add("union_edge_visits",len(succ),cap=16104)
        for ch in succ:
            if ch not in closure:heapq.heappush(pending,ch)
    raw=bytes(policy);add("policy_vectors_constructed",cap=2);add("policy_words_constructed",len(raw),cap=1010)
    need(all(raw[i]==data["BP4"][i] for i in range(len(raw)) if i not in closure),"off-closure BP4 untouched")
    sep={law:separate_closure(data,raw,law) for law in LAWS}
    fixed_union=set(sep[LAWS[0]])|set(sep[LAWS[1]])
    need(fixed_union<=closure,"fixed-law closures subset switching-support closure")
    witnesses=[]
    for i in sorted(closure):
        a=raw[i];need(eligible[i]&(1<<a) and data["allowed"][i]&(1<<a),"permissive action")
        for ch in data["union"][i][a]:
            add("closure_edge_checks",cap=16104);need(ch in closure,"complete closure")
        adv={}
        for law in LAWS:
            v=fr(data["rows"][i]["one_step_advantages"][law][str(a)])
            add("saved_closure_advantage_lookups",cap=2020);need(v>=0,"saved envelope witness")
            adv[law]=v
        witnesses.append({"state":i,"action":a,"saved_advantages":adv})
    tag=data["item"]["world"]
    ppin=save_blob("policies/"+tag+".BP4_FIRST.uint8",raw)
    return dict(world=tag,policy_file=ppin,root_action=raw[0],
        root_BP4_action=data["BP4"][0],root_BP4_in_CK=bool(eligible[0]&(1<<data["BP4"][0])),
        root_prior_shortcut_action=data["prior_policy"][0],root_CK_mask=eligible[0],
        changed_from_BP4=[i for i in range(len(raw)) if raw[i]!=data["BP4"][i]],
        changed_from_prior_shortcut=[i for i in range(len(raw)) if raw[i]!=data["prior_policy"][i]],
        switching_support_closure=sorted(closure),separate_fixed_law_closures=sep,
        fixed_law_union_closure=sorted(fixed_union),
        existing_qualified_H_states=sorted(fixed_union&available),
        missing_H_states=sorted(fixed_union-available),
        missing_H_switching_support_states=sorted(closure-available),saved_envelope_witnesses=witnesses,
        off_closure_BP4_preserved=True,shared_Q_feasibility_proved=False,
        exact_new_root_values_computed=False,switching_payoff_guarantee=False,
        guarantee="Each original fixed law separately: root and this switching-support closure dominate its saved max(P,R) envelope; no all-state or switching-payoff claim.")
def execute(protocol,cache,prepare_law):
    ids=json.loads(cache["combined2272_identities"])
    need(set(ids)=={"domain_codes","rows"} and ids["domain_codes"]=={"0":"design161","1":"fresh128"} and len(ids["rows"])==2272,"qualified H identity set")
    available={}
    for item in protocol["worlds"]:
        rows=[r for r in ids["rows"] if r.get("world")==item["world"]]
        need(len(rows)==1 and rows[0]=={"domain":"fresh128","global_state":item["root_global_state"],
             "source_policy":"SQ","state":0,"world":item["world"],"world_index":item["index"]},"only original root has H")
        available[item["world"]]={0}
    results=[]
    for item in protocol["worlds"]:
        data=decode(item,cache,prepare_law);K,eligible,excluded=boolean(data)
        bpin=save("worlds/"+item["world"]+".BOOLEAN.json.gz",{
            "world":item["world"],"K_full":K,"allowed_masks_full":data["allowed"],
            "eligible_masks_full":eligible,"nonviable_state_witnesses":excluded,
            "support_difference_rows":data["differences"],
            "two_law_supports_equal_every_action":not data["differences"],
            "union_support_is_not_a_probability_law":True},True)
        result=construct(data,K,eligible,available[item["world"]]);result["Boolean_file"]=bpin;results.append(result)
    freeze=save("ALL_NEW_POLICIES_FROZEN.json",{
        "schema":"hepta.complete-two-root-ck-policy-freeze.v1","protocol_sha256":PROTOCOL_SHA,
        "selection_rule":"REUSE: BP4 if in complete C_K, else lowest action ID; no terminal shortcut",
        "worlds":results,"counts_at_freeze":dict(COUNTS,**CORE),
        "new_value_DP":0,"new_Actor":0,"new_solver":0,"no_other_world_policy_changed":True})
    return {"status":"COMPLETED_TWO_PREVIOUS_K_SHORTCUTS","protocol_sha256":PROTOCOL_SHA,
        "frozen_policies":freeze,"worlds":[{k:v for k,v in r.items() if k!="saved_envelope_witnesses"} for r in results],
        "counts":dict(COUNTS,**CORE),"scope":"New abstract closed selectors only; no shared weights, new H, value DP or Actor result."}
if __name__=="__main__":
    START_CPU=time.process_time();START_WALL=time.monotonic()
    protocol_path=Path(sys.argv[1]);PROTOCOL_SHA=sys.argv[2];raw=protocol_path.read_bytes()
    need(sha(raw)==PROTOCOL_SHA,"protocol bytes");protocol=json.loads(raw)
    OUT=Path(protocol["execution_root"])/"output";OUT.mkdir(exist_ok=False)
    cache={pin["role"]:read_pin(pin) for pin in protocol["inputs"]}
    need(len(cache)==len(protocol["inputs"]),"unique input roles")
    helper_pin=next(x for x in protocol["sources"] if x["role"]=="original_fixed_value_core")
    read_pin(helper_pin);core=runpy.run_path(helper_pin["path"])
    try:
        result=execute(protocol,cache,core["prepare_law"])
        result.update(CPU_seconds=time.process_time()-START_CPU,wall_seconds=time.monotonic()-START_WALL)
        save("RESULT.json",result)
    except BaseException as exc:
        save("FAILED.json",{"type":type(exc).__name__,"message":str(exc),"counts":dict(COUNTS,**CORE),
            "CPU_seconds":time.process_time()-START_CPU,"wall_seconds":time.monotonic()-START_WALL})
        raise
    finally:
        save("OUTPUT_MANIFEST.json",{"files":OUTPUTS.copy()})
