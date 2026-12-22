"""J4 allocation interface only; independent of the frozen J1/J2 studies.
Same 827123 shared F32 parameters, real four-head emission, public feedback.
No loader, optimizer, resource dispatch, target-based choice or success claim.
"""
from fractions import Fraction as F
import torch
import neural_media_codecs as codec
import neural_media_model as original
import actual_ndu_assessment as ndu
import joint_core as joint

SCHEMA = "hepta.j4.shared-latent-allocation.interface.v1"
DENOMINATOR = 1 << 16
FAMILIES = ("adaptive_vertex", "simultaneous_dyadic16")
QUARTER_CATALOG = tuple(tuple(v*(DENOMINATOR//4) for v in (a,b,c,4-a-b-c))
                       for a in range(5) for b in range(5-a) for c in range(5-a-b))
MODEL_GIT = "281650ab9c84f747bf87d44b771c5837e12ae51b"
JOINT_GIT = "7df2baa1e8daac7fb930845b40462c78b96fcb2e"
PER_TREE = {"initial":1,"policy":3,"pre_flow":3,"post_flow":6,
            "head":24,"emit":24,"decode":28,"feedback":28}
need = joint.need
words = original.tensor_words

def allocation(k):
    need(type(k) in (tuple,list) and len(k)==4 and
         all(type(v) is int and 0<=v<=DENOMINATOR for v in k) and sum(k)==DENOMINATOR,
         "four integer latent allocation counts totaling 65536")
    return tuple(k)

def vertex(k):
    k=allocation(k)
    return next((m for m in range(4) if k[m]==DENOMINATOR), None)

def control(model,h,k,observation,remaining,mask,counters,post=False):
    """Vertex calls the original productive operator, without reimplementation."""
    k=allocation(k)
    need(not model.static and type(remaining) is int and remaining in (1,2) and type(post) is bool and
         tuple(h.shape)==(16,) and tuple(observation.shape)==(16,) and
         tuple(mask.shape)==(4,) and bool(torch.all(mask==1)),
         "nonstatic completed-four public state")
    a=vertex(k)
    if a is not None:
        return joint.control(model,h,a,observation,remaining,mask,counters,post=post)
    joint.bump(counters,"post_flow" if post else "pre_flow")
    # Exactly 44 inputs: 16 h + 5 allocation word + 16 feedback + 3 time + 4 mask.
    action_word=h.new_tensor([v/DENOMINATOR for v in k]+[0.0])
    budget_word=h.new_tensor([int(i==remaining-1) for i in range(3)])
    x=torch.cat((h,action_word,observation,budget_word,mask))
    drift=torch.tanh(model.linear("flow2",torch.tanh(model.linear("flow1",x))))
    if not post:
        gain=h.new_tensor([0.25+3*k[j//4]/(4*DENOMINATOR) for j in range(16)])
        drift=gain*drift
    result=torch.tanh(h+float(joint.CONTROL_STEP)*drift)
    need(bool(torch.isfinite(result).all()) and float(result.detach().abs().max())<=1,
         "finite bounded allocation-controlled public state")
    return result

def public_key(previous,k,raws):
    k=allocation(k); a=vertex(k)
    # Vertex transcripts retain the exact historical action component.
    tag=a if a is not None else b"allocation-dyadic16-v1\0"+b"".join(v.to_bytes(3,"big") for v in k)
    return joint.public_key(previous,tag,raws)

def choose(node,family):
    """A shared neural controller, never a tabular optimality certificate."""
    need(family in FAMILIES, "registered interface family")
    p=[joint.frac(v) for v in node["normalized_represented_probabilities"]]
    need(len(p)==5 and min(p)>0 and sum(p)==1,"exact represented actor law")
    if family=="adaptive_vertex":
        a=min(range(4),key=lambda m:(-p[m],m))
        return tuple(DENOMINATOR*int(m==a) for m in range(4))
    total=sum(p[:4]); quota=[DENOMINATOR*v/total for v in p[:4]]
    k=[v.numerator//v.denominator for v in quota]
    left=DENOMINATOR-sum(k)
    need(0<=left<4,"conditional dyadic16 Hamilton remainder")
    order=sorted(range(4),key=lambda m:(-(quota[m]-k[m]),m))
    for m in order[:left]:
        k[m]+=1
    return allocation(k)

def stop_laws(node):
    """Original three five-action laws projected onto {STOP, CONTINUE}.
    Their first four labels no longer select the allocation; choose() does.
    This is a new physical law, not the original J1/J2 73-leaf process.
    """
    p=[joint.frac(v) for v in node["normalized_represented_probabilities"]]
    need(len(p)==5 and min(p)>0 and sum(p)==1,"normalized full five-word actor")
    quota=[11*v for v in p]; counts=[v.numerator//v.denominator for v in quota]
    left=11-sum(counts)
    need(0<=left<5,"legacy Hamilton remainder")
    for m in sorted(range(5),key=lambda m:(-(quota[m]-counts[m]),m))[:left]:
        counts[m]+=1
    counts=[v+1 for v in counts]
    need(counts==node["integer_counts"],"original exact Hamilton16 actor record")
    n=1<<60; quota=[n*v for v in p]
    fine=[v.numerator//v.denominator for v in quota]; left=n-sum(fine)
    need(0<=left<5,"fine64 remainder")
    for m in sorted(range(5),key=lambda m:(-(quota[m]-fine[m]),m))[:left]:
        fine[m]+=1
    stopped={"continuous_q":(1+11*p[4])/16,
             "fine64_q":F(n+11*fine[4],1<<64),
             "legacy_hamilton16":F(counts[4],16)}
    need(all(F(1,16)<=v<=F(3,4) for v in stopped.values()),"same coverage stop bounds")
    return {name:(s,1-s) for name,s in stopped.items()}

@torch.no_grad()
def build_tree(model,packet,family,check,shared=None):
    """Seven physical leaves: STOP, two observed child STOPs, four terminals.
    Complete restoration inputs only. Targets and private innovation labels
    are absent from every public controller and latent transition.
    """
    joint.COUNTER_STAGE="actual"
    need(set(packet)=={"inputs","embedding","mask"} and family in FAMILIES,
         "target-free fixed actor packet and interface family")
    raw0=tuple(packet["inputs"]);mask=packet["mask"]
    need(len(raw0)==4 and all(type(v) is bytes for v in raw0) and
         tuple(mask.shape)==(4,) and bool(torch.all(mask==1)) and not model.static,
         "restoration-completed4 only; missing or first-generation input rejected")
    counters={}; shared={} if shared is None else shared
    check();joint.bump(counters,"initial");h0=model.initial(packet["embedding"],mask)
    root_key=(words(h0),words(mask))+raw0
    payloads=[];leaves=[];nodes=[];branches=[];controls=[];node_stops=[]
    def receive(mode,raw,head_sha=None):
        check();joint.bump(counters,"decode")
        decoded=codec.decode(mode,raw)
        need(codec.output_complete(mode,decoded),"structurally complete actual bytes")
        index=len(payloads)
        payloads.append({"mode":mode,"raw":raw,"decoded":decoded,"complete":True,
                         "sha256":codec.digest(raw),"head_f32_sha256":head_sha})
        return index
    def observe(ids):
        return h0.new_tensor(joint.feedback([payloads[i]["decoded"] for i in ids],counters))
    def actor(h,remaining,key):
        check()
        node=joint.policy(model,h,remaining,mask,key,shared,counters)
        k=choose(node,family)
        nodes.append(node);node_stops.append(stop_laws(node))
        return node,k
    def pre(h,k,obs,remaining):
        check()
        value=control(model,h,k,obs,remaining,mask,counters)
        controls.append({"remaining":remaining,"allocation_counts":list(k),
                         "input_state_f32_hex":words(h).hex(),
                         "feedback_f32_hex":words(obs).hex(),
                         "pre_state_f32_hex":words(value).hex()})
        return value
    def emit_four(value,sigma):
        ids=[]
        for mode in range(4):
            check();joint.bump(counters,"head")
            head=model.head(value,mode,sigma)
            need(bool(torch.isfinite(head).all()),"finite full actual joint head")
            tokens=codec.utf8_tokens((head[i].tolist() for i in range(64))) if mode==0 else head.tolist()
            joint.bump(counters,"emit");raw=codec.emit(mode,tokens)
            ids.append(receive(mode,raw,codec.digest(words(head))))
        return ids
    initial=[receive(m,raw0[m]) for m in range(4)];obs0=observe(initial)
    root,k0=actor(h0,2,root_key)
    leaves.append({"payload_ids":initial,"depth":0,"path":["STOP"],
                   "terminal_state_f32_hex":words(h0).hex(),"structural_complete":True})
    first=pre(h0,k0,obs0,2)
    for sigma in (-1,1):
        current=emit_four(first,sigma);obs1=observe(current)
        h1=control(model,first,k0,obs1,2,mask,counters,post=True)
        key=public_key(root_key,k0,[payloads[i]["raw"] for i in current])
        child,k1=actor(h1,1,key);start=len(leaves)
        leaves.append({"payload_ids":current,"depth":1,"path":[list(k0),sigma,"STOP"],
                       "terminal_state_f32_hex":words(h1).hex(),"structural_complete":True})
        second=pre(h1,k1,obs1,1)
        for tau in (-1,1):
            final=emit_four(second,tau);obs2=observe(final)
            h2=control(model,second,k1,obs2,1,mask,counters,post=True)
            leaves.append({"payload_ids":final,"depth":2,
                           "path":[list(k0),sigma,list(k1),tau],
                           "terminal_state_f32_hex":words(h2).hex(),"structural_complete":True})
        branches.append({"key":key,"node":child,"leaves":tuple(range(start,start+3)),
                         "first_feedback_f32_hex":words(obs1).hex()})
    laws={}
    for name in ndu.LAW_NAMES:
        s0,c0=node_stops[0][name];weights=[s0]
        for q in node_stops[1:]:
            s1,c1=q[name];weights.extend((c0*s1/2,c0*c1/4,c0*c1/4))
        need(len(weights)==7 and sum(weights)==1 and min(weights)>0,
             "all original innovation branches retained with exact mass")
        laws[name]=weights
    need(len(nodes)==3 and len(branches)==2 and len(leaves)==7 and
         len(payloads)==28 and counters==PER_TREE,"complete interface call and tree ledger")
    return {"schema":SCHEMA,"family":family,"root_key":root_key,"root_node":root,
            "nodes":nodes,"branches":branches,"leaves":leaves,"payloads":payloads,
            "controls":controls,"laws":laws,"counters":counters,
            "root_feedback_f32_hex":words(obs0).hex(),
            "encoder_calls_this_run":0,"optimizer_calls":0,
            "actual_quality_assessed_here":False,"actual_NDU_assessed_here":False,
            "four_vertex_control_distinctness_assessed_here":False,
            "physical_compute_allocation_claimed":False}

@torch.no_grad()
def audit_vertex_controls(model,h,observation,remaining,mask,check,counters):
    """Separate, fully charged qualification diagnostic; never a padded arm."""
    rows=[]
    for m in range(4):
        check();k=tuple(DENOMINATOR*int(j==m) for j in range(4))
        value=control(model,h,k,observation,remaining,mask,counters)
        rows.append(words(value).hex())
    return {"vertex_pre_states_f32_hex":rows,"distinct":len(set(rows))==4,
            "extra_pre_flow_calls":4,"not_in_PER_TREE":True}
