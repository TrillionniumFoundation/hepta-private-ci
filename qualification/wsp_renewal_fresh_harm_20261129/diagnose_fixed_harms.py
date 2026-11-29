"""Post-hoc attribution of exactly two opened confirmation harms; never selects heads."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
NAMES = ("STOP", "WAIT", "READ", "REPAIR", "SUBMIT0", "SUBMIT1")
TERMINAL = (0, 4, 5)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bound(path, expected, cap=8 << 20):
    with Path(path).open("rb") as handle:
        raw = handle.read(cap + 1)
    if len(raw) > cap or sha(raw) != expected:
        raise ValueError("bounded input identity changed")
    return raw


def write(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return dict(bytes=len(raw), sha256=sha(raw))


def from_pair(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def main(args):
    started, wall = time.process_time(), time.monotonic()
    protocol_bytes = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    if sha(Path(__file__).read_bytes()) != protocol["source_sha256"]:
        raise ValueError("post-hoc diagnostic source changed")
    if any(os.environ.get(key) != "1" for key in protocol["single_thread_env"]):
        raise ValueError("one numerical thread required")
    if len(os.sched_getaffinity(0)) != 1:
        raise ValueError("one CPU required")
    fresh = args.fresh_root / "qualification/wsp_renewal_confirmation_20261129"
    original_protocol = json.loads(bound(fresh / "FRESH_EXECUTION_PROTOCOL.json",
        protocol["fresh_protocol_sha256"]))
    source = json.loads(bound(fresh / "SOURCE_CONTRACTS.json",
        original_protocol["source_contracts_sha256"]))
    for pin in source["required_sources"]:
        bound(args.fresh_root / "pinned" / pin["path"], pin["sha256"])
    for name, digest in original_protocol["source_sha256"].items():
        bound(fresh / name, digest)
    exact_path = fresh.parent / "wsp_renewal_exact_certificate_20261129/exact_dag_certificate.py"
    bound(exact_path, original_protocol["exact_checker_sha256"])
    result = json.loads(bound(args.fresh_root / "evaluation/RESULT.json", protocol["result_sha256"]))
    records = json.loads(bound(args.fresh_root / "evaluation/WORLD_RESULTS.json",
        protocol["world_results_sha256"]))
    build = json.loads(bound(args.fresh_root / "construction/BUILD_SEAL.json",
        protocol["build_seal_sha256"]))
    cohort = json.loads(bound(args.cohort, protocol["cohort_sha256"]))
    if result["world_results_sha256"] != protocol["world_results_sha256"] or len(records) != 160:
        raise ValueError("completed original confirmation required")
    head_path = args.cohort.parent / cohort["head_archive_filename"]
    bound(head_path, protocol["head_archive_sha256"])
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    identity = args.output.stat().st_dev, args.output.stat().st_ino
    work = dict(graphs=0, graph_validations=0, policy_DP_passes=0, value_channels=0,
        occupancy_passes=0, selected_advantage_passes=0, exact_node_q_calls=0,
        direct_payoff_checks=0, score_calls=0, score_rows=0)
    vg = None
    try:
        write(args.output / "PROTOCOL_COPY.json", protocol)
        sys.path[:0] = [str(args.fresh_root / "pinned"), str(exact_path.parent), str(fresh)]
        import numpy as np
        import study_io as io
        import value_graph as vg
        import data_contract as dc
        import exact_dag_certificate as exact
        from fresh_io import runtime_record
        numeric = runtime_record(args.numeric_control, original_protocol["numeric_control"]["sha256"])
        for key in ("python_executable_sha256", "numpy_extension_sha256", "numpy_version",
                    "dispatch", "mxcsr_mode_bits"):
            if numeric[key] != result["numerical_capsule"][key]:
                raise ValueError("original confirmation numerical capsule differs")
        before = dict(vg.WORK)
        with np.load(head_path, allow_pickle=False) as archive:
            heads = {key: archive[key].copy() for key in archive.files}
        def budget():
            if time.process_time() - started > protocol["cpu_seconds"]:
                raise TimeoutError("fixed diagnostic CPU budget")
        def tagged(value):
            return dict(**exact.pair(value), as_float=float(value))
        cases = []
        for case_spec in protocol["cases"]:
            budget()
            fit, domain = case_spec["fit"], case_spec["domain"]
            matched = [row for row in records if row["fit"] == fit and row["domain"] == domain
                and row["arms"]["Q147_ACTIVE_SET"]["utility_delta"] < -1e-12]
            if len(matched) != 1:
                raise ValueError("the fixed previously observed harmful case is not unique")
            row = matched[0]
            if row["arms"]["Q147_ACTIVE_SET"]["utility_delta"] != case_spec["observed_delta"]:
                raise ValueError("observed case changed")
            item = next(x for x in build["records"] if
                (x["fit"], x["domain"], x["index"]) == (fit, domain, row["index"]))
            if item["fingerprint"] != row["fingerprint"]:
                raise ValueError("world identity differs")
            graph_pin = io.checked(args.fresh_root / "construction", item["graph"])
            feature_pin = io.checked(args.fresh_root / "construction", item["features"])
            if (graph_pin["sha256"] != row["graph_sha256"]
                    or feature_pin["sha256"] != row["features_sha256"]):
                raise ValueError("graph/cache identity differs")
            graph = dc.read(graph_pin["path"])
            work["graphs"] += 1
            with np.load(feature_pin["path"], allow_pickle=False) as archive:
                hidden = archive["H"].copy()
            arrays_path = args.fresh_root / "evaluation" / str(fit) / domain / str(row["index"]) / "ACTIONS_OCCUPANCIES.npz"
            bound(arrays_path, row["bound_actions_occupancies_sha256"])
            with np.load(arrays_path, allow_pickle=False) as archive:
                arrays = {key: archive[key].copy() for key in archive.files}
            arm_rows = cohort["parents"][str(fit)]["arms"]
            old_sha = arm_rows["KEEP"]["routed_head_sha256"]
            new_sha = arm_rows["Q147_ACTIVE_SET"]["routed_head_sha256"]
            old_actions = arrays[old_sha + "_actions"].tolist()
            new_actions = arrays[new_sha + "_actions"].tolist()
            checked = exact.validate(graph, old_actions, new_actions)
            work["graph_validations"] += 1
            n, order, initial, masks, terminal, edges, mass_error, edge_count = checked
            if hidden.shape != (n, 49) or not np.isfinite(hidden).all() or not np.all(hidden[:, 48] == 1):
                raise ValueError("original cached hidden profile")
            def q_channels(node, action, rewards, expenses):
                work["exact_node_q_calls"] += 1
                if action in TERMINAL:
                    return terminal[node][action], Fraction(0)
                return (sum((p * rewards[after] for p, after, _ in edges[node][action - 1]), Fraction(0)),
                    sum((p * (expenses[after] + fee) for p, after, fee in edges[node][action - 1]), Fraction(0)))
            def policy(actions):
                work["policy_DP_passes"] += 1
                work["value_channels"] += 3
                rewards, expenses = [Fraction(0)] * n, [Fraction(0)] * n
                for node in reversed(order):
                    if node % 32 == 0:
                        budget()
                    rewards[node], expenses[node] = q_channels(node, actions[node], rewards, expenses)
                values = [r - c for r, c in zip(rewards, expenses)]
                work["occupancy_passes"] += 1
                occupancy = [Fraction(0)] * n
                occupancy[initial] = Fraction(1)
                for node in order:
                    if actions[node] not in TERMINAL:
                        for p, after, _ in edges[node][actions[node] - 1]:
                            occupancy[after] += occupancy[node] * p
                reward = sum((occupancy[node] * terminal[node][actions[node]]
                    for node in order if actions[node] in TERMINAL), Fraction(0))
                expense = sum((occupancy[node] * p * fee for node in order
                    if actions[node] not in TERMINAL for p, _, fee in edges[node][actions[node] - 1]), Fraction(0))
                work["direct_payoff_checks"] += 1
                if reward != rewards[initial] or expense != expenses[initial]:
                    raise ArithmeticError("exact occupancy/payoff decomposition")
                return values, rewards, expenses, occupancy
            old_v, old_r, old_c, old_d = policy(old_actions)
            new_v, new_r, new_c, new_d = policy(new_actions)
            certificate = row["distinct_head_summaries"][new_sha]["exact_certificate"]
            for key, value in (("old_initial_value", old_v[initial]), ("new_initial_value", new_v[initial]),
                    ("initial_delta", new_v[initial] - old_v[initial]),
                    ("expected_reward", new_r[initial]), ("expected_expense", new_c[initial])):
                if from_pair(certificate[key]) != value:
                    raise ArithmeticError("saved original exact certificate differs")
            old_occupied_flips = [node for node in order if old_d[node] > 0 and old_actions[node] != new_actions[node]]
            if len(old_occupied_flips) != 1:
                raise ValueError("previously observed single old-occupied flip differs")
            first = old_occupied_flips[0]
            if any((old_d[i] > 0) != (arrays[old_sha + "_occupancy"][i] > 0)
                    or (new_d[i] > 0) != (arrays[new_sha + "_occupancy"][i] > 0) for i in range(n)):
                raise ArithmeticError("exact/F64 reachability differs")
            work["selected_advantage_passes"] += 1
            nodes = []
            pdi = reward_pdi = expense_pdi = Fraction(0)
            for node in order:
                r_q, c_q = q_channels(node, new_actions[node], old_r, old_c)
                ar, ac = r_q - old_r[node], c_q - old_c[node]
                advantage = ar - ac
                contribution, reward_part, expense_part = new_d[node] * advantage, new_d[node] * ar, new_d[node] * ac
                pdi += contribution
                reward_pdi += reward_part
                expense_pdi += expense_part
                nodes.append(dict(node=node, tick=graph["states"][node]["tick"],
                    old_action=NAMES[old_actions[node]], new_action=NAMES[new_actions[node]],
                    old_occupancy=tagged(old_d[node]), new_occupancy=tagged(new_d[node]),
                    old_value=tagged(old_v[node]), selected_advantage=tagged(advantage),
                    pdi_contribution=tagged(contribution), reward_contribution=tagged(reward_part),
                    expense_contribution=tagged(expense_part), newly_reached=old_d[node] == 0 and new_d[node] > 0))
            if (pdi != new_v[initial] - old_v[initial] or pdi != from_pair(certificate["incumbent_advantage_sum"])
                    or reward_pdi != new_r[initial] - old_r[initial]
                    or expense_pdi != new_c[initial] - old_c[initial]
                    or pdi != reward_pdi - expense_pdi):
                raise ArithmeticError("full exact PDI/reward/fee identity failed")
            at_first = []
            for action in range(6):
                if masks[first][action]:
                    rq, cq = q_channels(first, action, old_r, old_c)
                    q = rq - cq
                    at_first.append(dict(action=NAMES[action], legal=True, old_true_Q=tagged(q),
                        old_advantage=tagged(q - old_v[first]), old_reward_Q=tagged(rq), old_expense_Q=tagged(cq)))
                else:
                    at_first.append(dict(action=NAMES[action], legal=False, old_true_Q=None, old_advantage=None))
            score_records = {}
            for arm in case_spec["score_arms"]:
                arm_row = arm_rows[arm]
                key, head_sha = arm_row["routed_key"], arm_row["routed_head_sha256"]
                head = heads[key]
                if head.shape != (4, 49) or sha(np.ascontiguousarray(head, dtype="<f8").tobytes()) != head_sha:
                    raise ValueError("sealed head bytes differ")
                if arm != "KEEP" and not np.array_equal(head[3], heads[arm_rows["KEEP"]["routed_key"]][3]):
                    raise ValueError("this diagnosis requires fixed B")
                if work["score_calls"] >= protocol["maximum_head_calls"]:
                    raise RuntimeError("fixed extra head-call cap")
                scores, belief, logits = vg.strict_scores(head, hidden[first:first + 1])
                work["score_calls"] += 1
                work["score_rows"] += 1
                legal_scores = np.where(masks[first], scores[0], -np.inf)
                winner = int(legal_scores.argmax())
                saved = int(arrays[head_sha + "_actions"][first])
                if winner != saved:
                    raise ArithmeticError("single-row forward does not replay original action")
                runner_up = max(float(legal_scores[a]) for a in range(6) if a != winner)
                score_records[arm] = dict(head_sha256=head_sha, six_scores=scores[0].tolist(),
                    belief=float(belief[0]), winner=NAMES[winner], saved_action_replayed=True,
                    winner_margin=float(legal_scores[winner]) - runner_up,
                    parent_winner_minus_edited_winner=float(scores[0, old_actions[first]] - scores[0, new_actions[first]]))
            negatives = [x for x in nodes if from_pair(x["pdi_contribution"]) < 0]
            negatives.sort(key=lambda x: from_pair(x["pdi_contribution"]))
            new_negatives = [x for x in negatives if x["newly_reached"]]
            case_dir = args.output / (str(fit) + "_" + domain)
            case_dir.mkdir(mode=0o700)
            node_pin = write(case_dir / "EXACT_NODE_DECOMPOSITION.json", nodes)
            case_result = dict(fit=fit, domain=domain, index=row["index"], fingerprint=row["fingerprint"],
                graph_sha256=row["graph_sha256"], features_sha256=row["features_sha256"],
                bound_actions_occupancies_sha256=row["bound_actions_occupancies_sha256"],
                state_count=n, edge_count=edge_count, first_old_occupied_flip=first,
                first_flip_tick=graph["states"][first]["tick"], first_flip_state=graph["states"][first],
                old_action=NAMES[old_actions[first]], edited_action=NAMES[new_actions[first]],
                exact_old_initial=tagged(old_v[initial]), exact_new_initial=tagged(new_v[initial]),
                exact_delta=tagged(pdi), exact_old_reward=tagged(old_r[initial]),
                exact_new_reward=tagged(new_r[initial]), exact_old_expense=tagged(old_c[initial]),
                exact_new_expense=tagged(new_c[initial]), exact_reward_delta=tagged(reward_pdi),
                exact_expense_delta=tagged(expense_pdi), exact_PDI_residual=tagged(Fraction(0)),
                six_old_true_Q_and_advantages=at_first, actual_first_node_scores=score_records,
                saved_original_parent_report=row["distinct_head_summaries"][old_sha]["report"],
                saved_original_candidate_report=row["distinct_head_summaries"][new_sha]["report"],
                old_occupied_flip_count=len(old_occupied_flips),
                newly_reached_count=sum(old_d[i] == 0 and new_d[i] > 0 for i in range(n)),
                negative_reached_nodes=len(negatives), newly_reached_negative_nodes=len(new_negatives),
                total_negative_contribution=tagged(sum((from_pair(x["pdi_contribution"]) for x in negatives), Fraction(0))),
                total_newly_reached_negative_contribution=tagged(sum((from_pair(x["pdi_contribution"]) for x in new_negatives), Fraction(0))),
                largest_negative_contributions=negatives[:8], largest_newly_reached_negative_contributions=new_negatives[:8],
                complete_node_decomposition=node_pin, maximum_exact_probability_error=tagged(mass_error))
            write(case_dir / "RESULT.json", case_result)
            cases.append(case_result)
        budget()
        if work["score_calls"] != 5 or work["score_rows"] != 5:
            raise ArithmeticError("fixed completed row-call accounting")
        result = dict(schema="hepta-two-fixed-confirmation-harms-posthoc-v1", status="TWO_CASES_COMPLETE",
            source_sha256=sha(Path(__file__).read_bytes()), protocol_sha256=sha(protocol_bytes),
            original_confirmation_result_sha256=protocol["result_sha256"], cases=cases,
            work=work, original_work={key: vg.WORK[key] - before[key] for key in before},
            numerical_capsule=numeric, cpu_seconds=time.process_time() - started,
            process_cpu_seconds=time.process_time(), wall_seconds=time.monotonic() - wall,
            new_candidates=0, new_worlds=0, gradients=0, hidden_forwards=0, production_promotions=0,
            scope="Post-hoc mechanism attribution on exactly two already-opened confirmation cases; no new statistical confirmation.")
        if (args.output.stat().st_dev, args.output.stat().st_ino) != identity:
            raise RuntimeError("owned output directory changed")
        pin = write(args.output / "RESULT.json", result)
        print(json.dumps(dict(status=result["status"], result=pin, work=work), sort_keys=True), flush=True)
    except Exception:
        if (args.output.stat().st_dev, args.output.stat().st_ino) == identity:
            try:
                write(args.output / "FAILURE.json", dict(traceback=traceback.format_exc(), work=work,
                    original_work=None if vg is None else dict(vg.WORK),
                    cpu_seconds=time.process_time() - started, no_retry=True))
            except Exception:
                pass
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("fresh-root", "cohort", "numeric-control", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
