"""One frozen descriptive analysis of the existing fresh128 raw candidate.

Uses exact saved policy values and forward weighted-DAG occupancies.  It never
loads a neural runtime, evaluates readouts, solves a value DP, generates a seed,
fits parameters, or recommends/evaluates a fresh-informed model modification.
"""
from __future__ import annotations

from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import time

ROOT = Path(__file__).resolve().parent
KEEP = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
EDIT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
PEER = "9fb83a04d1cb24fa4905b57a05f674bf5452a726505355a888268a8eddf46a35"
ACTION = ("STOP", "WAIT", "READ", "REPAIR", "TERMINAL_4", "TERMINAL_5")
TERMINAL = (0, 4, 5)
START = (0.0, 0.0)
WORK = dict(worlds=0, states=0, input_files_bound=0, input_bytes_bound=0,
            parsed_graph_edges=0, local_value_equations=0, local_gross_equations=0,
            local_fee_equations=0, local_operator_edge_terms=0,
            state_difference_equations=0, forward_occupancy_passes=0,
            forward_occupancy_edge_records=0, positive_occupancy_multiplications=0,
            exact_root_value_PDI=0, exact_root_gross_PDI=0, exact_root_fee_PDI=0,
            occupancy_gross_fee_identities=0, safe_set_action_checks=0,
            negative_state_path_witnesses=0, negative_state_path_edges=0,
            single_flip_revert_formulas=0,
            new_neural_forwards=0, new_RN_rows=0, new_value_DP_solves=0,
            new_worlds=0, new_seeds=0, neural_training_steps=0, parameter_edits=0)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=sha(raw))


def bound(spec):
    raw = Path(spec["path"]).read_bytes()
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "pinned input: " + spec["path"])
    WORK["input_files_bound"] += 1
    WORK["input_bytes_bound"] += len(raw)
    return raw


def save(path, value, compressed=False):
    raw = canonical(value)
    if compressed:
        raw = gzip.compress(raw, compresslevel=1, mtime=0)
    with Path(path).open("xb") as handle:
        handle.write(raw)
    need(Path(path).read_bytes() == raw, "output exact byte readback")
    return dict(bytes=len(raw), sha256=sha(raw))


def unpack(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}, "exact fraction schema")
    denominator = int(value["denominator_hex"], 16)
    need(denominator > 0, "positive denominator")
    return F(int(value["numerator_hex"], 16), denominator)


def pack(value):
    return dict(numerator_hex=format(value.numerator, "x"), denominator_hex=format(value.denominator, "x"))


def show(value):
    return dict(exact=pack(value), display=float(value))


def scalar(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite binary64 graph scalar")
    return F.from_float(float(value))


def sign(value):
    return "positive" if value > 0 else "negative" if value < 0 else "zero"


def clock():
    return time.process_time(), time.monotonic()


def cost(start):
    return dict(cpu_seconds=time.process_time()-start[0], wall_seconds=time.monotonic()-start[1])


def guard():
    need(time.process_time()-START[0] < 30 and time.monotonic()-START[1] < 60,
         "fixed 30 CPU / 60 wall budget exhausted")


def increment(counter, key, value=1):
    counter[key] = counter.get(key, 0) + value


def group_add(groups, key, wc, wk, av, ag, af, gain, flip):
    row = groups.setdefault(key, dict(states=0, flips=0, candidate_root_reachable=0,
          KEEP_root_reachable=0, negative_value_states=0, negative_advantage_states=0,
          positive_advantage_states=0, value_contribution=F(), gross_contribution=F(),
          fee_contribution=F(), positive_contribution=F(), negative_contribution=F()))
    row["states"] += 1
    row["flips"] += int(flip)
    row["candidate_root_reachable"] += int(wc > 0)
    row["KEEP_root_reachable"] += int(wk > 0)
    row["negative_value_states"] += int(gain < 0)
    row["negative_advantage_states"] += int(av < 0)
    row["positive_advantage_states"] += int(av > 0)
    if wc:
        v, g, f = wc*av, wc*ag, wc*af
        row["value_contribution"] += v
        row["gross_contribution"] += g
        row["fee_contribution"] += f
        if v > 0:
            row["positive_contribution"] += v
        elif v < 0:
            row["negative_contribution"] += v


def serialize_groups(groups):
    return {key: {k: show(v) if isinstance(v, F) else v for k, v in row.items()}
            for key, row in sorted(groups.items())}


def reach(wc, wk):
    return "BOTH" if wc and wk else "CANDIDATE_ONLY" if wc else "KEEP_ONLY" if wk else "NEITHER"


def main():
    global START
    START = clock()
    protocol_raw = (ROOT/"PROTOCOL_FROZEN.json").read_bytes()
    plan = json.loads(protocol_raw)
    need(plan["status"] == "FROZEN_AFTER_PARENT_REVIEW", "reviewed frozen protocol")
    need(sha(Path(__file__).read_bytes()) == plan["source"]["sha256"], "frozen source identity")
    need(plan["bounds"]["cpu_seconds"] == 30 and plan["bounds"]["wall_seconds"] == 60, "frozen budgets")
    out = ROOT/"actual_v1"
    out.mkdir(exist_ok=False)
    save(out/"CLAIM.json", dict(source=plan["source"], protocol_sha256=sha(protocol_raw),
         models=dict(KEEP=KEEP, raw_attempted_EDIT=EDIT),
         selection="all128 existing paired worlds/all55413 states; six negative roots and all468 negative states detailed",
         role="post-hoc frozen mechanism description; no model selection, fresh-informed refit, or new confirmation"))
    signal.signal(signal.SIGALRM, lambda _s, _f: (_ for _ in ()).throw(TimeoutError("fixed wall budget")))
    signal.setitimer(signal.ITIMER_REAL, 60)
    completed, private_pins, all_flip_rows, negative_details = [], [], [], []
    group_kinds = ("candidate_action", "transition", "advantage_sign", "reachability", "state_gain_sign")
    aggregate = {kind: {} for kind in group_kinds}
    negative_classification, unsafe_classification = {}, {}
    global_witness_endpoints, path_lengths = {}, {}
    try:
        prep_start = clock()
        inputs = {name: bound(spec) for name, spec in plan["inputs"].items()}
        peer = json.loads(inputs["independent_peer_result"])
        peer_protocol = json.loads(inputs["independent_peer_protocol"])
        peer_cost = json.loads(inputs["independent_peer_external_cost"])
        manifest = json.loads(inputs["original_remote_manifest"])
        world_specs = json.loads(inputs["world_bindings"])["worlds"]
        need(sha(inputs["independent_peer_result"]) == PEER and peer["status"] == "PASS", "completed independently verified original raw evidence")
        need(peer["source"]["sha256"] == sha(inputs["independent_peer_source"]) and
             peer["protocol_sha256"] == sha(inputs["independent_peer_protocol"]), "complete prior peer chain")
        need(peer_cost["status"] == "COMPLETE_PASS_WITHIN_BUDGET" and peer_cost["complete"] is True and
             peer_cost["source_sha256"] == sha(inputs["independent_peer_source"]) and
             peer_cost["frozen_protocol_sha256"] == sha(inputs["independent_peer_protocol"]), "prior complete external status")
        need(peer_cost["wrapper_sha256"] == sha(inputs["independent_peer_runner"]) == peer_protocol["runner"]["sha256"], "prior external owner source")
        need(peer["original_KEEP_sha256"] == KEEP and peer["original_attempted_EDIT_sha256"] == EDIT,
             "original unchanged complete model identities from independent raw audit")
        need(peer["manifest"]["sha256"] == sha(inputs["original_remote_manifest"]) == peer_protocol["manifest"]["sha256"], "original complete manifest chain")
        need(peer["work"]["states"] == 55413 and peer["work"]["worlds"] == 128 and
             peer["accepted_worlds"] == 9 and peer["rollback_worlds"] == 119 and peer["all_final_bytes_verified"] is True,
             "prior complete raw and rollback scope")
        records = {row["path"]: row for row in manifest["files"]}
        need(len(records) == len(manifest["files"]) == 1877, "unique complete original file records")
        need(len(world_specs) == len(peer["worlds"]) == 128, "fixed whole128 population of recorded worlds")
        preparation_cost = cost(prep_start)
        for index, (spec, peer_world) in enumerate(zip(world_specs, peer["worlds"])):
            guard()
            world_start = clock()
            label = spec["label"]
            need(label == peer_world["label"] and index == spec["position"], "unselected original world order")
            graph_raw, vector_raw = bound(spec["graph"]), bound(spec["values"])
            for field, raw in (("graph", graph_raw), ("values", vector_raw)):
                record = records[spec[field]["original_relative_path"]]
                need(record["bytes"] == len(raw) and record["sha256"] == sha(raw), "local copy equals original complete manifest")
            graph, stored = json.loads(gzip.decompress(graph_raw)), json.loads(gzip.decompress(vector_raw))
            n, root = len(graph["states"]), graph["initial"]
            need(n == peer_world["states"] == spec["states"] and type(root) is int and 0 <= root < n, "same state domain/root")
            need(sorted(graph["order"]) == list(range(n)), "complete DAG topological order")
            need(all(len(graph[name]) == n for name in ("edges", "terminal", "masks", "keys")), "complete graph arrays")
            rank = {state: i for i, state in enumerate(graph["order"])}
            edges, terminal, mass_errors = [], [], []
            for state in range(n):
                mask = graph["masks"][state]
                need(len(mask) == 6 and all(type(v) is bool for v in mask) and all(mask[a] for a in TERMINAL), "exact six-action legal mask")
                need(len(graph["edges"][state]) == 3 and len(graph["terminal"][state]) == 6, "fixed action array shape")
                terminal.append([scalar(v) for v in graph["terminal"][state]])
                action_rows = []
                for action, links in enumerate(graph["edges"][state], 1):
                    need(mask[action] or not links, "no illegal action edges")
                    parsed = []
                    for probability, child, fee in links:
                        p, f = scalar(probability), scalar(fee)
                        need(p >= 0 and f >= 0 and type(child) is int and 0 <= child < n and rank[child] > rank[state], "positive-weight finite DAG")
                        parsed.append((p, child, f))
                        WORK["parsed_graph_edges"] += 1
                    action_rows.append(parsed)
                    if mask[action]:
                        mass_errors.append(sum((p for p, _, _ in parsed), F()) - 1)
                edges.append(action_rows)
            ka, ca = stored["keep_actions"], stored["candidate_actions"]
            names = ("keep_values", "candidate_values", "keep_gross", "candidate_gross", "keep_fees", "candidate_fees")
            kv, cv, kg, cg, kf, cf = [list(map(unpack, stored[name])) for name in names]
            need(all(len(v) == n for v in (ka, ca, kv, cv, kg, cg, kf, cf)), "all complete stored vectors")

            def operator(state, action, values, gross=None, fees=None):
                if action in TERMINAL:
                    return (terminal[state][action], terminal[state][action], F()) if gross is not None else terminal[state][action]
                v, g, f = F(), F(), F()
                for p, child, charge in edges[state][action-1]:
                    v += p*(values[child]-charge)
                    if gross is not None:
                        g += p*gross[child]
                        f += p*(charge+fees[child])
                    WORK["local_operator_edge_terms"] += 1
                return (v, g, f) if gross is not None else v

            dv, dg, df = [[b-a for a, b in zip(old, new)] for old, new in ((kv, cv), (kg, cg), (kf, cf))]
            avs, ags, afs, future = [], [], [], []
            for state in range(n):
                if state % 128 == 0:
                    guard()
                for actions, values, gross, fees in ((ka, kv, kg, kf), (ca, cv, cg, cf)):
                    action = actions[state]
                    need(type(action) is int and 0 <= action < 6 and graph["masks"][state][action], "recorded policy is legal")
                    need(operator(state, action, values, gross, fees) == (values[state], gross[state], fees[state]) and
                         values[state] == gross[state]-fees[state], "stored local V/G/C Bellman equations")
                    WORK["local_value_equations"] += 1
                    WORK["local_gross_equations"] += 1
                    WORK["local_fee_equations"] += 1
                av, ag, af = operator(state, ca[state], kv, kg, kf)
                av, ag, af = av-kv[state], ag-kg[state], af-kf[state]
                future_value = F() if ca[state] in TERMINAL else sum((p*dv[child] for p, child, _ in edges[state][ca[state]-1]), F())
                need(av == ag-af and dv[state] == av+future_value and dv[state] == dg[state]-df[state], "exact state local/downstream and gross/fee difference identities")
                if ka[state] == ca[state]:
                    need(av == ag == af == 0, "unchanged decisions have exactly zero local advantage")
                elif ka[state] in TERMINAL and ca[state] in TERMINAL:
                    raise ValueError("two distinct terminal actions selected despite fixed B/terminal readouts")
                avs.append(av); ags.append(ag); afs.append(af); future.append(future_value)
                WORK["state_difference_equations"] += 1

            def occupancy(actions):
                weights = [F()] * n
                weights[root] = F(1)
                for state in graph["order"]:
                    if actions[state] not in TERMINAL:
                        links = edges[state][actions[state]-1]
                        WORK["forward_occupancy_edge_records"] += len(links)
                        if weights[state]:
                            for p, child, _ in links:
                                weights[child] += weights[state]*p
                                WORK["positive_occupancy_multiplications"] += 1
                need(all(w >= 0 for w in weights), "nonnegative weighted occupancy")
                WORK["forward_occupancy_passes"] += 1
                return weights

            wc, wk = occupancy(ca), occupancy(ka)
            vterms = [w*a for w, a in zip(wc, avs)]
            gterms = [w*a for w, a in zip(wc, ags)]
            fterms = [w*a for w, a in zip(wc, afs)]
            need(sum(vterms, F()) == dv[root] and sum(gterms, F()) == dg[root] and sum(fterms, F()) == df[root], "all root performance-difference identities EXACT")
            WORK["exact_root_value_PDI"] += 1
            WORK["exact_root_gross_PDI"] += 1
            WORK["exact_root_fee_PDI"] += 1
            occupancy_accounting = {}
            for name, actions, weights, gross, fees in (("KEEP", ka, wk, kg, kf), ("candidate", ca, wc, cg, cf)):
                total_g = sum((weights[s]*terminal[s][actions[s]] for s in range(n) if actions[s] in TERMINAL), F())
                total_f = sum((weights[s]*p*f for s in range(n) if actions[s] not in TERMINAL for p, _, f in edges[s][actions[s]-1]), F())
                need(total_g == gross[root] and total_f == fees[root], "root direct occupancy gross/fee accounting")
                WORK["occupancy_gross_fee_identities"] += 2
                occupancy_accounting[name] = dict(reachable_states=sum(w > 0 for w in weights),
                     decision_weight=show(sum(weights, F())),
                     terminal_weight=show(sum((weights[s] for s in range(n) if actions[s] in TERMINAL), F())),
                     gross=show(total_g), fees=show(total_f))

            grouped = {kind: {} for kind in group_kinds}
            negative_counts, unsafe_counts, witness_endpoints = {}, {}, {}
            state_rows, flip_rows, negative_paths = [], [], []
            for state in range(n):
                av, ag, af = avs[state], ags[state], afs[state]
                flip = ka[state] != ca[state]
                transition = ACTION[ka[state]]+"->"+ACTION[ca[state]]
                reachability = reach(wc[state], wk[state])
                keys = dict(candidate_action=ACTION[ca[state]], transition=transition,
                            advantage_sign=sign(av), reachability=reachability, state_gain_sign=sign(dv[state]))
                for kind, key in keys.items():
                    group_add(grouped[kind], key, wc[state], wk[state], av, ag, af, dv[state], flip)
                    group_add(aggregate[kind], key, wc[state], wk[state], av, ag, af, dv[state], flip)
                row = dict(state=state, keep_action=ka[state], candidate_action=ca[state],
                           keep_occupancy=pack(wk[state]), candidate_occupancy=pack(wc[state]),
                           state_value_gain=pack(dv[state]), state_gross_gain=pack(dg[state]), state_fee_gain=pack(df[state]),
                           local_advantage=pack(av), local_gross_advantage=pack(ag), local_fee_advantage=pack(af),
                           downstream_value_difference=pack(future[state]),
                           value_contribution=pack(vterms[state]), gross_contribution=pack(gterms[state]), fee_contribution=pack(fterms[state]))
                if flip or dv[state] < 0:
                    legal_adv = {str(a): operator(state, a, kv)-kv[state] for a, legal in enumerate(graph["masks"][state]) if legal}
                    WORK["safe_set_action_checks"] += len(legal_adv)
                    safe = [int(a) for a, value in legal_adv.items() if value >= 0]
                    need(ka[state] in safe and ((ca[state] in safe) == (av >= 0)) and legal_adv[str(ca[state])] == av, "complete abstract legal safe-set classification")
                    row.update(legal_action_advantages={a: pack(v) for a, v in legal_adv.items()}, safe_actions_against_KEEP=safe)
                if av < 0:
                    key = "state_gain="+sign(dv[state])+"|reach="+reachability+"|"+transition
                    increment(unsafe_counts, key); increment(unsafe_classification, key)
                if dv[state] < 0:
                    key = "local="+sign(av)+"|downstream="+sign(future[state])+"|changed="+str(flip)+"|reach="+reachability+"|"+transition
                    increment(negative_counts, key); increment(negative_classification, key)
                    # Deterministic witness: stop at the first negative local
                    # advantage; otherwise choose lowest-index positive-edge
                    # child with negative saved value difference. No value DP.
                    path, cursor = [state], state
                    while avs[cursor] >= 0:
                        need(dv[cursor] < 0 and ca[cursor] not in TERMINAL, "negative gain with nonnegative local term has downstream continuation")
                        choices = sorted({child for p, child, _ in edges[cursor][ca[cursor]-1] if p > 0 and dv[child] < 0})
                        need(bool(choices), "negative weighted downstream sum has a negative positive-edge child")
                        child = choices[0]
                        need(rank[child] > rank[cursor], "strict forward witness path")
                        path.append(child); cursor = child
                        WORK["negative_state_path_edges"] += 1
                        need(len(path) <= n, "finite path")
                    need(avs[cursor] < 0 and dv[cursor] < 0 and ka[cursor] != ca[cursor], "witness ends at an actually changed unsafe decision")
                    witness = dict(state=state, path=path, endpoint=cursor,
                                   endpoint_advantage=pack(avs[cursor]), endpoint_state_gain=pack(dv[cursor]))
                    negative_paths.append(witness)
                    increment(witness_endpoints, str(cursor)); increment(global_witness_endpoints, label+":"+str(cursor))
                    increment(path_lengths, str(len(path)-1))
                    WORK["negative_state_path_witnesses"] += 1
                if flip:
                    revert = operator(state, ka[state], cv)-cv[state]
                    row["single_state_revert_local_delta_against_candidate"] = pack(revert)
                    row["single_state_revert_root_delta"] = pack(wc[state]*revert)
                    WORK["single_flip_revert_formulas"] += 1
                    flip_row = dict(label=label, state=state, keep_action=ACTION[ka[state]], candidate_action=ACTION[ca[state]],
                                    reachability=reachability, local_advantage_sign=sign(av), state_gain_sign=sign(dv[state]),
                                    root_contribution_sign=sign(vterms[state]), single_revert_root_delta_sign=sign(wc[state]*revert))
                    all_flip_rows.append(flip_row); flip_rows.append(flip_row)
                state_rows.append(row)
            negative = [s for s in range(n) if dv[s] < 0]
            positive = [s for s in range(n) if dv[s] > 0]
            unsafe = [s for s in range(n) if avs[s] < 0]
            flips = [s for s in range(n) if ka[s] != ca[s]]
            for kind, groups in grouped.items():
                need(sum((r["value_contribution"] for r in groups.values()), F()) == dv[root] and
                     sum((r["gross_contribution"] for r in groups.values()), F()) == dg[root] and
                     sum((r["fee_contribution"] for r in groups.values()), F()) == df[root], "every fixed grouping is a complete exact root partition")
            need(dv[root] == unpack(peer_world["root_gain"]) and len(negative) == peer_world["negative_states"] and
                 len(positive) == peer_world["positive_states"], "same independently verified raw candidate outcomes")
            need(peer_world["accepted"] is (dv[root] > 0 and not negative), "original all-state plus strict-root transaction gate")
            need(dv[root] >= 0 or any(wc[s] > 0 and avs[s] < 0 for s in range(n)), "negative root has a root-reachable local unsafe decision")
            summary = dict(label=label, domain=label.split("_")[0], states=n, root=root,
                root_gain=show(dv[root]), root_gross_gain=show(dg[root]), root_fee_gain=show(df[root]),
                KEEP_root=dict(value=show(kv[root]), gross=show(kg[root]), fees=show(kf[root])),
                raw_candidate_root=dict(value=show(cv[root]), gross=show(cg[root]), fees=show(cf[root])),
                PDI_value_residual=pack(sum(vterms, F())-dv[root]),
                PDI_gross_residual=pack(sum(gterms, F())-dg[root]), PDI_fee_residual=pack(sum(fterms, F())-df[root]),
                positive_contribution=show(sum((v for v in vterms if v > 0), F())),
                negative_contribution=show(sum((v for v in vterms if v < 0), F())),
                negative_states=len(negative), positive_states=len(positive), flips=len(flips),
                root_reachable_flips=sum(wc[s] > 0 for s in flips), root_unreachable_flips=sum(wc[s] == 0 for s in flips),
                local_unsafe_states=len(unsafe), root_reachable_local_unsafe_states=sum(wc[s] > 0 for s in unsafe),
                local_unsafe_with_nonnegative_state_gain=sum(dv[s] >= 0 for s in unsafe),
                negative_state_classification=negative_counts, unsafe_state_classification=unsafe_counts,
                negative_state_local_sign_counts={key: sum(sign(avs[s]) == key for s in negative) for key in ("negative", "zero", "positive")},
                witness_unique_unsafe_endpoints=len(witness_endpoints),
                legal_continuation_rows_with_mass_not_one=sum(v != 0 for v in mass_errors),
                maximum_exact_mass_error=show(max(map(abs, mass_errors), default=F())),
                native_accepted=peer_world["accepted"],
                transaction_final_sha256=peer_world["final_sha256"],
                occupancy=occupancy_accounting, groups={k: serialize_groups(g) for k, g in grouped.items()},
                action_provenance="Existing native source49/RN policy bound by prior full raw independent peer; no new scoring or real-affine substitution",
                cost_before_world_output=cost(world_start))
            if dv[root] < 0:
                negative_details.append(dict(label=label, raw_candidate_root_gain=show(dv[root]),
                    root_gross_gain=show(dg[root]), root_fee_gain=show(df[root]),
                    positive_contribution=summary["positive_contribution"], negative_contribution=summary["negative_contribution"],
                    root_reachable_changed_decisions=[row for row in flip_rows if row["reachability"] in ("BOTH", "CANDIDATE_ONLY")],
                    groups=summary["groups"], negative_state_local_sign_counts=summary["negative_state_local_sign_counts"]))
            proof = dict(label=label, root=root, graph=spec["graph"], saved_values=spec["values"],
                         original_state_order_sha256=graph["state_order_sha256"],
                         bound_native_parent_trace=peer_world["parent_exact_trace_sha256"],
                         bound_native_candidate_trace=peer_world["candidate_exact_trace_sha256"],
                         states=state_rows, negative_state_path_witnesses=negative_paths)
            filename = label+".ATTRIBUTION.private.json.gz"
            private_pins.append(dict(name=filename, **save(out/filename, proof, compressed=True)))
            save(out/(label+".SUMMARY.json"), summary)
            completed.append(summary)
            WORK["worlds"] += 1; WORK["states"] += n
            if (index+1) % 16 == 0 or dv[root] < 0:
                print(json.dumps(dict(completed=index+1, label=label, root_gain=float(dv[root]),
                      negative_states=len(negative), local_unsafe_states=len(unsafe), exact_PDI=True)), flush=True)
        need(WORK["worlds"] == 128 and WORK["states"] == 55413, "complete original128/state coverage")
        need(sum(w["negative_states"] for w in completed) == WORK["negative_state_path_witnesses"] == 468 and
             sum(w["positive_states"] for w in completed) == 885, "original exact negative/positive state counts")
        need([w["label"] for w in negative_details] == plan["previously_observed_negative_roots_in_original_order"], "all and only the six previously observed negative roots")
        need(sum(w["native_accepted"] for w in completed) == 9, "all original accepted and rejected outcomes retained")
        totals = [sum((unpack(w[name]["exact"]) for w in completed), F()) for name in ("root_gain", "root_gross_gain", "root_fee_gain")]
        need(totals[0] == totals[1]-totals[2], "aggregate gross/fee equality")
        for groups in aggregate.values():
            need(sum((r["value_contribution"] for r in groups.values()), F()) == totals[0], "full aggregate partition")
        guard()
        save(out/"ALL_FLIP_SIGNS_AND_REACHABILITY.json", dict(rows=all_flip_rows,
             scope="all128 raw candidate policy flips; signs/action labels/reachability only, no raw per-state values"))
        save(out/"SIX_NEGATIVE_ROOTS.json", dict(worlds=negative_details, selection="all six negative roots already observed before this analysis froze"))
        result = dict(schema="hepta.fresh128.exact_negative_mechanism_attribution.v1", status="PASS",
             source=plan["source"], protocol_sha256=sha(protocol_raw), independent_raw_peer_sha256=PEER,
             original_KEEP_sha256=KEEP, original_raw_candidate_sha256=EDIT,
             worlds=completed, total_root_value_difference=show(totals[0]),
             total_root_gross_difference=show(totals[1]), total_root_fee_difference=show(totals[2]),
             aggregate_groups={k: serialize_groups(g) for k, g in aggregate.items()},
             negative_state_classification=negative_classification, local_unsafe_classification=unsafe_classification,
             all_negative_state_path_length_counts=path_lengths,
             deterministic_unsafe_witness_endpoint_counts=global_witness_endpoints,
             total_flips=len(all_flip_rows),
             root_reachable_flips=sum(r["reachability"] in ("BOTH", "CANDIDATE_ONLY") for r in all_flip_rows),
             total_local_unsafe_states=sum(w["local_unsafe_states"] for w in completed),
             total_root_reachable_local_unsafe_states=sum(w["root_reachable_local_unsafe_states"] for w in completed),
             local_unsafe_with_nonnegative_state_gain=sum(w["local_unsafe_with_nonnegative_state_gain"] for w in completed),
             negative_value_states=468, positive_value_states=885, negative_roots=len(negative_details),
             negative_state_local_sign_counts={key: sum(w["negative_state_local_sign_counts"][key] for w in completed) for key in ("negative", "zero", "positive")},
             accepted_worlds=9, rollback_worlds=119, all_root_value_gross_fee_PDI_exact=True,
             all_negative_states_have_positive_edge_path_to_unsafe_decision=True,
             private_proof_files=private_pins, work=WORK, input_binding_cost=preparation_cost,
             cost_before_final_serialization=cost(START),
             limits=["Post-hoc mechanism description of already consumed fresh128 outcomes; no independent second confirmation or new statistical claim.",
                     "Every attempted raw candidate outcome is retained even when the native transaction rolled back.",
                     "Exact stored positive edge weights are never normalized. Occupancy is a path weight, not necessarily a probability distribution.",
                     "Legal safe sets are abstract policy sets against KEEP, not a proof of attainability by fixed B or shared Q147 within R0.",
                     "This is policy-level exact attribution, not intervention evidence about individual weights, representation coordinates, physical First-Passage laws or real market returns.",
                     "A local negative advantage may be offset by downstream gains; a negative state may have unchanged or locally positive action.",
                     "A deterministic witness path proves existence of an unsafe descendant, not uniqueness, minimum repair support or an executable weight patch.",
                     "Single-state reverts are abstract one-action counterfactuals only; no counterfactual neural model was created or evaluated.",
                     "Existing model/action provenance is reused from the independently audited native source49 arithmetic; real-affine scores are not substituted.",
                     "No model was tuned, selected, modified or newly evaluated using this analysis; GPI2 is not evaluated here."])
        save(out/"RESULT.json", result)
        print(json.dumps(dict(status="PASS", result_sha256=pin(out/"RESULT.json")["sha256"],
              negative_roots=6, negative_states=468, local_unsafe=result["total_local_unsafe_states"],
              negative_state_local_sign_counts=result["negative_state_local_sign_counts"], work=WORK)), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"FAILURE.json", dict(status="INCOMPLETE_RETAIN_ALL_PREFIXES_NO_AUTOMATIC_RETRY",
             type=type(error).__name__, message=str(error), completed_worlds=[w["label"] for w in completed],
             work=WORK, cost=cost(START)))
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"COMPLETE_COST.json", dict(**cost(START), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             scope="Single analytic child through complete/failed outputs; external waited cost includes interpreter and this final receipt."))


if __name__ == "__main__":
    main()
