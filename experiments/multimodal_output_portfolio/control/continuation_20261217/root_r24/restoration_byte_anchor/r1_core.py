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
