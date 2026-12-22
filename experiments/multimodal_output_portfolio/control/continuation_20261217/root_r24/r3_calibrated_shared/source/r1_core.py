"""R1 target-free seven-leaf residual restoration producer.
Independent source: does not mutate J1/J2/J3/J4 registrations or parameters.
Requires complete cached-encoder restoration inputs; no target is accepted by build_tree.
"""
import math
import struct
from fractions import Fraction as F
import torch
import neural_media_codecs as codec
import neural_media_model as original
import actual_ndu_assessment as ndu
import joint_core as joint
import j4_allocation as interface
import j4_seven_assessment as seven
import r1_native_residual as residual

SCHEMA="hepta.r1.seven-leaf-residual-tree.v1"
COMPACT_SCHEMA="hepta.r1.seven-leaf-residual-compact.v1"
FIELDS=("initial","policy","pre_flow","post_flow","head","emit","decode","feedback")
PARENT_LEAF=(None,0,1,1,0,4,4)
need,words=joint.need,original.tensor_words
pair,frac=joint.pair,joint.frac
DEPTHS,BRANCH_LEAVES,PRICE_GRID=seven.DEPTHS,seven.BRANCH_LEAVES,seven.PRICE_GRID
finite_hex,node_laws_three,seven_leaf_laws=seven.finite_hex,seven.node_laws_three,seven.seven_leaf_laws
fees=seven.fees
R1_TALLIES={"quality_attempts":0}

def expected_counters(beta,payloads):
    need(type(beta) is F and beta in residual.BETAS and len(payloads)==28,
         "one exact registered residual gate and every payload instance")
    head=sum(p["head_calls"] for p in payloads)
    emits=sum(p["primitive_emit_calls"] for p in payloads)
    decodes=sum(p["primitive_decode_calls"] for p in payloads)
    need(head==(0 if beta==0 else 18) and 0<=emits<=18 and decodes==4+emits,
         "actual head/codec workload and no fabricated reuse calls")
    return {"initial":1,"policy":3,"pre_flow":3,"post_flow":6,
            "head":head,"emit":emits,"decode":decodes,"feedback":28}

def payload_ledger(tree):
    return [{"mode":p["mode"],"bytes":len(p["raw"]),"sha256":p["sha256"],
             "head_f32_sha256":p["head_f32_sha256"],
             **{name:p[name] for name in ("source_instance","reused_input_bytes",
                 "changed_integer_coordinates","integer_delta_square_sum","primitive_emit_calls",
                 "primitive_decode_calls","head_calls","gate","unmodified_outside_known_damage_support")}}
            for p in tree["payloads"]]

def validate_ledger(tree):
    beta=joint.frac(tree["beta"])
    need(type(beta) is F and beta in residual.BETAS and len(tree["payloads"])==28,
         "whole fixed-gate output ledger")
    for index,p in enumerate(tree["payloads"]):
        mode=index%4;leaf=index//4
        need(p["mode"]==mode and type(p["raw"]) is bytes and len(p["raw"])<=codec.PAYLOAD_CAP and
             (mode==0 or len(p["raw"])>0) and p["sha256"]==codec.digest(p["raw"]) and
             p["complete"] is True and codec.output_complete(mode,p["decoded"]) and
             p["gate"]==joint.pair(beta),"complete original native payload instance")
        for name in ("changed_integer_coordinates","integer_delta_square_sum","primitive_emit_calls",
                     "primitive_decode_calls","head_calls"):
            need(type(p[name]) is int and p[name]>=0,"canonical nonnegative actual operation record")
        need(type(p["reused_input_bytes"]) is bool and p["unmodified_outside_known_damage_support"] is True,
             "explicit reuse and public support semantics")
        if leaf==0:
            need(p["source_instance"] is None and p["reused_input_bytes"] is False and
                 p["head_f32_sha256"] is None and p["head_calls"]==0 and
                 p["primitive_emit_calls"]==0 and p["primitive_decode_calls"]==1 and
                 p["changed_integer_coordinates"]==p["integer_delta_square_sum"]==0,
                 "four original root decodes, no generator")
            continue
        source=4*PARENT_LEAF[leaf]+mode;parent=tree["payloads"][source]
        need(type(p["source_instance"]) is int and p["source_instance"]==source,
             "exact current-payload parent reference")
        heads=int(mode>0 and beta>0)
        need(p["head_calls"]==heads and (p["head_f32_sha256"] is None if not heads else
             type(p["head_f32_sha256"]) is str and len(p["head_f32_sha256"])==64 and
             all(c in "0123456789abcdef" for c in p["head_f32_sha256"])),"actual head identity or bypass")
        if p["reused_input_bytes"]:
            need(p["raw"] is parent["raw"] and p["decoded"] is parent["decoded"] and
                 p["changed_integer_coordinates"]==p["integer_delta_square_sum"]==
                 p["primitive_emit_calls"]==p["primitive_decode_calls"]==0,
                 "literal input bytes/decoded object reused with zero codec calls")
        else:
            need(mode>0 and beta>0 and p["changed_integer_coordinates"]>0 and
                 p["primitive_emit_calls"]==p["primitive_decode_calls"]==1,
                 "one whole serialization/decode only for changed numeric coordinates")
        if mode==0 or beta==0:
            need(p["reused_input_bytes"],"text and zero-gate exact identity")
        elif not p["reused_input_bytes"]:
            old,new=parent["decoded"][1],p["decoded"][1]
            delta=[b-a for a,b in zip(old,new)]
            need(len(delta)==codec.LENGTHS[mode] and
                 sum(d!=0 for d in delta)==p["changed_integer_coordinates"] and
                 sum(d*d for d in delta)==p["integer_delta_square_sum"] and
                 all(d==0 or residual.damaged_coordinate(mode,i) for i,d in enumerate(delta)),
                 "all actual integer changes and support independently checked")
    need(tree["counters"]==expected_counters(beta,tree["payloads"]),"whole actual operation ledger")
    return beta


@torch.no_grad()
def build_tree(model,packet,family,beta,check,shared=None):
    """Seven physical leaves: STOP, two observed child STOPs, four terminals.
    Complete restoration inputs only. Targets and private innovation labels
    are absent from every public controller and latent transition.
    """
    joint.COUNTER_STAGE="actual"
    need(set(packet)=={"inputs","embedding","mask"} and family in interface.FAMILIES and type(beta) is F and beta in residual.BETAS,
         "target-free fixed actor packet and interface family")
    raw0=tuple(packet["inputs"]);mask=packet["mask"]
    need(len(raw0)==4 and all(type(v) is bytes for v in raw0) and
         tuple(mask.shape)==(4,) and bool(torch.all(mask==1)) and not model.static,
         "restoration-completed4 only; missing or first-generation input rejected")
    counters={key:0 for key in FIELDS}; shared={} if shared is None else shared
    check();joint.bump(counters,"initial");h0=model.initial(packet["embedding"],mask)
    root_key=(words(h0),words(mask))+raw0
    payloads=[];leaves=[];nodes=[];branches=[];controls=[];node_stops=[]
    def receive(mode,raw):
        check();joint.bump(counters,"decode")
        decoded=codec.decode(mode,raw)
        residual.validate_anchor(mode,raw,decoded,residual.TASK_KIND)
        need(codec.output_complete(mode,decoded),"structurally complete actual bytes")
        index=len(payloads)
        payloads.append({"mode":mode,"raw":raw,"decoded":decoded,"complete":True,
                         "sha256":codec.digest(raw),"head_f32_sha256":None,
                         "source_instance":None,"reused_input_bytes":False,
                         "changed_integer_coordinates":0,"integer_delta_square_sum":0,
                         "primitive_emit_calls":0,"primitive_decode_calls":1,
                         "head_calls":0,"gate":joint.pair(beta),
                         "unmodified_outside_known_damage_support":True})
        return index
    def observe(ids):
        return h0.new_tensor(joint.feedback([payloads[i]["decoded"] for i in ids],counters))
    def actor(h,remaining,key):
        check()
        node=joint.policy(model,h,remaining,mask,key,shared,counters)
        k=interface.choose(node,family)
        nodes.append(node);node_stops.append(interface.stop_laws(node))
        return node,k
    def pre(h,k,obs,remaining):
        check()
        value=interface.control(model,h,k,obs,remaining,mask,counters)
        controls.append({"remaining":remaining,"allocation_counts":list(k),
                         "input_state_f32_hex":words(h).hex(),
                         "feedback_f32_hex":words(obs).hex(),
                         "pre_state_f32_hex":words(value).hex()})
        return value
    def emit_four(value,sigma,parent_ids):
        need(len(parent_ids)==4 and all(payloads[j]["mode"]==m for m,j in enumerate(parent_ids)),
             "complete previously observed input payloads")
        ids=[]
        for mode,source in enumerate(parent_ids):
            check()
            parent=payloads[source]
            if mode==0:
                item=residual.copy_text(parent["raw"],parent["decoded"])
            else:
                head_words=None
                if beta:
                    joint.bump(counters,"head")
                    head=model.head(value,mode,sigma)
                    need(tuple(head.shape)==(codec.LENGTHS[mode],) and bool(torch.isfinite(head).all()),
                         "complete actual numeric residual head")
                    head_words=words(head)
                def event(name):
                    need(name in ("emit","decode"),"only actual primitive codec operations")
                    check();joint.bump(counters,name)
                item=residual.residual_update(mode,parent["raw"],parent["decoded"],
                                              head_words,beta,check,call_event=event)
            index=len(payloads)
            payloads.append({"mode":mode,"raw":item["raw"],"decoded":item["decoded"],"complete":True,
                             "sha256":codec.digest(item["raw"]),
                             "head_f32_sha256":item["head_word_sha256"],
                             "source_instance":source,"reused_input_bytes":item["reused_input_bytes"],
                             "changed_integer_coordinates":item["changed_integer_coordinates"],
                             "integer_delta_square_sum":item.get("integer_delta_square_sum",0),
                             "primitive_emit_calls":item["primitive_emit_calls"],
                             "primitive_decode_calls":item["primitive_decode_calls"],
                             "head_calls":int(mode>0 and beta>0),"gate":joint.pair(beta),
                             "unmodified_outside_known_damage_support":
                                 item.get("unmodified_outside_known_damage_support",mode==0)})
            need(payloads[index]["decoded"] is parent["decoded"] if item["reused_input_bytes"] else True,
                 "reused bytes retain their actual decoded object")
            ids.append(index)
        return ids
    initial=[receive(m,raw0[m]) for m in range(4)];obs0=observe(initial)
    root,k0=actor(h0,2,root_key)
    leaves.append({"payload_ids":initial,"depth":0,"path":["STOP"],
                   "terminal_state_f32_hex":words(h0).hex(),"structural_complete":True})
    first=pre(h0,k0,obs0,2)
    for sigma in (-1,1):
        current=emit_four(first,sigma,initial);obs1=observe(current)
        h1=interface.control(model,first,k0,obs1,2,mask,counters,post=True)
        key=interface.public_key(root_key,k0,[payloads[i]["raw"] for i in current])
        child,k1=actor(h1,1,key);start=len(leaves)
        leaves.append({"payload_ids":current,"depth":1,"path":[list(k0),sigma,"STOP"],
                       "terminal_state_f32_hex":words(h1).hex(),"structural_complete":True})
        second=pre(h1,k1,obs1,1)
        for tau in (-1,1):
            final=emit_four(second,tau,current);obs2=observe(final)
            h2=interface.control(model,second,k1,obs2,1,mask,counters,post=True)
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
         len(payloads)==28 and counters==expected_counters(beta,payloads),"complete interface call and tree ledger")
    return {"schema":SCHEMA,"family":family,"beta":joint.pair(beta),"root_key":root_key,"root_node":root,
            "nodes":nodes,"branches":branches,"leaves":leaves,"payloads":payloads,
            "controls":controls,"laws":laws,"counters":counters,
            "root_feedback_f32_hex":words(obs0).hex(),
            "encoder_calls_this_run":0,"optimizer_calls":0,
            "actual_quality_assessed_here":False,"actual_NDU_assessed_here":False,
            "four_vertex_control_distinctness_assessed_here":False,
            "physical_compute_allocation_claimed":False,
            "task_kind":residual.TASK_KIND,"numeric_zero_gate_has_no_head_gradient":beta==0}


def validate_tree(tree, family, check):
    need(family in interface.FAMILIES and tree["family"] == family and
         tree["schema"] == SCHEMA and tree["task_kind"] == residual.TASK_KIND, "fixed seven-leaf source family")
    need(len(tree["nodes"]) == 3 and len(tree["branches"]) == 2 and
         len(tree["leaves"]) == 7 and len(tree["payloads"]) == 28 and
         len(tree["controls"]) == 3 and tree["counters"] == expected_counters(joint.frac(tree["beta"]),tree["payloads"]),
         "complete production dimensions and actual calls")
    validate_ledger(tree)
    counters = {}
    rows, audit = node_laws_three(tree["nodes"], check, counters)
    laws = seven_leaf_laws(rows)
    need(tree["laws"] == laws, "independent represented-word physical law")
    need(tree["root_node"] == tree["nodes"][0] and
         len(tree["root_key"]) == 6 and all(type(v) is bytes for v in tree["root_key"]),
         "whole original root and actor")
    need(len(tree["root_key"][0]) == 64 and len(tree["root_key"][1]) == 16,
         "complete initial latent and mask words")
    need(tree["root_key"][0].hex() == tree["nodes"][0]["state_f32_hex"] and
         struct.unpack("<4f", tree["root_key"][1]) == (1.0, 1.0, 1.0, 1.0),
         "same completed-four initial public state")
    need(tuple(p["raw"] for p in tree["payloads"][:4]) == tree["root_key"][2:],
         "original root literal payloads")
    need(ndu.public_digest(tree["root_key"]) == tree["nodes"][0]["public_history_sha256"],
         "full original root public digest")
    for index, payload in enumerate(tree["payloads"]):
        check()
        need(payload["mode"] == index % 4 and type(payload["raw"]) is bytes and
             len(payload["raw"]) <= codec.PAYLOAD_CAP and
             payload["sha256"] == codec.digest(payload["raw"]) and payload["complete"] is True and
             codec.output_complete(payload["mode"], payload["decoded"]),
             "actual structurally complete payload instance")
    allocations = [interface.choose(node, family) for node in tree["nodes"]]
    for n, (node, control) in enumerate(zip(tree["nodes"], tree["controls"])):
        remaining = 2 if n == 0 else 1
        need(node["remaining_refines"] == remaining and node["completed_modalities"] == [True] * 4 and
             control["remaining"] == remaining and control["input_state_f32_hex"] == node["state_f32_hex"] and
             tuple(control["allocation_counts"]) == allocations[n], "public state and deterministic allocation")
        finite_hex(node["state_f32_hex"], 16, True)
        finite_hex(control["feedback_f32_hex"], 16, True)
        finite_hex(control["pre_state_f32_hex"], 16, True)
    need(tree["root_feedback_f32_hex"] == tree["controls"][0]["feedback_f32_hex"],
         "original root feedback")
    for j, leaf in enumerate(tree["leaves"]):
        need(leaf["depth"] == DEPTHS[j] and leaf["payload_ids"] == list(range(4*j, 4*j+4)) and
             leaf["structural_complete"] is True, "unique full seven-leaf topology")
        finite_hex(leaf["terminal_state_f32_hex"], 16, True)
    need(tree["leaves"][0]["path"] == ["STOP"] and
         tree["leaves"][0]["terminal_state_f32_hex"] == tree["nodes"][0]["state_f32_hex"],
         "root STOP retains the initial state")
    for n, sigma in enumerate((-1, 1)):
        branch = tree["branches"][n]
        ids = tree["leaves"][1+3*n]["payload_ids"]
        key = interface.public_key(tree["root_key"], allocations[0],
                                   [tree["payloads"][i]["raw"] for i in ids])
        need(branch["key"] == key and branch["node"] == tree["nodes"][n+1] and
             tuple(branch["leaves"]) == BRANCH_LEAVES[n] and
             branch["first_feedback_f32_hex"] == tree["controls"][n+1]["feedback_f32_hex"] and
             ndu.public_digest(key) == tree["nodes"][n+1]["public_history_sha256"],
             "complete actual child history excludes the private innovation")
        stop = tree["leaves"][1+3*n]
        need(stop["path"] == [list(allocations[0]), sigma, "STOP"] and
             stop["terminal_state_f32_hex"] == tree["nodes"][n+1]["state_f32_hex"],
             "actual child STOP")
        for second, tau in enumerate((-1, 1)):
            need(tree["leaves"][2+3*n+second]["path"] ==
                 [list(allocations[0]), sigma, list(allocations[n+1]), tau],
                 "all physical second innovations retained")
    if tree["branches"][0]["key"] == tree["branches"][1]["key"]:
        need(tree["nodes"][1] == tree["nodes"][2] and allocations[1] == allocations[2],
             "one actor and allocation per tied public history")
        for j in range(3):
            left, right = tree["leaves"][1+j], tree["leaves"][4+j]
            need(left["terminal_state_f32_hex"] == right["terminal_state_f32_hex"] and
                 [tree["payloads"][i]["raw"] for i in left["payload_ids"]] ==
                 [tree["payloads"][i]["raw"] for i in right["payload_ids"]],
                 "deterministic continuation under equal actual public history")
    return rows, laws, audit, counters



def score_tree_residual(tree, targets, video_id, scale, check):
    """Targets only appear after the target-free full inference tree exists."""
    need(video_id in joint.TRAIN_IDS and len(targets) == 4, "fixed TRAIN scorer")
    rows, laws, audit, law_counters = validate_tree(tree, tree["family"], check)
    qualities = []
    for payload in tree["payloads"]:
        check()
        R1_TALLIES["quality_attempts"] += 1
        value = codec.quality(payload["mode"], payload["decoded"], targets[payload["mode"]])
        need(type(value) is F and 0 <= value <= 1, "exact actual codec quality")
        qualities.append(value)
    charge = fees(scale)
    leaves, bad = [], []
    for j, leaf in enumerate(tree["leaves"]):
        q = [qualities[i] for i in leaf["payload_ids"]]
        reward = codec.joint_quality(q) - charge[DEPTHS[j]]
        phi = F(codec.q32(reward), 1 << 32)
        count = laws["legacy_hamilton16"][j] * 1024
        if not (0 <= reward <= 1 and 0 <= phi <= 1):
            bad.append({"leaf": j, "reward": pair(reward), "phi": pair(phi), "depth": DEPTHS[j]})
        leaf.update(modal_quality=q, quality=codec.joint_quality(q), fee=charge[DEPTHS[j]],
                    reward=reward, phi=phi, count=int(count))
        leaves.append({"phi": phi, "reward": reward, "quality": q, "count": int(count),
                       "complete": True, "depth": DEPTHS[j]})
    for payload, value in zip(tree["payloads"], qualities):
        payload["quality"] = value
    return {"video_id": video_id, "family": tree["family"], "beta": tree["beta"], "root_key": tree["root_key"],
            "root_node": tree["nodes"][0], "leaves": leaves, "laws": laws,
            "branches": [{"key": b["key"], "node": b["node"], "leaves": BRANCH_LEAVES[n]}
                         for n, b in enumerate(tree["branches"])],
            "node_law_audit": audit, "domain_failures": bad, "incomplete_paths": [],
            "actual_quality_calls": 28, "law_reconstruction": law_counters}



def assessment_residual(cohort,control_ok,beta,scale,check):
    need(type(beta) is F and beta in residual.BETAS and
         all(t["beta"]==pair(beta) for t in cohort),"same fixed residual gate throughout the cohort")
    result=seven.assessment_seven(cohort,control_ok,scale,check)
    result["schema"]="hepta.r1.seven-leaf-residual-assessment.v1"
    result["beta"]=pair(beta)
    result["restoration_only"]=True
    result["numeric_zero_gate_has_no_head_gradient"]=beta==0
    return result



def compact_tree_residual(tree, scored, root_class, child_classes, vertex_report):
    return {"schema": COMPACT_SCHEMA, "family": tree["family"], "beta": tree["beta"], "video_id": scored["video_id"],
            "root_class": root_class, "child_classes": list(child_classes), "nodes": tree["nodes"],
            "root_feedback_f32_hex": tree["root_feedback_f32_hex"],
            "child_feedback_f32_hex": [b["first_feedback_f32_hex"] for b in tree["branches"]],
            "allocations": [list(interface.choose(node, tree["family"])) for node in tree["nodes"]],
            "controls": tree["controls"], "vertex_controls": vertex_report["records"],
            "diagnostic_counters": vertex_report["counters"],
            "leaf_quality": [[pair(v) for v in row["quality"]] for row in scored["leaves"]],
            "controls_distinct": vertex_report["all_distinct"], "actual_counters": tree["counters"],
            "payload_manifest_sha256": codec.digest(joint.canonical(joint.payload_manifest(tree))),
            "payload_count": 28, "residual_ledger": payload_ledger(tree), "payload_bytes": sum(len(p["raw"]) for p in tree["payloads"])}



def validate_compact_ledger(item):
    beta=joint.frac(item["beta"])
    need(beta in residual.BETAS and item["beta"]==joint.pair(beta) and
         len(item["residual_ledger"])==28,"one exact gate and complete instance ledger")
    ledger=item["residual_ledger"]
    for index,p in enumerate(ledger):
        mode=index%4;leaf=index//4
        need(type(p["mode"]) is int and p["mode"]==mode and type(p["bytes"]) is int and
             0<p["bytes"]<=codec.PAYLOAD_CAP and (mode!=0 or p["bytes"]<=63) and
             type(p["sha256"]) is str and len(p["sha256"])==64 and
             all(c in "0123456789abcdef" for c in p["sha256"]) and p["gate"]==item["beta"],
             "complete-candidate byte count and original payload identity")
        if mode==2:
            need(p["bytes"]==32044,"complete signed PCM WAV framing")
        if mode==3:
            need(p["bytes"]==12616,"complete AVI framing")
        for name in ("changed_integer_coordinates","integer_delta_square_sum","primitive_emit_calls",
                     "primitive_decode_calls","head_calls"):
            need(type(p[name]) is int and p[name]>=0,"canonical actual ledger integer")
        need(type(p["reused_input_bytes"]) is bool and p["unmodified_outside_known_damage_support"] is True,
             "explicit known-support reuse")
        if leaf==0:
            need(p["source_instance"] is None and p["reused_input_bytes"] is False and
                 p["head_f32_sha256"] is None and p["head_calls"]==0 and
                 p["primitive_emit_calls"]==0 and p["primitive_decode_calls"]==1 and
                 p["changed_integer_coordinates"]==p["integer_delta_square_sum"]==0,
                 "exact original root instance")
            continue
        source=4*PARENT_LEAF[leaf]+mode;parent=ledger[source]
        need(type(p["source_instance"]) is int and p["source_instance"]==source,
             "same-mode prior leaf is the exact source")
        heads=int(mode>0 and beta>0)
        need(p["head_calls"]==heads and (p["head_f32_sha256"] is None if not heads else
             type(p["head_f32_sha256"]) is str and len(p["head_f32_sha256"])==64 and
             all(c in "0123456789abcdef" for c in p["head_f32_sha256"])),"complete head source or bypass")
        if p["reused_input_bytes"]:
            need(p["sha256"]==parent["sha256"] and p["bytes"]==parent["bytes"] and
                 p["changed_integer_coordinates"]==p["integer_delta_square_sum"]==
                 p["primitive_emit_calls"]==p["primitive_decode_calls"]==0,"all reuse identities and zero codec calls")
        else:
            span=65535 if mode==2 else 255
            need(heads==1 and 0<p["changed_integer_coordinates"]<=codec.LENGTHS[mode] and
                 0<p["integer_delta_square_sum"]<=codec.LENGTHS[mode]*span*span and
                 p["primitive_emit_calls"]==p["primitive_decode_calls"]==1,"bounded actual changed numeric serialization")
        if not heads:
            need(p["reused_input_bytes"],"text and beta0 exact byte reuse")
    need(item["actual_counters"]==expected_counters(beta,ledger) and
         item["payload_bytes"]==sum(p["bytes"] for p in ledger) and
         item["payload_manifest_sha256"]==codec.digest(joint.canonical(
             [{k:p[k] for k in ("mode","bytes","sha256","head_f32_sha256")} for p in ledger])),
         "whole actual counts and exact standard payload-manifest identity")
    return beta


def restore_compact_residual(items, family, beta, scale, check):
    need(family in interface.FAMILIES and len(items) == 8 and
         tuple(x["video_id"] for x in items) == joint.TRAIN_IDS, "fixed complete family cohort")
    cohort, counters, roots, children, child_nodes, class_contexts = [], {}, {}, {}, {}, {}
    for c, item in enumerate(items):
        check()
        need(item["schema"] == COMPACT_SCHEMA and item["family"] == family and item["beta"] == pair(beta) and item["root_class"] == c and
             len(item["nodes"]) == 3 and len(item["leaf_quality"]) == 7 and
             len(item["child_classes"]) == len(item["child_feedback_f32_hex"]) == 2 and
             len(item["allocations"]) == 3 and item["payload_count"] == 28 and
             validate_compact_ledger(item) == beta, "complete compact dimensions")
        seven.validate_compact_controls(item)
        rows, audit = node_laws_three(item["nodes"], check, counters)
        laws = seven_leaf_laws(rows)
        need(item["allocations"] == [list(interface.choose(node, family)) for node in item["nodes"]],
             "allocations independently derived from actual F32 probabilities")
        for node in item["nodes"]:
            digest = node["public_history_sha256"]
            need(type(digest) is str and len(digest) == 64 and
                 all(ch in "0123456789abcdef" for ch in digest), "complete canonical public digest")
            need(all(type(v) is int for v in node["integer_counts"]), "canonical actual integer counts")
        root = item["nodes"][0]["public_history_sha256"]
        need(type(item["root_class"]) is int and root not in roots, "eight distinct original root public digests")
        roots[root] = c
        classes = []
        for n in range(2):
            node = item["nodes"][n+1]
            key = node["public_history_sha256"]
            index = children.setdefault(key, len(children))
            need(type(item["child_classes"][n]) is int and item["child_classes"][n] == index and
                 class_contexts.setdefault(index, c) == c and
                 child_nodes.setdefault(index, node) == node,
                 "canonical classes and one actor at each tied full public history")
            classes.append(index)
        if classes[0] == classes[1]:
            need(item["leaf_quality"][1:4] == item["leaf_quality"][4:7] and
                 item["child_feedback_f32_hex"][0] == item["child_feedback_f32_hex"][1] and
                 item["allocations"][1] == item["allocations"][2],
                 "deterministic aliased continuation, with both masses preserved")
        leaves, bad = [], []
        price = fees(scale)
        for j, values in enumerate(item["leaf_quality"]):
            q = [frac(v) for v in values]
            need(len(q) == 4 and all(0 <= v <= 1 for v in q), "four exact quality values")
            reward = codec.joint_quality(q) - price[DEPTHS[j]]
            phi = F(codec.q32(reward), 1 << 32)
            if not (0 <= reward <= 1 and 0 <= phi <= 1):
                bad.append({"leaf": j, "reward": pair(reward), "phi": pair(phi), "depth": DEPTHS[j]})
            count = laws["legacy_hamilton16"][j] * 1024
            leaves.append({"phi": phi, "reward": reward, "quality": q, "count": int(count),
                           "complete": True, "depth": DEPTHS[j]})
        def key(kind, index):
            need(type(index) is int and 0 <= index < 16, "finite seven-tree public class")
            return (kind, index.to_bytes(2, "big"))
        cohort.append({"video_id": item["video_id"], "family": family, "beta": pair(beta),
            "root_key": key(b"root", c), "root_node": item["nodes"][0],
            "branches": [{"key": key(b"child", classes[n]), "node": item["nodes"][n+1],
                          "leaves": BRANCH_LEAVES[n]} for n in range(2)],
            "leaves": leaves, "laws": laws, "node_law_audit": audit,
            "domain_failures": bad, "incomplete_paths": []})
    need(len(roots) == 8 and 8 <= len(children) <= 16, "all original physical roots and child aliases")
    return cohort, counters



def audit_tree_residual(tree, scored, item):
    return {"schema": "hepta.r1.seven-leaf-residual-native-audit.v1", "family": tree["family"], "beta": tree["beta"],
            "video_id": scored["video_id"], "nodes": tree["nodes"],
            "root_public_sha256": ndu.public_digest(tree["root_key"]),
            "child_public_sha256": [ndu.public_digest(b["key"]) for b in tree["branches"]],
            "payloads": joint.payload_manifest(tree), "residual_ledger": item["residual_ledger"], "controls": tree["controls"],
            "vertex_controls": item["vertex_controls"],
            "leaves": [{"path": row["path"], "payload_ids": row["payload_ids"], "depth": row["depth"],
                        "terminal_state_f32_hex": row["terminal_state_f32_hex"], "count": row["count"],
                        "quality": [pair(v) for v in row["modal_quality"]], "fee": pair(row["fee"]),
                        "reward": pair(row["reward"]), "phi": pair(row["phi"])}
                       for row in tree["leaves"]],
            "actual_counters": tree["counters"], "diagnostic_counters": item["diagnostic_counters"],
            "new_encoder_calls": 0, "full_media_in_this_audit": False,
            "independent_media_and_cold_still_required": True}



def evaluate_family_train8(model, packets, family, beta, check, media_sink=None):
    need(family in interface.FAMILIES and len(packets) == 8 and type(beta) is F and beta in residual.BETAS and not model.static,
         "one complete fixed shared-model family")
    before = {name: dict(values) for name, values in joint.RUN_TALLIES.items()}
    items, direct_cohort, roots, children, shared = [], [], {}, {}, {}
    quality_before = R1_TALLIES["quality_attempts"]
    quality_calls = 0
    reconstructed = 0
    for packet, video_id in zip(packets, joint.TRAIN_IDS):
        check()
        need(set(packet["actor"]) == {"inputs", "embedding", "mask"}, "strict target-free actor packet")
        tree = build_tree(model, packet["actor"], family, beta, check, shared)
        vertices = seven.qualify_vertices(model, tree, packet["actor"]["mask"], check)
        scored = score_tree_residual(tree, packet["targets"], video_id, F(1), check)
        quality_calls += scored["actual_quality_calls"]
        reconstructed += scored["law_reconstruction"]["reconstructed_node_laws"]
        root = roots.setdefault(tree["root_key"], len(roots))
        classes = [children.setdefault(b["key"], len(children)) for b in tree["branches"]]
        item = compact_tree_residual(tree, scored, root, classes, vertices)
        direct_cohort.append(scored)
        items.append(item)
        if media_sink is not None:
            media_sink(video_id, tree, scored, audit_tree_residual(tree, scored, item))
    control_ok = all(item["controls_distinct"] for item in items)
    direct = assessment_residual(direct_cohort, control_ok, beta, F(1), check)
    prices = []
    total_math = dict(direct["exact_work"])
    for scale in PRICE_GRID:
        restored, counts = restore_compact_residual(items, family, beta, scale, check)
        reconstructed += counts["reconstructed_node_laws"]
        result = assessment_residual(restored, control_ok, beta, scale, check)
        for key, value in result["exact_work"].items():
            total_math[key] += value
        prices.append({"scale": pair(scale), "assessment": result})
    need(joint.strip_public_labels(direct) == joint.strip_public_labels(prices[0]["assessment"]),
         "whole direct/compact first-price scientific equality, including exact work")
    for name in ndu.LAW_NAMES:
        need(all(row["assessment"]["laws"][name]["quality"] ==
                 prices[0]["assessment"]["laws"][name]["quality"] for row in prices),
             "all prices preserve the identical original quality inequalities")
    expected = {name: sum(item["actual_counters"][name] for item in items) for name in FIELDS}
    expected["pre_flow"] += 96
    actual = {key: joint.RUN_TALLIES["actual"].get(key, 0) - before["actual"].get(key, 0) for key in FIELDS}
    need(actual == expected and joint.RUN_TALLIES["proxy"] == before["proxy"] and quality_calls == 224 and
         reconstructed == 96 and R1_TALLIES["quality_attempts"]-quality_before == 224, "all production, qualification and evaluator calls explicitly charged")
    need(total_math["inverse_calls"] <= 384 and total_math["inverse_comparisons"] <= 30720 and
         total_math["local_evaluations"] <= 672, "four complete bounded assessments")
    grouping = {"root_classes": len(roots), "child_classes": len(children),
                "physical_child_branches": 16, "physical_leaves": 56,
                "alias_branches_retained": 16-len(children),
                "class_sizes": [sum(item["child_classes"].count(i) for item in items)
                                for i in range(len(children))]}
    need(len(roots) == 8 and 8 <= len(children) <= 16 and sum(grouping["class_sizes"]) == 16,
         "whole physical cohort retained")
    return {"schema": "hepta.r1.seven-leaf-residual-evaluator-output.v1", "family": family, "beta":pair(beta),
            "items": items, "price_family": prices, "public_grouping": grouping,
            "actual_counts": actual, "production_model_methods": 8*(13+18*int(beta>0)),
            "extra_vertex_model_methods": 96, "completed_model_methods": 8*(13+18*int(beta>0))+96,
            "actual_quality_calls": quality_calls, "reconstructed_actual_actor_records": reconstructed,
            "all_exact_math_calls": total_math, "new_encoder_calls": 0, "optimizer_calls": 0,
            "checkpoint_backend_limits_and_cold_verified_here": False,
            "all_original_J1_J2_J3_J4_sources_unchanged": True,
            "output_instance_source_references_complete": True,
            "numeric_zero_gate_has_no_head_gradient": beta==0}



def proxy_context(model,packet,item,family,beta,scale,arm,check,counters):
    """Proposal only: continuous residuals; incumbent allocation/history/feedback frozen."""
    actor=packet["actor"];mask=actor["mask"]
    need(item["family"]==family and beta in residual.BETAS and beta>0,"same family and positive proposal gate")
    roots={};targets={};support={}
    for mode in (1,2,3):
        check();joint.bump(counters,"decode")
        decoded=codec.decode(mode,actor["inputs"][mode])
        residual.validate_anchor(mode,actor["inputs"][mode],decoded,residual.TASK_KIND)
        roots[mode]=torch.tensor(decoded[1],dtype=torch.float64)
        targets[mode]=torch.tensor(packet["targets"][mode][1],dtype=torch.float64)
        support[mode]=torch.tensor([residual.damaged_coordinate(mode,j) for j in range(codec.LENGTHS[mode])],
                                   dtype=torch.float64)
    joint.bump(counters,"initial");h0=model.initial(actor["embedding"],mask)
    need(words(h0).hex()==item["nodes"][0]["state_f32_hex"],"incumbent initial state replay")
    obs0=joint.tensor_from_hex(item["root_feedback_f32_hex"],16)
    def q_policy(h,remaining,node):
        joint.bump(counters,"policy");p=model.policy(h,remaining,mask)
        need(words(p).hex()==node["policy_f32_hex"],"incumbent actor replay")
        p=p.to(torch.float64);p=p/p.sum()
        return (1+11*p)/16
    text_quality=float(frac(item["leaf_quality"][0][0]))

    def emit_proxy(pre,sigma,anchor,depth):
        outputs={};qualities=[torch.tensor(text_quality,dtype=torch.float64)]
        for mode in (1,2,3):
            check();joint.bump(counters,"head");head=model.head(pre,mode,sigma)
            need(tuple(head.shape)==(codec.LENGTHS[mode],) and bool(torch.isfinite(head).all()) and
                 float(head.detach().abs().max())<=1,"bounded numeric proposal head")
            low,high=(-32768,32767) if mode==2 else (0,255)
            gain=32768 if mode==2 else 127.5
            value=torch.clamp(anchor[mode]+float(beta)*gain*support[mode]*head.to(torch.float64),low,high)
            outputs[mode]=value;span=65535 if mode==2 else 255
            qualities.append(1-(((value-targets[mode])/span)**2).mean())
        q=torch.stack(qualities)
        return outputs,q.sum()/8+q.min()/2-float(fees(scale)[depth])
    root_q=q_policy(h0,2,item["nodes"][0]);k0=tuple(item["allocations"][0])
    pre=interface.control(model,h0,k0,obs0,2,mask,counters)
    need(words(pre).hex()==item["controls"][0]["pre_state_f32_hex"],"incumbent pre-control replay")
    groups={}
    for n,sigma in enumerate((-1,1)):
        first,value1=emit_proxy(pre,sigma,roots,1)
        obs1=joint.tensor_from_hex(item["child_feedback_f32_hex"][n],16)
        h1=interface.control(model,pre,k0,obs1,2,mask,counters,post=True)
        need(words(h1).hex()==item["nodes"][n+1]["state_f32_hex"],"incumbent public state replay")
        child=q_policy(h1,1,item["nodes"][n+1]);k1=tuple(item["allocations"][n+1])
        second=interface.control(model,h1,k1,obs1,1,mask,counters)
        need(words(second).hex()==item["controls"][n+1]["pre_state_f32_hex"],"incumbent child pre-control")
        reach=(1-root_q[4])/2
        values=[value1];weights=[reach*child[4]]
        for tau in (-1,1):
            _,value2=emit_proxy(second,tau,first,2)
            values.append(value2);weights.append(reach*(1-child[4])/2)
        group=groups.setdefault(item["child_classes"][n],([],[]))
        group[0].extend(values);group[1].extend(weights)
    root_quality=[frac(v) for v in item["leaf_quality"][0]]
    root_phi=F(codec.q32(codec.joint_quality(root_quality)-fees(scale)[0]),1<<32)
    values=[torch.tensor(float(root_phi),dtype=torch.float64)];weights=[root_q[4]]
    for values1,weights1 in groups.values():
        values.append(joint.proxy_ce(values1,weights1,arm));weights.append(torch.stack(weights1).sum())
    return joint.proxy_ce(values,weights,arm)


def gradient(model,packets,items,family,beta,scale,arm,check):
    joint.COUNTER_STAGE="proxy"
    need(arm in joint.ARMS and family in interface.FAMILIES and len(packets)==len(items)==8 and
         tuple(x["video_id"] for x in items)==joint.TRAIN_IDS and beta in residual.BETAS and beta>0,
         "fixed TRAIN8 positive-gate proposal only")
    for parameter in model.parameters():
        parameter.requires_grad_(True);parameter.grad=None
    counters={};values=[]
    for packet,item in zip(packets,items):
        check();value=proxy_context(model,packet,item,family,beta,scale,arm,check,counters)
        need(bool(torch.isfinite(value)),"finite proxy objective")
        joint.bump(counters,"backward");(value/8).backward();values.append(float(value.detach()))
        check()
    expected={"initial":8,"policy":24,"pre_flow":24,"post_flow":16,"head":144,"decode":24,"backward":8}
    need(counters==expected,"complete symmetric proxy/backward budget")
    squared=0.0;blocks=[];nonzero=0
    for name,_ in original.SHAPES:
        parameter=model.weights[name];g=parameter.grad;unused=g is None
        if unused:
            parameter.grad=torch.zeros_like(parameter);g=parameter.grad
        need(bool(torch.isfinite(g).all()),"finite shared gradient block")
        norm2=float((g.detach().to(torch.float64)**2).sum());n=int(torch.count_nonzero(g))
        squared+=norm2;nonzero+=n
        blocks.append({"name":name,"unused_in_graph_zero_filled":unused,"nonzero_words":n,"norm_square":norm2})
    need(math.isfinite(squared) and squared>=0,"finite whole gradient norm")
    return {"profile":arm,"family":family,"candidate_beta":pair(beta),"scale":pair(scale),
            "proxy_value":sum(values)/8,"per_context":values,"gradient_norm":math.sqrt(squared),
            "nonzero_gradient_words":nonzero,"parameter_blocks":blocks,"calls":counters,
            "proxy_only":True,"proxy_real_extension_domain":["-1","1"],
            "actual_codec_NDU_domain_unchanged":[0,1],"new_encoder_calls":0,"encoder_VJP_calls":0,
            "fusion_adapter_backward_contexts":8,"text_head_gradient_claimed":False,
            "unbiased_actual_objective_gradient_claimed":False,
            "approximation":"Unrounded native-coordinate residuals with saturation, continuous three-law-floor proxy, incumbent public allocation/history/feedback fixed symmetrically. Actual codec, Hamilton, aliases and gates are recomputed for the full candidate."}


def cohort_bundle(checkpoint,evaluation):
    return {"schema":"hepta.r1.seven-leaf-baseline.v1","family":evaluation["family"],
            "beta":evaluation["beta"],"checkpoint_sha256":codec.digest(checkpoint),
            "context_ids":list(joint.TRAIN_IDS),"price_grid":[pair(v) for v in PRICE_GRID],
            "items":evaluation["items"],
            "assessment_hashes":[codec.digest(joint.canonical(row["assessment"]))
                                 for row in evaluation["price_family"]],
            "new_encoder_calls":0,"full_media_cold_pending":True}

def read_baseline(baseline,current,family,scale,check):
    need(baseline["schema"]=="hepta.r1.seven-leaf-baseline.v1" and baseline["family"]==family and
         baseline["checkpoint_sha256"]==codec.digest(current) and
         baseline["context_ids"]==list(joint.TRAIN_IDS) and
         baseline["price_grid"]==[pair(v) for v in PRICE_GRID] and len(baseline["assessment_hashes"])==3,
         "whole actual accepted residual baseline at the same shared point")
    beta=frac(baseline["beta"])
    cohort,counts=restore_compact_residual(baseline["items"],family,beta,scale,check)
    old=assessment_residual(cohort,all(x["controls_distinct"] for x in baseline["items"]),beta,scale,check)
    need(codec.digest(joint.canonical(old))==baseline["assessment_hashes"][PRICE_GRID.index(scale)],
         "selected-price baseline exact whole reconstruction")
    need(old["eligible"] is True,"this new constrained study starts from an actually eligible accepted anchor")
    return beta,old,counts

def train_step(current,origin,packets,baseline,family,arm,step,scale,check,audit_sink=None,proposal_sink=None):
    need(family in interface.FAMILIES and arm in joint.ARMS and type(step) is int and 0<=step<4 and
         scale in PRICE_GRID,"one of four fixed same-budget slots")
    before_beta,before,baseline_counts=read_baseline(baseline,current,family,scale,check)
    ball=joint.exact_ball(current,origin,check);need(ball["inside"],"unchanged original shared global sphere")
    beta=residual.BETAS[step+1]
    need(joint.STEP_SIZES==(F(1,256),F(1,512),F(1,1024),F(1,2048)),"original fixed proposal step sizes")
    model=original.from_checkpoint(current,joint.layout_for(current))
    grad=gradient(model,packets,baseline["items"],family,beta,scale,arm,check)
    candidate,proposal=joint.propose(model,origin,step,grad,check)
    if proposal_sink is not None:
        proposal_sink(candidate,proposal)
    if not proposal["ball"]["inside"]:
        return candidate,None,{"schema":"hepta.r1.training-step.v1","status":"PROJECTED_F32_BALL_REJECT",
            "accepted":False,"family":family,"arm":arm,"step":step,"scale":pair(scale),
            "input_beta":pair(before_beta),"candidate_beta":pair(beta),"next_beta":pair(before_beta),
            "gradient":grad,"proposal":proposal,"candidate_checkpoint_sha256":codec.digest(candidate),
            "next_checkpoint_sha256":codec.digest(current),"baseline_restored_exact_work":before["exact_work"],
            "baseline_restored_actor_records":baseline_counts,"actual_candidate_evaluation_completed":False}

    evaluation=evaluate_family_train8(model,packets,family,beta,check,audit_sink)
    after=evaluation["price_family"][PRICE_GRID.index(scale)]["assessment"]
    lo0,hi0=joint.objective_interval(before,arm)
    if after["domain_failures"]:
        improvement=None;strict=False
    else:
        lo1,hi1=joint.objective_interval(after,arm);improvement=lo1-hi0
        strict=improvement>F(1,1<<32)
    point_changed=candidate!=current or beta!=before_beta
    accepted=after["eligible"] and strict and point_changed
    unchanged,_=model.checkpoint()
    need(unchanged==candidate,"actual evaluation left all shared parameter bytes unchanged")
    bundle=cohort_bundle(candidate,evaluation)
    report={"schema":"hepta.r1.training-step.v1","status":"ACCEPT" if accepted else "HOLD",
            "accepted":accepted,"family":family,"arm":arm,"step":step,"scale":pair(scale),
            "input_beta":pair(before_beta),"candidate_beta":pair(beta),
            "next_beta":pair(beta if accepted else before_beta),"gradient":grad,"proposal":proposal,
            "objective_improvement_lower":None if improvement is None else pair(improvement),
            "strict_margin":pair(F(1,1<<32)),"candidate_eligible":after["eligible"],"baseline_was_eligible":True,
            "baseline_objectives":{a:before["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
            "candidate_objectives":{a:after["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
            "candidate_checkpoint_sha256":codec.digest(candidate),
            "next_checkpoint_sha256":codec.digest(candidate if accepted else current),
            "candidate_evaluation":evaluation,"baseline_restored_exact_work":before["exact_work"],
            "baseline_restored_actor_records":baseline_counts,
            "actual_candidate_evaluation_completed":True,"actual_proxy_model_methods":216,
            "actual_proxy_codec_decodes":24,"actual_backward_calls":8,"new_encoder_calls":0,"new_encoder_VJP_calls":0,
            "all_fully_returned_proposals_offered_to_sink":True,"unknown_slots_not_closed_here":True,
            "nonzero_integer_changes_by_context":[sum(p["changed_integer_coordinates"] for p in x["residual_ledger"])
                                                  for x in evaluation["items"]],
            "inference_target_free":True,"heldout_used_for_proposal_or_acceptance":False,
            "zero_beta_numeric_training_claimed":False,"first_generation_supported":False}
    check()
    return candidate,bundle,report



# R2 independent training extension. Original R1 definitions above remain unchanged.
# Inference always uses the original target-free build_tree/evaluate_family_train8.
R2_SCHEMA = "hepta.r2.shared-audio-constrained-probe.v1"
R2_BETA = F(1,64)
R2_TRUST = F(1,256)
R2_SUPPORT = (4000,12000)
R2_DIM = 8000*17
R2_DUAL_STEPS = 512

def r2_proxy_context(model,packet,item,family,scale,arm,check,counters):
    """Training only: targets enter losses, never actor/flow/feedback/allocation."""
    actor=packet["actor"];mask=actor["mask"]
    need(set(actor)=={"inputs","embedding","mask"} and item["family"]==family,
         "strict original target-free actor and same family")
    roots={};targets={};support={}
    for mode in (1,2,3):
        check();joint.bump(counters,"decode")
        decoded=codec.decode(mode,actor["inputs"][mode])
        residual.validate_anchor(mode,actor["inputs"][mode],decoded,residual.TASK_KIND)
        roots[mode]=torch.tensor(decoded[1],dtype=torch.float64)
        targets[mode]=torch.tensor(packet["targets"][mode][1],dtype=torch.float64)
        support[mode]=torch.tensor([residual.damaged_coordinate(mode,j) for j in range(codec.LENGTHS[mode])],
                                  dtype=torch.float64)
    root_audio=tuple(int(v) for v in roots[2].tolist());target_audio=packet["targets"][2][1]
    raw_sse=sum((a-b)**2 for a,b in zip(root_audio,target_audio))
    need(type(raw_sse) is int and raw_sse>=0 and codec.LENGTHS[2]==16000,
         "original full audio SSE and 8000-coordinate update support")
    raw_loss=torch.tensor(float(raw_sse),dtype=torch.float64)
    joint.bump(counters,"initial");h0=model.initial(actor["embedding"],mask)
    need(words(h0).hex()==item["nodes"][0]["state_f32_hex"],"actual incumbent initial state")
    obs0=joint.tensor_from_hex(item["root_feedback_f32_hex"],16)
    def q_policy(h,remaining,node):
        joint.bump(counters,"policy");p=model.policy(h,remaining,mask)
        need(words(p).hex()==node["policy_f32_hex"],"actual incumbent policy replay")
        p=p.to(torch.float64);p=p/p.sum()
        return (1+11*p)/16
    text_quality=float(frac(item["leaf_quality"][0][0]));rounding_bounds=[]
    def emit_proxy(pre,sigma,anchor,depth):
        outputs={};quality=[torch.tensor(text_quality,dtype=torch.float64)]
        for mode in (1,2,3):
            check();joint.bump(counters,"head");head=model.head(pre,mode,sigma)
            need(tuple(head.shape)==(codec.LENGTHS[mode],) and bool(torch.isfinite(head).all())
                 and float(head.detach().abs().max())<=1,"bounded original numeric head")
            if mode==2 and depth==1:
                rounding_bounds.append(r2_exact_audio_rounding_bound(root_audio,target_audio,words(head),check))
            gain=32768 if mode==2 else 127.5
            low,high=(-32768,32767) if mode==2 else (0,255)
            value=torch.clamp(anchor[mode]+float(R2_BETA)*gain*support[mode]*head.to(torch.float64),low,high)
            outputs[mode]=value
            span=65535 if mode==2 else 255
            quality.append(1-(((value-targets[mode])/span)**2).mean())
        qs=torch.stack(quality)
        payoff=qs.sum()/8+qs.min()/2-float(fees(scale)[depth])
        audio_sse=((outputs[2]-targets[2])**2).sum()
        return outputs,payoff,audio_sse
    root_q=q_policy(h0,2,item["nodes"][0]);k0=tuple(item["allocations"][0])
    pre=interface.control(model,h0,k0,obs0,2,mask,counters)
    need(words(pre).hex()==item["controls"][0]["pre_state_f32_hex"],"incumbent root control")
    groups={};losses=[raw_loss]
    for n,sigma in enumerate((-1,1)):
        first,value1,loss1=emit_proxy(pre,sigma,roots,1);losses.append(loss1)
        obs1=joint.tensor_from_hex(item["child_feedback_f32_hex"][n],16)
        h1=interface.control(model,pre,k0,obs1,2,mask,counters,post=True)
        need(words(h1).hex()==item["nodes"][n+1]["state_f32_hex"],"incumbent public feedback state")
        child=q_policy(h1,1,item["nodes"][n+1]);k1=tuple(item["allocations"][n+1])
        second=interface.control(model,h1,k1,obs1,1,mask,counters)
        need(words(second).hex()==item["controls"][n+1]["pre_state_f32_hex"],"incumbent child control")
        reach=(1-root_q[4])/2;values=[value1];weights=[reach*child[4]]
        for tau in (-1,1):
            _,value2,loss2=emit_proxy(second,tau,first,2)
            losses.append(loss2);values.append(value2);weights.append(reach*(1-child[4])/2)
        group=groups.setdefault(item["child_classes"][n],([],[]))
        group[0].extend(values);group[1].extend(weights)
    root_quality=[frac(v) for v in item["leaf_quality"][0]]
    root_phi=F(codec.q32(codec.joint_quality(root_quality)-fees(scale)[0]),1<<32)
    values=[torch.tensor(float(root_phi),dtype=torch.float64)];weights=[root_q[4]]
    for vv,ww in groups.values():
        values.append(joint.proxy_ce(vv,ww,arm));weights.append(torch.stack(ww).sum())
    objective=joint.proxy_ce(values,weights,arm)
    exact_counts={}
    node_laws,_=node_laws_three(item["nodes"],check,exact_counts)
    masses=seven_leaf_laws(node_laws)
    need(len(losses)==7 and set(masses)==set(ndu.LAW_NAMES),"all original seven leaves and three laws")
    margins=[]
    for law in ndu.LAW_NAMES:
        value=sum(losses[j]*float(masses[law][j]) for j in range(7))
        margins.append((raw_loss-value)/8000)
    need(bool(torch.isfinite(objective)) and all(bool(torch.isfinite(v)) for v in margins),
         "finite proposal-only objective and native-unit constraints")
    return objective,margins,{"video_id":item["video_id"],"raw_audio_SSE":raw_sse,
        "objective":float(objective.detach()),"native_MSE_proxy_margins":[float(v.detach()) for v in margins],
        "laws":list(ndu.LAW_NAMES),"raw_samples":16000,"damage_support":8000,
        "proxy_actor_law_reconstruction":exact_counts,
        "frozen_incumbent_public_classes":item["child_classes"],
        "actual_integer_or_new_public_history_derivative_claimed":False,
        "conditional_root_rounding_bounds":rounding_bounds}

def r2_linearization(model,packets,items,family,scale,arm,check):
    need(len(packets)==len(items)==8 and tuple(x["video_id"] for x in items)==joint.TRAIN_IDS,
         "complete original TRAIN8 only")
    for p in model.parameters():
        p.requires_grad_(False);p.grad=None
    parameters=(model.weights["head2_w"],model.weights["head2_b"])
    for p in parameters:
        p.requires_grad_(True)
    def vector(grads):
        need(len(grads)==2 and all(g is not None and bool(torch.isfinite(g).all()) for g in grads),
             "finite full shared audio-head gradients")
        w,b=grads
        need(tuple(w.shape)==(16000,16) and tuple(b.shape)==(16000,),
             "unchanged shared audio-head layout")
        need(int(torch.count_nonzero(w[:4000]))==int(torch.count_nonzero(w[12000:]))==
             int(torch.count_nonzero(b[:4000]))==int(torch.count_nonzero(b[12000:]))==0,
             "outside-support proposal gradient is exactly zero")
        return torch.cat((w[4000:12000].reshape(-1),b[4000:12000])).detach().to(torch.float64)
    joint.COUNTER_STAGE="proxy";counters={};g=torch.zeros(R2_DIM,dtype=torch.float64)
    A=torch.empty((24,R2_DIM),dtype=torch.float64);row_index=0;cvalues=[];records=[]
    for packet,item in zip(packets,items):
        check();value,margins,record=r2_proxy_context(model,packet,item,family,scale,arm,check,counters)
        joint.bump(counters,"backward")
        g+=vector(torch.autograd.grad(value/8,parameters,retain_graph=True,create_graph=False))
        for j,margin in enumerate(margins):
            check();joint.bump(counters,"backward")
            A[row_index].copy_(vector(torch.autograd.grad(margin,parameters,retain_graph=j<2,create_graph=False)))
            row_index+=1
            cvalues.append(float(margin.detach()))
        records.append(record)
        del value,margins
        check()
    c=torch.tensor(cvalues,dtype=torch.float64)
    expected={"initial":8,"policy":24,"pre_flow":24,"post_flow":16,"head":144,"decode":24,"backward":32}
    need(counters==expected and row_index==24 and tuple(A.shape)==(24,R2_DIM) and tuple(g.shape)==(R2_DIM,) and
         bool(torch.isfinite(A).all()) and bool(torch.isfinite(g).all()) and bool(torch.isfinite(c).all()),
         "one common head, all 24 proxy rows, symmetric complete gradient budget")
    return g,A,c,{"schema":R2_SCHEMA,"arm":arm,"family":family,"scale":pair(scale),
       "candidate_beta":pair(R2_BETA),"parameter_subspace":"head2_w/b rows 4000:12000 only",
       "subspace_words":R2_DIM,"shared_across_all_contexts_and_innovations":True,
       "proxy_objective":sum(x["objective"] for x in records)/8,"context_records":records,
       "calls":counters,"objective_gradient_l2":float(torch.linalg.vector_norm(g)),
       "constraint_gradient_l2":[float(v) for v in torch.linalg.vector_norm(A,dim=1)],
       "target_visible_only_to_training_loss":True,"new_encoder_calls":0,"encoder_VJP_calls":0,
       "policy_parameters_frozen":True,"old_R1_registration_modified":False,
       "proxy_scope":"Unrounded PCM/RGB, original incumbent feedback/allocation/history fixed. Exact three original incumbent laws weight 24 audio constraints. Actual candidate uses fresh closed-loop codec, histories and all96 gates."}

def r2_projected_dual(g,A,c,radius,check):
    """Finite proposal search, not a proof of true or affine feasibility."""
    need(tuple(A.shape)==(24,R2_DIM) and tuple(g.shape)==(R2_DIM,) and tuple(c.shape)==(24,) and
         math.isfinite(radius) and radius>0,"bounded declared shared-head trust problem")
    check()
    norms=torch.linalg.vector_norm(A,dim=1)
    zero_rows=norms==0
    scale=torch.where(zero_rows,torch.ones_like(norms),norms)
    rows=A
    rows.div_(scale[:,None])  # Consume the private Jacobian in place; no second 26 MiB copy.
    offset=c/scale
    need(bool(torch.isfinite(rows).all()) and bool(torch.isfinite(offset).all()),"finite positive row scaling")
    norm_g=float(torch.linalg.vector_norm(g))
    u=g*(radius/norm_g) if norm_g else torch.zeros_like(g)
    gram=rows@rows.T;gram=(gram+gram.T)/2
    b=rows@u;uu=float(torch.dot(u,u))
    need(bool(torch.isfinite(gram).all()) and float(torch.trace(gram))<=24+2**-36,
         "finite normalized Gram with fixed projected-gradient Lipschitz bound")
    lam=torch.zeros(24,dtype=torch.float64);best=None;journal=[];reason="FIXED_ITERATION_CAP"
    tolerance=2**-36
    for iteration in range(R2_DUAL_STEPS):
        if iteration%8==0:check()
        gl=gram@lam
        squared=uu+2*float(torch.dot(lam,b))+float(torch.dot(lam,gl))
        need(math.isfinite(squared) and squared>=-2**-36*max(1.0,uu),"finite Gram norm estimate")
        norm_v=math.sqrt(max(0.0,squared))
        shrink=min(1.0,radius/norm_v) if norm_v else 1.0
        residual=offset+shrink*(b+gl)
        violation=max(0.0,-float(residual.min()))
        utility=shrink*(uu+float(torch.dot(lam,b)))
        key=(violation,-utility,iteration)
        if best is None or key<best[0]:
            best=(key,lam.clone(),iteration)
        next_lam=torch.clamp(lam-residual/32,min=0)
        delta=float(torch.linalg.vector_norm(next_lam-lam))
        if iteration%16==0 or iteration==R2_DUAL_STEPS-1:
            journal.append({"iteration":iteration,"scaled_max_violation":violation,
                            "projected_dual_step_l2":delta,"trust_shrink":shrink,
                            "multiplier_max":float(lam.max())})
        if violation<=tolerance and delta<=tolerance:
            reason="ESTIMATED_KKT_TOLERANCE";break
        if not bool(torch.isfinite(next_lam).all()) or float(next_lam.max())>2**20:
            reason="FINITE_MULTIPLIER_RANGE_STOP";break
        lam=next_lam
    check();lam=best[1]
    v=u+rows.T@lam;norm_v=float(torch.linalg.vector_norm(v))
    d=v*(min(1.0,radius/norm_v) if norm_v else 1.0)
    norm_d=float(torch.linalg.vector_norm(d))
    if norm_d>radius:d=d*(radius/norm_d)
    scaled=offset+rows@d
    residual=scale*scaled
    need(bool(torch.isfinite(d).all()) and bool(torch.isfinite(residual).all()) and
         float(torch.linalg.vector_norm(d))<=radius*(1+2**-48),"finite reconstructed bounded proposal")
    conjugate=.5*norm_v**2 if norm_v<=radius else radius*norm_v-.5*radius**2
    dual=-conjugate-float(torch.dot(lam,offset))
    primal=.5*float(torch.dot(d,d))-float(torch.dot(u,d))
    feasible=float(scaled.min())>=-tolerance
    report={"schema":"hepta.r2.projected-dual-proposal.v1","iterations":iteration+1,
        "iteration_cap":R2_DUAL_STEPS,"stop_reason":reason,"chosen_iteration":best[2],
        "unit_metric":"identity in the explicitly frozen 136000-word shared subspace",
        "row_scaling_preserves_declared_affine_halfspaces":True,
        "native_MSE_row_scales":[float(v) for v in scale],
        "normalized_constraint_offsets":[float(v) for v in offset],
        "normalized_objective_cross":[float(v) for v in b],
        "normalized_objective_squared_norm":uu,
        "zero_gradient_rows":[j for j in range(24) if bool(zero_rows[j])],
        "zero_gradient_negative_margin_rows":[j for j in range(24) if bool(zero_rows[j]) and float(c[j])<0],
        "trust_radius":radius,"direction_l2":float(torch.linalg.vector_norm(d)),
        "objective_gradient_l2":norm_g,"predicted_objective_gain":float(torch.dot(g,d)),
        "native_MSE_affine_residuals":[float(v) for v in residual],
        "scaled_affine_residuals":[float(v) for v in scaled],
        "proxy_affine_feasible_estimated":feasible,
        "estimated_primal":primal,"estimated_dual":dual,
        "estimated_gap_if_estimated_feasible":primal-dual if feasible else None,
        "multipliers":[float(v) for v in lam],"normalized_Gram":[[float(v) for v in row] for row in gram],
        "iteration_journal":journal,"strict_infeasibility_proved":False,
        "actual_feasibility_proved":False,"floating_gap_is_estimated_only":True,
        "selection":"lowest observed affine maximum violation, then highest normalized proxy gain, then earliest iteration",
        "scope":"Dual of min .5||d||^2-u.d subject to scaled c+A d>=0 and ||d||<=radius; finite numerical iterates only. No enlarged parameter ball or constraints."}
    return d,report


def r2_exact_audio_rounding_bound(parent,target,head_words,check):
    """Training-only bound conditional on these observed F32 head words.
    No model call, byte serializer or feedback construction occurs here.
    """
    need(len(parent)==len(target)==16000 and type(head_words) is bytes and len(head_words)==64000,
         "complete conditional PCM data and actual observed head words")
    need(all(type(v) is int and -32768<=v<=32767 for v in parent) and
         all(type(v) is int and -32768<=v<=32767 for v in target),"original PCM integer range")
    # F32 = n/2^149; beta*gain=512, hence exact displacement n/2^140.
    den=1<<140;sse_numerator=0;rounded_sse=0;abs_residual_numerator=0;selected=0;changed=0
    for j,(word,) in enumerate(struct.iter_unpack("<I",head_words)):
        if j%512==0:check()
        magnitude=word&0x7fffffff
        need(magnitude<=0x3f800000,"finite observed head in original tanh range")
        old=parent[j]
        if 4000<=j<12000:
            exponent=(magnitude>>23)&255
            mantissa=(magnitude&0x7fffff)|(0x800000 if exponent else 0)
            numerator=mantissa<<(exponent-1 if exponent else 0)
            if word>>31:numerator=-numerator
            z=max(-32768*den,min(32767*den,old*den+numerator))
            rounded=residual.round_even_ratio(z,den)
            selected+=1;abs_residual_numerator+=abs(z-target[j]*den)
        else:
            z=old*den;rounded=old
        r=z-target[j]*den
        sse_numerator+=r*r;rounded_sse+=(rounded-target[j])**2;changed+=int(rounded!=old)
    need(selected==8000,"whole fixed audio damage support")
    difference=abs(rounded_sse*den*den-sse_numerator)
    bound_numerator=abs_residual_numerator*den+selected*(den*den//4)
    need(difference<=bound_numerator,"exact nearest-even conditional SSE error bound")
    return {"observed_head_sha256":codec.digest(head_words),"beta":pair(R2_BETA),
        "conditional_unrounded_SSE":pair(F(sse_numerator,den*den)),
        "conditional_rounded_integer_SSE":rounded_sse,
        "absolute_rounding_SSE_difference":pair(F(difference,den*den)),
        "rounding_SSE_bound":pair(F(bound_numerator,den*den)),
        "quality_error_bound":pair(F(bound_numerator,den*den*16000*65535**2)),
        "changed_integer_coordinates":changed,"native_serializer_calls":0,"new_model_calls":0,
        "scope":"Only these frozen parent/target/observed head words. Bound does not include a changed hidden state, future feedback, alias branch, parameter derivative error or an independently decoded actual byte output."}

def r2_apply_audio_direction(model,current,origin,d,radius,check):
    need(tuple(d.shape)==(R2_DIM,) and bool(torch.isfinite(d).all()) and
         float(torch.linalg.vector_norm(d))<=radius*(1+2**-48),"bounded full shared subspace direction")
    old,layout=model.checkpoint();need(old==current,"unmodified common checkpoint before proposal")
    with torch.no_grad():
        w=model.weights["head2_w"];b=model.weights["head2_b"]
        w[4000:12000].copy_((w[4000:12000].to(torch.float64)+d[:128000].reshape(8000,16)).to(torch.float32))
        b[4000:12000].copy_((b[4000:12000].to(torch.float64)+d[128000:]).to(torch.float32))
    candidate,new_layout=model.checkpoint();check()
    delta={}
    for row in layout["layout"]:
        begin=row["offset"];length=row["bytes"];end=begin+length
        if row["name"] not in ("head2_w","head2_b"):
            need(candidate[begin:end]==old[begin:end],"every nonaudio shared parameter byte frozen")
        else:
            stride=16 if row["name"].endswith("_w") else 1
            need(candidate[begin:begin+4*4000*stride]==old[begin:begin+4*4000*stride] and
                 candidate[begin+4*12000*stride:end]==old[begin+4*12000*stride:end],
                 "audio parameters outside known damage support frozen")
        before=struct.unpack("<%dI"%(length//4),old[begin:end])
        after=struct.unpack("<%dI"%(length//4),candidate[begin:end])
        delta[row["name"]]=sum(a!=b for a,b in zip(before,after))
    ball=joint.exact_ball(candidate,origin,check)
    return candidate,{"proposal_created":candidate!=current,"checkpoint_sha256":new_layout["sha256"],
        "changed_words_by_parameter":delta,"whole_original_sphere":ball,
        "all827123_shared_words_included":True,"new_parameters":0,"trust_radius":radius,
        "F64_direction_l2":float(torch.linalg.vector_norm(d)),"F32_only_after_subspace_update":True,
        "all_nonaudio_and_outside_support_parameters_frozen":True,
        "radial_whole_parameter_projection_performed":False}

def r2_expected_gross(items,family,beta,scale,check):
    cohort,_=restore_compact_residual(items,family,beta,scale,check)
    value={}
    for law in ndu.LAW_NAMES:
        value[law]=sum((sum((t["laws"][law][j]*codec.joint_quality(t["leaves"][j]["quality"])
                               for j in range(7)),F(0)) for t in cohort),F(0))/8
    return value

def r2_probe(current,origin,packets,baseline,family,arm,scale,check,
             audit_sink=None,proposal_sink=None):
    """One bounded preregistered independent probe; no retry or prior replacement."""
    need(family in interface.FAMILIES and arm in joint.ARMS and scale in PRICE_GRID,
         "one fixed R2 family/arm/price")
    before_beta,before,baseline_counts=read_baseline(baseline,current,family,scale,check)
    need(before_beta==0,"R2 first probe starts at the original actual literal-byte anchor")
    original_ball=joint.exact_ball(current,origin,check)
    need(original_ball["inside"],"unchanged original global parameter ball")
    distance=math.sqrt(float(frac(original_ball["squared_distance"])))
    # Inscribed ball only; final exact F32 sphere gate remains mandatory.
    radius=min(float(R2_TRUST),max(0.0,1/8-1/(1<<20)-distance))
    need(radius>0,"strictly positive original-ball inscribed trust radius")
    model=original.from_checkpoint(current,joint.layout_for(current))
    g,A,c,linearization=r2_linearization(model,packets,baseline["items"],family,scale,arm,check)
    direction,dual=r2_projected_dual(g,A,c,radius,check)
    candidate,proposal=r2_apply_audio_direction(model,current,origin,direction,radius,check)
    if proposal_sink is not None:proposal_sink(candidate,proposal)
    report={"schema":R2_SCHEMA,"family":family,"arm":arm,"scale":pair(scale),
        "input_beta":pair(before_beta),"candidate_beta":pair(R2_BETA),"candidate_checkpoint_sha256":codec.digest(candidate),
        "baseline_restored_exact_work":before["exact_work"],"baseline_restored_actor_records":baseline_counts,
        "linearization":linearization,"dual":dual,"proposal":proposal,
        "actual_proxy_model_methods":216,"actual_proxy_codec_decodes":24,"actual_backward_calls":32,
        "conditional_root_rounding_analyses":16,
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_parameters":0,
        "actual_candidate_evaluation_completed":False,"accepted":False,
        "next_checkpoint_sha256":codec.digest(current),"next_beta":pair(before_beta),
        "inference_target_free":True,"targets_only_in_training_loss_and_separate_scoring":True,
        "EVAL_used_for_proposal_or_acceptance":False,"zero_beta_numeric_training_claimed":False,
        "first_generation_supported":False,"original_R1_registration_changed":False,
        "whole_actual_F32_and_codec_gates_required":True,"full_media_cold_pending":True,
        "counterfactual_or_proxy_score_is_not_actual_success":True}
    if not proposal["whole_original_sphere"]["inside"]:
        report["status"]="F32_BALL_REJECT"
        return candidate,None,report
    # A finite numerical dual failure is recorded; it does not invent an actual
    # infeasibility theorem or skip the one registered actual candidate check.
    for parameter in model.parameters():parameter.requires_grad_(False)
    evaluation=evaluate_family_train8(model,packets,family,R2_BETA,check,audit_sink)
    after=evaluation["price_family"][PRICE_GRID.index(scale)]["assessment"]
    _,before_hi=joint.objective_interval(before,arm)
    if after["domain_failures"]:
        improvement=None;strict=False
    else:
        after_lo,_=joint.objective_interval(after,arm)
        improvement=after_lo-before_hi;strict=improvement>F(1,1<<32)
    old_gross=r2_expected_gross(baseline["items"],family,before_beta,scale,check)
    new_gross=r2_expected_gross(evaluation["items"],family,R2_BETA,scale,check)
    gross_delta={law:new_gross[law]-old_gross[law] for law in ndu.LAW_NAMES}
    changed=sum(p["changed_integer_coordinates"] for item in evaluation["items"] for p in item["residual_ledger"])
    actual_all_prices_eligible=all(row["assessment"]["eligible"] for row in evaluation["price_family"])
    media_improved=changed>0 and gross_delta[joint.PRIMARY_LAW]>0
    accepted=actual_all_prices_eligible and strict and media_improved
    final,_=model.checkpoint();need(final==candidate,"actual evaluation preserves full candidate bytes")
    bundle=cohort_bundle(candidate,evaluation)
    report.update({"status":"ACCEPT" if accepted else "HOLD","accepted":accepted,
        "next_checkpoint_sha256":codec.digest(candidate if accepted else current),
        "next_beta":pair(R2_BETA if accepted else before_beta),
        "actual_candidate_evaluation_completed":True,"candidate_evaluation":evaluation,
        "actual_all_three_prices_eligible":actual_all_prices_eligible,
        "objective_improvement_lower":None if improvement is None else pair(improvement),
        "strict_objective_margin":pair(F(1,1<<32)),
        "gross_joint_quality_change":{law:pair(v) for law,v in gross_delta.items()},
        "gross_improvement_required_in_this_new_study":True,"strict_gross_margin":["0","1"],
        "actual_changed_integer_coordinate_occurrences":changed,"actual_media_improved":media_improved,
        "baseline_objectives":{a:before["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "candidate_objectives":{a:after["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "public_history_changes_require_full_actual_repartition":True,
        "additional_gross_attribution_actor_law_reconstructions":48,
        "actual_stopping_fee_change_not_equated_to_media_improvement":True,
        "all_fully_returned_proposals_offered_to_sink":True,"unknown_slots_not_closed":True})
    check()
    return candidate,bundle,report



# R3 independent integer-value-anchored shared-audio repair.
# All preceding R1/R2 definitions and registrations remain unchanged.
R3_SCHEMA="hepta.r3.integer-anchored-shared-audio-repair.v1"
R3_BETA=F(1,64)
R3_TRUST=F(1,512)
R3_MSE_GUARD=F(1)
R3_COORDINATE_SWEEPS=64
R3_COORDINATE_BISECTIONS=48
R3_LAMBDA_LIMIT=float(1<<20)
R3_INITIAL_SHA256="730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
R3_EXPANSION_SHA256="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0"

def r3_proxy_context(model,packet,item,family,scale,check,counters):
    """Training only: targets enter losses, never actor/flow/feedback/allocation."""
    actor=packet["actor"];mask=actor["mask"]
    need(set(actor)=={"inputs","embedding","mask"} and item["family"]==family,
         "strict original target-free actor and same family")
    roots={};targets={};support={}
    for mode in (1,2,3):
        check();joint.bump(counters,"decode")
        decoded=codec.decode(mode,actor["inputs"][mode])
        residual.validate_anchor(mode,actor["inputs"][mode],decoded,residual.TASK_KIND)
        roots[mode]=torch.tensor(decoded[1],dtype=torch.float64)
        targets[mode]=torch.tensor(packet["targets"][mode][1],dtype=torch.float64)
        support[mode]=torch.tensor([residual.damaged_coordinate(mode,j) for j in range(codec.LENGTHS[mode])],
                                  dtype=torch.float64)
    root_audio=tuple(int(v) for v in roots[2].tolist());target_audio=packet["targets"][2][1]
    raw_sse=sum((a-b)**2 for a,b in zip(root_audio,target_audio))
    need(type(raw_sse) is int and raw_sse>=0 and codec.LENGTHS[2]==16000,
         "original full audio SSE and 8000-coordinate update support")
    raw_loss=torch.tensor(float(raw_sse),dtype=torch.float64)
    joint.bump(counters,"initial");h0=model.initial(actor["embedding"],mask)
    need(words(h0).hex()==item["nodes"][0]["state_f32_hex"],"actual incumbent initial state")
    obs0=joint.tensor_from_hex(item["root_feedback_f32_hex"],16)
    def q_policy(h,remaining,node):
        joint.bump(counters,"policy");p=model.policy(h,remaining,mask)
        need(words(p).hex()==node["policy_f32_hex"],"actual incumbent policy replay")
        p=p.to(torch.float64);p=p/p.sum()
        return (1+11*p)/16
    text_quality=float(frac(item["leaf_quality"][0][0]));rounding_bounds=[]
    def emit_proxy(pre,sigma,anchor,depth):
        outputs={};quality=[torch.tensor(text_quality,dtype=torch.float64)]
        for mode in (1,2,3):
            check();joint.bump(counters,"head");head=model.head(pre,mode,sigma)
            need(tuple(head.shape)==(codec.LENGTHS[mode],) and bool(torch.isfinite(head).all())
                 and float(head.detach().abs().max())<=1,"bounded original numeric head")
            if mode==2 and depth==1:
                rounding_bounds.append(r2_exact_audio_rounding_bound(root_audio,target_audio,words(head),check))
            gain=32768 if mode==2 else 127.5
            low,high=(-32768,32767) if mode==2 else (0,255)
            value=torch.clamp(anchor[mode]+float(R2_BETA)*gain*support[mode]*head.to(torch.float64),low,high)
            outputs[mode]=value
            span=65535 if mode==2 else 255
            quality.append(1-(((value-targets[mode])/span)**2).mean())
        qs=torch.stack(quality)
        payoff=qs.sum()/8+qs.min()/2-float(fees(scale)[depth])
        audio_sse=((outputs[2]-targets[2])**2).sum()
        return outputs,payoff,audio_sse
    root_q=q_policy(h0,2,item["nodes"][0]);k0=tuple(item["allocations"][0])
    pre=interface.control(model,h0,k0,obs0,2,mask,counters)
    need(words(pre).hex()==item["controls"][0]["pre_state_f32_hex"],"incumbent root control")
    soft_payoffs=[];losses=[raw_loss]
    for n,sigma in enumerate((-1,1)):
        first,value1,loss1=emit_proxy(pre,sigma,roots,1);losses.append(loss1);soft_payoffs.append(value1)
        obs1=joint.tensor_from_hex(item["child_feedback_f32_hex"][n],16)
        h1=interface.control(model,pre,k0,obs1,2,mask,counters,post=True)
        need(words(h1).hex()==item["nodes"][n+1]["state_f32_hex"],"incumbent public feedback state")
        child=q_policy(h1,1,item["nodes"][n+1]);k1=tuple(item["allocations"][n+1])
        second=interface.control(model,h1,k1,obs1,1,mask,counters)
        need(words(second).hex()==item["controls"][n+1]["pre_state_f32_hex"],"incumbent child control")
        for tau in (-1,1):
            _,value2,loss2=emit_proxy(second,tau,first,2)
            losses.append(loss2);soft_payoffs.append(value2)
    exact_counts={}
    node_laws,_=node_laws_three(item["nodes"],check,exact_counts)
    masses=seven_leaf_laws(node_laws)
    need(len(losses)==7 and len(soft_payoffs)==6 and set(masses)==set(ndu.LAW_NAMES),
         "all original seven leaves and three laws")
    actual_phi=[F(codec.q32(codec.joint_quality([frac(v) for v in row])-fees(scale)[DEPTHS[j]]),1<<32)
                for j,row in enumerate(item["leaf_quality"])]
    need(all(0<=v<=1 for v in actual_phi),"complete actual expansion terminal domain")
    terminal=[torch.tensor(float(actual_phi[0]),dtype=torch.float64)]
    terminal.extend(torch.tensor(float(actual_phi[j+1]),dtype=torch.float64)+(value-value.detach())
                    for j,value in enumerate(soft_payoffs))
    groups={}
    for n,klass in enumerate(item["child_classes"]):
        groups.setdefault(klass,[]).extend(range(1+3*n,4+3*n))
    primary=masses[joint.PRIMARY_LAW];objectives={}
    for objective_arm in joint.ARMS:
        values=[terminal[0]];weights=[torch.tensor(float(primary[0]),dtype=torch.float64)]
        for indices in groups.values():
            ws=[torch.tensor(float(primary[j]),dtype=torch.float64) for j in indices]
            values.append(joint.proxy_ce([terminal[j] for j in indices],ws,objective_arm))
            weights.append(torch.tensor(float(sum((primary[j] for j in indices),F(0))),dtype=torch.float64))
        objectives[objective_arm]=joint.proxy_ce(values,weights,objective_arm)
    denominator=16000*65535**2
    integer_sse=[(1-frac(row[2]))*denominator for row in item["leaf_quality"]]
    need(len(integer_sse)==7 and all(v.denominator==1 and v>=0 for v in integer_sse) and
         integer_sse[0]==raw_sse,"actual complete integer PCM qualities match training raw data")
    margins=[];unrounded=[];exact_margins=[];corrections=[]
    for law in ndu.LAW_NAMES:
        value=sum(losses[j]*float(masses[law][j]) for j in range(7))
        proxy=(raw_loss-value)/8000
        actual=(F(raw_sse)-sum((masses[law][j]*integer_sse[j] for j in range(7)),F(0)))/8000
        anchored=torch.tensor(float(actual),dtype=torch.float64)+(proxy-proxy.detach())
        margins.append(anchored);unrounded.append(float(proxy.detach()))
        exact_margins.append(pair(actual));corrections.append(float(actual)-float(proxy.detach()))
    need(all(bool(torch.isfinite(v)) for v in objectives.values()) and
         all(bool(torch.isfinite(v)) for v in margins),"finite value-anchored proposal and both objectives")
    return objectives,margins,{"video_id":item["video_id"],"raw_audio_SSE":raw_sse,
        "objectives":{a:float(v.detach()) for a,v in objectives.items()},
        "actual_terminal_Q32": [pair(v) for v in actual_phi],
        "objective_terminal_values_anchored":True,"objective_law":joint.PRIMARY_LAW,
        "objective_frozen_actual_leaf_masses":[pair(v) for v in primary],
        "native_MSE_proxy_margins_unrounded":unrounded,
        "actual_integer_MSE_margins":exact_margins,"detached_calibration_offsets":corrections,
        "native_MSE_anchored_values":[float(v.detach()) for v in margins],
        "laws":list(ndu.LAW_NAMES),"raw_samples":16000,"damage_support":8000,
        "proxy_actor_law_reconstruction":exact_counts,
        "frozen_incumbent_public_classes":item["child_classes"],
        "actual_integer_or_new_public_history_derivative_claimed":False,
        "conditional_root_rounding_bounds":rounding_bounds}


def r3_linearization(model,packets,items,family,scale,check):
    need(len(packets)==len(items)==8 and tuple(x["video_id"] for x in items)==joint.TRAIN_IDS and
         all(frac(x["beta"])==R3_BETA for x in items),"all actual positive-gate expansion contexts")
    for p in model.parameters():
        p.requires_grad_(False);p.grad=None
    parameters=(model.weights["head2_w"],model.weights["head2_b"])
    for p in parameters:p.requires_grad_(True)
    def vector(grads):
        need(len(grads)==2 and all(g is not None and bool(torch.isfinite(g).all()) for g in grads),
             "finite shared head derivatives")
        w,b=grads
        need(tuple(w.shape)==(16000,16) and tuple(b.shape)==(16000,) and
             int(torch.count_nonzero(w[:4000]))==int(torch.count_nonzero(w[12000:]))==
             int(torch.count_nonzero(b[:4000]))==int(torch.count_nonzero(b[12000:]))==0,
             "unchanged full head layout and outside-support zeros")
        return torch.cat((w[4000:12000].reshape(-1),b[4000:12000])).detach().to(torch.float64)
    joint.COUNTER_STAGE="proxy";counters={}
    gradients={a:torch.zeros(R2_DIM,dtype=torch.float64) for a in joint.ARMS}
    A=torch.empty((24,R2_DIM),dtype=torch.float64);cvalues=[];records=[];row_index=0
    for packet,item in zip(packets,items):
        check();values,margins,record=r3_proxy_context(model,packet,item,family,scale,check,counters)
        for objective_arm in joint.ARMS:
            joint.bump(counters,"backward")
            gradients[objective_arm]+=vector(torch.autograd.grad(values[objective_arm]/8,parameters,
                                           retain_graph=True,create_graph=False))
        for j,margin in enumerate(margins):
            check();joint.bump(counters,"backward")
            A[row_index].copy_(vector(torch.autograd.grad(margin,parameters,retain_graph=j<2,create_graph=False)))
            cvalues.append(float(margin.detach()));row_index+=1
        records.append(record);del values,margins;check()
    c=torch.tensor(cvalues,dtype=torch.float64)
    need(counters=={"initial":8,"policy":24,"pre_flow":24,"post_flow":16,"head":144,
                    "decode":24,"backward":40} and row_index==24 and
         bool(torch.isfinite(A).all()) and bool(torch.isfinite(c).all()) and
         all(bool(torch.isfinite(v).all()) for v in gradients.values()),"bounded equal two-arm derivative work")
    gm,gn=(gradients[a] for a in joint.ARMS)
    nm,nn=(float(torch.linalg.vector_norm(v)) for v in (gm,gn))
    dot=float(torch.dot(gm,gn));cosine=dot/(nm*nn) if nm and nn else None
    orthogonal=float(torch.linalg.vector_norm(gn-gm*(dot/(nm*nm)))) if nm else nn
    return gradients,A,c,{"schema":R3_SCHEMA,"family":family,"scale":pair(scale),
        "calls":counters,"actual_integer_value_anchored":True,
        "integer_codec_derivative_claimed":False,"context_records":records,
        "objectives":{a:sum(r["objectives"][a] for r in records)/8 for a in joint.ARMS},
        "gradient_norms":{a:float(torch.linalg.vector_norm(v)) for a,v in gradients.items()},
        "gradient_dot":dot,"gradient_cosine_estimated":cosine,
        "NDU_component_orthogonal_to_mean_norm_estimated":orthogonal,
        "NDU_orthogonal_fraction_estimated":orthogonal/nn if nn else None,
        "constraint_gradient_l2":[float(v) for v in torch.linalg.vector_norm(A,dim=1)],
        "shared_subspace_words":R2_DIM,"target_visible_only_to_training_loss":True,
        "same_native_point_for_both_objectives":True,"new_encoder_calls":0,"encoder_VJP_calls":0,
        "scope":"Frozen actual feedback/allocation/history, unrounded gradients, exact actual integer-value offsets. New integer branches and feedback are admitted only by whole actual evaluation."}


def r3_coordinate_dual(g,A,c,radius,check):
    """Bounded full-row numerical proposal, not a feasibility proof."""
    need(tuple(A.shape)==(24,R2_DIM) and tuple(g.shape)==(R2_DIM,) and tuple(c.shape)==(24,) and
         math.isfinite(radius) and radius>0 and bool(torch.isfinite(g).all()) and
         bool(torch.isfinite(A).all()) and bool(torch.isfinite(c).all()),"complete finite shared linearization")
    norms=torch.linalg.vector_norm(A,dim=1)
    scale=torch.where(norms==0,torch.ones_like(norms),norms)
    rows=A;rows.div_(scale[:,None])
    guarded=(c-float(R3_MSE_GUARD))/scale
    norm_g=float(torch.linalg.vector_norm(g))
    u=g*(radius/norm_g) if norm_g else torch.zeros_like(g)
    matrix=rows@rows.T;matrix=(matrix+matrix.T)/2
    need(bool(torch.isfinite(matrix).all()) and float(torch.trace(matrix))<=24+2**-36,
         "finite complete normalized Gram")
    G=[[float(v) for v in row] for row in matrix]
    b=[float(v) for v in rows@u];offset=[float(v) for v in guarded]
    uu=float(torch.dot(u,u));lam=[0.0]*24;best=None;journal=[]
    updates=0;derivatives=0;reason="FIXED_SWEEP_CAP";tolerance=2**-36
    def dot(x,y):return sum(a*b for a,b in zip(x,y))
    def state(multipliers):
        gl=[dot(row,multipliers) for row in G]
        n=uu+2*dot(multipliers,b)+dot(multipliers,gl)
        need(math.isfinite(n) and n>=-2**-36*max(1.0,uu),"bounded finite Gram norm estimate")
        n=max(n,0.0);norm=math.sqrt(n)
        shrink=min(1.0,radius/norm) if norm else 1.0
        res=[offset[j]+shrink*(b[j]+gl[j]) for j in range(24)]
        need(all(math.isfinite(v) for v in res),"finite complete affine residuals")
        utility=shrink*(uu+dot(multipliers,b))
        return gl,n,res,utility,shrink
    def record(sweep):
        nonlocal best
        gl,n,res,utility,shrink=state(lam)
        violation=max(0.0,-min(res))
        complementary=max(abs(min(lam[j],res[j])) for j in range(24))
        key=(violation,-utility,sweep)
        if best is None or key<best[0]:best=(key,list(lam),sweep)
        if sweep<0 or sweep%8==7 or sweep==R3_COORDINATE_SWEEPS-1:
            journal.append({"sweep":sweep,"scaled_max_violation":violation,
                "projected_KKT_residual_estimated":complementary,
                "trust_shrink":shrink,"multiplier_max":max(lam)})
        return violation,complementary
    record(-1);completed_sweeps=0
    for sweep in range(R3_COORDINATE_SWEEPS):
        range_stop=False
        for i in range(24):
            if i%8==0:check()
            gl,n,_,_,_=state(lam)
            old=lam[i];diag=G[i][i]
            need(math.isfinite(diag) and diag>=0,"nonnegative reported coordinate diagonal")
            z=b[i]+gl[i]-old*diag
            n0=n-2*old*(b[i]+gl[i])+old*old*diag
            need(math.isfinite(n0) and n0>=-2**-36*max(1.0,n),"bounded coordinate base-norm estimate")
            n0=max(n0,0.0)
            def derivative(value):
                nonlocal derivatives
                derivatives+=1
                ns=n0+2*value*z+value*value*diag
                need(math.isfinite(ns) and ns>=-2**-36*max(1.0,n0),
                     "finite coordinate trust norm")
                nv=math.sqrt(max(ns,0.0))
                shrink=min(1.0,radius/nv) if nv else 1.0
                answer=offset[i]+shrink*(z+value*diag)
                need(math.isfinite(answer),"finite coordinate dual derivative")
                return answer
            if derivative(0.0)>=0:
                lam[i]=0.0
            else:
                hi=min(R3_LAMBDA_LIMIT,max(radius/32,2*old,2**-40))
                value_hi=derivative(hi);doublings=0
                while value_hi<0 and hi<R3_LAMBDA_LIMIT:
                    hi=min(R3_LAMBDA_LIMIT,2*hi);value_hi=derivative(hi);doublings+=1
                    need(doublings<=64,"bounded coordinate bracketing")
                if value_hi<0:
                    lam[i]=hi;reason="FINITE_MULTIPLIER_RANGE_STOP";range_stop=True
                else:
                    lo=0.0
                    for _ in range(R3_COORDINATE_BISECTIONS):
                        mid=(lo+hi)/2
                        if derivative(mid)<0:lo=mid
                        else:hi=mid
                    lam[i]=hi
            updates+=1
            need(math.isfinite(lam[i]) and 0<=lam[i]<=R3_LAMBDA_LIMIT,"finite nonnegative multiplier")
            if range_stop:break
        completed_sweeps=sweep+1
        violation,complementary=record(sweep)
        if range_stop:break
        if violation<=tolerance and complementary<=tolerance:
            reason="ESTIMATED_KKT_TOLERANCE";break
    check()
    multiplier=torch.tensor(best[1],dtype=torch.float64)
    v=u+rows.T@multiplier;nv=float(torch.linalg.vector_norm(v))
    direction=v*(min(1.0,radius/nv) if nv else 1.0)
    norm_d=float(torch.linalg.vector_norm(direction))
    if norm_d>radius:direction=direction*(radius/norm_d)
    scaled=guarded+rows@direction
    physical_guarded=scale*scaled
    physical=physical_guarded+float(R3_MSE_GUARD)
    need(bool(torch.isfinite(direction).all()) and bool(torch.isfinite(physical).all()) and
         float(torch.linalg.vector_norm(direction))<=radius*(1+2**-48),
         "full-dimensional reconstructed direction and all original rows")
    conjugate=.5*nv*nv if nv<=radius else radius*nv-.5*radius*radius
    dual=-conjugate-float(torch.dot(multiplier,guarded))
    primal=.5*float(torch.dot(direction,direction))-float(torch.dot(u,direction))
    feasible=float(scaled.min())>=-tolerance
    return direction,{"schema":R3_SCHEMA,"method":"bounded cyclic coordinate dual, all24 rows",
        "sweep_cap":R3_COORDINATE_SWEEPS,"completed_sweeps":completed_sweeps,
        "coordinate_bisections":R3_COORDINATE_BISECTIONS,"coordinate_updates":updates,
        "coordinate_derivative_evaluations":derivatives,"chosen_sweep":best[2],
        "stop_reason":reason,"iteration_journal":journal,"rows_removed":0,
        "requested_actual_value_guard_MSE":pair(R3_MSE_GUARD),
        "original_actual_value_offsets":[float(v) for v in c],
        "normalized_guarded_offsets":offset,"native_MSE_row_scales":[float(v) for v in scale],
        "normalized_Gram":G,"normalized_objective_cross":b,"normalized_objective_squared_norm":uu,
        "multipliers":[float(v) for v in multiplier],"scaled_guarded_affine_residuals":[float(v) for v in scaled],
        "native_MSE_affine_residuals":[float(v) for v in physical],
        "native_MSE_guarded_affine_residuals":[float(v) for v in physical_guarded],
        "zero_gradient_rows":[j for j in range(24) if float(norms[j])==0],
        "zero_gradient_negative_guarded_offset_rows":[j for j in range(24) if float(norms[j])==0 and float(guarded[j])<0],
        "direction_l2":float(torch.linalg.vector_norm(direction)),"trust_radius":radius,
        "objective_gradient_l2":norm_g,"predicted_objective_gain":float(torch.dot(g,direction)),
        "estimated_primal":primal,"estimated_dual":dual,
        "estimated_gap_if_estimated_feasible":primal-dual if feasible else None,
        "guarded_affine_feasible_estimated":feasible,
        "strict_infeasibility_proved":False,"actual_feasibility_proved":False,
        "scope":"Finite numerical solution of the guarded value-anchored affine trust model only. Final candidate passes or fails independently under the original integer codec, public histories, all96 constraints and sphere."}


def r3_read_point(bundle,expected_sha,family,beta,scale,require_eligible,check):
    need(bundle["schema"]=="hepta.r1.seven-leaf-baseline.v1" and bundle["family"]==family and
         bundle["checkpoint_sha256"]==expected_sha and bundle["context_ids"]==list(joint.TRAIN_IDS) and
         bundle["price_grid"]==[pair(v) for v in PRICE_GRID] and len(bundle["assessment_hashes"])==3 and
         frac(bundle["beta"])==beta,"complete separately bound original or expansion cohort")
    cohort,counts=restore_compact_residual(bundle["items"],family,beta,scale,check)
    result=assessment_residual(cohort,all(x["controls_distinct"] for x in bundle["items"]),beta,scale,check)
    need(codec.digest(joint.canonical(result))==bundle["assessment_hashes"][PRICE_GRID.index(scale)],
         "whole actual point assessment reconstructed exactly")
    if require_eligible:need(result["eligible"] is True,"original admitted comparator remains eligible")
    need(not result["domain_failures"],"expansion is a complete in-domain actual point, not an admitted update")
    return cohort,result,counts


def r3_cohort_attribution(cohort,scale):
    result={}
    for law in ndu.LAW_NAMES:
        gross=F(0);fee=F(0);audio=F(0)
        for t in cohort:
            gross+=sum((t["laws"][law][j]*codec.joint_quality(t["leaves"][j]["quality"])
                        for j in range(7)),F(0))/8
            fee+=sum((t["laws"][law][j]*fees(scale)[DEPTHS[j]] for j in range(7)),F(0))/8
            audio+=sum((t["laws"][law][j]*t["leaves"][j]["quality"][2] for j in range(7)),F(0))/8
        result[law]={"gross":gross,"fee":fee,"audio_quality":audio}
    return result


def r3_public_point_comparison(before_items,after_items):
    need(len(before_items)==len(after_items)==8,"complete actual before/after public comparison")
    totals={"public_history_changes":0,"state_word_changes":0,"policy_word_changes":0,
            "feedback_word_changes":0,"pre_state_word_changes":0,"allocation_changes":0}
    contexts=[]
    def changed(a,b):
        need(type(a) is str and type(b) is str and len(a)==len(b) and len(a)%8==0,
             "same complete native word field")
        return sum(a[i:i+8]!=b[i:i+8] for i in range(0,len(a),8))
    for old,new in zip(before_items,after_items):
        need(old["video_id"]==new["video_id"],"same training public context")
        row={key:0 for key in totals}
        for i in range(3):
            a,b=old["nodes"][i],new["nodes"][i]
            row["public_history_changes"]+=int(a["public_history_sha256"]!=b["public_history_sha256"])
            row["state_word_changes"]+=changed(a["state_f32_hex"],b["state_f32_hex"])
            row["policy_word_changes"]+=changed(a["policy_f32_hex"],b["policy_f32_hex"])
            row["pre_state_word_changes"]+=changed(old["controls"][i]["pre_state_f32_hex"],
                                                    new["controls"][i]["pre_state_f32_hex"])
            row["allocation_changes"]+=int(old["allocations"][i]!=new["allocations"][i])
        for i in range(2):
            row["feedback_word_changes"]+=changed(old["child_feedback_f32_hex"][i],new["child_feedback_f32_hex"][i])
        for key,value in row.items():totals[key]+=value
        contexts.append({"video_id":old["video_id"],**row})
    return {"totals":totals,"contexts":contexts,
            "scope":"Actual pointwise fields only; future state stability is not assumed."}


def r3_probe(expansion,origin,packets,initial_baseline,expansion_cohort,family,arm,check,
             audit_sink=None,proposal_sink=None):
    """One new fixed shared-head repair; failed expansion is not an incumbent."""
    scale=F(1)
    need(family in interface.FAMILIES and arm in joint.ARMS and
         tuple(interface.FAMILIES)==("adaptive_vertex","simultaneous_dyadic16") and
         tuple(joint.ARMS)==("mean","implicit_cubic_q8over9") and
         codec.digest(expansion)==R3_EXPANSION_SHA256 and R3_BETA==R2_BETA,
         "fixed same expansion point, family, primary price and two equal-work arms")
    before_cohort,before,before_counts=r3_read_point(initial_baseline,R3_INITIAL_SHA256,
                                                   family,F(0),scale,True,check)
    expanded_cohort,expanded,expanded_counts=r3_read_point(expansion_cohort,R3_EXPANSION_SHA256,
                                                         family,R3_BETA,scale,False,check)
    ball=joint.exact_ball(expansion,origin,check)
    need(ball["inside"],"actual rejected expansion still lies in original global sphere")
    radius=min(float(R3_TRUST),max(0.0,1/8-1/(1<<20)-math.sqrt(float(frac(ball["squared_distance"])))))
    need(radius>0,"strict original-ball inscribed local radius")
    model=original.from_checkpoint(expansion,joint.layout_for(expansion))
    gradients,A,c,linearization=r3_linearization(model,packets,expansion_cohort["items"],family,scale,check)
    direction,dual=r3_coordinate_dual(gradients[arm],A,c,radius,check)
    predicted={a:float(torch.dot(g,direction)) for a,g in gradients.items()}
    candidate,proposal=r2_apply_audio_direction(model,expansion,origin,direction,radius,check)
    del gradients,A,c,direction
    if proposal_sink is not None:proposal_sink(candidate,proposal)
    report={"schema":R3_SCHEMA,"family":family,"arm":arm,"scale":pair(scale),
        "initial_admitted_checkpoint_sha256":R3_INITIAL_SHA256,"initial_admitted_beta":["0","1"],
        "expansion_checkpoint_sha256":R3_EXPANSION_SHA256,"expansion_beta":pair(R3_BETA),
        "expansion_is_not_an_accepted_incumbent":True,"candidate_beta":pair(R3_BETA),
        "candidate_checkpoint_sha256":codec.digest(candidate),"linearization":linearization,"dual":dual,
        "predicted_objective_gains_at_expansion":predicted,"proposal":proposal,
        "original_point_counts":before_counts,"expansion_point_counts":expanded_counts,
        "original_point_exact_work":before["exact_work"],"expansion_point_exact_work":expanded["exact_work"],
        "actual_proxy_model_methods":216,"actual_proxy_codec_decodes":24,"actual_backward_calls":40,
        "actual_candidate_evaluation_completed":False,"accepted":False,
        "next_checkpoint_sha256":R3_INITIAL_SHA256,"next_beta":["0","1"],
        "next_cohort_on_HOLD":"original actually eligible theta7 beta0 family cohort",
        "inference_target_free":True,"targets_only_in_training_loss_and_separate_scoring":True,
        "new_encoder_calls":0,"new_encoder_VJP_calls":0,"new_parameter_words":0,
        "EVAL_used_for_proposal_or_acceptance":False,"old_R1_and_R2_registrations_changed":False,
        "actual_integer_derivative_claimed":False,"first_generation_supported":False,
        "full_media_cold_pending":True,"unknown_slots_not_closed":True}
    if not proposal["whole_original_sphere"]["inside"]:
        report["status"]="F32_BALL_REJECT";return candidate,None,report
    for parameter in model.parameters():parameter.requires_grad_(False)
    evaluation=evaluate_family_train8(model,packets,family,R3_BETA,check,audit_sink)
    after=evaluation["price_family"][0]["assessment"]
    _,before_hi=joint.objective_interval(before,arm)
    if after["domain_failures"]:
        improvement=None;strict=False
    else:
        after_lo,_=joint.objective_interval(after,arm)
        improvement=after_lo-before_hi;strict=improvement>F(1,1<<32)
    actual_cohort,new_counts=restore_compact_residual(evaluation["items"],family,R3_BETA,scale,check)
    old_attr=r3_cohort_attribution(before_cohort,scale)
    expansion_attr=r3_cohort_attribution(expanded_cohort,scale)
    new_attr=r3_cohort_attribution(actual_cohort,scale)
    gross={law:new_attr[law]["gross"]-old_attr[law]["gross"] for law in ndu.LAW_NAMES}
    changed=sum(p["changed_integer_coordinates"] for item in evaluation["items"] for p in item["residual_ledger"])
    all_eligible=all(row["assessment"]["eligible"] for row in evaluation["price_family"])
    media_improved=changed>0 and gross[joint.PRIMARY_LAW]>0
    accepted=all_eligible and strict and media_improved
    final,_=model.checkpoint();need(final==candidate,"whole candidate preserved by actual evaluation")
    bundle=cohort_bundle(candidate,evaluation)
    def convert(value):return {law:{key:pair(v) for key,v in row.items()} for law,row in value.items()}
    deltas={law:{key:pair(new_attr[law][key]-old_attr[law][key]) for key in ("gross","fee","audio_quality")}
            for law in ndu.LAW_NAMES}
    expansion_deltas={law:{key:pair(new_attr[law][key]-expansion_attr[law][key]) for key in ("gross","fee","audio_quality")}
                      for law in ndu.LAW_NAMES}
    report.update({"status":"ACCEPT" if accepted else "HOLD","accepted":accepted,
        "next_checkpoint_sha256":codec.digest(candidate) if accepted else R3_INITIAL_SHA256,
        "next_beta":pair(R3_BETA) if accepted else ["0","1"],
        "actual_candidate_evaluation_completed":True,"candidate_evaluation":evaluation,
        "actual_all_three_prices_eligible":all_eligible,
        "objective_improvement_lower":None if improvement is None else pair(improvement),
        "strict_objective_margin":pair(F(1,1<<32)),"gross_joint_quality_change":{law:pair(v) for law,v in gross.items()},
        "strict_gross_margin":["0","1"],"actual_changed_integer_coordinate_occurrences":changed,
        "actual_media_improved":media_improved,"original_attribution":convert(old_attr),
        "expansion_attribution":convert(expansion_attr),"candidate_attribution":convert(new_attr),
        "actual_changes_from_original":deltas,"actual_changes_from_rejected_expansion":expansion_deltas,
        "attribution_price":pair(scale),"other_registered_fee_scales_are_linear":True,
        "baseline_objectives":{a:before["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "expansion_objectives":{a:expanded["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "candidate_objectives":{a:after["laws"][joint.PRIMARY_LAW]["profiles"][a] for a in joint.ARMS},
        "public_field_comparison":r3_public_point_comparison(expansion_cohort["items"],evaluation["items"]),
        "additional_attribution_actor_records":new_counts,
        "gross_media_gain_not_equated_to_fee_or_public_partition_gain":True,
        "all_fully_returned_proposals_offered_to_sink":True})
    check();return candidate,bundle,report
