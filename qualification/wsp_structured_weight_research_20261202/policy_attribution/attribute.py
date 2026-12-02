"""Fixed-candidate finite-DAG performance-difference attribution.

Checks stored local Bellman equations and propagates exact forward occupancies.
Does not evaluate a neural model, rerun source49 dots, solve policy value DPs,
train, edit parameters, search candidates, or read the separate fresh128 data.
"""
from __future__ import annotations

import copy
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
PARENT_SHA = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
CANDIDATE_SHA = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
ACTION = ("STOP", "WAIT", "READ", "REPAIR", "TERMINAL_4", "TERMINAL_5")
TERMINAL = (0, 4, 5)
START = (0.0, 0.0)
WORK = {"worlds": 0, "states": 0, "bound_archive_bytes": 0,
        "graph_edge_records_validated": 0, "stored_argmax_checks": 0,
        "policy_local_value_equations": 0, "policy_local_gross_equations": 0,
        "policy_local_fee_equations": 0, "local_operator_edge_terms": 0,
        "state_difference_equations": 0, "forward_occupancy_passes": 0,
        "forward_occupancy_edges_examined": 0, "positive_occupancy_multiplications": 0,
        "root_value_PDI_identities": 0, "root_gross_PDI_identities": 0,
        "root_fee_PDI_identities": 0, "root_occupancy_reward_identities": 0,
        "single_flip_revert_formulas": 0, "new_model_forwards": 0,
        "new_source49_dot_rows": 0, "new_policy_value_DP_solves": 0,
        "new_worlds": 0, "neural_training_steps": 0, "parameter_edits": 0}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def read(spec):
    raw = Path(spec["path"]).read_bytes()
    require(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "input pin: " + spec["path"])
    return raw


def frac(value):
    require(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}, "exact fraction schema")
    denominator = int(value["denominator_hex"], 16)
    require(denominator > 0, "positive exact denominator")
    return F(int(value["numerator_hex"], 16), denominator)


def packed(value):
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}


def show(value):
    return {"exact": packed(value), "display": float(value)}


def scalar(value):
    require(type(value) in (int, float) and math.isfinite(value), "finite scalar")
    return F.from_float(float(value))


def word(value):
    return struct.unpack("<Q", struct.pack("<d", float(value)))[0]


def number(value):
    x = struct.unpack("<d", struct.pack("<Q", value))[0]
    require(math.isfinite(x), "finite stored readout word")
    return x


def typed(value):
    if type(value) is float:
        return ["f64", f"{word(value):016x}"]
    if type(value) is list:
        return ["list", [typed(x) for x in value]]
    if type(value) is dict:
        return ["dict", [[k, typed(v)] for k, v in sorted(value.items())]]
    require(value is None or type(value) in (int, str, bool), "JSON typed tree")
    return [type(value).__name__, value]


def protected(model):
    target = copy.deepcopy(model)
    for row in range(3):
        target["network"]["w2"][row] = None
        target["network"]["b2"][row] = None
    return typed(target)


def head(model):
    network = model["network"]
    require(len(network["w2"]) == len(network["b2"]) == 4, "four readouts")
    require(all(len(row) == 48 for row in network["w2"]), "48 hidden units")
    return [float(x) for j in range(4) for x in network["w2"][j] + [network["b2"][j]]]


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as handle:
        handle.write(raw)
    require(Path(path).read_bytes() == raw, "evidence readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


def clock():
    return time.process_time(), time.monotonic()


def cost(start):
    return {"cpu_seconds": time.process_time() - start[0],
            "wall_seconds": time.monotonic() - start[1]}


def guard():
    require(time.process_time() - START[0] < 30 and time.monotonic() - START[1] < 60,
            "fixed 30 CPU / 60 wall second budget exhausted")


def sign(value):
    return "positive" if value > 0 else "negative" if value < 0 else "zero"


def blank_group():
    return {"states": 0, "reachable_states": 0, "flips": 0,
            "advantage_positive_states": 0, "advantage_negative_states": 0,
            "advantage_zero_states": 0, "occupancy": F(), "value_contribution": F(),
            "positive_value_contribution": F(), "negative_value_contribution": F(),
            "gross_contribution": F(), "fee_contribution": F()}


def add_group(groups, key, occupancy, advantage, gross_advantage, fee_advantage, flip):
    row = groups.setdefault(key, blank_group())
    row["states"] += 1
    row["reachable_states"] += int(occupancy > 0)
    row["flips"] += int(flip)
    row["advantage_" + sign(advantage) + "_states"] += 1
    row["occupancy"] += occupancy
    contribution = occupancy * advantage
    row["value_contribution"] += contribution
    if contribution > 0:
        row["positive_value_contribution"] += contribution
    elif contribution < 0:
        row["negative_value_contribution"] += contribution
    row["gross_contribution"] += occupancy * gross_advantage
    row["fee_contribution"] += occupancy * fee_advantage


def serial_groups(groups):
    return {key: {k: show(v) if isinstance(v, F) else v for k, v in row.items()}
            for key, row in sorted(groups.items())}


def main():
    global START
    START = clock()
    protocol_raw = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    plan = json.loads(protocol_raw)
    require(sha(Path(__file__).read_bytes()) == plan["source"]["sha256"], "frozen source")
    require(plan["budget_cpu_seconds"] == 30 and plan["budget_wall_seconds"] == 60, "frozen budgets")
    out = ROOT / "actual_v1"
    out.mkdir(exist_ok=False)
    save(out / "CLAIM.json", {"protocol_sha256": sha(protocol_raw), "source": plan["source"],
                              "candidate_sha256": CANDIDATE_SHA, "new_candidate_or_training": False,
                              "selection": "all sixteen original adapted development graphs; all states; all flips"})
    signal.signal(signal.SIGALRM, lambda signum, frame: (_ for _ in ()).throw(TimeoutError("fixed wall budget")))
    signal.setitimer(signal.ITIMER_REAL, 60)
    completed, all_flips, root_unreachable_flips, file_pins = [], [], [], []
    costs = {}
    try:
        prep = clock()
        inputs = {name: read(spec) for name, spec in plan["inputs"].items()}
        owner = json.loads(inputs["owner_result"])
        owner_plan = json.loads(inputs["owner_protocol"])
        peer = json.loads(inputs["independent_peer"])
        values = json.loads(inputs["values"])["worlds"]
        prior = json.loads(inputs["exact_keep"])
        export = json.loads(inputs["export_protocol"])
        require(owner["source"]["sha256"] == sha(inputs["owner_source"]), "owner source chain")
        require(owner["protocol"]["sha256"] == sha(inputs["owner_protocol"]), "owner protocol chain")
        require(owner["values"]["sha256"] == sha(inputs["values"]), "owner exact vectors")
        require(owner["candidate"]["sha256"] == sha(inputs["recovery_candidate"]), "owner stored candidate")
        require(inputs["candidate"] == inputs["recovery_candidate"] + b"\n", "old full model restored by only trailing LF")
        require(sha(inputs["candidate"]) == CANDIDATE_SHA, "original frozen candidate identity")
        require(owner_plan["reader"]["sha256"] == sha(inputs["qualified_reader_source"]), "source49 profile chain")
        require(owner["work"]["baseline_rn"]["full_rows_completed"] == 26064 and
                owner["work"]["candidate_rn"]["full_rows_completed"] == 26064, "complete stored source49 receipts")
        require(peer["status"] == "PASS" and peer["original_candidate_sha256"] == CANDIDATE_SHA,
                "independent exact candidate peer")
        require(peer["source_sha256"] == sha(inputs["independent_peer_source"]), "peer source chain")
        require(peer["protocol_sha256"] == sha(inputs["independent_peer_protocol"]), "peer protocol chain")
        with zipfile.ZipFile(io.BytesIO(inputs["parent_archive"])) as archive:
            parent_raw = archive.read("ORIGINAL_KEEP.MODEL.json")
        require(sha(parent_raw) == PARENT_SHA, "parent full checkpoint identity")
        parent, candidate = json.loads(parent_raw), json.loads(inputs["candidate"])
        require(protected(parent) == protected(candidate), "typed protected tree")
        old, new = head(parent), head(candidate)
        require([word(x) for x in old[147:]] == [word(x) for x in new[147:]], "fixed B49")
        old_head_hash = sha(b"".join(struct.pack("<d", x) for x in old))
        radius = sum((scalar(x) ** 2 for x in old[:147]), F()) / 4
        edit = sum(((scalar(b) - scalar(a)) ** 2 for a, b in zip(old[:147], new[:147])), F())
        require(edit <= radius and edit == frac(owner["exact_edit_squared"]) and
                radius == frac(owner["exact_radius_squared"]), "original R0")
        require(sum(word(a) != word(b) for a, b in zip(old[:147], new[:147])) == 147,
                "fixed candidate 147 changed words")
        require(len(values) == len(plan["worlds"]) == 16, "exact sixteen worlds")
        records = {row["member"]: row for row in export["files"]}
        costs["core_input_binding"] = cost(prep)
        aggregate = {kind: {} for kind in ("candidate_action", "action_class", "transition", "advantage_sign", "reachability")}
        offset = 0
        for index, (spec, stored) in enumerate(zip(plan["worlds"], values)):
            guard()
            world_started = clock()
            world = stored["id"]
            require(world == spec["world"] and spec["name"] == owner_plan["archive_order"][index], "frozen world order")
            record = records["original/" + spec["name"]]
            archive_raw = read(spec)
            require(len(archive_raw) == record["bytes"] == stored["archive"]["bytes"] and
                    sha(archive_raw) == record["sha256"] == stored["archive"]["sha256"], "archive/export/vector binding")
            WORK["bound_archive_bytes"] += len(archive_raw)
            with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
                names = archive.namelist()
                require(len(names) == len(set(names)), "unique archive member names")
                members = json.loads(archive.read("MEMBER_SHA256.json"))
                selected = {name: archive.read(name) for name in (
                    "GRAPH.json", "BINDINGS.json", "ORIGINAL_H.f64le",
                    "ORIGINAL_KEEP_scores.f64le", "ORIGINAL_KEEP_actions.i64le")}
            for name, raw in selected.items():
                require(len(raw) == members[name]["bytes"] and sha(raw) == members[name]["sha256"], "selected member identity")
            graph = json.loads(selected["GRAPH.json"])
            binding = json.loads(selected["BINDINGS.json"])
            n = len(graph["states"])
            require(n == prior["world_state_counts"][index] == spec["states"], "world state count")
            require(sorted(graph["order"]) == list(range(n)), "complete acyclic order")
            require(len(graph["edges"]) == len(graph["terminal"]) == len(graph["masks"]) == len(graph["keys"]) == n,
                    "complete state-aligned graph arrays")
            require(type(graph["initial"]) is int and 0 <= graph["initial"] < n, "root index")
            root = graph["initial"]
            rank = {state: order for order, state in enumerate(graph["order"])}
            keep_meta = binding["metadata"]["ORIGINAL/KEEP"]
            require(keep_meta["model_file"]["sha256"] == PARENT_SHA and
                    keep_meta["model_identity"]["head_f64_le_sha256"] == old_head_hash, "graph parent/full-head identity")
            for name in ("ORIGINAL_H.f64le", "ORIGINAL_KEEP_scores.f64le", "ORIGINAL_KEEP_actions.i64le"):
                require(sha(selected[name]) == binding["arrays"][name]["sha256"], "capture-array binding")
            require(binding["arrays"]["ORIGINAL_H.f64le"]["shape"] == [n, 49] and
                    len(selected["ORIGINAL_H.f64le"]) == n * 392, "fixed hidden domain")
            require(len(selected["ORIGINAL_KEEP_scores.f64le"]) == n * 48, "six captured score words")
            keep = list(struct.unpack("<" + "q" * n, selected["ORIGINAL_KEEP_actions.i64le"]))
            pi = stored["candidate_actions"]
            require(keep == stored["keep_actions"] == prior["keep_actions"][offset:offset + n] and len(pi) == n,
                    "stored policies and exact KEEP identity")
            vector_names = ("keep_values", "candidate_values", "keep_gross", "candidate_gross", "keep_fees", "candidate_fees")
            vectors = {name: [frac(x) for x in stored[name]] for name in vector_names}
            require(all(len(v) == n for v in vectors.values()) and len(stored["candidate_q_words"]) == n,
                    "complete exact vector shapes")
            require(vectors["keep_values"] == [frac(x) for x in prior["keep_values"][offset:offset + n]], "original exact KEEP values")
            masks = graph["masks"]
            edges = []
            mass_errors = []
            for state, row in enumerate(graph["edges"]):
                require(len(row) == 3 and len(masks[state]) == 6 and all(type(x) is bool for x in masks[state]), "three continuation / six action layout")
                action_edges = []
                for action, links in enumerate(row, start=1):
                    parsed = []
                    for probability, child, fee in links:
                        pr, charge = scalar(probability), scalar(fee)
                        require(type(child) is int and 0 <= child < n and rank[child] > rank[state], "strict DAG edge order")
                        require(pr >= 0 and charge >= 0, "nonnegative original edge weights and fees")
                        parsed.append((pr, child, charge))
                        WORK["graph_edge_records_validated"] += 1
                    action_edges.append(parsed)
                    if masks[state][action]:
                        mass_errors.append(sum((p for p, _, _ in parsed), F()) - 1)
                edges.append(action_edges)
            terminals = [[scalar(x) for x in row] for row in graph["terminal"]]
            require(all(len(row) == 6 for row in terminals), "six terminal slots")
            for state in range(n):
                legal = [a for a, allowed in enumerate(masks[state]) if allowed]
                require(legal and keep[state] in legal and pi[state] in legal, "stored legal policies")
                scores = [number(x) for x in struct.unpack_from("<6Q", selected["ORIGINAL_KEEP_scores.f64le"], state * 48)]
                require(max(legal, key=lambda a: (scores[a], -a)) == keep[state], "captured KEEP first-index argmax")
                require(len(stored["candidate_q_words"][state]) == 3, "three source49 Q readouts")
                scores[1:4] = [number(int(x, 16)) for x in stored["candidate_q_words"][state]]
                require(max(legal, key=lambda a: (scores[a], -a)) == pi[state], "stored source49 candidate first-index argmax")
                WORK["stored_argmax_checks"] += 2

            def operator(state, action, vs, gs, cs):
                if action in TERMINAL:
                    return terminals[state][action], terminals[state][action], F()
                links = edges[state][action - 1]
                WORK["local_operator_edge_terms"] += 3 * len(links)
                return (sum((p * (vs[c] - fee) for p, c, fee in links), F()),
                        sum((p * gs[c] for p, c, fee in links), F()),
                        sum((p * (fee + cs[c]) for p, c, fee in links), F()))

            k_v, c_v = vectors["keep_values"], vectors["candidate_values"]
            k_g, c_g = vectors["keep_gross"], vectors["candidate_gross"]
            k_c, c_c = vectors["keep_fees"], vectors["candidate_fees"]
            delta = [b - a for a, b in zip(k_v, c_v)]
            dg = [b - a for a, b in zip(k_g, c_g)]
            dc = [b - a for a, b in zip(k_c, c_c)]
            advantages, gross_advantages, fee_advantages, downstream, revert_advantages = [], [], [], [], []
            for state in range(n):
                if state % 128 == 0:
                    guard()
                for actions, vs, gs, cs in ((keep, k_v, k_g, k_c), (pi, c_v, c_g, c_c)):
                    evaluated = operator(state, actions[state], vs, gs, cs)
                    require(evaluated == (vs[state], gs[state], cs[state]) and vs[state] == gs[state] - cs[state],
                            "all stored local value/gross/fee Bellman equations")
                    WORK["policy_local_value_equations"] += 1
                    WORK["policy_local_gross_equations"] += 1
                    WORK["policy_local_fee_equations"] += 1
                av, ag, ac = operator(state, pi[state], k_v, k_g, k_c)
                av -= k_v[state]
                ag -= k_g[state]
                ac -= k_c[state]
                require(av == ag - ac, "local value/gross/fee advantage decomposition")
                future = F() if pi[state] in TERMINAL else sum((p * delta[c] for p, c, fee in edges[state][pi[state] - 1]), F())
                require(delta[state] == av + future and delta[state] == dg[state] - dc[state], "all-state difference identity")
                if keep[state] == pi[state]:
                    require(av == ag == ac == 0, "unchanged action exact zero advantage")
                rollback = operator(state, keep[state], c_v, c_g, c_c)[0] - c_v[state]
                advantages.append(av)
                gross_advantages.append(ag)
                fee_advantages.append(ac)
                downstream.append(future)
                revert_advantages.append(rollback)
                WORK["state_difference_equations"] += 1

            def occupancy(actions):
                weights = [F()] * n
                weights[root] = F(1)
                for state in graph["order"]:
                    if actions[state] not in TERMINAL:
                        links = edges[state][actions[state] - 1]
                        WORK["forward_occupancy_edges_examined"] += len(links)
                        if weights[state]:
                            for pr, child, fee in links:
                                weights[child] += weights[state] * pr
                                WORK["positive_occupancy_multiplications"] += 1
                require(all(w >= 0 for w in weights), "positive weighted occupancy")
                WORK["forward_occupancy_passes"] += 1
                return weights

            wc, wk = occupancy(pi), occupancy(keep)
            terms = [w * a for w, a in zip(wc, advantages)]
            gterms = [w * a for w, a in zip(wc, gross_advantages)]
            cterms = [w * a for w, a in zip(wc, fee_advantages)]
            require(sum(terms, F()) == delta[root], "exact root performance-difference identity")
            require(sum(gterms, F()) == dg[root] and sum(cterms, F()) == dc[root], "exact gross and fee PDI")
            require(sum(terms, F()) == sum(gterms, F()) - sum(cterms, F()), "root gross minus fee PDI")
            WORK["root_value_PDI_identities"] += 1
            WORK["root_gross_PDI_identities"] += 1
            WORK["root_fee_PDI_identities"] += 1
            occupancy_summary = {}
            for kind, actions, weights, gross, fees in (("KEEP", keep, wk, k_g, k_c), ("CANDIDATE", pi, wc, c_g, c_c)):
                terminal_mass = sum((weights[s] for s in range(n) if actions[s] in TERMINAL), F())
                terminal_reward = sum((weights[s] * terminals[s][actions[s]] for s in range(n) if actions[s] in TERMINAL), F())
                edge_fees = sum((weights[s] * p * fee for s in range(n) if actions[s] not in TERMINAL
                                 for p, child, fee in edges[s][actions[s] - 1]), F())
                require(terminal_reward == gross[root] and edge_fees == fees[root], "root occupancy/gross/fee accounting")
                occupancy_summary[kind] = {"positive_states": sum(w > 0 for w in weights),
                    "decision_mass": show(sum(weights, F())), "terminal_mass": show(terminal_mass),
                    "terminal_mass_minus_one": show(terminal_mass - 1),
                    "gross_from_terminal_occupancy": show(terminal_reward), "fees_from_edge_occupancy": show(edge_fees)}
                WORK["root_occupancy_reward_identities"] += 2

            grouped = {kind: {} for kind in aggregate}
            flipped = [s for s in range(n) if keep[s] != pi[s]]
            negative_states = [s for s, value in enumerate(advantages) if value < 0]
            private_rows = []
            for state in range(n):
                av, ag, ac = advantages[state], gross_advantages[state], fee_advantages[state]
                flip = keep[state] != pi[state]
                keys = {"candidate_action": ACTION[pi[state]],
                        "action_class": "TERMINAL" if pi[state] in TERMINAL else ACTION[pi[state]],
                        "transition": ACTION[keep[state]] + "->" + ACTION[pi[state]],
                        "advantage_sign": sign(av),
                        "reachability": "CANDIDATE_ROOT_REACHABLE" if wc[state] else "CANDIDATE_ROOT_UNREACHABLE"}
                for kind, key in keys.items():
                    add_group(grouped[kind], key, wc[state], av, ag, ac, flip)
                    add_group(aggregate[kind], key, wc[state], av, ag, ac, flip)
                record = {"state": state, "keep_action": keep[state], "candidate_action": pi[state],
                          "candidate_occupancy": packed(wc[state]), "keep_occupancy": packed(wk[state]),
                          "local_advantage": packed(av), "local_gross_advantage": packed(ag),
                          "local_fee_advantage": packed(ac), "value_contribution": packed(terms[state]),
                          "gross_contribution": packed(gterms[state]), "fee_contribution": packed(cterms[state]),
                          "state_value_gain": packed(delta[state]), "downstream_compensation": packed(downstream[state]),
                          "keep_under_candidate_advantage": packed(revert_advantages[state])}
                if flip:
                    impact = wc[state] * revert_advantages[state]
                    record.update({"single_state_revert_root_delta": packed(impact),
                                   "state_context": graph["states"][state]})
                    public_flip = {"world": world, "state": state, "keep_action": ACTION[keep[state]],
                                   "candidate_action": ACTION[pi[state]], "candidate_root_reachable": bool(wc[state]),
                                   "keep_root_reachable": bool(wk[state]), "local_advantage_sign": sign(av),
                                   "state_gain_sign": sign(delta[state]), "PDI_contribution_sign": sign(terms[state]),
                                   "single_state_revert_root_delta_sign": sign(impact),
                                   "all_state_value_preserving_revert_condition": revert_advantages[state] == 0}
                    all_flips.append(public_flip)
                    if not wc[state]:
                        root_unreachable_flips.append({"world": world, "state": state})
                    WORK["single_flip_revert_formulas"] += 1
                private_rows.append(record)
            for kind, groups in grouped.items():
                require(sum((r["value_contribution"] for r in groups.values()), F()) == delta[root], "all group partitions sum to root delta")
            require(sum((terms[s] for s in flipped), F()) == delta[root], "all root gain assigned to changed decisions")
            require(sum((max(F(), x) for x in terms), F()) + sum((min(F(), x) for x in terms), F()) == delta[root],
                    "positive/negative contribution partition")
            expected = owner["worlds"][index]
            require(delta[root] == frac(expected["root_gain"]) and len(flipped) == expected["action_changes"], "owner root and flip summaries")
            require(sum(v > 0 for v in delta) == expected["positive_states"] and
                    sum(v < 0 for v in delta) == expected["negative_states"], "owner all-state summaries")
            summary = {"world": world, "states": n, "root": root, "root_gain": show(delta[root]),
                "root_gross_gain": show(dg[root]), "root_fee_gain": show(dc[root]),
                "KEEP_root": {"value": show(k_v[root]), "gross": show(k_g[root]), "fees": show(k_c[root])},
                "candidate_root": {"value": show(c_v[root]), "gross": show(c_g[root]), "fees": show(c_c[root])},
                "PDI_residual": packed(sum(terms, F()) - delta[root]),
                "positive_PDI_total": show(sum((x for x in terms if x > 0), F())),
                "negative_PDI_total": show(sum((x for x in terms if x < 0), F())),
                "flips": len(flipped), "candidate_root_reachable_flips": sum(wc[s] > 0 for s in flipped),
                "candidate_root_unreachable_flip_states": [s for s in flipped if not wc[s]],
                "keep_root_unreachable_flip_states": [s for s in flipped if not wk[s]],
                "all_local_negative_advantage_states": len(negative_states),
                "root_reachable_local_negative_advantage_states": sum(wc[s] > 0 for s in negative_states),
                "local_negative_with_nonnegative_state_gain": sum(delta[s] >= 0 for s in negative_states),
                "value_preserving_revert_flip_states": [s for s in flipped if revert_advantages[s] == 0],
                "single_revert_harmful_reachable_flip_states": [s for s in flipped if wc[s] * revert_advantages[s] < 0],
                "single_revert_helpful_reachable_flip_states": [s for s in flipped if wc[s] * revert_advantages[s] > 0],
                "unmodified_edge_mass_policy": "exact stored positive dyadics, never normalized",
                "legal_continuation_rows_with_mass_not_one": sum(x != 0 for x in mass_errors),
                "maximum_legal_continuation_mass_error": show(max(map(abs, mass_errors), default=F())),
                "occupancy": occupancy_summary, "groups": {k: serial_groups(g) for k, g in grouped.items()},
                "model_action_source": "Pinned existing source49 RN score words and first-index argmax; no exact-real score substitution",
                "cost": cost(world_started)}
            proof = {"world": world, "archive": {k: spec[k] for k in ("bytes", "sha256")},
                     "graph_sha256": sha(selected["GRAPH.json"]), "hidden_sha256": sha(selected["ORIGINAL_H.f64le"]),
                     "original_state_order_sha256": graph["state_order_sha256"],
                     "source49_receipt": plan["inputs"]["owner_result"], "root": root, "states": private_rows}
            filename = world + ".ATTRIBUTION.private.json"
            file_pins.append({"name": filename, **save(out / filename, proof)})
            save(out / (world + ".SUMMARY.json"), summary)
            completed.append(summary)
            offset += n
            WORK["worlds"] += 1
            WORK["states"] += n
            print(json.dumps({"world": world, "root_gain": float(delta[root]), "PDI_residual_exact_zero": True,
                              "flips": len(flipped), "reachable_flips": summary["candidate_root_reachable_flips"],
                              "negative_advantages": len(negative_states)}), flush=True)
        require(offset == 8688 and len(all_flips) == 42, "fixed complete original domain")
        require(len(completed) == 16, "complete root coverage")
        total_delta = sum((frac(w["root_gain"]["exact"]) for w in completed), F())
        for kind, groups in aggregate.items():
            require(sum((r["value_contribution"] for r in groups.values()), F()) == total_delta,
                    "aggregate partition is a sum of roots, not a probability-normalized score")
        guard()
        save(out / "ALL_42_FLIP_REACHABILITY.json", {"rows": all_flips,
             "state_metadata_excluded": True, "root_unreachable": root_unreachable_flips,
             "scope": "Identifiers, action labels and signs only; numeric per-state values and contexts remain private."})
        result = {"schema": "hepta.fixed_policy_performance_difference_attribution.v1", "status": "PASS",
            "source": plan["source"], "protocol_sha256": sha(protocol_raw), "candidate_sha256": CANDIDATE_SHA,
            "parent_sha256": PARENT_SHA, "worlds": completed,
            "sum_of_sixteen_root_gains": show(total_delta),
            "mean_of_sixteen_root_gains_descriptive_only": show(total_delta / 16),
            "aggregate_groups": {k: serial_groups(g) for k, g in aggregate.items()},
            "total_flips": len(all_flips), "candidate_root_reachable_flips": sum(r["candidate_root_reachable"] for r in all_flips),
            "candidate_root_unreachable_flips": root_unreachable_flips,
            "positive_roots": sum(frac(w["root_gain"]["exact"]) > 0 for w in completed),
            "negative_roots": sum(frac(w["root_gain"]["exact"]) < 0 for w in completed),
            "negative_local_advantage_states": sum(w["all_local_negative_advantage_states"] for w in completed),
            "reachable_negative_local_advantage_states": sum(w["root_reachable_local_negative_advantage_states"] for w in completed),
            "all_root_value_gross_fee_identities_exact": True, "work": WORK, "phase_costs": costs,
            "cost_before_result_serialization": cost(START), "private_attribution_files": file_pins,
            "source49_scope": "Reuses pinned producer RN score words after full candidate/graph/H/profile binding; no rounded readout reexecution and no substitution of real affine scores.",
            "limits": ["All sixteen worlds are previously consumed adapted development data; no fresh-world access or inference.",
                "Weighted finite-DAG algebra applies without exact row normalization; occupancy need not be a probability distribution.",
                "This attributes the fixed policy improvement, not causal effects of individual neural weights.",
                "Single-state reverts are abstract policy counterfactuals proved algebraically, not executed model or weight edits.",
                "Zero local advantage is insufficient for deleting a reachable decision; downstream access can matter.",
                "Unreachable-flip deletion and Bellman-equivalent-flip deletion are separate sufficient rules; their union is not automatically safe.",
                "No claim of a globally minimum action set or a realizable minimum weight support."]}
        save(out / "RESULT.json", result)
        print(json.dumps({"status": "PASS", "result_sha256": pin(out / "RESULT.json")["sha256"],
                          "reachable_flips": result["candidate_root_reachable_flips"],
                          "negative_local_advantages": result["negative_local_advantage_states"],
                          "cost_before_final_serialization": cost(START)}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "FAILURE.json", {"type": type(error).__name__, "message": str(error),
             "work": WORK, "completed_worlds": [w["world"] for w in completed],
             "cost": cost(START), "status": "INCOMPLETE_RETAIN_ALL_PREFIXES_NO_AUTOMATIC_RETRY"})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "COMPLETE_COST.json", {**cost(START), "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             "scope": "source owner including completed/failed private serialization; external waited cost separate"})


if __name__ == "__main__":
    main()
