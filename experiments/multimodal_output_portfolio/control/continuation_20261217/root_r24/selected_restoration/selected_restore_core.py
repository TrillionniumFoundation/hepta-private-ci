"""J2 restoration-only selected-output forward routes; no target enters inference.
Original J1 sources and its 24-slot registration remain immutable.
"""
import struct
import zlib
from fractions import Fraction as F
import torch
import joint_core as j1
codec=j1.codec
ndu=j1.ndu
original=j1.original
SCHEMA="hepta.j2.selected-restoration.v1"
TASK_KIND="restoration_completed4"
ROUTES={
 "identity":{"kind":"residual","alpha":["0","1"],"text":"copy"},
 "selected_overwrite":{"kind":"overwrite","alpha":["1","1"],"text":"head"},
 "selected_residual_quarter":{"kind":"residual","alpha":["1","4"],"text":"head"},
 "numeric_identity_text_head":{"kind":"residual","alpha":["0","1"],"text":"head"}}
FIELDS=("initial","policy","pre_flow","post_flow","head","emit","decode","feedback")
need=j1.need
pair=j1.pair
frac=j1.frac
words=j1.words
canonical=j1.canonical

def expected_counts(route):
    need(route in ROUTES,"fixed independently preregistered route")
    n=0 if route=="identity" else 18 if route=="numeric_identity_text_head" else 72
    return dict(zip(FIELDS,(1,9,36,72,n,n,4+n,292)))

def round_even_ratio(n,d):
    need(type(n) is int and type(d) is int and d>0,"integer coordinate ratio")
    q,r=divmod(n,d)
    return q+int(2*r>d or (2*r==d and q%2!=0))

def native_coordinates(mode,head):
    need(mode in (1,2,3),"numeric modality")
    values=head.tolist()
    need(type(values) is list and len(values)==codec.LENGTHS[mode] and
         all(type(v) is float and -1<=v<=1 for v in values),"bounded actual head")
    if mode==2:
        return tuple(int(round(32767*v)) for v in values)
    return tuple(max(0,min(255,int(round(127.5*(v+1))))) for v in values)

def residual_coordinates(mode,current,endpoint,alpha):
    need(mode in (1,2,3) and type(current) is tuple and type(endpoint) is tuple and
         len(current)==len(endpoint)==codec.LENGTHS[mode],"complete native integer coordinates")
    n,d=alpha.numerator,alpha.denominator
    need(0<n<=d,"positive residual only; zero must retain original bytes")
    low,high=(-32768,32767) if mode==2 else (0,255)
    need(all(type(v) is int and low<=v<=high for v in current+endpoint),"native signed/RGB range")
    out=tuple(round_even_ratio((d-n)*x+n*y,d) for x,y in zip(current,endpoint))
    need(all(low<=v<=high for v in out),"convex integer interpolation remains in native range")
    return out

def emit_native_coordinates(mode,values):
    need(mode in (1,2,3) and type(values) is tuple and len(values)==codec.LENGTHS[mode],
         "complete native numeric serializer")
    low,high=(-32768,32767) if mode==2 else (0,255)
    need(all(type(v) is int and low<=v<=high for v in values),"native coordinate range")
    if mode==2:
        pcm=struct.pack("<16000h",*values)
        fmt=struct.pack("<HHIIHH",1,1,16000,32000,2,16)
        raw=codec.chunk(b"RIFF",b"WAVE"+codec.chunk(b"fmt ",fmt)+codec.chunk(b"data",pcm))
    else:
        rgb=bytes(values)
        if mode==1:
            scan=b"".join(b"\0"+rgb[96*y:96*(y+1)] for y in range(32))
            header=struct.pack(">IIBBBBB",32,32,8,2,0,0,0)
            raw=b"\x89PNG\r\n\x1a\n"+codec.png_chunk(b"IHDR",header)+codec.png_chunk(b"IDAT",zlib.compress(scan,0))+codec.png_chunk(b"IEND",b"")
        else:
            frames=[rgb[3072*i:3072*(i+1)] for i in range(4)]
            bgr=[bytes(f[(31-y)*96+x*3+c] for y in range(32) for x in range(32) for c in (2,1,0)) for f in frames]
            movi=codec.chunk(b"LIST",b"movi"+b"".join(codec.chunk(b"00db",f) for f in bgr))
            raw=codec.chunk(b"RIFF",b"AVI "+codec.avi_header()+movi+codec.chunk(b"idx1",codec.avi_index()))
    need(len(raw)<=codec.PAYLOAD_CAP,"original finite codec payload cap")
    return raw

@torch.no_grad()
def build_tree(model,packet,route,check,shared=None,task_kind=TASK_KIND):
    """Forward receives only raw/current inputs, cached embeddings and present mask."""
    need(task_kind==TASK_KIND and route in ROUTES,"restoration-only fixed route; no missing-output completion")
    need(type(packet) is dict and set(packet)=={"inputs","embedding","mask"},"target-free actor whitelist")
    raw0=tuple(packet["inputs"]);mask=packet["mask"]
    need(len(raw0)==4 and all(type(x) is bytes and len(x)>0 for x in raw0) and
         tuple(mask.shape)==(4,) and bool(torch.all(mask==1)),"all four original outputs must already be present")
    config=ROUTES[route];alpha=frac(config["alpha"])
    j1.COUNTER_STAGE="actual"
    counters={k:0 for k in FIELDS};shared={} if shared is None else shared
    payloads=[];nodes=[];leaves=[];branches=[];transitions=[];events=[]
    reuse={"unselected_payload_references":0,"selected_exact_byte_references":0,
           "selected_emissions":0,"selected_bytes_changed":0,"selected_decoded_changed":0}
    def receive(mode,raw,head_sha=None):
        check();j1.bump(counters,"decode")
        decoded=codec.decode(mode,raw)
        need(codec.output_complete(mode,decoded),"restoration requires structurally complete actual decoded outputs")
        index=len(payloads)
        payloads.append({"mode":mode,"raw":raw,"decoded":decoded,"complete":True,
                         "sha256":codec.digest(raw),"head_f32_sha256":head_sha})
        return index
    # Reject absent/incomplete original output artifacts before any model call.
    initial=[receive(m,raw0[m]) for m in range(4)]
    j1.bump(counters,"initial");h0=model.initial(packet["embedding"],mask)
    root_key=(words(h0),words(mask))+raw0
    def observe(ids):
        return h0.new_tensor(j1.feedback([payloads[j]["decoded"] for j in ids],counters))
    def actions(h,obs,remaining):
        pres=[j1.control(model,h,a,obs,remaining,mask,counters) for a in range(4)]
        w=[words(v) for v in pres]
        transitions.append({"remaining":remaining,"input_state_f32_hex":words(h).hex(),
            "feedback_f32_hex":words(obs).hex(),"control_states_f32_hex":[v.hex() for v in w],
            "distinct_control_states":len(set(w))})
        return pres
    def submit(pre,selected,sigma,previous):
        check();current=list(previous);reuse["unselected_payload_references"]+=3
        old_id=current[selected];old=payloads[old_id]
        direct_copy=(selected==0 and config["text"]=="copy") or (selected!=0 and alpha==0)
        if direct_copy:
            reuse["selected_exact_byte_references"]+=1
            events.append({"selected_mode":selected,"before":old_id,"after":old_id,
                           "route":"original-bytes-identity","head_attempted":False})
            return current
        j1.bump(counters,"head");head=model.head(pre,selected,sigma)
        need(head.dtype==torch.float32 and bool(torch.isfinite(head).all()),"finite actual original F32 head")
        head_sha=codec.digest(words(head))
        j1.bump(counters,"emit")
        if selected==0:
            raw=codec.emit(0,codec.utf8_tokens((head[i].tolist() for i in range(64))))
        elif config["kind"]=="overwrite":
            raw=codec.emit(selected,head.tolist())
        else:
            endpoint=native_coordinates(selected,head)
            values=residual_coordinates(selected,old["decoded"][1],endpoint,alpha)
            raw=emit_native_coordinates(selected,values)
        new_id=receive(selected,raw,head_sha);current[selected]=new_id
        need(all(current[m]==previous[m] for m in range(4) if m!=selected),"unselected artifacts stay identical")
        reuse["selected_emissions"]+=1
        reuse["selected_bytes_changed"]+=int(raw!=old["raw"])
        reuse["selected_decoded_changed"]+=int(payloads[new_id]["decoded"][1]!=old["decoded"][1])
        events.append({"selected_mode":selected,"before":old_id,"after":new_id,
                       "route":"original-utf8-head" if selected==0 else config["kind"],
                       "alpha":pair(alpha) if selected!=0 else None,"head_attempted":True})
        return current
    obs0=observe(initial)
    root=j1.policy(model,h0,2,mask,root_key,shared,counters);nodes.append(root)
    k=root["integer_counts"]
    leaves.append({"payload_ids":initial,"count":64*k[4],"depth":0,"path":["STOP"],
                   "terminal_state_f32_hex":words(h0).hex(),"structural_complete":True})
    first_pres=actions(h0,obs0,2)
    for action in range(4):
        for sigma in (-1,1):
            check();pre=first_pres[action];current=submit(pre,action,sigma,initial);obs1=observe(current)
            h1=j1.control(model,pre,action,obs1,2,mask,counters,post=True)
            key=j1.public_key(root_key,action,[payloads[j]["raw"] for j in current])
            node=j1.policy(model,h1,1,mask,key,shared,counters);nodes.append(node)
            ell=node["integer_counts"];stop=len(leaves)
            leaves.append({"payload_ids":current,"count":2*k[action]*ell[4],"depth":1,
                "path":[action,sigma,"STOP"],"terminal_state_f32_hex":words(h1).hex(),
                "structural_complete":True})
            seconds=actions(h1,obs1,1);refines=[]
            for second in range(4):
                indices=[]
                for tau in (-1,1):
                    final=submit(seconds[second],second,tau,current);obs2=observe(final)
                    h2=j1.control(model,seconds[second],second,obs2,1,mask,counters,post=True)
                    indices.append(len(leaves))
                    leaves.append({"payload_ids":final,"count":k[action]*ell[second],"depth":2,
                        "path":[action,sigma,second,tau],"terminal_state_f32_hex":words(h2).hex(),
                        "structural_complete":True})
                refines.append(indices)
            branches.append({"first_action":action,"public_key":key,"legal_actions":list(range(5)),
                "stop_leaf":stop,"refine_leaves":refines,"first_feedback_f32_hex":words(obs1).hex()})
    expected=expected_counts(route)
    need(len(nodes)==9 and len(leaves)==73 and len(branches)==8 and len(events)==72 and
         len(payloads)==expected["decode"] and counters==expected,"complete physical enumeration and actual route call budgets")
    need(sum(x["count"] for x in leaves)==1024 and reuse["unselected_payload_references"]==216 and
         reuse["selected_emissions"]==expected["head"] and
         reuse["selected_exact_byte_references"]+reuse["selected_emissions"]==72,"all branch mass retained without alias pruning")
    if route=="identity":
        need(all(l["payload_ids"]==initial for l in leaves),"every identity leaf keeps all original bytes")
    return {"schema":SCHEMA,"route":route,"route_parameters":config,"root_key":root_key,
        "root_feedback_f32_hex":words(obs0).hex(),"nodes":nodes,"leaves":leaves,"branches":branches,
        "payloads":payloads,"transitions":transitions,"events":events,"reuse":reuse,"counters":counters,
        "controls_distinct_at_all_nodes":all(t["distinct_control_states"]==4 for t in transitions),
        "decoder_route":"selected-native-coordinate-restoration-v1","new_encoder_calls":0,
        "private_innovation_to_next_state":"only through actual committed public bytes",
        "input_present":[True]*4,"output_requested":[True]*4,"output_complete":[True]*4}

def score_tree(tree,targets,video_id,check,counters):
    """Targets are evaluator inputs only, after the entire public tree exists."""
    need(len(targets)==4 and tree["schema"]==SCHEMA and tree["route"] in ROUTES and
         len(tree["payloads"])==expected_counts(tree["route"])["decode"],"complete restoration evaluator inputs")
    qualities=[]
    for payload in tree["payloads"]:
        check();qualities.append(codec.quality(payload["mode"],payload["decoded"],targets[payload["mode"]]))
    rows,audit=ndu.law_rows(tree["nodes"],check,counters)
    laws={law:ndu.leaf_law(rows[law]) for law in ndu.LAW_NAMES}
    leaves=[];failures=[]
    for i,leaf in enumerate(tree["leaves"]):
        q=[qualities[j] for j in leaf["payload_ids"]]
        joint=codec.joint_quality(q);charge=j1.fee(leaf["depth"])
        reward=joint-charge;phi=F(codec.q32(reward),1<<32)
        leaf.update(quality=joint,modal_quality=q,fee=charge,reward=reward,phi=phi)
        if not(0<=reward<=1 and 0<=phi<=1):
            failures.append({"leaf":i,"reward":pair(reward),"phi":pair(phi),"depth":leaf["depth"]})
        need(laws["legacy_hamilton16"][i]==F(leaf["count"],1024),"same independently reconstructed physical mass")
        leaves.append({"phi":phi,"reward":reward,"quality":q,"count":leaf["count"],"complete":True,"depth":leaf["depth"]})
    for payload,q in zip(tree["payloads"],qualities):payload["quality"]=q
    branches=[{"key":b["public_key"],"leaves":tuple(range(b["stop_leaf"],b["stop_leaf"]+9)),
               "node":tree["nodes"][i+1]} for i,b in enumerate(tree["branches"])]
    return {"video_id":video_id,"root_key":tree["root_key"],"root_node":tree["nodes"][0],
        "branches":branches,"leaves":leaves,"laws":laws,"node_law_audit":audit,
        "domain_failures":failures,"incomplete_paths":[]}

def fee(depth):
    return j1.fee(depth)

def restore_compact(items,ids,route,check):
    need(len(items)==8 and tuple(x["video_id"] for x in items)==tuple(ids),"fixed compact cohort")
    cohort=[];counters={}
    for item in items:
        need(len(item["nodes"])==9 and len(item["leaf_quality"])==73 and
             len(item["child_classes"])==len(item["child_feedback_f32_hex"])==8 and
             item["route"]==route and item["payload_count"]==expected_counts(route)["decode"] and
             item["actual_counters"]==expected_counts(route),"complete compact dimensions and counters")
        rows,audit=ndu.law_rows(item["nodes"],check,counters)
        laws={law:ndu.leaf_law(rows[law]) for law in ndu.LAW_NAMES}
        leaves=[];bad=[]
        for i,qs in enumerate(item["leaf_quality"]):
            q=[frac(x) for x in qs]
            need(len(q)==4 and all(0<=x<=1 for x in q),"exact four quality values")
            depth=0 if i==0 else 1 if (i-1)%9==0 else 2
            reward=codec.joint_quality(q)-fee(depth);phi=F(codec.q32(reward),1<<32)
            if not(0<=reward<=1 and 0<=phi<=1):
                bad.append({"leaf":i,"reward":pair(reward),"phi":pair(phi),"depth":depth})
            count=laws["legacy_hamilton16"][i]*1024
            need(count.denominator==1,"whole legacy mass")
            leaves.append({"phi":phi,"reward":reward,"quality":q,"count":int(count),
                           "complete":True,"depth":depth})
        def key(kind,n):
            need(type(n) is int and 0<=n<72,"finite canonical public class index")
            return (kind,n.to_bytes(2,"big"))
        cohort.append({"video_id":item["video_id"],"root_key":key(b"root",item["root_class"]),
          "root_node":item["nodes"][0],"leaves":leaves,"laws":laws,"node_law_audit":audit,
          "domain_failures":bad,"incomplete_paths":[],
          "branches":[{"key":key(b"child",item["child_classes"][n]),"leaves":tuple(range(1+9*n,10+9*n)),
                       "node":item["nodes"][n+1]} for n in range(8)]})
    return cohort


def compact_tree(tree,scored,root_class,child_classes):
    item=j1.compact_tree(tree,scored,root_class,child_classes)
    item.update(schema=SCHEMA,route=tree["route"],route_parameters=tree["route_parameters"],
                payload_count=len(tree["payloads"]),reuse=tree["reuse"])
    return item

def audit_tree(video_id,tree,scored):
    audit=j1.audit_tree(video_id,tree,scored)
    audit.update(schema=SCHEMA,route=tree["route"],route_parameters=tree["route_parameters"],
                 events=tree["events"],reuse=tree["reuse"],payload_count=len(tree["payloads"]),
                 restoration_only=True,missing_or_first_generation_supported=False)
    return audit

def evaluate_train(model,packets,route,check,media_sink=None):
    need(route in ROUTES and len(packets)==8,"one complete fixed TRAIN8 route")
    cohort=[];items=[];roots={};children={};shared={};counters={}
    for packet,video_id in zip(packets,j1.TRAIN_IDS):
        check();tree=build_tree(model,packet["actor"],route,check,shared)
        scored=score_tree(tree,packet["targets"],video_id,check,counters);cohort.append(scored)
        root_class=roots.setdefault(tree["root_key"],len(roots))
        classes=[children.setdefault(b["public_key"],len(children)) for b in tree["branches"]]
        items.append(compact_tree(tree,scored,root_class,classes))
        if media_sink is not None:media_sink(video_id,tree,scored)
    need(len(roots)==8,"same eight distinct actual complete public roots")
    control_ok=all(x["controls_distinct"] for x in items)
    direct=j1.assessment(cohort,control_ok,check)
    restored=restore_compact(items,j1.TRAIN_IDS,route,check)
    result=j1.assessment(restored,control_ok,check)
    need(j1.strip_public_labels(direct)==j1.strip_public_labels(result),
         "new actual public grouping and independent compact global-NDU reconstruction")
    if route=="identity":
        need(all(frac(q["expected"])==frac(q["raw_input_floor"])
                 for law in result["laws"].values() for q in law["quality"]),
             "actual all96 identity equalities; no inference about other tasks")
    grouping={"root_classes":len(roots),"child_classes":len(children),
              "physical_child_branches":64,"physical_leaves":584,
              "alias_branches_retained":64-len(children),
              "class_sizes":[sum(item["child_classes"].count(i) for item in items) for i in range(len(children))]}
    need(sum(grouping["class_sizes"])==64,"all physical child probabilities included")
    return items,result,grouping

def assess_price_family(items,route,check):
    saved=j1.FEE_SCALE;out=[]
    try:
        for scale in j1.PRICE_GRID:
            j1.set_cost(pair(scale));cohort=restore_compact(items,j1.TRAIN_IDS,route,check)
            out.append({"scale":pair(scale),"assessment":
                        j1.assessment(cohort,all(x["controls_distinct"] for x in items),check)})
    finally:j1.set_cost(pair(saved))
    return out

def cohort_bundle(checkpoint,items,result,grouping,route):
    return {"schema":"hepta.j2.restoration-cohort.v1","route":route,"route_parameters":ROUTES[route],
            "checkpoint_sha256":codec.digest(checkpoint),"context_ids":list(j1.TRAIN_IDS),
            "fee_profile":[pair(x) for x in j1.FEES],"price_scale":pair(j1.FEE_SCALE),
            "items":items,"assessment_sha256":codec.digest(canonical(result)),"public_grouping":grouping,
            "reference_fees_not_CPU_calibrated":True,"new_encoder_calls":0}

def violation_vector(result):
    rows=[];squared=F(0);worst=F(0)
    for law in ndu.LAW_NAMES:
        for row in result["laws"][law]["quality"]:
            deficit=max(F(0),frac(row["raw_input_floor"])-frac(row["expected"]))
            rows.append({"law":law,"context":row["context"],"mode":row["mode"],"deficit":pair(deficit)})
            worst=max(worst,deficit);squared+=deficit*deficit
    need(len(rows)==96,"all original quality inequalities")
    return {"scale":"one for every normalized modality quality","maximum_deficit":pair(worst),
            "sum_squared_deficits":pair(squared),"rows":rows,
            "role":"diagnostic only; no new optimization or changed J1 acceptance"}

