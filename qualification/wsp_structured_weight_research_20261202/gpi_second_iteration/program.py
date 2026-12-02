"""One fixed second GPI proposal in Q147, followed by exact and source49 gates.

Research-only artifact creation. Parent is the complete frozen 0cc model; all
states use its value as floor. The target READ must beat every other legal
action. No candidate search, fresh data, neural training, or live adoption.
"""
from __future__ import annotations

import copy
from fractions import Fraction as F
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent
ANCHOR = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
CURRENT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
TERMINAL = (0, 4, 5)
MARGIN, SOLVER_GUARD = F(1, 2**30), F(1, 2**36)
START = (0.0, 0.0)
PHASE = "not_started"
PHASE_START = (0.0, 0.0)
WORK = {"solver_calls": 0, "objective_calls": 0, "objective_jacobian_calls": 0,
        "constraint_calls": 0, "constraint_jacobian_calls": 0, "solver_callbacks": 0,
        "states_loaded": 0, "old_score_argmax_checks": 0, "floor_action_equations": 0,
        "floor_edge_terms": 0, "current_value_equations": 0, "constraint_memberships": 0,
        "unique_constraints": 0, "target_comparisons": 0, "stored_exact_inner_checks": 0,
        "new_candidate_RN": {}, "new_candidate_argmax": 0, "new_policy_DP_states": 0,
        "new_policy_DP_edge_terms": 0, "new_gross_fee_edge_terms": 0,
        "baseline_RN_rows_recomputed": 0, "baseline_policy_value_DPs_recomputed": 0,
        "new_backbone_forwards": 0, "neural_backpropagations": 0,
        "neural_training_steps": 0, "new_worlds": 0, "live_model_mutations": 0}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def clock():
    return time.process_time(), time.monotonic()


def elapsed(start):
    return {"cpu_seconds": time.process_time() - start[0], "wall_seconds": time.monotonic() - start[1]}


def enter_phase(name):
    global PHASE, PHASE_START
    PHASE, PHASE_START = name, clock()
    signal.setitimer(signal.ITIMER_REAL, 60)


def guard():
    if time.process_time() - PHASE_START[0] >= 30 or time.monotonic() - PHASE_START[1] >= 60:
        raise TimeoutError("fixed phase budget exhausted: " + PHASE)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def read(spec):
    raw = Path(spec["path"]).read_bytes()
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "pinned input: " + spec["path"])
    return raw


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
    need(Path(path).read_bytes() == raw, "serialized evidence readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


def save_raw(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    need(Path(path).read_bytes() == raw, "raw evidence readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


def f64(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite scalar")
    return F.from_float(float(value))


def frac(value):
    return F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))


def pack(value):
    return {"numerator_hex": format(value.numerator, "x"), "denominator_hex": format(value.denominator, "x")}


def show(value):
    return {"exact": pack(value), "display": float(value)}


def word(value):
    return struct.unpack("<Q", struct.pack("<d", float(value)))[0]


def number(value):
    result = struct.unpack("<d", struct.pack("<Q", value))[0]
    need(math.isfinite(result), "finite captured score/hidden word")
    return result


def typed(value):
    if type(value) is float:
        return ["f64", f"{word(value):016x}"]
    if type(value) is list:
        return ["list", [typed(v) for v in value]]
    if type(value) is dict:
        return ["dict", [[k, typed(v)] for k, v in sorted(value.items())]]
    need(value is None or type(value) in (int, bool, str), "typed JSON tree")
    return [type(value).__name__, value]


def protected(model):
    target = copy.deepcopy(model)
    for j in range(3):
        target["network"]["w2"][j] = None
        target["network"]["b2"][j] = None
    return typed(target)


def heads(model):
    net = model["network"]
    need(len(net["w2"]) == len(net["b2"]) == 4 and all(len(row) == 48 for row in net["w2"]), "four affine heads")
    return [float(v) for j in range(4) for v in net["w2"][j] + [net["b2"][j]]]


def dot(a, b):
    return sum((x * y for x, y in zip(a, b) if x and y), F())


def action_value(world, state, action, values):
    if action in TERMINAL:
        return world["terminal"][state][action]
    links = world["edges"][state][action - 1]
    WORK["floor_edge_terms"] += len(links)
    return sum((p * (values[child] - fee) for p, child, fee in links), F())


def load_inputs(plan):
    raw = {key: read(value) for key, value in plan["inputs"].items()}
    owner = json.loads(raw["owner_result"])
    owner_plan = json.loads(raw["owner_protocol"])
    prior = json.loads(raw["exact_keep"])
    export = json.loads(raw["export_protocol"])
    stored = json.loads(raw["values"])["worlds"]
    attribution = json.loads(raw["attribution_result"])
    need(sha(raw["current_model"]) == CURRENT and raw["current_model"] == raw["recovery_candidate"] + b"\n", "original complete 0cc parent")
    need(owner["candidate"]["sha256"] == sha(raw["recovery_candidate"]) and owner["values"]["sha256"] == sha(raw["values"]), "owner candidate/vector receipt")
    need(owner["source"]["sha256"] == sha(raw["owner_source"]) and owner["protocol"]["sha256"] == sha(raw["owner_protocol"]), "owner source/protocol chain")
    need(owner_plan["reader"]["sha256"] == sha(raw["qualified_reader"]), "qualified source49 chain")
    need(owner["work"]["candidate_rn"]["full_rows_completed"] == 26064, "all current source49 readouts retained")
    need(attribution["status"] == "PASS" and attribution["candidate_sha256"] == CURRENT and
         attribution["work"]["states"] == 8688 and attribution["all_root_value_gross_fee_identities_exact"], "full exact current-policy attribution receipt")
    need(attribution["source"]["sha256"] == sha(raw["attribution_source"]) and
         attribution["protocol_sha256"] == sha(raw["attribution_protocol"]), "attribution implementation chain")
    with zipfile.ZipFile(io.BytesIO(raw["anchor_archive"])) as archive:
        anchor_raw = archive.read("ORIGINAL_KEEP.MODEL.json")
    need(sha(anchor_raw) == ANCHOR, "original cce6 anchor")
    anchor, current = json.loads(anchor_raw), json.loads(raw["current_model"])
    need(protected(anchor) == protected(current), "original protected domain remains frozen")
    anchor_all, current_all = heads(anchor), heads(current)
    need([word(x) for x in anchor_all[147:]] == [word(x) for x in current_all[147:]], "B49 equality")
    anchor_q, current_q = list(map(f64, anchor_all[:147])), list(map(f64, current_all[:147]))
    radius = dot(anchor_q, anchor_q) / 4
    current_distance = dot([b - a for a, b in zip(anchor_q, current_q)], [b - a for a, b in zip(anchor_q, current_q)])
    need(current_distance <= radius < 1 and max(map(abs, anchor_q)) < 2, "original anchor ball and source49 overflow envelope")
    need(radius == frac(owner["exact_radius_squared"]) and current_distance == frac(owner["exact_edit_squared"]), "historical exact radius identity")
    anchor_head_hash = sha(b"".join(struct.pack("<d", x) for x in anchor_all))
    records = {row["member"]: row for row in export["files"]}
    need(len(stored) == len(plan["worlds"]) == 16, "original sixteen worlds")
    worlds, offset = [], 0
    for index, (spec, prior_world) in enumerate(zip(plan["worlds"], stored)):
        guard()
        need(spec["world"] == prior_world["id"] and spec["name"] == owner_plan["archive_order"][index], "fixed archive order")
        data = read(spec)
        record = records["original/" + spec["name"]]
        need(sha(data) == record["sha256"] == prior_world["archive"]["sha256"], "archive/export/current-vector binding")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            need(len(names) == len(set(names)), "unique archive members")
            members = json.loads(archive.read("MEMBER_SHA256.json"))
            selected = {name: archive.read(name) for name in ("GRAPH.json", "BINDINGS.json", "ORIGINAL_H.f64le", "ORIGINAL_KEEP_scores.f64le", "ORIGINAL_KEEP_actions.i64le")}
        for name, content in selected.items():
            need(len(content) == members[name]["bytes"] and sha(content) == members[name]["sha256"], "complete selected member identity")
        graph, binding = json.loads(selected["GRAPH.json"]), json.loads(selected["BINDINGS.json"])
        n, root = len(graph["states"]), graph["initial"]
        need(n == spec["states"] == prior["world_state_counts"][index] and sorted(graph["order"]) == list(range(n)), "complete ordered graph")
        need(type(root) is int and 0 <= root < n, "root index")
        need(len(graph["edges"]) == len(graph["terminal"]) == len(graph["masks"]) == n, "aligned graph arrays")
        need(binding["metadata"]["ORIGINAL/KEEP"]["model_file"]["sha256"] == ANCHOR and
             binding["metadata"]["ORIGINAL/KEEP"]["model_identity"]["head_f64_le_sha256"] == anchor_head_hash, "graph model identity")
        for name in ("ORIGINAL_H.f64le", "ORIGINAL_KEEP_scores.f64le", "ORIGINAL_KEEP_actions.i64le"):
            need(sha(selected[name]) == binding["arrays"][name]["sha256"], "captured-array binding")
        need(len(selected["ORIGINAL_H.f64le"]) == 392 * n and len(selected["ORIGINAL_KEEP_scores.f64le"]) == 48 * n, "H49 and score6 shapes")
        masks = [sum(int(ok) << a for a, ok in enumerate(row)) for row in graph["masks"]]
        need(all(len(row) == 6 and all(type(x) is bool for x in row) for row in graph["masks"]) and all(mask & 1 for mask in masks), "legal action masks")
        hwords = [list(struct.unpack_from("<49Q", selected["ORIGINAL_H.f64le"], state * 392)) for state in range(n)]
        h = [[f64(number(v)) for v in row] for row in hwords]
        need(all(row[-1] == 1 and max(map(abs, row)) <= 1 for row in h), "same fixed hidden enclosure")
        scores = [list(struct.unpack_from("<6Q", selected["ORIGINAL_KEEP_scores.f64le"], state * 48)) for state in range(n)]
        keep = list(struct.unpack("<" + "q" * n, selected["ORIGINAL_KEEP_actions.i64le"]))
        current_actions = prior_world["candidate_actions"]
        need(keep == prior_world["keep_actions"] == prior["keep_actions"][offset:offset+n] and len(current_actions) == n, "two frozen action vectors")
        fields = {key: [frac(v) for v in prior_world[key]] for key in ("keep_values", "keep_gross", "keep_fees", "candidate_values", "candidate_gross", "candidate_fees")}
        need(all(len(v) == n for v in fields.values()), "complete exact vectors")
        need(fields["keep_values"] == [frac(v) for v in prior["keep_values"][offset:offset+n]], "original exact KEEP vector")
        need(all(v >= k for v, k in zip(fields["candidate_values"], fields["keep_values"])), "current full-state KEEP floor")
        for state in range(n):
            legal = [a for a in range(6) if masks[state] & (1 << a)]
            base_scores = [number(v) for v in scores[state]]
            need(max(legal, key=lambda a: (base_scores[a], -a)) == keep[state], "baseline captured first-index argmax")
            need(len(prior_world["candidate_q_words"][state]) == 3, "stored three Q readouts")
            base_scores[1:4] = [number(int(v, 16)) for v in prior_world["candidate_q_words"][state]]
            need(max(legal, key=lambda a: (base_scores[a], -a)) == current_actions[state], "current source49 action receipt")
            WORK["old_score_argmax_checks"] += 2
        rank = {state: i for i, state in enumerate(graph["order"])}
        edges = []
        for state, row in enumerate(graph["edges"]):
            need(len(row) == 3, "three continuation actions")
            converted = []
            for links in row:
                parsed = []
                for probability, child, fee in links:
                    pr, charge = f64(probability), f64(fee)
                    need(type(child) is int and 0 <= child < n and rank[child] > rank[state] and pr >= 0 and charge >= 0, "original nonnegative weighted DAG")
                    parsed.append((pr, child, charge))
                converted.append(parsed)
            edges.append(converted)
        terminal = [[f64(v) for v in row] for row in graph["terminal"]]
        need(all(len(row) == 6 for row in terminal), "terminal reward slots")
        worlds.append({"id": prior_world["id"], "n": n, "root": root, "order": graph["order"],
                       "archive": {"bytes": len(data), "sha256": sha(data)}, "graph_sha256": sha(selected["GRAPH.json"]),
                       "H_sha256": sha(selected["ORIGINAL_H.f64le"]), "masks": masks, "hwords": hwords, "h": h,
                       "scores": scores, "keep": keep, "current_actions": current_actions, "vectors": fields,
                       "edges": edges, "terminal": terminal})
        offset += n
        WORK["states_loaded"] += n
    need(offset == 8688, "full consumed development domain")
    return anchor, current, anchor_q, current_q, radius, worlds


def build_constraints(worlds, anchor_q, current_q, target):
    inflation, eta = (1 + F(1, 2**53)) ** 11, F(1, 2**1074)
    rows, memberships, seen, target_diagnostics = [], [], {}, None
    for w in worlds:
        w["safe"], w["witness"], w["cover"] = [], [], []
        floor = w["vectors"]["candidate_values"]
        for state in range(w["n"]):
            if state % 128 == 0:
                guard()
            legal = [a for a in range(6) if w["masks"][state] & (1 << a)]
            fixed = max((a for a in TERMINAL if a in legal), key=lambda a: (number(w["scores"][state][a]), -a))
            cover = sorted([fixed] + [a for a in (1, 2, 3) if a in legal])
            action_values = {a: action_value(w, state, a, floor) for a in legal}
            WORK["floor_action_equations"] += len(legal)
            need(action_values[w["current_actions"][state]] == floor[state], "exact current Bellman equation")
            WORK["current_value_equations"] += 1
            safe = [a for a in legal if action_values[a] >= floor[state]]
            is_target = w["id"] == target["world"] and state == target["state"]
            witness = target["action"] if is_target else w["current_actions"][state]
            need(witness in cover and witness in safe, "fixed witness is reachable-family and floor-safe")
            ordinary_unsafe = [a for a in cover if a not in safe]
            compared = [a for a in legal if a != witness] if is_target else ordinary_unsafe
            w["safe"].append(safe)
            w["witness"].append(witness)
            w["cover"].append(cover)
            if is_target:
                target_advantage = action_values[witness] - floor[state]
                need(w["current_actions"][state] == target["old_action"] == 1 and witness == 2,
                     "only prescribed WAIT to READ target")
                need(target_advantage == frac(target["exact_advantage"]) and target_advantage > 0,
                     "predeclared strict target advantage")
                need(action_values[1] == floor[state] and 1 in safe, "documented zero-step-safe-WAIT issue")
                target_diagnostics = {"world": w["id"], "state": state, "old_action": 1, "target_action": 2,
                    "strict_advantage": pack(target_advantage), "safe_actions": safe, "legal_actions": legal,
                    "all_other_legal_actions_forced_below_READ": compared, "zero_step_target_rows": []}

            def form(action):
                coefficients = [F()] * 147
                if action in (1, 2, 3):
                    offset = (action - 1) * 49
                    coefficients[offset:offset+49] = w["h"][state]
                    mean = dot(w["h"][state], current_q[offset:offset+49])
                    envelope_sum = sum((abs(h) * (abs(q) + 1) for h, q in zip(w["h"][state], anchor_q[offset:offset+49])), F())
                    error = (inflation - 1) * envelope_sum + 49 * eta * inflation
                    return coefficients, mean, error
                return coefficients, f64(number(w["scores"][state][action])), F()

            if not compared:
                continue
            wa, wm, we = form(witness)
            for other in compared:
                ba, bm, be = form(other)
                coefficients = tuple(a - b for a, b in zip(wa, ba))
                rhs = bm - wm + we + be + MARGIN
                key = (coefficients, rhs)
                if key not in seen:
                    seen[key] = len(rows)
                    rows.append({"a": coefficients, "inner": rhs})
                row_index = seen[key]
                membership = {"world": w["id"], "state": state, "witness": witness, "other": other,
                              "row": row_index, "reason": "TARGET_READ_BEATS_ALL_LEGAL" if is_target else "UNSAFE_BELOW_CURRENT_WITNESS"}
                memberships.append(membership)
                if is_target:
                    target_diagnostics["zero_step_target_rows"].append({"other": other, "row": row_index, "rhs": pack(rhs), "zero_step_violates": rhs > 0})
                    WORK["target_comparisons"] += 1
    need(target_diagnostics is not None and any(row["zero_step_violates"] for row in target_diagnostics["zero_step_target_rows"]),
         "target represented concretely: unchanged model must violate a forced READ comparison")
    WORK["constraint_memberships"], WORK["unique_constraints"] = len(memberships), len(rows)
    return rows, memberships, target_diagnostics


def evaluate_candidate(worlds, q_words, reader, out, target):
    summaries, proofs = [], []
    with (out / "VALIDATION_PROGRESS.private.jsonl").open("x") as stream, (out / "VALIDATION_RN_ROWS.private.bin").open("xb") as row_stream:
        for w in worlds:
            guard()
            actions, qrows = [], []
            for state in range(w["n"]):
                if state % 128 == 0:
                    guard()
                    stream.write(json.dumps({"world": w["id"], "phase": "RN", "completed_state_rows": state, "work": WORK}) + "\n")
                    stream.flush()
                    row_stream.flush()
                scores, row_words, raw_words = w["scores"][state].copy(), [], []
                for action in range(3):
                    result = reader.full_row_score(q_words[action*49:(action+1)*49], w["hwords"][state], WORK["new_candidate_RN"])
                    scores[action+1] = result
                    row_words.append(f"{result:016x}")
                    raw_words.append(result)
                actual = reader.first_index_argmax(scores, w["masks"][state])
                actions.append(actual)
                qrows.append(row_words)
                row_stream.write(struct.pack("<4Q", *raw_words, actual))
                WORK["new_candidate_argmax"] += 1
                need(actual in w["safe"][state], "actual source49 action below current value floor")
                if w["id"] == target["world"] and state == target["state"]:
                    need(actual == target["action"], "actual READ at fixed target")
            values, gross, fees = [F()] * w["n"], [F()] * w["n"], [F()] * w["n"]
            for index, state in enumerate(reversed(w["order"])):
                if index % 128 == 0:
                    guard()
                action = actions[state]
                if action in TERMINAL:
                    values[state] = gross[state] = w["terminal"][state][action]
                else:
                    links = w["edges"][state][action - 1]
                    values[state] = sum((p * (values[child] - fee) for p, child, fee in links), F())
                    gross[state] = sum((p * gross[child] for p, child, fee in links), F())
                    fees[state] = sum((p * (fee + fees[child]) for p, child, fee in links), F())
                    WORK["new_policy_DP_edge_terms"] += len(links)
                    WORK["new_gross_fee_edge_terms"] += 2 * len(links)
                need(values[state] == gross[state] - fees[state], "new exact gross minus fees")
                WORK["new_policy_DP_states"] += 1
            current_v, keep_v = w["vectors"]["candidate_values"], w["vectors"]["keep_values"]
            gain_current = [v - base for v, base in zip(values, current_v)]
            gain_keep = [v - base for v, base in zip(values, keep_v)]
            root = w["root"]
            summary = {"world": w["id"], "states": w["n"], "root": root,
                "candidate_root_value": show(values[root]), "candidate_root_gross": show(gross[root]), "candidate_root_fees": show(fees[root]),
                "relative_to_current": {"root_gain": show(gain_current[root]),
                    "root_gross_gain": show(gross[root] - w["vectors"]["candidate_gross"][root]),
                    "root_fee_gain": show(fees[root] - w["vectors"]["candidate_fees"][root]),
                    "negative_states": sum(x < 0 for x in gain_current), "positive_states": sum(x > 0 for x in gain_current),
                    "action_changes": sum(a != b for a, b in zip(actions, w["current_actions"]))},
                "relative_to_KEEP": {"root_gain": show(gain_keep[root]),
                    "root_gross_gain": show(gross[root] - w["vectors"]["keep_gross"][root]),
                    "root_fee_gain": show(fees[root] - w["vectors"]["keep_fees"][root]),
                    "negative_states": sum(x < 0 for x in gain_keep), "positive_states": sum(x > 0 for x in gain_keep),
                    "action_changes": sum(a != b for a, b in zip(actions, w["keep"]))}}
            summaries.append(summary)
            proof = {"world": w["id"], "archive": w["archive"], "graph_sha256": w["graph_sha256"], "H_sha256": w["H_sha256"],
                     "current_actions": w["current_actions"], "candidate_actions": actions,
                     "candidate_q_words": qrows, "safe_actions": w["safe"], "witness": w["witness"], "fixed_B_covers": w["cover"],
                     "floor": [pack(v) for v in current_v], "candidate_values": [pack(v) for v in values],
                     "candidate_gross": [pack(v) for v in gross], "candidate_fees": [pack(v) for v in fees]}
            proofs.append({"world": w["id"], **save(out / (w["id"] + ".VALUES.private.json"), proof)})
            save(out / (w["id"] + ".SUMMARY.json"), summary)
            stream.write(json.dumps({"world": w["id"], "phase": "WORLD_COMPLETE", "summary": summary, "work": WORK}) + "\n")
            stream.flush()
            row_stream.flush()
            print(json.dumps({"world": w["id"], "root_gain_vs_current": float(gain_current[root]),
                              "negative_states_vs_current": summary["relative_to_current"]["negative_states"]}), flush=True)
    target_summary = next(w for w in summaries if w["world"] == target["world"])
    passed = all(w["relative_to_current"]["negative_states"] == 0 for w in summaries) and frac(target_summary["relative_to_current"]["root_gain"]["exact"]) > 0
    return passed, summaries, proofs


def main():
    global START
    START = clock()
    plan_raw = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    plan = json.loads(plan_raw)
    need(sha(Path(__file__).read_bytes()) == plan["source"]["sha256"], "frozen source")
    need(plan["status"] == "FROZEN_AFTER_PARENT_SOURCE_REVIEW", "parent source-review gate")
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        need(os.environ.get(name) == "1", "single-thread numerical family")
    out = ROOT / "actual_v1"
    out.mkdir(exist_ok=False)
    signal.signal(signal.SIGALRM, lambda signum, frame: (_ for _ in ()).throw(TimeoutError("fixed phase wall budget: " + PHASE)))
    phases, diagnostics = {}, {}
    try:
        enter_phase("proposal_with_input_and_constraint_construction")
        import numpy as np
        import scipy
        from scipy.optimize import minimize
        need(np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0", "frozen dependencies")
        if hasattr(os, "sched_setaffinity"):
            os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        save(out / "CLAIM.json", {"source": plan["source"], "protocol_sha256": sha(plan_raw),
            "current_model_sha256": CURRENT, "anchor_model_sha256": ANCHOR,
            "classification": "Second GPI iteration using previously consumed development data only",
            "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
            "no_parameter_or_target_retuning": True, "live_adoption": False})
        anchor, current, anchor_q, current_q, radius, worlds = load_inputs(plan)
        rows, memberships, target_diagnostics = build_constraints(worlds, anchor_q, current_q, plan["target"])
        diagnostics["target"] = target_diagnostics
        guard()
        constraint_pin = save(out / "CONSTRAINTS.private.json", {
            "row_order": "first exact occurrence in frozen world/state/other-action order",
            "variable": "stored_candidate_Q minus complete frozen0cc_Q",
            "rounding_envelope_center": ANCHOR, "acceptance_ball_center": ANCHOR,
            "rows": [{"a": [pack(v) for v in row["a"]], "inner": pack(row["inner"])} for row in rows],
            "memberships": memberships, "strict_margin": pack(MARGIN), "numerical_guard": pack(SOLVER_GUARD),
            "original_anchor_radius_squared": pack(radius), "target": target_diagnostics})

        def upward(value):
            number = float(value)
            return math.nextafter(number, math.inf) if f64(number) < value else number

        A = np.asarray([[float(v) for v in row["a"]] for row in rows], dtype=np.float64)
        b = np.asarray([upward(row["inner"] + SOLVER_GUARD) for row in rows], dtype=np.float64)
        need(np.isfinite(A).all() and np.isfinite(b).all(), "finite QP data")
        need(all(f64(float(value)) == exact_value for row, exact_row in zip(A, rows) for value, exact_value in zip(row, exact_row["a"])), "exact coefficient cast")
        a_pin = save_raw(out / "A.f64le", A.astype("<f8", copy=False).tobytes())
        b_pin = save_raw(out / "B_SOLVER.f64le", b.astype("<f8", copy=False).tobytes())
        impossible = [i for i, row in enumerate(rows) if not any(row["a"]) and row["inner"] > 0]
        diagnostics["zero_step_negative_solver_rows"] = int(np.count_nonzero(b > 0))
        diagnostics["zero_step_min_solver_slack"] = float(np.min(-b))
        need(not impossible, "fixed witness branch contains exact contradictory zero row; no solver or retuning")
        print(json.dumps({"phase": "FROZEN_QP_BEFORE_SOLE_SOLVER", "constraints": len(rows), "memberships": len(memberships),
                          "target_comparisons": WORK["target_comparisons"], "constraints_sha256": constraint_pin["sha256"]}), flush=True)

        def objective(x):
            guard(); WORK["objective_calls"] += 1
            return 0.5 * float(x @ x)

        def objective_jacobian(x):
            guard(); WORK["objective_jacobian_calls"] += 1
            return x

        def constraint(x):
            guard(); WORK["constraint_calls"] += 1
            return A @ x - b

        def constraint_jacobian(x):
            guard(); WORK["constraint_jacobian_calls"] += 1
            return A

        def callback(x):
            guard(); WORK["solver_callbacks"] += 1

        solve_start = clock()
        WORK["solver_calls"] += 1
        solution = minimize(objective, np.zeros(147, dtype=np.float64), jac=objective_jacobian,
                            constraints=[{"type": "ineq", "fun": constraint, "jac": constraint_jacobian}],
                            method="SLSQP", callback=callback, options={"maxiter": 256, "ftol": 1e-12, "disp": False})
        diagnostics["solver_only_cost"] = elapsed(solve_start)
        proposal = np.asarray(solution.x, dtype=np.float64)
        multipliers = np.asarray(getattr(solution, "multipliers", []), dtype=np.float64)
        save_raw(out / "SOLVER_X.f64le", proposal.astype("<f8", copy=False).tobytes())
        save_raw(out / "SOLVER_LAMBDA.f64le", multipliers.astype("<f8", copy=False).tobytes())
        proposal_finite = bool(np.isfinite(proposal).all() and np.isfinite(multipliers).all())
        solver_record = {"success": bool(solution.success), "status": int(solution.status), "message": str(solution.message),
            "iterations": int(solution.nit), "finite": proposal_finite,
            "x": [float(v) for v in proposal] if proposal_finite else None,
            "multipliers": [float(v) for v in multipliers] if proposal_finite else None,
            "cost": diagnostics["solver_only_cost"], "work_after_solver": copy.deepcopy(WORK)}
        save(out / "SOLVER_PROPOSAL.private.json", solver_record)
        guard()
        phases[PHASE] = elapsed(PHASE_START)
        need(solution.success and proposal_finite and len(proposal) == 147, "sole fixed solver failed; retain proposal and return0cc")

        enter_phase("stored_exact_gates_and_all16_RN_DP_validation")
        current_all = heads(current)
        q = []
        for old, change in zip(current_all[:147], proposal):
            new = float(old + float(change))
            need(math.isfinite(new), "finite materialized coefficient")
            q.append(old if new == old else 0.0 if new == 0.0 else new)
        candidate = copy.deepcopy(current)
        for j in range(3):
            candidate["network"]["w2"][j] = q[j*49:j*49+48]
            candidate["network"]["b2"][j] = q[j*49+48]
        candidate_pin = save(out / "CANDIDATE.private.MODEL.json", candidate)
        parsed = json.loads((out / "CANDIDATE.private.MODEL.json").read_bytes())
        need([word(v) for v in heads(parsed)[:147]] == [word(v) for v in q], "all147 serialized words read back")
        need(protected(parsed) == protected(current) == protected(anchor) and
             [word(v) for v in heads(parsed)[147:]] == [word(v) for v in current_all[147:]], "full non-Q and B49 protection")
        qf = list(map(f64, q))
        step = [v - base for v, base in zip(qf, current_q)]
        anchor_delta = [v - base for v, base in zip(qf, anchor_q)]
        step_squared, anchor_distance = dot(step, step), dot(anchor_delta, anchor_delta)
        slacks = [dot(row["a"], step) - row["inner"] for row in rows]
        WORK["stored_exact_inner_checks"] = len(slacks)
        gate = {"step_center": CURRENT, "ball_center": ANCHOR,
            "step_squared": show(step_squared), "anchor_distance_squared": show(anchor_distance),
            "anchor_radius_squared": pack(radius), "anchor_squared_ratio": float(anchor_distance / radius),
            "inside_original_anchor_R0": anchor_distance <= radius,
            "negative_inner_rows": sum(v < 0 for v in slacks), "minimum_inner_slack": show(min(slacks)),
            "all147_serialized_words_verified": True, "protected_tree_and_B49": True,
            "changed_Q_words_vs_current": sum(word(a) != word(b) for a, b in zip(q, current_all[:147]))}
        save(out / "STORED_EXACT_GATES.json", gate)
        need(gate["inside_original_anchor_R0"] and gate["negative_inner_rows"] == 0,
             "stored candidate failed original-anchor ball or current-step INNER gate; return0cc without projection/retry")
        if len(multipliers) == len(rows) and all(float(v) >= 0 for v in multipliers):
            lambdas = [f64(float(v)) for v in multipliers]
            at, linear = [F()] * 147, F()
            for row, lam in zip(rows, lambdas):
                if lam:
                    linear += row["inner"] * lam
                    for j, value in enumerate(row["a"]):
                        if value:
                            at[j] += value * lam
            dual, primal = linear - dot(at, at) / 2, step_squared / 2
            need(primal >= dual, "valid exact weak duality for current-step INNER branch")
            diagnostics["step_inner_weak_duality"] = {"primal": show(primal), "dual": show(dual), "gap": show(primal - dual),
                "scope": "minimum step norm for fixed current-value witnesses and forced target, not global NDU optimum"}
        else:
            diagnostics["step_inner_weak_duality"] = {"status": "UNAVAILABLE_NONNEGATIVE_MULTIPLIER_CONDITION_NOT_MET", "no_multiplier_projection": True}
        guard()
        source_spec = plan["inputs"]["qualified_reader"]
        need(sha(Path(source_spec["path"]).read_bytes()) == source_spec["sha256"], "source49 unchanged before validation")
        module_spec = importlib.util.spec_from_file_location("gpi2_qualified_source49", source_spec["path"])
        reader = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(reader)
        passed, summaries, values_pins = evaluate_candidate(worlds, [word(v) for v in q], reader, out, plan["target"])
        guard()
        phases[PHASE] = elapsed(PHASE_START)
        result = {"schema": "hepta.gpi_second_iteration.fixed_dev.v1", "status": "PASS" if passed else "REJECTED_ENDPOINT_KEEP_CURRENT",
            "source": plan["source"], "protocol_sha256": sha(plan_raw), "anchor_sha256": ANCHOR,
            "parent_sha256": CURRENT, "candidate": candidate_pin, "constraints": constraint_pin, "A": a_pin, "b_solver": b_pin,
            "stored_exact_gates": gate, "target": target_diagnostics, "diagnostics": diagnostics,
            "worlds": summaries, "values_files": values_pins, "work": WORK, "phase_costs": phases,
            "negative_states_vs_current": sum(w["relative_to_current"]["negative_states"] for w in summaries),
            "positive_states_vs_current": sum(w["relative_to_current"]["positive_states"] for w in summaries),
            "positive_roots_vs_current": sum(frac(w["relative_to_current"]["root_gain"]["exact"]) > 0 for w in summaries),
            "research_output": "VALIDATED_CANDIDATE_NO_LIVE_ADOPTION" if passed else "UNCHANGED_CURRENT0cc",
            "scope": ["Second GPI iteration on the same previously consumed16 development graphs; no fresh128 data.",
                "Original0cc parent retained in full; every state uses V_0cc floor, including36 previously root-unreachable repairs.",
                "Ordinary safe actions may change while preserving their full current state value; no blind off-path deletion.",
                "Target READ is forced above every legal competitor including safe WAIT; root improvement still independently required.",
                "Objective uses step from0cc; hard norm gate and source49 rounding enclosure use original cce6 anchor.",
                "Analytic objective and constraint derivatives are used; no neural-backbone backpropagation.",
                "B terminal score words and hidden capture are fixed; original nonnegative dyadic edges are not renormalized.",
                "No global NDU optimality, minimum weight support, real-market generalization or live deployment claim."]}
        save(out / "RESULT.json", result)
        print(json.dumps({"status": result["status"], "candidate_sha256": candidate_pin["sha256"],
                          "result_sha256": pin(out / "RESULT.json")["sha256"], "phase_costs": phases}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        phases.setdefault(PHASE, elapsed(PHASE_START))
        save(out / "FAILURE.json", {"status": "REJECTED_OR_INCOMPLETE_KEEP_FULL_CURRENT0cc_NO_RETRY",
            "type": type(error).__name__, "message": str(error), "phase": PHASE, "phase_costs": phases,
            "work": WORK, "diagnostics": diagnostics, "current_model_unchanged": CURRENT})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "COMPLETE_COST.json", {**elapsed(START), "phase_costs": phases,
            "maximum_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope": "whole source owner, including failed/completed artifact serialization; external waited receipt separate"})


if __name__ == "__main__":
    main()
