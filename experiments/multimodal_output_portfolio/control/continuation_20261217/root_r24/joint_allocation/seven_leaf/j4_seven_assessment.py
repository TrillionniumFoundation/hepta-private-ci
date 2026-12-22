"""Independent J4 seven-leaf assessment adapter; no dispatch or optimization.
Frozen real shared model/codec/three laws; target data enters scoring only.
The original J1/J2 modules and registration are never modified.
"""
import math
import struct
from fractions import Fraction as F

import neural_media_codecs as codec
import actual_ndu_assessment as ndu
import joint_core as joint
import j4_allocation as interface

SCHEMA = "hepta.j4.seven-leaf-assessment.v1"
COMPACT_SCHEMA = "hepta.j4.seven-leaf-compact.v1"
DEPTHS = (0, 1, 2, 2, 1, 2, 2)
BRANCH_LEAVES = ((1, 2, 3), (4, 5, 6))
FINE_N, FINE_DENOMINATOR = 1 << 60, 1 << 64
BASE_FEES = (F(10, 64), F(25, 64), F(39, 64))
PRICE_GRID = (F(1), F(1, 2), F(1, 4))
FIELDS = ("initial", "policy", "pre_flow", "post_flow", "head", "emit", "decode", "feedback")
need, pair, frac = joint.need, joint.pair, joint.frac


def fees(scale):
    need(type(scale) in (F, list, tuple), "explicit exact registered price")
    scale = scale if type(scale) is F else frac(scale)
    need(scale in PRICE_GRID, "complete original price family")
    return tuple(scale * value for value in BASE_FEES)


def finite_hex(text, count, cube=False):
    need(type(text) is str and len(text) == 8 * count and
         all(ch in "0123456789abcdef" for ch in text), "whole canonical F32 words")
    values = struct.unpack("<" + str(count) + "f", bytes.fromhex(text))
    need(all(math.isfinite(v) and (not cube or abs(v) <= 1) for v in values),
         "finite original F32 state and optional cube")
    return values


def node_laws_three(nodes, check, counters):
    need(len(nodes) == 3, "three actual actor nodes")
    continuous, fine, legacy, audit = [], [], [], []
    all_five = True
    for index, node in enumerate(nodes):
        check()
        counters["reconstructed_node_laws"] = counters.get("reconstructed_node_laws", 0) + 1
        need(counters["reconstructed_node_laws"] <= 192, "two fixed family assessments with three actual nodes")
        raw = bytes.fromhex(node["policy_f32_hex"])
        need(len(raw) == 20, "five actual F32 probabilities")
        values = struct.unpack("<5f", raw)
        need(all(math.isfinite(v) and v > 0 for v in values), "positive finite actual policy words")
        legal = tuple(node["legal_actions"])
        need(legal == tuple(sorted(set(legal))) and legal and all(0 <= j < 5 for j in legal),
             "actual legal action menu")
        words = [F.from_float(v) for v in values]
        total = sum(words[j] for j in legal)
        p = [words[j] / total if j in legal else F(0) for j in range(5)]
        need([pair(v) for v in p] == node["normalized_represented_probabilities"],
             "independent F32 normalization agrees with actual actor")
        quotas = [(16 - len(legal)) * v for v in p]
        counts = [v.numerator // v.denominator for v in quotas]
        left = 16 - len(legal) - sum(counts)
        order = sorted(legal, key=lambda j: (-(quotas[j] - counts[j]), j))
        need(0 <= left < len(legal), "Hamilton remainder")
        for j in order[:left]:
            counts[j] += 1
        counts = [value + int(j in legal) for j, value in enumerate(counts)]
        need(counts == node["integer_counts"] and sum(counts) == 16, "actual Hamilton16 exact counts")
        legacy.append([F(v, 16) for v in counts])
        item = {"node": index, "policy_f32_hex": node["policy_f32_hex"],
                "legal_actions": list(legal), "normalized_probability": [pair(v) for v in p],
                "Hamilton16_counts": counts, "fine64": None}
        if legal != tuple(range(5)):
            all_five = False
            continuous.append(None)
            fine.append(None)
        else:
            quota = [FINE_N * v for v in p]
            weights = [v.numerator // v.denominator for v in quota]
            remainder = FINE_N - sum(weights)
            need(0 <= remainder <= 4, "fine64 remainder count")
            ranking = sorted(range(5), key=lambda j: (-(quota[j] - weights[j]), j))
            for j in ranking[:remainder]:
                weights[j] += 1
            q = [(1 + 11 * v) / 16 for v in p]
            f = [F(FINE_N + 11 * value, FINE_DENOMINATOR) for value in weights]
            tv = sum(abs(x - y) for x, y in zip(q, f)) / 2
            need(sum(weights) == FINE_N and sum(q) == sum(f) == 1
                 and min(q + f) >= F(1, 16) and tv <= F(33, 40 * FINE_N),
                 "original floor-mixture/fine64 law and exact TV bound")
            continuous.append(q)
            fine.append(f)
            item["fine64"] = {"latent_weights": [str(v) for v in weights],
                              "action_numerators": [str(FINE_N + 11 * v) for v in weights],
                              "denominator": str(FINE_DENOMINATOR), "TV_from_continuous": pair(tv)}
        audit.append(item)
    need(all_five, "complete four-modality J4 menu remains all five actions")
    return {"continuous_q": continuous if all_five else None,
            "fine64_q": fine if all_five else None, "legacy_hamilton16": legacy}, audit


def seven_leaf_laws(rows):
    result = {}
    for name in ndu.LAW_NAMES:
        actor = rows[name]
        need(len(actor) == 3 and all(len(v) == 5 and min(v) >= F(1, 16)
             and sum(v) == 1 for v in actor), "three complete original five-action laws")
        s0 = actor[0][4]
        weights = [s0]
        for child in actor[1:]:
            s1 = child[4]
            weights.extend(((1 - s0) * s1 / 2,
                            (1 - s0) * (1 - s1) / 4,
                            (1 - s0) * (1 - s1) / 4))
        need(len(weights) == 7 and min(weights) > 0 and sum(weights) == 1,
             "complete seven physical leaves, no discarded alias mass")
        result[name] = weights
    counts = [v * 1024 for v in result["legacy_hamilton16"]]
    need(all(v.denominator == 1 and v > 0 for v in counts) and sum(counts) == 1024,
         "new seven-leaf physical counts still total exactly 1024")
    return result


def validate_tree(tree, family, check):
    need(family in interface.FAMILIES and tree["family"] == family and
         tree["schema"] == interface.SCHEMA, "fixed seven-leaf source family")
    need(len(tree["nodes"]) == 3 and len(tree["branches"]) == 2 and
         len(tree["leaves"]) == 7 and len(tree["payloads"]) == 28 and
         len(tree["controls"]) == 3 and tree["counters"] == interface.PER_TREE,
         "complete production dimensions and actual calls")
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
        head = payload["head_f32_sha256"]
        need(head is None if index < 4 else type(head) is str and len(head) == 64 and
             all(ch in "0123456789abcdef" for ch in head), "original bytes or actual head identity")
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


def qualify_vertices(model, tree, mask, check):
    """Actual separate pre-flow diagnostic, charged in addition to production."""
    counters = {}
    records = []
    for n, control in enumerate(tree["controls"]):
        check()
        h = joint.tensor_from_hex(control["input_state_f32_hex"], 16)
        observation = joint.tensor_from_hex(control["feedback_f32_hex"], 16)
        result = interface.audit_vertex_controls(model, h, observation, control["remaining"],
                                                 mask, check, counters)
        k = tuple(control["allocation_counts"])
        vertex = interface.vertex(k)
        if vertex is not None:
            need(result["vertex_pre_states_f32_hex"][vertex] == control["pre_state_f32_hex"],
                 "actual selected vertex is byte-identical to the original productive control")
        records.append({"node": n, "remaining": control["remaining"],
                        "input_state_f32_hex": control["input_state_f32_hex"],
                        "feedback_f32_hex": control["feedback_f32_hex"], **result})
    need(counters == {"pre_flow": 12}, "all twelve extra vertex calls charged separately")
    return {"records": records, "counters": counters,
            "all_distinct": all(row["distinct"] for row in records),
            "not_production_padding": True}


def score_tree_seven(tree, targets, video_id, scale, check):
    """Targets only appear after the target-free full inference tree exists."""
    need(video_id in joint.TRAIN_IDS and len(targets) == 4, "fixed TRAIN scorer")
    rows, laws, audit, law_counters = validate_tree(tree, tree["family"], check)
    qualities = []
    for payload in tree["payloads"]:
        check()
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
    return {"video_id": video_id, "family": tree["family"], "root_key": tree["root_key"],
            "root_node": tree["nodes"][0], "leaves": leaves, "laws": laws,
            "branches": [{"key": b["key"], "node": b["node"], "leaves": BRANCH_LEAVES[n]}
                         for n, b in enumerate(tree["branches"])],
            "node_law_audit": audit, "domain_failures": bad, "incomplete_paths": [],
            "actual_quality_calls": 28, "law_reconstruction": law_counters}


def assessment_seven(cohort, control_ok, scale, check):
    need(len(cohort) == 8 and tuple(t["video_id"] for t in cohort) == joint.TRAIN_IDS and
         len({t["root_key"] for t in cohort}) == 8 and
         len({t["family"] for t in cohort}) == 1, "eight original distinct full public roots")
    need(all(len(t["leaves"]) == 7 and len(t["branches"]) == 2 for t in cohort),
         "complete seven-leaf cohorts")
    counters = joint.new_counters()
    reports = {}
    quality_pass = True
    for law in ndu.LAW_NAMES:
        quality_rows = []
        for c, tree in enumerate(cohort):
            weights = tree["laws"][law]
            need(len(weights) == 7 and min(weights) > 0 and sum(weights) == 1,
                 "every complete physical law retained")
            for mode in range(4):
                value = sum(weights[j] * tree["leaves"][j]["quality"][mode] for j in range(7))
                floor = tree["leaves"][0]["quality"][mode]
                quality_rows.append({"context": c, "mode": mode, "expected": pair(value),
                                     "raw_input_floor": pair(floor), "passed": value >= floor})
        quality_pass = quality_pass and all(row["passed"] for row in quality_rows)
        profiles = {name: ndu.recursive(cohort, law, name, check, counters) for name in joint.ARMS}
        flat = sum(t["laws"][law][j] * t["leaves"][j]["phi"] for t in cohort for j in range(7))/8
        if profiles["mean"]["available"]:
            need(profiles["mean"]["interval"] == [pair(flat), pair(flat)],
                 "two-level conditional mean equals all 56 weighted leaves")
        reports[law] = {"profiles": profiles, "quality": quality_rows, "mean_flat": pair(flat)}
    domain = [{"context": c, **row} for c, tree in enumerate(cohort) for row in tree["domain_failures"]]
    return {"schema": SCHEMA, "family": cohort[0]["family"], "laws": reports,
            "domain_failures": domain, "all96_raw_restoration_floors_pass": quality_pass,
            "all_control_states_distinct_at_every_node": bool(control_ok),
            "control_gate": "four frozen vertex controls at every actual seven-leaf actor state",
            "eligible": not domain and quality_pass and bool(control_ok),
            "exact_work": counters, "fee_profile": [pair(v) for v in fees(scale)],
            "old_literal_floor_gate_claimed": False, "encoder_calls_this_run": 0}


def compact_tree_seven(tree, scored, root_class, child_classes, vertex_report):
    return {"schema": COMPACT_SCHEMA, "family": tree["family"], "video_id": scored["video_id"],
            "root_class": root_class, "child_classes": list(child_classes), "nodes": tree["nodes"],
            "root_feedback_f32_hex": tree["root_feedback_f32_hex"],
            "child_feedback_f32_hex": [b["first_feedback_f32_hex"] for b in tree["branches"]],
            "allocations": [list(interface.choose(node, tree["family"])) for node in tree["nodes"]],
            "controls": tree["controls"], "vertex_controls": vertex_report["records"],
            "diagnostic_counters": vertex_report["counters"],
            "leaf_quality": [[pair(v) for v in row["quality"]] for row in scored["leaves"]],
            "controls_distinct": vertex_report["all_distinct"], "actual_counters": tree["counters"],
            "payload_manifest_sha256": codec.digest(joint.canonical(joint.payload_manifest(tree))),
            "payload_count": 28, "payload_bytes": sum(len(p["raw"]) for p in tree["payloads"])}


def validate_compact_controls(item):
    need(len(item["controls"]) == len(item["vertex_controls"]) == 3 and
         item["diagnostic_counters"] == {"pre_flow": 12}, "complete independent vertex diagnostic")
    all_distinct = True
    for n, (control, vertex) in enumerate(zip(item["controls"], item["vertex_controls"])):
        remaining = 2 if n == 0 else 1
        need(control["remaining"] == remaining and item["nodes"][n]["remaining_refines"] == remaining and
             item["nodes"][n]["completed_modalities"] == [True] * 4 and
             control["input_state_f32_hex"] == item["nodes"][n]["state_f32_hex"] and
             control["allocation_counts"] == item["allocations"][n],
             "compact actual allocation state")
        for key in ("input_state_f32_hex", "feedback_f32_hex", "pre_state_f32_hex"):
            finite_hex(control[key], 16, True)
        need(vertex["node"] == n and vertex["remaining"] == remaining and
             vertex["input_state_f32_hex"] == control["input_state_f32_hex"] and
             vertex["feedback_f32_hex"] == control["feedback_f32_hex"] and
             vertex["extra_pre_flow_calls"] == 4 and vertex["not_in_PER_TREE"] is True,
             "separate actual vertex diagnostic input and charge")
        words = vertex["vertex_pre_states_f32_hex"]
        need(len(words) == 4, "all four vertices, not only selected vertex")
        for word in words:
            finite_hex(word, 16, True)
        distinct = len(set(words)) == 4
        need(vertex["distinct"] is distinct, "literal four-vertex distinctness")
        all_distinct = all_distinct and distinct
        chosen = interface.vertex(item["allocations"][n])
        if chosen is not None:
            need(words[chosen] == control["pre_state_f32_hex"],
                 "same original selected vertex arithmetic")
    need(item["controls_distinct"] is all_distinct, "full compact distinctness summary")
    need(item["root_feedback_f32_hex"] == item["controls"][0]["feedback_f32_hex"] and
         item["child_feedback_f32_hex"] == [v["feedback_f32_hex"] for v in item["controls"][1:]],
         "complete actual public feedback linkage")


def restore_compact_seven(items, family, scale, check):
    need(family in interface.FAMILIES and len(items) == 8 and
         tuple(x["video_id"] for x in items) == joint.TRAIN_IDS, "fixed complete family cohort")
    cohort, counters, roots, children, child_nodes, class_contexts = [], {}, {}, {}, {}, {}
    for c, item in enumerate(items):
        check()
        need(item["schema"] == COMPACT_SCHEMA and item["family"] == family and item["root_class"] == c and
             len(item["nodes"]) == 3 and len(item["leaf_quality"]) == 7 and
             len(item["child_classes"]) == len(item["child_feedback_f32_hex"]) == 2 and
             len(item["allocations"]) == 3 and item["payload_count"] == 28 and
             item["actual_counters"] == interface.PER_TREE, "complete compact dimensions")
        validate_compact_controls(item)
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
        cohort.append({"video_id": item["video_id"], "family": family,
            "root_key": key(b"root", c), "root_node": item["nodes"][0],
            "branches": [{"key": key(b"child", classes[n]), "node": item["nodes"][n+1],
                          "leaves": BRANCH_LEAVES[n]} for n in range(2)],
            "leaves": leaves, "laws": laws, "node_law_audit": audit,
            "domain_failures": bad, "incomplete_paths": []})
    need(len(roots) == 8 and 8 <= len(children) <= 16, "all original physical roots and child aliases")
    return cohort, counters


def audit_tree_seven(tree, scored, item):
    return {"schema": "hepta.j4.seven-leaf-native-audit.v1", "family": tree["family"],
            "video_id": scored["video_id"], "nodes": tree["nodes"],
            "root_public_sha256": ndu.public_digest(tree["root_key"]),
            "child_public_sha256": [ndu.public_digest(b["key"]) for b in tree["branches"]],
            "payloads": joint.payload_manifest(tree), "controls": tree["controls"],
            "vertex_controls": item["vertex_controls"],
            "leaves": [{"path": row["path"], "payload_ids": row["payload_ids"], "depth": row["depth"],
                        "terminal_state_f32_hex": row["terminal_state_f32_hex"], "count": row["count"],
                        "quality": [pair(v) for v in row["modal_quality"]], "fee": pair(row["fee"]),
                        "reward": pair(row["reward"]), "phi": pair(row["phi"])}
                       for row in tree["leaves"]],
            "actual_counters": tree["counters"], "diagnostic_counters": item["diagnostic_counters"],
            "new_encoder_calls": 0, "full_media_in_this_audit": False,
            "independent_media_and_cold_still_required": True}


def evaluate_family_train8(model, packets, family, check, media_sink=None):
    need(family in interface.FAMILIES and len(packets) == 8 and not model.static,
         "one complete fixed shared-model family")
    before = {name: dict(values) for name, values in joint.RUN_TALLIES.items()}
    items, direct_cohort, roots, children, shared = [], [], {}, {}, {}
    quality_calls = 0
    reconstructed = 0
    for packet, video_id in zip(packets, joint.TRAIN_IDS):
        check()
        need(set(packet["actor"]) == {"inputs", "embedding", "mask"}, "strict target-free actor packet")
        tree = interface.build_tree(model, packet["actor"], family, check, shared)
        vertices = qualify_vertices(model, tree, packet["actor"]["mask"], check)
        scored = score_tree_seven(tree, packet["targets"], video_id, F(1), check)
        quality_calls += scored["actual_quality_calls"]
        reconstructed += scored["law_reconstruction"]["reconstructed_node_laws"]
        root = roots.setdefault(tree["root_key"], len(roots))
        classes = [children.setdefault(b["key"], len(children)) for b in tree["branches"]]
        item = compact_tree_seven(tree, scored, root, classes, vertices)
        direct_cohort.append(scored)
        items.append(item)
        if media_sink is not None:
            media_sink(video_id, tree, scored, audit_tree_seven(tree, scored, item))
    control_ok = all(item["controls_distinct"] for item in items)
    direct = assessment_seven(direct_cohort, control_ok, F(1), check)
    prices = []
    total_math = dict(direct["exact_work"])
    for scale in PRICE_GRID:
        restored, counts = restore_compact_seven(items, family, scale, check)
        reconstructed += counts["reconstructed_node_laws"]
        result = assessment_seven(restored, control_ok, scale, check)
        for key, value in result["exact_work"].items():
            total_math[key] += value
        prices.append({"scale": pair(scale), "assessment": result})
    need(joint.strip_public_labels(direct) == joint.strip_public_labels(prices[0]["assessment"]),
         "whole direct/compact first-price scientific equality, including exact work")
    for name in ndu.LAW_NAMES:
        need(all(row["assessment"]["laws"][name]["quality"] ==
                 prices[0]["assessment"]["laws"][name]["quality"] for row in prices),
             "all prices preserve the identical original quality inequalities")
    expected = {name: interface.PER_TREE[name] * 8 for name in FIELDS}
    expected["pre_flow"] += 96
    actual = {key: joint.RUN_TALLIES["actual"].get(key, 0) - before["actual"].get(key, 0) for key in FIELDS}
    need(actual == expected and joint.RUN_TALLIES["proxy"] == before["proxy"] and quality_calls == 224 and
         reconstructed == 96, "all production, qualification and evaluator calls explicitly charged")
    need(total_math["inverse_calls"] <= 384 and total_math["inverse_comparisons"] <= 30720 and
         total_math["local_evaluations"] <= 672, "four complete bounded assessments")
    grouping = {"root_classes": len(roots), "child_classes": len(children),
                "physical_child_branches": 16, "physical_leaves": 56,
                "alias_branches_retained": 16-len(children),
                "class_sizes": [sum(item["child_classes"].count(i) for item in items)
                                for i in range(len(children))]}
    need(len(roots) == 8 and 8 <= len(children) <= 16 and sum(grouping["class_sizes"]) == 16,
         "whole physical cohort retained")
    return {"schema": "hepta.j4.seven-leaf-evaluator-output.v1", "family": family,
            "items": items, "price_family": prices, "public_grouping": grouping,
            "actual_counts": actual, "production_model_methods": 296,
            "extra_vertex_model_methods": 96, "completed_model_methods": 392,
            "actual_quality_calls": quality_calls, "reconstructed_actual_actor_records": reconstructed,
            "all_exact_math_calls": total_math, "new_encoder_calls": 0, "optimizer_calls": 0,
            "checkpoint_backend_limits_and_cold_verified_here": False,
            "all_original_J1_J2_J3_sources_unchanged": True}


def compare_family_assessments(vertex, simultaneous):
    """Exact pairwise arithmetic only; full native provenance is an outer gate."""
    need(vertex["family"] == "adaptive_vertex" and
         simultaneous["family"] == "simultaneous_dyadic16" and
         len(vertex["price_family"]) == len(simultaneous["price_family"]) == 3,
         "both complete original family reports")
    need([row["scale"] for row in vertex["price_family"]] ==
         [row["scale"] for row in simultaneous["price_family"]] == [pair(v) for v in PRICE_GRID],
         "every predeclared price retained, no price selection")
    rows = []
    for first, second in zip(vertex["price_family"], simultaneous["price_family"]):
        a, b = first["assessment"], second["assessment"]
        pair_eligible = a["eligible"] is True and b["eligible"] is True
        for law in ndu.LAW_NAMES:
            differences = {}
            for objective in joint.ARMS:
                left, right = a["laws"][law]["profiles"][objective], b["laws"][law]["profiles"][objective]
                if not (left["available"] and right["available"]):
                    differences[objective] = {"available": False, "left_available": left["available"],
                                              "right_available": right["available"],
                                              "no_partial_average": True}
                    continue
                lo = frac(right["interval"][0]) - frac(left["interval"][1])
                hi = frac(right["interval"][1]) - frac(left["interval"][0])
                need(lo <= hi, "exact two-family paired objective interval")
                differences[objective] = {"available": True, "simultaneous_minus_vertex": [pair(lo), pair(hi)]}
            separated = False
            if all(row["available"] for row in differences.values()):
                m = [frac(v) for v in differences["mean"]["simultaneous_minus_vertex"]]
                n = [frac(v) for v in differences["implicit_cubic_q8over9"]["simultaneous_minus_vertex"]]
                tol = F(1, 1 << 32)
                separated = pair_eligible and ((m[1] < -tol and n[0] > tol) or
                                                (n[1] < -tol and m[0] > tol))
            rows.append({"scale": first["scale"], "law": law, "both_logically_eligible": pair_eligible,
                         "differences": differences, "strict_pairwise_preference_separation": separated})
    return {"schema": "hepta.j4.seven-leaf-pairwise-arithmetic.v1", "rows": rows,
            "comparisons": 18, "primary_law": joint.PRIMARY_LAW,
            "same_checkpoint_and_native_provenance_verified_here": False,
            "requires_complete_same_checkpoint_input_backend_budget_and_cold_outer_gate": True,
            "family_optimality_or_generalization_claimed": False}
