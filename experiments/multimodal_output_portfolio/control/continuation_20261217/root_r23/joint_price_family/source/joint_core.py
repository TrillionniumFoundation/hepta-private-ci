"""J1 shared-latent joint-generation core: source-only research version.
Frozen real encoder cache; shared original 827123 F32 weights. No target enters
public inference. Soft gradients propose; exact serialized objectives accept.
"""
import array
import hashlib
import json
import math
import struct
import sys
from fractions import Fraction as F

import torch
import neural_media_codecs as codec
import neural_media_model as original
import actual_ndu_assessment as ndu

SCHEMA = "hepta.joint-latent.raw-restore.v1"
PARAMETERS = 827123
RADIUS2 = F(1, 64)
BASE_FEES = (F(10,64), F(25,64), F(39,64))
PRICE_GRID = (F(1), F(1,2), F(1,4))
FEE_SCALE = F(1)
FEES = BASE_FEES
PRIMARY_LAW = "fine64_q"
ARMS = ("mean", "implicit_cubic_q8over9")
STEP_SIZES = (F(1,256), F(1,512), F(1,1024), F(1,2048))
MODES = ("text", "image", "audio", "video")
EXTS = ("txt", "png", "wav", "avi")
TRAIN_IDS = ("P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105")
EVAL_IDS = ("P03_26","P26_30","P28_23","P32_07","P02_13","P11_21","P04_26","P07_18")
ACTUAL_PER_TREE = {"initial":1,"policy":9,"pre_flow":36,"post_flow":72,
                  "head":288,"emit":288,"decode":292,"feedback":292}
CONTROL_STEP = F(1,8)
RUN_TALLIES = {"actual":{},"proxy":{}}
COUNTER_STAGE = "actual"
MODEL_SHA = "281650ab9c84f747bf87d44b771c5837e12ae51b"
CODEC_SHA256 = "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pair(v):
    v = F(v)
    return [str(v.numerator), str(v.denominator)]

def frac(v):
    need(type(v) in (list,tuple) and len(v)==2, "rational pair")
    return F(int(v[0]),int(v[1]))

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")

def words(value):
    return original.tensor_words(value)

def bump(counters, key, count=1):
    counters[key] = counters.get(key,0)+count
    row=RUN_TALLIES[COUNTER_STAGE];row[key]=row.get(key,0)+count

def fee(depth):
    need(type(depth) is int and 0 <= depth <= 2, "two joint epochs")
    units = 8 + min(depth+1,2) + 1 + 14*depth
    need(F(units,64)*FEE_SCALE==FEES[depth], "explicit joint call-unit ledger")
    return FEES[depth]

def feedback(decoded, counters):
    rows=[]
    for m in range(4):
        bump(counters,"feedback")
        rows.append(codec.feedback(m,decoded[m]))
    return [sum(row[j] for row in rows)/4 for j in range(16)]

def control(model,h,action,observation,remaining,mask,counters,post=False):
    need(action in range(4) and remaining in (1,2), "joint control")
    bump(counters,"post_flow" if post else "pre_flow")
    drift=model.advance(h,action,observation,remaining-1,mask)
    if not post:
        scale=h.new_tensor([1.0 if j//4==action else 0.25 for j in range(16)])
        drift=scale*drift
    result=torch.tanh(h+float(CONTROL_STEP)*drift)
    need(bool(torch.isfinite(result).all()) and float(result.detach().abs().max())<=1,
         "finite bounded public latent")
    return result

def public_key(root_key,action,raws):
    need(len(raws)==4 and all(type(x) is bytes for x in raws), "four public payload bytes")
    return root_key+(action,)+tuple(raws)

def policy(model,h,remaining,mask,key,shared,counters):
    bump(counters,"policy")
    p=model.policy(h,remaining,mask)
    v=[F.from_float(float(x)) for x in p.detach().tolist()]
    need(len(v)==5 and min(v)>0, "five finite positive F32 policy words")
    z=sum(v); norm=[x/z for x in v]
    q=[11*x for x in norm]; k=[x.numerator//x.denominator for x in q]
    left=11-sum(k)
    for j in sorted(range(5),key=lambda j:(-(q[j]-k[j]),j))[:left]:
        k[j]+=1
    k=[x+1 for x in k]
    record={"public_history_sha256":ndu.public_digest(key),"state_f32_hex":words(h).hex(),
            "policy_f32_hex":words(p).hex(),"normalized_represented_probabilities":[pair(x) for x in norm],
            "integer_counts":k,"remaining_refines":remaining,"legal_actions":list(range(5)),
            "completed_modalities":[True]*4}
    previous=shared.setdefault(key,record)
    need(previous==record, "one deterministic actor per complete public transcript")
    return record

@torch.no_grad()
def build_tree(model, packet, check, shared=None):
    """Only actual inputs, real cached embedding, and mask are admitted."""
    global COUNTER_STAGE
    COUNTER_STAGE="actual"
    need(set(packet)=={"inputs","embedding","mask"}, "target-free actor input")
    raw0=tuple(packet["inputs"]); mask=packet["mask"]
    need(len(raw0)==4 and tuple(mask.shape)==(4,) and bool(torch.all(mask==1)),
         "four present original input modalities")
    counters={}; shared={} if shared is None else shared
    bump(counters,"initial"); h0=model.initial(packet["embedding"],mask)
    root_key=(words(h0),words(mask))+raw0
    payloads=[]; nodes=[]; leaves=[]; branches=[]; transitions=[]
    def receive(mode,raw,head_sha=None):
        check(); bump(counters,"decode")
        decoded=codec.decode(mode,raw); complete=codec.output_complete(mode,decoded)
        need(complete, "all emitted/raw modalities structurally complete")
        index=len(payloads)
        payloads.append({"mode":mode,"raw":raw,"decoded":decoded,"complete":complete,
                         "sha256":codec.digest(raw),"head_f32_sha256":head_sha})
        return index
    def observe(ids):
        return h0.new_tensor(feedback([payloads[j]["decoded"] for j in ids],counters))
    def emit_four(pre,sigma):
        ids=[]
        for mode in range(4):
            check(); bump(counters,"head")
            head=model.head(pre,mode,sigma)
            need(bool(torch.isfinite(head).all()),"finite full actual joint head")
            tokens=codec.utf8_tokens((head[i].tolist() for i in range(64))) if mode==0 else head.tolist()
            bump(counters,"emit"); raw=codec.emit(mode,tokens)
            ids.append(receive(mode,raw,codec.digest(words(head))))
        return ids
    def actions(h,obs,remaining):
        pres=[control(model,h,a,obs,remaining,mask,counters) for a in range(4)]
        w=[words(v) for v in pres]
        transitions.append({"remaining":remaining,"input_state_f32_hex":words(h).hex(),
                            "feedback_f32_hex":words(obs).hex(),
                            "control_states_f32_hex":[v.hex() for v in w],
                            "distinct_control_states":len(set(w))})
        return pres
    initial=[receive(m,raw0[m]) for m in range(4)]; obs0=observe(initial)
    root=policy(model,h0,2,mask,root_key,shared,counters); nodes.append(root)
    k=root["integer_counts"]
    leaves.append({"payload_ids":initial,"count":64*k[4],"depth":0,"path":["STOP"],
                   "terminal_state_f32_hex":words(h0).hex(),"structural_complete":True})
    first_pres=actions(h0,obs0,2)
    for a in range(4):
        for sigma in (-1,1):
            check(); pre=first_pres[a]; current=emit_four(pre,sigma); obs1=observe(current)
            h1=control(model,pre,a,obs1,2,mask,counters,post=True)
            key=public_key(root_key,a,[payloads[j]["raw"] for j in current])
            node=policy(model,h1,1,mask,key,shared,counters); nodes.append(node)
            ell=node["integer_counts"]; stop=len(leaves)
            leaves.append({"payload_ids":current,"count":2*k[a]*ell[4],"depth":1,
                           "path":[a,sigma,"STOP"],"terminal_state_f32_hex":words(h1).hex(),
                           "structural_complete":True})
            seconds=actions(h1,obs1,1); refines=[]
            for b in range(4):
                indices=[]
                for tau in (-1,1):
                    final=emit_four(seconds[b],tau);obs2=observe(final)
                    h2=control(model,seconds[b],b,obs2,1,mask,counters,post=True)
                    indices.append(len(leaves))
                    leaves.append({"payload_ids":final,"count":k[a]*ell[b],"depth":2,
                                   "path":[a,sigma,b,tau],"terminal_state_f32_hex":words(h2).hex(),
                                   "structural_complete":True})
                refines.append(indices)
            branches.append({"first_action":a,"public_key":key,"legal_actions":list(range(5)),
                             "stop_leaf":stop,"refine_leaves":refines,
                             "first_feedback_f32_hex":words(obs1).hex()})
    need(len(payloads)==292 and len(nodes)==9 and len(leaves)==73 and len(branches)==8,
         "complete joint tree sizes")
    need(sum(x["count"] for x in leaves)==1024 and counters==ACTUAL_PER_TREE,
         "complete physical mass and actual call counts")
    return {"schema":SCHEMA,"root_key":root_key,"root_feedback_f32_hex":words(obs0).hex(),
            "nodes":nodes,"leaves":leaves,"branches":branches,"payloads":payloads,
            "transitions":transitions,"counters":counters,
            "controls_distinct_at_all_nodes":all(t["distinct_control_states"]==4 for t in transitions),
            "decoder_route":"joint-shared-latent-full-four-v1","new_encoder_calls":0}

def score_tree(tree,targets,video_id,check,counters):
    """Targets enter only after the complete public inference tree exists."""
    need(len(targets)==4 and len(tree["payloads"])==292, "complete evaluator inputs")
    qualities=[]
    for payload in tree["payloads"]:
        check();qualities.append(codec.quality(payload["mode"],payload["decoded"],targets[payload["mode"]]))
    rows,audit=ndu.law_rows(tree["nodes"],check,counters)
    laws={law:ndu.leaf_law(rows[law]) for law in ndu.LAW_NAMES}
    leaves=[];failures=[]
    for i,leaf in enumerate(tree["leaves"]):
        q=[qualities[j] for j in leaf["payload_ids"]]
        joint=codec.joint_quality(q);charge=fee(leaf["depth"])
        reward=joint-charge;phi=F(codec.q32(reward),1<<32)
        leaf.update(quality=joint,modal_quality=q,fee=charge,reward=reward,phi=phi)
        if not (0<=reward<=1 and 0<=phi<=1):
            failures.append({"leaf":i,"reward":pair(reward),"phi":pair(phi),"depth":leaf["depth"]})
        need(laws["legacy_hamilton16"][i]==F(leaf["count"],1024),"independent old16 physical count")
        leaves.append({"phi":phi,"reward":reward,"quality":q,"count":leaf["count"],
                       "complete":True,"depth":leaf["depth"]})
    for payload,q in zip(tree["payloads"],qualities):
        payload["quality"]=q
    branches=[{"key":b["public_key"],"leaves":tuple(range(b["stop_leaf"],b["stop_leaf"]+9)),
               "node":tree["nodes"][i+1]} for i,b in enumerate(tree["branches"])]
    return {"video_id":video_id,"root_key":tree["root_key"],"root_node":tree["nodes"][0],
            "branches":branches,"leaves":leaves,"laws":laws,"node_law_audit":audit,
            "domain_failures":failures,"incomplete_paths":[]}

def new_counters():
    return {"inverse_calls":0,"inverse_comparisons":0,"local_evaluations":0}

def assessment(cohort,control_ok,check):
    need(len(cohort)==8 and len({t["video_id"] for t in cohort})==8,"eight fixed contexts")
    counters=new_counters();laws={};quality_pass=True
    for law in ndu.LAW_NAMES:
        rows=[]
        for c,t in enumerate(cohort):
            for m in range(4):
                expected=sum(t["laws"][law][j]*t["leaves"][j]["quality"][m] for j in range(73))
                floor=t["leaves"][0]["quality"][m]
                rows.append({"context":c,"mode":m,"expected":pair(expected),
                             "raw_input_floor":pair(floor),"passed":expected>=floor})
        quality_pass=quality_pass and all(r["passed"] for r in rows)
        profiles={a:ndu.recursive(cohort,law,a,check,counters) for a in ARMS}
        flat=sum(t["laws"][law][j]*t["leaves"][j]["phi"] for t in cohort for j in range(73))/8
        if profiles["mean"]["available"]:
            need(profiles["mean"]["interval"]==[pair(flat),pair(flat)],"recursive mean equals full leaf mean")
        laws[law]={"profiles":profiles,"quality":rows,"mean_flat":pair(flat)}
    domain=[{"context":c,**r} for c,t in enumerate(cohort) for r in t["domain_failures"]]
    return {"schema":"hepta.j1.actual-cohort-assessment.v1","laws":laws,
            "domain_failures":domain,"all96_raw_restoration_floors_pass":quality_pass,
            "all_control_states_distinct_at_every_node":bool(control_ok),
            "eligible":not domain and quality_pass and control_ok,"exact_work":counters,
            "fee_profile":[pair(x) for x in FEES],"old_literal_floor_gate_claimed":False,
            "encoder_calls_this_run":0}

def compact_tree(tree,scored,root_class,child_classes):
    return {"video_id":scored["video_id"],"root_class":root_class,"child_classes":child_classes,
            "nodes":tree["nodes"],"root_feedback_f32_hex":tree["root_feedback_f32_hex"],
            "child_feedback_f32_hex":[b["first_feedback_f32_hex"] for b in tree["branches"]],
            "leaf_quality":[[pair(q) for q in l["quality"]] for l in scored["leaves"]],
            "controls_distinct":tree["controls_distinct_at_all_nodes"],"actual_counters":tree["counters"],
            "payload_manifest_sha256":codec.digest(canonical(payload_manifest(tree))),
            "payload_count":292,"payload_bytes":sum(len(p["raw"]) for p in tree["payloads"])}

def restore_compact(items,ids,check):
    need(len(items)==8 and tuple(x["video_id"] for x in items)==tuple(ids),"fixed compact cohort")
    cohort=[];counters={}
    for item in items:
        need(len(item["nodes"])==9 and len(item["leaf_quality"])==73 and
             len(item["child_classes"])==len(item["child_feedback_f32_hex"])==8 and
             item["actual_counters"]==ACTUAL_PER_TREE,"complete compact dimensions and counters")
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

def strip_public_labels(obj):
    if type(obj) is list:
        return [strip_public_labels(x) for x in obj]
    if type(obj) is dict:
        return {k:strip_public_labels(v) for k,v in obj.items()
                if k not in ("root_public_sha256","public_sha256")}
    return obj

def evaluate(model,packets,ids,check,media_sink=None):
    need(len(packets)==8 and tuple(ids) in (TRAIN_IDS,EVAL_IDS),"complete preregistered split")
    cohort=[];items=[];roots={};children={};shared={};counters={}
    for packet,video_id in zip(packets,ids):
        check();tree=build_tree(model,packet["actor"],check,shared)
        scored=score_tree(tree,packet["targets"],video_id,check,counters);cohort.append(scored)
        root_class=roots.setdefault(tree["root_key"],len(roots))
        classes=[children.setdefault(b["public_key"],len(children)) for b in tree["branches"]]
        items.append(compact_tree(tree,scored,root_class,classes))
        if media_sink is not None:
            media_sink(video_id,tree,scored)
    need(len(roots)==8,"eight distinct actual initial raw/public tuples")
    control_ok=all(x["controls_distinct"] for x in items)
    direct=assessment(cohort,control_ok,check)
    restored=restore_compact(items,ids,check);result=assessment(restored,control_ok,check)
    need(strip_public_labels(direct)==strip_public_labels(result),
         "independent compact reproduction of every non-label scientific field")
    return items,result

class InverseCubic(torch.autograd.Function):
    @staticmethod
    def forward(ctx,rhs):
        need(rhs.dtype==torch.float64 and bool(torch.isfinite(rhs).all()) and
             bool(torch.all((rhs>=-1)&(rhs<=1))),"explicit proposal-only real extension on [-1,1]")
        x=rhs.clone()
        for _ in range(12):
            x=x-(1.125*x+x*x*x/64-rhs)/(1.125+3*x*x/64)
        need(float((1.125*x+x*x*x/64-rhs).abs().max())<=2**-48,"proxy implicit residual")
        ctx.save_for_backward(x)
        return x
    @staticmethod
    def backward(ctx,gradient):
        (x,)=ctx.saved_tensors
        return gradient/(1.125+3*x*x/64)

def proxy_ce(values,weights,arm):
    need(arm in ARMS and values and len(values)==len(weights),"proxy profile inputs")
    v=torch.stack(values).to(torch.float64);w=torch.stack(weights).to(torch.float64)
    p=w/w.sum();mu=(p*v).sum()
    need(bool(torch.all((v.detach()>=-1)&(v.detach()<=1))),"proxy extension values in [-1,1]")
    if arm=="mean":
        return mu
    variance=(p*(v-mu)**2).sum()
    return InverseCubic.apply(mu-variance/4)

def tensor_from_hex(raw,count):
    values=struct.unpack("<%df"%count,bytes.fromhex(raw))
    need(all(math.isfinite(x) for x in values),"finite exact baseline words")
    return torch.tensor(values,dtype=torch.float32,device="cpu")

def soft_terminal(model,pre,sigma,targets,depth,counters):
    q=[]
    for m in range(4):
        bump(counters,"head")
        q.append(original.soft_quality(m,model.head(pre,m,sigma),targets[m]).to(torch.float64))
    q=torch.stack(q)
    return q.sum()/8+q.min()/2-float(fee(depth))

def proxy_context(model,packet,item,arm,check,counters):
    """Continuous score proposal with the received actual byte feedback frozen."""
    actor=packet["actor"];mask=actor["mask"];targets=packet["targets"]
    bump(counters,"initial");h0=model.initial(actor["embedding"],mask)
    need(words(h0).hex()==item["nodes"][0]["state_f32_hex"],"actual baseline initial state")
    obs0=tensor_from_hex(item["root_feedback_f32_hex"],16)
    def q_policy(h,remaining,node):
        bump(counters,"policy");p=model.policy(h,remaining,mask)
        need(words(p).hex()==node["policy_f32_hex"],"actual baseline policy replay")
        p=p.to(torch.float64);p=p/p.sum()
        return (1+11*p)/16
    root_q=q_policy(h0,2,item["nodes"][0])
    pres=[control(model,h0,a,obs0,2,mask,counters) for a in range(4)]
    groups={}
    for n in range(8):
        check();a=n//2;sigma=-1 if n%2==0 else 1;pre=pres[a]
        q1=soft_terminal(model,pre,sigma,targets,1,counters)
        obs1=tensor_from_hex(item["child_feedback_f32_hex"][n],16)
        h1=control(model,pre,a,obs1,2,mask,counters,post=True)
        need(words(h1).hex()==item["nodes"][n+1]["state_f32_hex"],"public byte-feedback state replay")
        child_q=q_policy(h1,1,item["nodes"][n+1]);reach=root_q[a]/2
        values=[q1];weights=[reach*child_q[4]]
        seconds=[control(model,h1,b,obs1,1,mask,counters) for b in range(4)]
        for b in range(4):
            for tau in (-1,1):
                values.append(soft_terminal(model,seconds[b],tau,targets,2,counters))
                weights.append(reach*child_q[b]/2)
        group=groups.setdefault(item["child_classes"][n],([],[]))
        group[0].extend(values);group[1].extend(weights)
    root_quality=[frac(q) for q in item["leaf_quality"][0]]
    root_phi=F(codec.q32(codec.joint_quality(root_quality)-fee(0)),1<<32)
    values=[torch.tensor(float(root_phi),dtype=torch.float64)]
    weights=[root_q[4]]
    for v,w in groups.values():
        values.append(proxy_ce(v,w,arm));weights.append(torch.stack(w).sum())
    return proxy_ce(values,weights,arm)

def gradient(model,packets,items,arm,check):
    global COUNTER_STAGE
    COUNTER_STAGE="proxy"
    need(arm in ARMS and len(packets)==len(items)==8 and
         tuple(x["video_id"] for x in items)==TRAIN_IDS and
         len({x["root_class"] for x in items})==8,"TRAIN-only distinct public roots")
    for p in model.parameters():
        p.requires_grad_(True);p.grad=None
    counters={};values=[]
    for packet,item in zip(packets,items):
        check();v=proxy_context(model,packet,item,arm,check,counters)
        need(bool(torch.isfinite(v)),"finite continuous proposal objective")
        bump(counters,"backward");(v/8).backward();values.append(float(v.detach()))
        check()
    expected={"initial":8,"policy":72,"pre_flow":288,"post_flow":64,"head":2304,"backward":8}
    need(counters==expected,"eight exact proxy enumeration/backward budgets")
    squared=0.0;nonzero=0
    for name,_ in original.SHAPES:
        g=model.weights[name].grad
        need(g is not None and bool(torch.isfinite(g).all()),"every shared parameter block has finite gradient")
        squared+=float((g.detach().to(torch.float64)**2).sum())
        nonzero+=int(torch.count_nonzero(g))
    return {"profile":arm,"proxy_value":sum(values)/8,"per_context":values,
            "gradient_norm":math.sqrt(squared),"nonzero_gradient_words":nonzero,
            "calls":counters,"proxy_only":True,"proxy_real_extension_domain":["-1","1"],
            "actual_codec_NDU_domain_unchanged":[0,1],
            "actual_codec_feedback_derivative":"held fixed",
            "encoder_VJP_calls":0,"encoder_counter_scope":"frozen EmbeddingGemma-2; fusion adapter receives autograd",
            "fusion_adapter_backward_contexts":8,"unbiased_actual_objective_gradient_claimed":False}

def layout_for(raw):
    rows=[];offset=0
    for name,shape in original.SHAPES:
        size=4*math.prod(shape)
        rows.append({"name":name,"shape":list(shape),"offset":offset,"bytes":size});offset+=size
    need(offset==4*PARAMETERS==len(raw),"whole original F32 layout")
    return {"layout":rows,"parameters":PARAMETERS,"initial_fusion":original.FUSION,
            "static_output_feedback":False,"sha256":codec.digest(raw)}

def exact_ball(raw,origin,check):
    need(len(raw)==len(origin)==4*PARAMETERS,"whole shared F32 sphere")
    squared=0;changed=0
    for i,(a,b) in enumerate(zip(struct.iter_unpack("<I",raw),struct.iter_unpack("<I",origin))):
        if i%8192==0:
            check()
        x=original.f32_units(a[0]);y=original.f32_units(b[0])
        squared+=(x-y)**2;changed+=a!=b
    need(i+1==PARAMETERS,"every shared word measured")
    return {"squared_distance":pair(F(squared,1<<298)),"radius_squared":pair(RADIUS2),
            "inside":squared<=(1<<292),"changed_from_origin_words":changed,
            "all827123_shared_words_included":True}

def propose(model,origin,step,gradient_report,check):
    need(type(step) is int and 0<=step<4,"fixed four-step schedule")
    norm=gradient_report["gradient_norm"]
    need(math.isfinite(norm) and norm>=0,"finite full gradient norm")
    old,old_layout=model.checkpoint()
    if norm==0:
        return old,{"proposal_created":False,"reason":"ZERO_GRADIENT","step":step,
                    "ball":exact_ball(old,origin,check),"additional_gradient_calls_in_projection":0}
    offset=0;proposed={};origins={};distance=0.0
    for name,shape in original.SHAPES:
        check();size=4*math.prod(shape);part=origin[offset:offset+size];offset+=size
        arr=array.array("f");arr.frombytes(part)
        if sys.byteorder!="little":
            arr.byteswap()
        base=torch.tensor(arr.tolist(),dtype=torch.float64).reshape(shape)
        value=model.weights[name].detach().to(torch.float64)
        g=model.weights[name].grad.detach().to(torch.float64)
        candidate=value+(float(STEP_SIZES[step])/norm)*g
        proposed[name]=candidate;origins[name]=base
        distance+=float(((candidate-base)**2).sum())
    need(offset==len(origin) and math.isfinite(distance),"all shared proposed coordinates")
    inward=1/8-1/(1<<20)
    scale=min(1.0,inward/math.sqrt(distance)) if distance else 1.0
    with torch.no_grad():
        for name,_ in original.SHAPES:
            value=origins[name]+scale*(proposed[name]-origins[name])
            model.weights[name].copy_(value.to(torch.float32))
    candidate,new_layout=model.checkpoint();check()
    ball=exact_ball(candidate,origin,check);delta={}
    for row in old_layout["layout"]:
        j=row["offset"];n=row["bytes"]
        a=struct.unpack("<%dI"%(n//4),old[j:j+n])
        b=struct.unpack("<%dI"%(n//4),candidate[j:j+n])
        delta[row["name"]]=sum(x!=y for x,y in zip(a,b))
    return candidate,{"proposal_created":candidate!=old,"step":step,"step_size":pair(STEP_SIZES[step]),
                      "projection_scale_f64":scale,"ball":ball,"changed_words_by_parameter":delta,
                      "checkpoint_sha256":new_layout["sha256"],"F32_only_after_F64_projection":True}

def objective_interval(report,arm):
    result=report["laws"][PRIMARY_LAW]["profiles"][arm]
    need(result["available"],"whole objective available")
    return tuple(frac(x) for x in result["interval"])

def train_step(current,origin,packets,baseline,arm,step,check,audit_sink=None,proposal_sink=None):
    need(arm in ARMS and type(step) is int and 0<=step<4,"fixed registered training arm/step")
    need(baseline["schema"]=="hepta.j1.baseline.v1" and
         baseline["checkpoint_sha256"]==codec.digest(current) and
         baseline["fee_profile"]==[pair(x) for x in FEES] and
         tuple(baseline["context_ids"])==TRAIN_IDS,"whole actual baseline bound to current checkpoint")
    old_cohort=restore_compact(baseline["items"],TRAIN_IDS,check)
    old=assessment(old_cohort,all(x["controls_distinct"] for x in baseline["items"]),check)
    need(codec.digest(canonical(old))==baseline["assessment_sha256"],"baseline records independently reconstructed")
    ball_before=exact_ball(current,origin,check)
    need(ball_before["inside"] and not old["domain_failures"],"original ball and complete actual NDU domain")
    model=original.from_checkpoint(current,layout_for(current))
    grad=gradient(model,packets,baseline["items"],arm,check)
    candidate,proposal=propose(model,origin,step,grad,check)
    if proposal_sink is not None:
        proposal_sink(candidate,proposal)
    if not proposal["ball"]["inside"]:
        return candidate,None,{"schema":"hepta.j1.training-step.v1","status":"PROJECTED_F32_BALL_REJECT",
          "accepted":False,"arm":arm,"step":step,"gradient":grad,"proposal":proposal,
          "candidate_checkpoint_sha256":codec.digest(candidate),"next_checkpoint_sha256":codec.digest(current)}
    items,after=evaluate(model,packets,TRAIN_IDS,check,audit_sink)
    lo0,hi0=objective_interval(old,arm)
    if after["domain_failures"]:
        improvement=None;strict=False
    else:
        lo1,hi1=objective_interval(after,arm);improvement=lo1-hi0
        strict=improvement>F(1,1<<32)
    accepted=after["eligible"] and strict and candidate!=current
    bundle={"schema":"hepta.j1.baseline.v1","checkpoint_sha256":codec.digest(candidate),
            "context_ids":list(TRAIN_IDS),"fee_profile":[pair(x) for x in FEES],
            "items":items,"assessment_sha256":codec.digest(canonical(after)),
            "price_scale":pair(FEE_SCALE)}
    report={"schema":"hepta.j1.training-step.v1","status":"ACCEPT" if accepted else "HOLD",
            "accepted":accepted,"arm":arm,"step":step,"gradient":grad,"proposal":proposal,
            "objective_improvement_lower":None if improvement is None else pair(improvement),
            "strict_margin":pair(F(1,1<<32)),"candidate_eligible":after["eligible"],
            "baseline_was_eligible":old["eligible"],
            "baseline_objectives":{a:old["laws"][PRIMARY_LAW]["profiles"][a] for a in ARMS},
            "candidate_objectives":{a:after["laws"][PRIMARY_LAW]["profiles"][a] for a in ARMS},
            "candidate_checkpoint_sha256":codec.digest(candidate),
            "next_checkpoint_sha256":codec.digest(candidate if accepted else current),
            "new_encoder_calls":0,"new_encoder_VJP_calls":0,"actual_tree_count":8,
            "actual_method_calls":8*406,"actual_head_calls":8*288,
            "actual_codec_emits":8*288,"actual_codec_decodes":8*292,
            "actual_proxy_method_calls":8*342,"actual_backward_calls":8,
            "heldout_used_for_proposal_or_acceptance":False,
            "all_fully_returned_proposals_offered_to_sink_before_evaluation":True}
    check()
    return candidate,bundle,report

def set_cost(scale):
    global FEE_SCALE,FEES
    value=frac(scale)
    need(value in PRICE_GRID,"only the complete preregistered cost family is allowed")
    FEE_SCALE=value;FEES=tuple(value*x for x in BASE_FEES)

def assess_price_family(items,ids,check):
    """Every saved actual candidate is rescored at every registered price."""
    saved=FEE_SCALE;out=[]
    try:
        for scale in PRICE_GRID:
            set_cost(pair(scale));cohort=restore_compact(items,ids,check)
            out.append({"scale":pair(scale),
                        "assessment":assessment(cohort,all(x["controls_distinct"] for x in items),check)})
    finally:
        set_cost(pair(saved))
    return out

def select_finite_pool(records,scale):
    """TRAIN-only common candidate pool; no evaluation-driven selection."""
    need(frac(scale) in PRICE_GRID and len(records)==9,"complete common+eight proposal slots")
    slots=["common"]+["mean_%d"%i for i in range(4)]+["ndu_%d"%i for i in range(4)]
    need([r["candidate_slot"] for r in records]==slots,"all registered successful and failed slots")
    need(all(r["split"]=="train" and r["scale"]==scale for r in records),
         "one fixed price and no evaluation selection")
    eligible=[r for r in records if r.get("assessment") is not None and
              r["assessment"]["eligible"] and r.get("ball",{}).get("inside") is True]
    if not eligible:
        return {"status":"NO_ELIGIBLE_CHECKPOINT","selected":None,"all_pool_candidates":9}
    chosen={}
    for arm in ARMS:
        incumbent=eligible[0]
        for candidate in eligible[1:]:
            if objective_interval(candidate["assessment"],arm)[0]>objective_interval(incumbent["assessment"],arm)[1]:
                incumbent=candidate
        chosen[arm]=incumbent
    m=chosen["mean"];n=chosen["implicit_cubic_q8over9"]
    mg=objective_interval(m["assessment"],"mean")[0]-objective_interval(n["assessment"],"mean")[1]
    ng=objective_interval(n["assessment"],"implicit_cubic_q8over9")[0]-objective_interval(m["assessment"],"implicit_cubic_q8over9")[1]
    return {"status":"FINITE_TRAIN_POOL_LOCKED",
            "selected":{a:r["checkpoint_sha256"] for a,r in chosen.items()},
            "all_pool_candidates":9,"eligible_pool_candidates":len(eligible),
            "strict_preference_separation":mg>F(1,1<<32) and ng>F(1,1<<32),
            "mean_winner_minus_ndu_winner_mean_lower":pair(mg),
            "ndu_winner_minus_mean_winner_ndu_lower":pair(ng),
            "same_selected_checkpoint":m["checkpoint_sha256"]==n["checkpoint_sha256"],
            "ndu_finite_pool_suboptimality_upper":pair(max(objective_interval(r["assessment"],"implicit_cubic_q8over9")[1] for r in eligible)-objective_interval(n["assessment"],"implicit_cubic_q8over9")[0]),
            "ndu_overlap_ties_keep_earlier_registered_slot":True,
            "continuous_family_global_optimum_claimed":False,"evaluation_in_selection":False}

def payload_manifest(tree):
    return [{"mode":p["mode"],"bytes":len(p["raw"]),"sha256":p["sha256"],
             "head_f32_sha256":p["head_f32_sha256"]} for p in tree["payloads"]]

def audit_tree(video_id,tree,scored):
    return {"video_id":video_id,"schema":SCHEMA,"nodes":tree["nodes"],
            "root_public_sha256":ndu.public_digest(tree["root_key"]),
            "child_public_sha256":[ndu.public_digest(b["public_key"]) for b in tree["branches"]],
            "payloads":payload_manifest(tree),"transitions":tree["transitions"],
            "leaves":[{"path":l["path"],"payload_ids":l["payload_ids"],"count":l["count"],
                       "depth":l["depth"],"terminal_state_f32_hex":l["terminal_state_f32_hex"],
                       "quality":[pair(q) for q in l["modal_quality"]],
                       "fee":pair(l["fee"]),"reward":pair(l["reward"]),"phi":pair(l["phi"])}
                      for l in tree["leaves"]],
            "actual_counters":tree["counters"],"new_encoder_calls":0,
            "full_media_in_this_audit":False,
            "full_media_cold_shards_required_before_final_claim":True}

def baseline_bundle(checkpoint,items,result,ids):
    return {"schema":"hepta.j1.baseline.v1","checkpoint_sha256":codec.digest(checkpoint),
            "context_ids":list(ids),"fee_profile":[pair(x) for x in FEES],
            "price_scale":pair(FEE_SCALE),"items":items,
            "assessment_sha256":codec.digest(canonical(result))}

def reprice_baseline(bundle,scale,ids,check):
    saved=FEE_SCALE
    try:
        set_cost(bundle["price_scale"])
        need(bundle["fee_profile"]==[pair(x) for x in FEES],"original bundle fixed price")
        old=assessment(restore_compact(bundle["items"],ids,check),
                       all(x["controls_distinct"] for x in bundle["items"]),check)
        need(codec.digest(canonical(old))==bundle["assessment_sha256"],
             "entire received baseline scientific records reproduced")
        set_cost(scale)
        result=assessment(restore_compact(bundle["items"],ids,check),
                          all(x["controls_distinct"] for x in bundle["items"]),check)
        out=dict(bundle);out["fee_profile"]=[pair(x) for x in FEES]
        out["price_scale"]=pair(FEE_SCALE);out["assessment_sha256"]=codec.digest(canonical(result))
        return out,result
    finally:
        set_cost(pair(saved))
