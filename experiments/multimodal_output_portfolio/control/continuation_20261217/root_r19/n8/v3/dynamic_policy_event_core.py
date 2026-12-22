"""Finite shared-policy count events over the frozen, accepted N7 generator.
No source in this module executes a model on import or changes a repository ref.
Hamilton16 remains the primary law; fine64 sampling is an explicit separate API.
The original 96 quality floors and original theta0 ball are never weakened.
"""
from fractions import Fraction as F
import hashlib
import math
import struct

BASE = "730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
PARAMETERS = 827123
POLICY_W_WORD = 14272
POLICY_B_WORD = 14382
FEATURES = 23
POLICY_WORDS = 115
CELL_MARGIN = F(1, 4096)
FINE_N = 1 << 60
ACTION_DENOMINATOR = 1 << 64
# The common counterfactual winner is retained, even though A and B reverse preference.
FROZEN_TARGETS = (
    ("joint_catalog_winner", (3, 4), (1, 4)),
    ("mean_preferred_witness", (3, 4), (0, 4)),
    ("ndu_preferred_witness", (0, 4), (1, 4)),
    ("resource_catalog_tie_reference", (2, 4), (2, 4)),
)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def fraction(x):
    need(isinstance(x, (list, tuple)) and len(x) == 2, "complete rational pair")
    return F(int(x[0]), int(x[1]))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def probabilities(raw, legal=(0, 1, 2, 3, 4)):
    need(type(raw) is bytes and len(raw) == 20, "five actual F32 policy words")
    need(tuple(sorted(set(legal))) == tuple(legal) and 1 <= len(legal) <= 5 and
         all(type(a) is int and 0 <= a < 5 for a in legal), "nonempty canonical legal menu")
    values = struct.unpack("<5f", raw)
    need(all(math.isfinite(v) and v > 0 for v in values), "actual finite positive F32 softmax")
    total = sum((F.from_float(values[a]) for a in legal), F(0))
    return tuple(F.from_float(values[a])/total if a in legal else F(0) for a in range(5))

def hamilton16(p, legal=(0, 1, 2, 3, 4)):
    need(len(p) == 5 and sum(p) == 1 and all(p[a] > 0 for a in legal) and
         all(p[a] == 0 for a in range(5) if a not in legal), "normalized legal law")
    quota = [(16-len(legal))*v for v in p]
    floor = [q.numerator//q.denominator for q in quota]
    left = 16-len(legal)-sum(floor)
    order = sorted(legal, key=lambda a: (-(quota[a]-floor[a]), a))
    need(0 <= left < len(legal), "complete Hamilton remainder")
    for a in order[:left]:
        floor[a] += 1
    counts = tuple(floor[a] + int(a in legal) for a in range(5))
    need(sum(counts) == 16 and all(counts[a] >= 1 for a in legal), "all legal mass retained")
    return counts

def fine64_weights(p, legal=(0, 1, 2, 3, 4)):
    """Exact floor-mixture integer law. Calling this API does NOT switch the primary law."""
    need(len(p) == 5 and sum(p) == 1 and all(p[a] > 0 for a in legal) and
         all(p[a] == 0 for a in range(5) if a not in legal), "normalized legal law")
    quota = [FINE_N*v for v in p]
    w = [q.numerator//q.denominator for q in quota]
    remainder = FINE_N-sum(w)
    order = sorted(legal, key=lambda a: (-(quota[a]-w[a]), a))
    need(0 <= remainder < len(legal), "fixed fine64 remainder")
    for a in order[:remainder]:
        w[a] += 1
    k = len(legal)
    numerators = tuple(FINE_N+(16-k)*w[a] if a in legal else 0 for a in range(5))
    need(sum(numerators) == ACTION_DENOMINATOR and
         all(numerators[a] >= FINE_N for a in legal), "whole exact 64-bit action measure")
    continuous = tuple((1+(16-k)*p[a])/16 if a in legal else F(0) for a in range(5))
    actual = tuple(F(n, ACTION_DENOMINATOR) for n in numerators)
    tv = sum((abs(a-b) for a, b in zip(continuous, actual)), F(0))/2
    bound = F((16-k)*(k*k//4), 16*k*FINE_N)
    need(tv <= bound, "legal-menu fine64 total-variation certificate")
    return numerators, {"TV_from_continuous": pair(tv), "TV_bound": pair(bound),
                        "legal_count": k, "new_physical_law_not_implicitly_enabled": True}

def fine64_action(numerators, uniform_word):
    """Map an externally supplied uniform uint64 by exact prefix lengths; no RNG is created."""
    need(len(numerators) == 5 and all(type(x) is int and x >= 0 for x in numerators) and
         sum(numerators) == ACTION_DENOMINATOR, "complete integer action measure")
    need(type(uniform_word) is int and 0 <= uniform_word < ACTION_DENOMINATOR,
         "one supplied uniform 64-bit word")
    endpoint = 0
    for a, mass in enumerate(numerators):
        endpoint += mass
        if uniform_word < endpoint:
            return a
    raise AssertionError("unreachable complete prefix partition")

def count_transfer(counts, event):
    need(len(counts) == 5 and sum(counts) == 16 and min(counts) >= 1, "original complete counts")
    a, b = event
    need(a != b and 0 <= a < 5 and 0 <= b < 5 and counts[a] >= 2, "one legal count transfer")
    out = list(counts)
    out[a] -= 1
    out[b] += 1
    return tuple(out)

def scalar(linear, p):
    return sum((a*b for a, b in zip(linear, p)), F(0))

def cell_target(p0, counts, margin=CELL_MARGIN):
    """Finite exact probability-space construction; no lambda sweep or model trial.
    Each possible Hamilton award set supplies one strict interior point. Intersect
    the segment from the real represented p0 with that exact linear cell, then
    choose its fixed 1/16 interior offset. Minimize exact probability distance
    across these <=30 finite segments. This is not a shared-theta feasibility proof.
    """
    need(len(p0) == 5 and sum(p0) == 1 and min(p0) > 0 and
         len(counts) == 5 and sum(counts) == 16 and min(counts) >= 1, "complete event input")
    need(F(0) < margin <= F(1, 4096), "frozen conservative quota margin")
    options = []
    for mask in range(1, 31):
        award = tuple(a for a in range(5) if mask & (1 << a))
        n = len(award)
        floor = [counts[a]-1-int(a in award) for a in range(5)]
        if min(floor) < 0:
            continue
        remainders = [F(3*n+5, 20) if a in award else F(3*n, 20) for a in range(5)]
        star = tuple(F(floor[a]+remainders[a], 11) for a in range(5))
        need(sum(star) == 1 and hamilton16(star) == tuple(counts), "exact interior realizes target")
        lines = []
        for a in range(5):
            v = [F(0)]*5
            v[a] = F(11)
            lines.append((tuple(v), F(floor[a])+margin))
            v = [F(0)]*5
            v[a] = F(-11)
            lines.append((tuple(v), -F(floor[a]+1)+margin))
        for a in award:
            for b in range(5):
                if b in award:
                    continue
                v = [F(0)]*5
                v[a], v[b] = F(11), F(-11)
                lines.append((tuple(v), F(floor[a]-floor[b])+margin))
        lower = F(0)
        for v, bound in lines:
            start, end = scalar(v, p0), scalar(v, star)
            need(end >= bound, "strict interior satisfies complete cell")
            if start < bound:
                need(end > start, "cell intersection progresses toward interior")
                lower = max(lower, (bound-start)/(end-start))
        need(0 <= lower < 1, "finite nonempty event segment")
        t = lower+(1-lower)/16
        target = tuple((1-t)*a+t*b for a, b in zip(p0, star))
        need(hamilton16(target) == tuple(counts) and
             all(scalar(v, target) >= b for v, b in lines), "guarded exact event target")
        distance = sum(((a-b)**2 for a, b in zip(target, p0)), F(0))
        options.append((distance, mask, target, lines, t, tuple(floor), award))
    need(options, "at least one complete target cell")
    distance, mask, target, lines, t, floor, award = min(options, key=lambda x: (x[0], x[1]))
    return {"counts": tuple(counts), "probabilities": target, "inequalities": lines,
            "distance_squared": distance, "segment_parameter": t, "floor": floor,
            "award": award, "award_mask": mask, "shared_theta_not_yet_realized": True}

def policy_slots(layout, raw):
    need(type(raw) is bytes and len(raw) == 4*PARAMETERS and
         layout["sha256"] == sha(raw) and layout["parameters"] == PARAMETERS and
         layout["static_output_feedback"] is False, "complete original-layout checkpoint")
    blocks = {r["name"]: r for r in layout["layout"]}
    need(len(blocks) == len(layout["layout"]), "unique checkpoint blocks")
    w, b = blocks["policy_w"], blocks["policy_b"]
    need(w == {"name": "policy_w", "shape": [5, 22], "offset": 57088, "bytes": 440} and
         b == {"name": "policy_b", "shape": [5], "offset": 57528, "bytes": 20},
         "original 115-word shared actor byte layout")
    return tuple(tuple(POLICY_W_WORD+22*a+j for j in range(22))+(POLICY_B_WORD+a,)
                 for a in range(5))

def policy_values(raw, layout):
    slots = policy_slots(layout, raw)
    return tuple(tuple(struct.unpack_from("<f", raw, 4*s)[0] for s in row) for row in slots)

def at149(value):
    need(type(value) is float and math.isfinite(value), "finite represented F32")
    n, d = value.as_integer_ratio()
    need((1 << 149) % d == 0, "exact F32 integer unit")
    return n*((1 << 149)//d)

def admit_origin_budget(seed_raw, origin_raw, layout, check=lambda: None):
    need(sha(seed_raw) == BASE and sha(origin_raw) == ORIGIN and
         len(seed_raw) == len(origin_raw) == 4*PARAMETERS, "same accepted N7 and original theta0")
    slots = {s for row in policy_slots(layout, seed_raw) for s in row}
    fixed, all_seed = 0, 0
    for i, ((a,), (b,)) in enumerate(zip(struct.iter_unpack("<f", seed_raw),
                                       struct.iter_unpack("<f", origin_raw))):
        if i % 4096 == 0:
            check()
        need(math.isfinite(a) and math.isfinite(b) and abs(a) <= 4 and abs(b) <= 4,
             "whole bounded original parameter words")
        d = at149(a)-at149(b)
        all_seed += d*d
        if i not in slots:
            fixed += d*d
    need(all_seed <= (1 << 298)//64 and fixed < (1 << 298)//64,
         "accepted N7 and nonempty original-radius policy budget")
    return F((1 << 298)//64-fixed, 1 << 298), F(all_seed, 1 << 298)

def frozen_nodes(trees):
    need(len(trees) == 8, "complete train8 catalog")
    nodes, public, features = [], {}, {}
    for c, tree in enumerate(trees):
        need(tree["checkpoint_sha256"] == BASE and tree["decoder_route"] == "text-initial-memory-v1" and
             tree["requested_modalities"] == [True]*4 and len(tree["policy_nodes"]) == 9,
             "actual N7 tree and complete fixed current actor state")
        for n, node in enumerate(tree["policy_nodes"]):
            need(node["legal_actions"] == list(range(5)) and node["completed_modalities"] == [True]*4,
                 "unchanged all-five complete action menu")
            hraw = bytes.fromhex(node["state_f32_hex"])
            need(len(hraw) == 64, "whole current public F32 state")
            h = struct.unpack("<16f", hraw)
            remaining = 2 if n == 0 else 1
            need(node["remaining_refines"] == remaining, "same two decision stages")
            p_raw = bytes.fromhex(node["policy_f32_hex"])
            p = probabilities(p_raw)
            counts = hamilton16(p)
            need(counts == tuple(node["integer_counts"]), "actual anchor Hamilton counts")
            x = tuple(h)+(remaining/2, (2-remaining)/2)+(1.0,)*4+(1.0,)
            need(len(x) == 23 and all(math.isfinite(v) and abs(v) <= 1 for v in x),
                 "original shared actor features plus bias")
            for table, key in ((public, node["public_history_sha256"]),
                               (features, (hraw, remaining))):
                previous = table.setdefault(key, p_raw)
                need(previous == p_raw, "same public/actor features have one actual shared actor")
            nodes.append({"context": c, "node": n, "remaining": remaining, "features": x,
                          "public_history_sha256": node["public_history_sha256"],
                          "anchor_words": p_raw, "anchor_p": p, "anchor_counts": counts})
    return nodes

def build_frozen_target(nodes, label):
    need(len(nodes) == 72 and label in {x[0] for x in FROZEN_TARGETS}, "one preregistered target")
    _, root_event, child_event = next(x for x in FROZEN_TARGETS if x[0] == label)
    cells = []
    for row in nodes:
        event = root_event if row["node"] == 0 else child_event
        cells.append(cell_target(row["anchor_p"], count_transfer(row["anchor_counts"], event)))
    return {"label": label, "root_event": root_event, "child_event": child_event,
            "cells": cells, "only_probability_space_proposal": True,
            "same_theta_realization_and_original96_pending": True}

def solve_target_chart(seed_policy, origin_policy, policy_radius_squared, nodes, target,
                       np, minimize_fn, check):
    """One bounded numerical SLSQP proposal in the original 115 shared parameters.
    np and minimize_fn must come from the runner's separately pinned existing
    NumPy/SciPy environment. No install, model, target access, restart or fallback.
    Failure is retained. Even success is only F64 proposal feasibility.
    """
    need(len(nodes) == 72 and len(target["cells"]) == 72, "whole coupled actor graph")
    x = np.asarray([r["features"] for r in nodes], dtype=np.float64)
    start = np.asarray(seed_policy, dtype=np.float64).reshape(5, 23)
    origin = np.asarray(origin_policy, dtype=np.float64).reshape(5, 23)
    need(bool(np.isfinite(x).all()) and bool(np.isfinite(start).all()) and
         bool(np.isfinite(origin).all()), "finite frozen F64 chart")
    arrays = []
    for cell in target["cells"]:
        arrays.append((np.asarray([[float(v) for v in a] for a, _ in cell["inequalities"]],
                                  dtype=np.float64),
                       np.asarray([float(b) for _, b in cell["inequalities"]], dtype=np.float64)))
    radius = float(policy_radius_squared)
    evaluations = {"chart": 0, "objective": 0, "iterations": 0}
    def chart(v):
        check()
        evaluations["chart"] += 1
        need(evaluations["chart"] <= 2048, "bounded analytic chart evaluations")
        w = np.asarray(v, dtype=np.float64).reshape(5, 23)
        z = x @ w.T
        tanh = np.tanh(z)
        logits = 1.5*tanh
        logits = logits-logits.max(axis=1, keepdims=True)
        ex = np.exp(logits)
        p = ex/ex.sum(axis=1, keepdims=True)
        need(bool(np.isfinite(p).all()) and bool((p > 0).all()), "finite positive chart probabilities")
        return w, tanh, p
    def objective(v):
        check()
        evaluations["objective"] += 1
        d = np.asarray(v).reshape(5, 23)-start
        return float((d*d).sum())
    def objective_jac(v):
        check()
        return 2*(np.asarray(v).reshape(5, 23)-start).reshape(-1)
    def inequalities(v):
        w, _, p = chart(v)
        values = [a @ p[n]-b for n, (a, b) in enumerate(arrays)]
        values.append(np.asarray([radius-float(((w-origin)**2).sum())]))
        return np.concatenate(values)
    def inequalities_jac(v):
        w, tanh, p = chart(v)
        rows = []
        for n, (a, _b) in enumerate(arrays):
            dp_dz = (np.diag(p[n])-np.outer(p[n], p[n]))*(1.5*(1-tanh[n]**2))[None, :]
            rows.append(np.einsum("ij,k->ijk", a @ dp_dz, x[n]).reshape(len(a), 115))
        rows.append((-2*(w-origin).reshape(-1))[None, :])
        return np.vstack(rows)
    def callback(_v):
        check()
        evaluations["iterations"] += 1
        need(evaluations["iterations"] <= 64, "one fixed 64-iteration proposal cap")
    result = minimize_fn(objective, start.reshape(-1), jac=objective_jac, method="SLSQP",
        bounds=[(-4.0, 4.0)]*115,
        constraints=[{"type": "ineq", "fun": inequalities, "jac": inequalities_jac}],
        callback=callback, options={"maxiter": 64, "ftol": 1e-12, "disp": False})
    check()
    residual = inequalities(result.x)
    ok = bool(result.success) and bool(np.isfinite(result.x).all()) and \
         bool(np.isfinite(residual).all()) and float(residual.min()) >= -1e-9
    return {"schema": "N8.shared-policy-numerical-proposal.v1", "label": target["label"],
            "success": ok, "solver_success": bool(result.success), "status": int(result.status),
            "message": str(result.message), "iterations": int(result.nit),
            "minimum_F64_inequality_residual": float(residual.min()),
            "objective": float(result.fun), "evaluations": evaluations,
            "policy": result.x.reshape(5, 23).tolist() if ok else None,
            "one_solver_only": True, "actual_F32_policy_calls": 0,
            "actual_gate_or_global_optimality_claimed": False}

def write_policy_checkpoint(seed_raw, origin_raw, layout, policy, check=lambda: None):
    need(sha(seed_raw) == BASE and sha(origin_raw) == ORIGIN, "fixed N7 and original theta0")
    slots = policy_slots(layout, seed_raw)
    need(len(policy) == 5 and all(len(row) == 23 for row in policy), "one 115-parameter proposal")
    output = bytearray(seed_raw)
    changed = []
    allowed = set()
    for row, indices in zip(policy, slots):
        for value, slot in zip(row, indices):
            value = float(value)
            need(math.isfinite(value) and abs(value) <= 4, "finite proposal box4")
            raw = struct.pack("<f", value)
            actual = struct.unpack("<f", raw)[0]
            need(math.isfinite(actual) and abs(actual) <= 4, "represented F32 box4")
            allowed.add(slot)
            if raw != seed_raw[4*slot:4*slot+4]:
                changed.append(slot)
            output[4*slot:4*slot+4] = raw
    need(0 < len(changed) <= 115, "one nonzero shared policy event proposal")
    whole, step = 0, 0
    for i, ((original,), (before,), (after,)) in enumerate(zip(
            struct.iter_unpack("<f", origin_raw), struct.iter_unpack("<f", seed_raw),
            struct.iter_unpack("<f", output))):
        if i % 4096 == 0:
            check()
        need(math.isfinite(original) and math.isfinite(after) and abs(after) <= 4,
             "whole represented actual checkpoint")
        if i not in allowed:
            need(output[4*i:4*i+4] == seed_raw[4*i:4*i+4], "all827008 generator words byte exact")
        whole += (at149(after)-at149(original))**2
        step += (at149(after)-at149(before))**2
    need(whole <= (1 << 298)//64, "exact full original theta0 radius1/8")
    return bytes(output), {"schema": "N8.shared-policy-F32-edit.v1", "changed_slots": changed,
        "changed_words": len(changed), "all_generator_words_byte_exact": True,
        "actual_original_L2_squared": pair(F(whole, 1 << 298)),
        "actual_policy_step_L2_squared": pair(F(step, 1 << 298)), "original_radius_pass": True,
        "policy_frozen_to_thetaF": False, "old_fixed_law_acceptance_not_reused": True}

def validate_actual_policy_words(nodes, target, actual_words):
    """Validate actual model.policy outputs supplied by the native runner.
    A valid probability chart or solver success never substitutes for these words.
    """
    need(len(nodes) == len(target["cells"]) == len(actual_words) == 72, "all original actor calls")
    public, features, rows, mismatches = {}, {}, [], []
    changed = 0
    for index, (node, cell, raw) in enumerate(zip(nodes, target["cells"], actual_words)):
        p = probabilities(raw)
        counts = hamilton16(p)
        changed += counts != node["anchor_counts"]
        if counts != cell["counts"]:
            mismatches.append({"context": node["context"], "node": node["node"],
                               "wanted": list(cell["counts"]), "actual": list(counts)})
        for table, key in ((public, node["public_history_sha256"]),
                           (features, tuple(node["features"]))):
            previous = table.setdefault(key, raw)
            need(previous == raw, "one actual shared actor on all identical observable features")
        fine, certificate = fine64_weights(p)
        rows.append({"context": node["context"], "node": node["node"],
                     "policy_f32_hex": raw.hex(), "normalized_probability": [pair(x) for x in p],
                     "Hamilton16_counts": list(counts), "fine64_numerators": [str(x) for x in fine],
                     "fine64_certificate": certificate})
    return {"schema": "N8.actual-policy-words-validation.v1", "label": target["label"],
            "passed": changed > 0 and not mismatches, "actual_actor_nodes": 72,
            "changed_Hamilton_nodes": changed, "target_cell_mismatches": mismatches, "rows": rows,
            "actual_original96_and_fresh_full_trees_still_required": True,
            "this_is_not_a_native_terminal_receipt": True}

def leaf_counts(nodes):
    need(len(nodes) == 9, "nine actual policy nodes")
    k = nodes[0]["integer_counts"]
    out = [64*k[4]]
    for n in range(8):
        a, ell = n//2, nodes[n+1]["integer_counts"]
        out.append(2*k[a]*ell[4])
        for b in range(4):
            out.extend((k[a]*ell[b],)*2)
    need(len(out) == 73 and min(out) > 0 and sum(out) == 1024, "whole positive Hamilton path law")
    return out

def validate_full_generator(before, after, before_media, after_media, policy_receipt, checkpoint_sha):
    """Whole record AND raw media equality, allowing only actor/law/count changes.
    The caller supplies all8 current anchor/candidate archive dictionaries after
    complete hash/size admission. Nothing is inferred from a single payload hash.
    """
    need(len(before) == len(after) == len(before_media) == len(after_media) == 8 and
         policy_receipt["passed"] and len(policy_receipt["rows"]) == 72,
         "all actual full trees and independently validated actual actor calls")
    rewards = payloads = 0
    for c, (old, new, old_media, new_media) in enumerate(zip(before, after, before_media, after_media)):
        need(old["checkpoint_sha256"] == BASE and new["checkpoint_sha256"] == checkpoint_sha,
             "same frozen generator anchor and exact actual new controller checkpoint")
        need(set(old) == set(new), "complete equal record field sets")
        mutable = {"checkpoint_sha256", "policy_nodes", "leaves"}
        need({k:v for k,v in old.items() if k not in mutable} ==
             {k:v for k,v in new.items() if k not in mutable},
             "all generator states/payload descriptions/public graph/fees/inputs byte identities unchanged")
        need(len(old_media) == len(new_media) == len(new["payload_storage"]) == 76 and
             set(old_media) == set(new_media), "all76 actual canonical media members")
        for member in new["payload_storage"]:
            name = member["name"]
            need(type(old_media[name]) is bytes and old_media[name] == new_media[name] and
                 len(new_media[name]) == member["bytes"] and sha(new_media[name]) == member["sha256"],
                 "every complete actual raw media payload unchanged")
            payloads += 1
        need(len(old["policy_nodes"]) == len(new["policy_nodes"]) == 9, "all nine actual nodes")
        for n, (op, np) in enumerate(zip(old["policy_nodes"], new["policy_nodes"])):
            need(set(op) == set(np), "whole actual node field sets")
            allow = {"policy_f32_hex", "normalized_represented_probabilities", "integer_counts"}
            need({k:v for k,v in op.items() if k not in allow} ==
                 {k:v for k,v in np.items() if k not in allow},
                 "actor input state, public history, remaining budget and legal actions unchanged")
            observed = policy_receipt["rows"][9*c+n]
            need(np["policy_f32_hex"] == observed["policy_f32_hex"] and
                 np["integer_counts"] == observed["Hamilton16_counts"] and
                 np["normalized_represented_probabilities"] == observed["normalized_probability"],
                 "fresh whole-tree actor exactly replays actual cached-state actor")
        counts = leaf_counts(new["policy_nodes"])
        need(len(old["leaves"]) == len(new["leaves"]) == 73, "whole original canonical leaf catalog")
        for i, (ol, nl) in enumerate(zip(old["leaves"], new["leaves"])):
            need(set(ol) == set(nl) and {k:v for k,v in ol.items() if k != "count"} ==
                 {k:v for k,v in nl.items() if k != "count"} and nl["count"] == counts[i],
                 "every full leaf payoff/quality/fee/Q32 fixed; count freshly reconstructed")
            rewards += 1
    need(payloads == 608 and rewards == 584, "whole generator invariance, not early-only")
    return {"schema": "N8.dynamic-law-fixed-generator-guard.v1", "passed": True,
            "all608_complete_raw_payloads_byte_equal": True, "all584_leaf_Q32_exact": True,
            "all_states_public_graph_and_legal_menus_equal": True,
            "all72_actual_actor_calls_replayed": True, "changed_law_intentionally_allowed": True,
            "old_fixed_law_protocol_would_not_accept_this_change": True}

def actual_dynamic_gate(assessment, floors, baseline_fees, fresh_guard, edit, policy_receipt):
    """New explicit dynamic-law gate; original evaluator, floors, net payoff and radius.
    It intentionally does NOT claim the old frozen-policy/unchanged-count gate.
    """
    laws = ("continuous_q", "fine64_q", "legacy_hamilton16")
    need(len(floors) == 8 and all(len(x) == 4 for x in floors) and
         not assessment["domain_failures"] and not assessment["incomplete_paths"],
         "original full domain and completion")
    need(fresh_guard["passed"] and fresh_guard["all608_complete_raw_payloads_byte_equal"] and
         fresh_guard["all584_leaf_Q32_exact"] and edit["original_radius_pass"] and
         edit["all_generator_words_byte_exact"] and policy_receipt["passed"],
         "actual shared-controller realization plus independent complete generation")
    rows, fees = [], {}
    for law in laws:
        data = assessment["laws"][law]
        need(data["available"] and len(data["quality"]) == 32 and len(data["leaf_probabilities"]) == 8 and
             all(data["profiles"][p]["available"] for p in
                 ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")), "all original laws and profiles")
        seen = set()
        for row in data["quality"]:
            c, m = row["context"], row["modality"]
            need((c, m) not in seen and 0 <= c < 8 and 0 <= m < 4, "unique original quality coordinate")
            seen.add((c, m))
            q, floor = fraction(row["expected"]), fraction(floors[c][m])
            need(fraction(row["floor"]) == floor and fraction(row["margin"]) == q-floor,
                 "unchanged original exact kappa")
            rows.append({"law": law, "context": c, "mode": m, "quality": pair(q),
                         "kappa": pair(floor), "passed": q >= floor})
        cost = F(0)
        for masses in data["leaf_probabilities"]:
            need(len(masses) == 73 and sum(map(fraction, masses)) == 1, "all whole actual leaf mass")
            for i, mass in enumerate(masses):
                depth = 0 if i == 0 else 1 if (i-1) % 9 == 0 else 2
                cost += fraction(mass)*F((10, 15, 19)[depth], 64)/8
        fees[law] = cost
    all96 = len(rows) == 96 and all(r["passed"] for r in rows)
    cost_cap = all(fees[law] <= fraction(baseline_fees[law]) for law in laws)
    primary = assessment["laws"]["legacy_hamilton16"]["profiles"]
    return {"schema": "N8.explicit-dynamic-policy-eligibility.v1",
            "scientific_eligible": all96 and cost_cap, "original96_pass": all96,
            "actual_original_quality_rows": rows, "three_law_common_anchor_fee_cap_pass": cost_cap,
            "expected_fees": {law: pair(v) for law,v in fees.items()},
            "objectives": {p: primary[p]["interval"] for p in
                           ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")},
            "resource_is_expected_existing_fee_not_measured_wall_time": True,
            "counts_allowed_to_change_under_new_explicit_protocol": True,
            "old_fixed_policy_and_count_cell_gate_claimed": False,
            "public_graph_and_all_terminal_coordinates_fixed": True,
            "original_theta0_radius_unchanged": True, "test_time_targets_supplied": False,
            "global_optimum_claimed": False, "heldout_used": False, "automatic_adoption": False}
