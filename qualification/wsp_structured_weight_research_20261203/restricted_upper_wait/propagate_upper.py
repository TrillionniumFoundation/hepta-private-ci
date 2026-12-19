"""One exact restricted-upper DAG propagation after a verified WAIT action cut.

All inputs are original16 development graphs. No model, RN replay, policy-value
DP, weight proposal, LP/QP or dual search. This DOES perform one new upper DP.
"""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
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
import types
import zipfile

ANCHOR = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
CURRENT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
EXPECTED_COVER_RESULT = "6ae0219a5d3bc71c10527a0e09a1a54d2fe9d0d21f27bfb9afc30535e600f7df"
EXPECTED_CUT_CERT = "a2b936fa76c44b676aef264f3661df156c61739ac4a0b735d435eebd3e2c7043"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def packed(value):
    return {"numerator_hex": format(value.numerator, "x"), "denominator_hex": format(value.denominator, "x")}


def exact(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite original F64 scalar")
    return F.from_float(float(value))


def unpacked(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}, "exact rational schema")
    result = F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))
    need(packed(result) == value, "canonical reduced rational")
    return result


def read(spec):
    need(type(spec) is dict and set(spec) == {"path", "bytes", "sha256"}, "exact input pin schema")
    raw = Path(spec["path"]).read_bytes()
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "complete identity: " + spec["path"])
    return raw


def save(path, value, compressed=False):
    raw = gzip.compress(canonical(value), mtime=0) if compressed else canonical(value) + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def module(name, spec):
    result = types.ModuleType(name)
    result.__file__ = spec["path"]
    sys.modules[name] = result
    exec(compile(read(spec), result.__file__, "exec"), result.__dict__)
    return result


class Budget:
    def __init__(self):
        self.wall = time.monotonic()
        self.cpu = time.process_time()

    def spent(self):
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return {"phase_CPU_seconds": time.process_time() - self.cpu,
                "whole_child_CPU_seconds_so_far": usage.ru_utime + usage.ru_stime,
                "phase_wall_seconds": time.monotonic() - self.wall,
                "maxrss_KiB": usage.ru_maxrss}

    def check(self):
        usage = self.spent()
        need(usage["whole_child_CPU_seconds_so_far"] < 9.5 and usage["phase_wall_seconds"] < 19,
             "fixed budget reserve reached; retain prefix, no retry")


def equation(w, state, action, values, work, prefix):
    work[prefix + "_action_equations"] += 1
    if action in (0, 4, 5):
        return exact(w["g"]["terminal"][state][action])
    need(action in (1, 2, 3), "original action alphabet")
    edges = w["edges"][state][action - 1]
    work[prefix + "_edge_terms"] += len(edges)
    return sum((p * (values[child] - fee) for p, child, fee in edges), F())


def bind_cut(p, base, radius, work):
    cover = json.loads(read(p["finite_cover_result"]))
    need(p["finite_cover_result"]["sha256"] == EXPECTED_COVER_RESULT and
         cover["protocol_sha256"] == p["finite_cover_protocol"]["sha256"] and
         cover["status"] == "COMPLETE_FINITE_COVER_INCONCLUSIVE_NOT_FEASIBILITY", "same complete original finite cover")
    old_plan = json.loads(read(p["finite_cover_protocol"]))
    need(old_plan["projection_protocol"] == p["base_projection_protocol"], "cut and current value domain share exact base protocol")
    owner = json.loads(read(p["finite_cover_cost"]))
    need(owner["status"] == "COMPLETE_WITHIN_BUDGET" and
         owner["child_result"] == p["finite_cover_result"] and
         owner["protocol_sha256"] == p["finite_cover_protocol"]["sha256"], "original cut completed within its budget")
    node = [x for x in cover["nodes"] if x["node"] == "WINNER_5"]
    need(len(node) == 1 and node[0]["strict_original_ball_exclusion"] is True and
         node[0]["condition"] == {"world": "IID_006", "state": 7, "actual_winner": 5,
                                  "complete_N_alternatives": [1, 5],
                                  "relaxed_OUTER_regions_may_overlap_but_cover_all_actual_winners": True}, "specific complete [1,5] cut condition")
    checkpoint = node[0]["checkpoints"][-1]
    need(checkpoint["sweep"] == 16 and checkpoint["certificate"] == p["cut_certificate"] and
         checkpoint["lambda"] == p["cut_lambda"] and node[0]["rows"] == p["cut_rows"], "exact final cut evidence")
    certificate = json.loads(read(p["cut_certificate"]))
    need(p["cut_certificate"]["sha256"] == EXPECTED_CUT_CERT and
         certificate["strict_original_ball_exclusion"] is True and
         unpacked(certificate["radius_squared"]) == radius, "cut sphere and exact certificate identity")
    read(p["cut_lambda"])
    read(p["cut_rows"])
    # This stage consumes the completed independent verifier receipt. It does
    # not rerun that verifier, its original dual search or its row reconstruction.
    peer = json.loads(read(p["independent_cut_peer"]))
    need(p["independent_cut_peer_assertions"] and p["root_review_accepts_exact_cut_peer"] is True,
         "independent proof must be accepted before this new DP")
    for assertion in p["independent_cut_peer_assertions"]:
        value = peer
        need(type(assertion["path"]) is list and assertion["path"], "nonempty peer field path")
        for key in assertion["path"]:
            value = value[key]
        need(value == assertion["equals"], "independent peer declared acceptance fields")
    need(base["model_sha256"] == ANCHOR and base["current_model"]["sha256"] == CURRENT,
         "independent cut is consumed only for exact original anchor and floor")
    work["verified_cut_receipts_consumed"] = 1


def build_rows(worlds, domains, q0, geometry, work, budget, prefix):
    rows = []
    matrix = hashlib.sha256()
    for wi, (w, actions) in enumerate(zip(worlds, domains)):
        for state, choices in enumerate(actions):
            if state % 128 == 0:
                budget.check()
            if len(choices) != 1:
                continue
            a = choices[0]
            am, ae = geometry.form(w, state, a, q0)
            h = geometry.h_exact(w, state)
            # All actual original competitors stay in score comparisons. These
            # analytical action cuts never change the deployed legal-action mask.
            for b in w["covers"][state]:
                if b == a:
                    continue
                bm, be = geometry.form(w, state, b, q0)
                vector = [F()] * 147
                if a in (1, 2, 3):
                    vector[(a - 1) * 49:a * 49] = h
                if b in (1, 2, 3):
                    vector[(b - 1) * 49:b * 49] = [-x for x in h]
                fv = [float(x) for x in vector]
                need(all(exact(x) == y for x, y in zip(fv, vector)), "coefficient casts exact, zero canonical")
                matrix.update(struct.pack("<147d", *fv))
                rows.append({"world_index": wi, "world": w["id"], "state": state,
                             "preferred": a, "competitor": b,
                             "rhs": packed(bm - am - ae - be),
                             "h_row_sha256": sha(w["hraw"][392 * state:392 * (state + 1)])})
                work[prefix + "_necessary_OUTER_rows"] += 1
    return rows, matrix.hexdigest()


def row_key(row):
    return row["world_index"], row["state"], row["preferred"], row["competitor"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, "frozen complete protocol")
    p = json.loads(raw)
    need(p["review_status"] == "APPROVED_FIXED_METHOD" and
         p["budget"] == {"cpu_seconds": 10, "wall_seconds": 20} and
         p["analysis_domains"] == "ALL_OLD_N_THEN_FORCE_ONLY_IID006_STATE7_WAIT1" and
         p["upper_DP_sweeps"] == 1 and p["additional_solver_or_projection"] is False,
         "one fixed exact upper propagation, no new search")
    need(read(p["source"]) == Path(__file__).read_bytes(), "actual algorithm source identity")
    out = Path(p["output"])
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget()
    work = {key: 0 for key in (
        "stored_oracle_state_equations_checked", "stored_oracle_edge_terms_checked",
        "current_stored_argmax_rows_checked", "current_stored_Bellman_states_checked",
        "current_action_equations", "current_edge_terms", "necessary_action_equations",
        "necessary_edge_terms", "necessary_action_sets_constructed", "verified_cut_receipts_consumed",
        "lookup_policy_memberships_checked", "new_restricted_upper_DP", "upper_states_evaluated",
        "upper_action_equations", "upper_edge_terms", "refined_action_equations", "refined_edge_terms",
        "old_necessary_OUTER_rows", "refined_necessary_OUTER_rows", "new_weight_candidates",
        "new_model_forwards", "new_hidden_forwards", "new_RN_replays", "new_policy_value_DP",
        "new_QP_or_LP", "new_dual_searches", "new_lambda_projections", "neural_backward_calls",
        "neural_optimizer_steps", "new_worlds")}
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("fixed wall watchdog")))
    signal.setitimer(signal.ITIMER_REAL, 19)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    try:
        base = json.loads(read(p["base_projection_protocol"]))
        need(base["review_status"] == "APPROVED_FIXED_METHOD", "original projection protocol frozen")
        projection = module("upper_admit_original_floor", base["source"])
        geometry = module("upper_original_geometry", base["geometry_source"])
        helper = module("upper_original_model_helpers", base["model_helpers"])
        reader = module("upper_stored_word_reader", base["qualified_reader"])
        read(base["source49"])
        with zipfile.ZipFile(io.BytesIO(read(base["model_archive"]))) as archive:
            anchor_raw = archive.read("ORIGINAL_KEEP.MODEL.json")
        need(sha(anchor_raw) == ANCHOR == base["model_sha256"], "exact complete cce6 fit11 model")
        anchor = json.loads(anchor_raw)
        current = json.loads(read(base["current_model"]))
        need(anchor["fit"] == current["fit"] == 11 and helper.protected(anchor) == helper.protected(current),
             "original typed protected model semantics")
        ah, ch = helper.head(anchor), helper.head(current)
        need([helper.word(x) for x in ah[147:]] == [helper.word(x) for x in ch[147:]], "fixed B49 words")
        q0 = [exact(x) for x in ah[:147]]
        radius = sum((x * x for x in q0), F()) / 4
        need(len(q0) == 147 and 0 < radius < 1 and
             sum(((exact(y) - x) ** 2 for x, y in zip(q0, ch[:147])), F()) <= radius,
             "original center, current inside original sphere, source49 unit-coordinate enclosure")
        bind_cut(p, base, radius, work)
        worlds = geometry.load_worlds(base, q0, work, budget)
        original_worlds, counts = projection.admit_current_and_floor(base, worlds, reader, helper, geometry, work, budget)
        old_N = json.loads(gzip.decompress(read(p["old_N_receipt"])))
        need(old_N == {"floor": "U on originalM134; original V0cc outside", "worlds": original_worlds, "counts": counts},
             "all original N/floor/M receipts exactly reconstructed")
        need(counts["singleton_N_states"] == 6557 and counts["multiple_N_states"] == 2131,
             "same original action partition")
        old_domains = [[list(x) for x in w["N"]] for w in worlds]
        cut_domains = [[list(x) for x in w["N"]] for w in worlds]
        current_values = json.loads(read(base["current_values"]))["worlds"]
        for w, prior, domains in zip(worlds, current_values, old_domains):
            for state in range(w["n"]):
                action = w["best"][state][0] if state in w["M"] else prior["candidate_actions"][state]
                need(action in domains[state], "unrestricted lookup-policy construction remains in all old N")
                work["lookup_policy_memberships_checked"] += 1
        wi, state, action = 6, 7, 1
        w = worlds[wi]
        need(w["id"] == "IID_006" and old_domains[wi][state] == [1, 5] and
             w["covers"][state] == [1, 5] and w["best"][state] == [5] and state not in w["M"] and
             current_values[wi]["candidate_actions"][state] == action, "same original non-M WAIT cut and excluded oracle action")
        cut_domains[wi][state] = [action]
        save(out / "ADMISSION_PRIVATE.json", {"anchor": ANCHOR, "floor_model": CURRENT,
             "radius_squared": packed(radius), "independent_cut_peer": p["independent_cut_peer"],
             "exact_stored_Bellman_values_not_F64_DP_values": True, "original_counts": counts,
             "lookup_policy_is_constructively_feasible_but_not_claimed_shared_head": True,
             "cut": {"world": w["id"], "state": state, "winner": action}})
        # Before this one cut, max over old N is exactly old U: every old
        # U-optimal action belongs to N. Hence only ancestors can need updating.
        parents = [set() for _ in range(w["n"])]
        for s, choices in enumerate(cut_domains[wi]):
            for a in choices:
                if a in (1, 2, 3):
                    for probability, child, fee in w["edges"][s][a - 1]:
                        if probability > 0:
                            parents[child].add(s)
        pending, affected = [state], set()
        while pending:
            s = pending.pop()
            if s not in affected:
                affected.add(s)
                pending.extend(parents[s])
        need(not affected.intersection(w["M"]), "unique-optimal M positive-edge closure cannot reach non-M state7 through old N")
        upper = [list(x["u"]) for x in worlds]
        changed, equations = [], []
        work["new_restricted_upper_DP"] = 1
        for s in reversed(w["g"]["order"]):
            if s not in affected:
                continue
            budget.check()
            values = {a: equation(w, s, a, upper[wi], work, "upper") for a in cut_domains[wi][s]}
            value = max(values.values())
            need(w["floor"][s] <= value <= w["u"][s], "restricted upper bound lies between feasible lookup floor and original U")
            upper[wi][s] = value
            if value != w["u"][s]:
                changed.append(s)
            equations.append({"state": s, "old_upper": packed(w["u"][s]), "new_upper": packed(value),
                              "action_values": {str(a): packed(v) for a, v in values.items()},
                              "complete_argmax": [a for a, v in values.items() if v == value]})
            work["upper_states_evaluated"] += 1
        need(state in changed and upper[wi][state] < w["u"][state], "removing the unique old optimum strictly changes this upper")
        restricted, all_refined, histogram, shrunk = [], [], {}, []
        for i, (world, domain, values) in enumerate(zip(worlds, cut_domains, upper)):
            ns, action_values = [], []
            for s, choices in enumerate(domain):
                if s % 128 == 0:
                    budget.check()
                need(world["floor"][s] <= values[s] <= world["u"][s], "whole exact upper/floor ordering")
                if s in world["M"]:
                    need(values[s] == world["u"][s], "all original mandatory values and roots unchanged")
                av = {a: equation(world, s, a, values, work, "refined") for a in choices}
                need(max(av.values()) == values[s], "complete exact restricted-upper Bellman identities, no second solve")
                selected = [a for a in choices if av[a] >= world["floor"][s]]
                need(selected and set(selected) <= set(old_domains[i][s]), "all actual feasible actions retained; no empty set")
                if len(old_domains[i][s]) == 1:
                    need(selected == old_domains[i][s], "old singleton necessary action remains")
                if selected != old_domains[i][s]:
                    shrunk.append({"world": world["id"], "state": s, "old_N": old_domains[i][s], "refined_N": selected})
                histogram[str(len(selected))] = histogram.get(str(len(selected)), 0) + 1
                ns.append(selected)
                action_values.append({str(a): packed(v) for a, v in av.items()})
            all_refined.append(ns)
            restricted.append({"world": world["id"], "M": sorted(world["M"]),
                               "upper": [packed(v) for v in values], "floor": [packed(v) for v in world["floor"]],
                               "analysis_action_domain": domain, "refined_necessary_actions": ns,
                               "T_a_restricted_upper": action_values,
                               "root": world["g"]["initial"], "root_upper": packed(values[world["g"]["initial"]])})
        old_rows, old_matrix = build_rows(worlds, old_domains, q0, geometry, work, budget, "old")
        old_receipt = json.loads(gzip.decompress(read(p["old_parent_rows"])))
        need(old_rows == old_receipt["rows"] and len(old_rows) == 2729 and
             old_matrix == old_receipt["matrix_f64le_sha256"], "full original parent row identity and coefficient bytes")
        new_rows, new_matrix = build_rows(worlds, all_refined, q0, geometry, work, budget, "refined")
        lookup = {row_key(row): i for i, row in enumerate(new_rows)}
        need(len(lookup) == len(new_rows), "unique state-action-comparison membership")
        mapping = []
        for row in old_rows:
            j = lookup[row_key(row)]
            need(row == new_rows[j], "every original singleton necessary row is preserved exactly")
            mapping.append(j)
        root_rows = json.loads(gzip.decompress(read(base["root_rows"])))
        need(len(root_rows["rows"]) == 190 and all(new_rows[lookup[row_key(r)]] == r for r in root_rows["rows"]),
             "original mandatory190 necessary comparisons retained")
        oldkeys = {row_key(row) for row in old_rows}
        additions = [i for i, row in enumerate(new_rows) if row_key(row) not in oldkeys]
        known_wait = (6, 7, 1, 5)
        need(known_wait in lookup, "proved WAIT winner still compared against original excluded terminal competitor")
        propagation_rows = [i for i in additions if row_key(new_rows[i]) != known_wait]
        upper_pin = save(out / "RESTRICTED_UPPER_PRIVATE.json.gz", {"worlds": restricted,
                        "changed_world": w["id"], "affected_states": sorted(affected), "changed_states": sorted(changed),
                        "incremental_DP_equations": equations, "original_N_to_refined_changes": shrunk}, compressed=True)
        row_pin = save(out / "REFINED_N_SINGLETON_OUTER_PRIVATE.json.gz", {"rows": new_rows,
                      "matrix_shape": [len(new_rows), 147], "matrix_f64le_sha256": new_matrix,
                      "old_parent_row_to_new_row": mapping, "additional_rows": additions,
                      "beyond_already_known_WAIT_rows": propagation_rows,
                      "necessary_OUTER_no_INNER_margin_or_guard": True,
                      "original_legal_masks_unchanged": True}, compressed=True)
        budget.check()
        result = {"status": "COMPLETE_RESTRICTED_UPPER_PROPAGATION_NO_FEASIBILITY_CLAIM",
                  "source": p["source"], "protocol_sha256": args.protocol_sha256,
                  "anchor": ANCHOR, "floor_model": CURRENT, "cut_certificate": p["cut_certificate"],
                  "independent_cut_peer": p["independent_cut_peer"], "upper_evidence": upper_pin, "rows": row_pin,
                  "affected_states": len(affected), "strictly_lowered_upper_states": len(changed),
                  "old_N_histogram": counts["N_cardinality_histogram"], "refined_N_histogram": histogram,
                  "states_with_smaller_N": len(shrunk), "old_parent_rows": len(old_rows),
                  "refined_necessary_rows": len(new_rows), "additional_necessary_rows": len(additions),
                  "additional_rows_beyond_proved_WAIT_comparison": len(propagation_rows),
                  "all_roots_and_M_upper_unchanged": True, "all_floors_below_restricted_upper": True,
                  "exact_rational_values_and_equations": True, "all_original16_adaptive_dev": True,
                  "new_shared_head_feasibility_or_infeasibility_proven": False, "work": work,
                  "phase_cost_before_final_write": budget.spent(),
                  "limits": ["One new upper DP, not zero DP.",
                             "Lookup-policy feasibility does not imply original-ball shared-head feasibility.",
                             "New singleton rows are necessary OUTER, not successful model edits.",
                             "All multi-action disjunctions retained; no fresh128 used."]}
        save(out / "RESULT.json", result)
        budget.check()
        print(json.dumps({"status": result["status"], "additional_rows_beyond_proved_WAIT_comparison": len(propagation_rows), "work": work}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "FAILURE.json", {"type": type(error).__name__, "message": str(error), "work": work,
                                   "no_retry": True, "partial_results_do_not_override_failure": True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out / "COMPLETE_COST.json", budget.spent())


if __name__ == "__main__":
    main()
