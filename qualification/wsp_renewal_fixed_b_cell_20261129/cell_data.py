"""Source-bound all-parent numeric preflight; no candidate or QP is created."""
from fractions import Fraction
import numpy as np
from exact_dag_certificate import TERMINAL, pair, validate
from cell_io import array_hash, arrays
from policy_cell import positive_support


def count(work, budget, name, amount=1):
    work[name] = work.get(name, 0) + amount
    budget()


def fixed_b_optimum(graph, scores, target, work, budget):
    count(work, budget, "preflight_graph_validation_attempts")
    checked = validate(graph, target, target)
    n, order, initial, masks, terminal, edges, _, _ = checked
    count(work, budget, "preflight_graph_validations_completed")
    count(work, budget, "fixed_b_exact_DP_attempts")
    values, observed, optimal = [Fraction(0)] * n, [0] * n, [[] for _ in range(n)]
    for node in reversed(order):
        count(work, budget, "fixed_b_exact_DP_nodes")
        terminals = [a for a in TERMINAL if masks[node][a]]
        if not terminals:
            raise ValueError("fixed legal terminal absent")
        winner = max(terminals, key=lambda a: (float(scores[node, a]), -a))
        options = [(terminal[node][winner], -winner)]
        for action in (1, 2, 3):
            if not masks[node][action]:
                continue
            value = sum((p * (values[after] - fee)
                for p, after, fee in edges[node][action - 1]), Fraction(0))
            count(work, budget, "fixed_b_exact_DP_edges", len(edges[node][action - 1]))
            options.append((value, -action))
        values[node], negative = max(options)
        observed[node] = -negative
        optimal[node] = sorted(-a for value, a in options if value == values[node])
    count(work, budget, "fixed_b_exact_DPs_completed")
    if observed != target:
        node = next(i for i in range(n) if observed[i] != target[i])
        raise ValueError("fixed saved UB policy/tie differs: "
            + str(dict(node=node, expected_action=target[node], rebuilt_action=observed[node])))
    support = positive_support(checked, target, work, budget)
    return dict(initial=pair(values[initial]), optimal_actions=optimal, support=support,
        support_unique=all(len(optimal[node]) == 1 for node in support))


def source_manifest(spec, bank_parent):
    if bank_parent["status"] != "BANK83_GENERATION_DIAGNOSTIC_COMPLETE":
        raise ValueError("original Bank source incomplete")
    rows = bank_parent["source_reconstruction"]
    if len(rows) != 32 or len({row["world_index"] for row in rows}) != 32:
        raise ValueError("all32 unique authenticated score identities required")
    actual = {row["world_index"]: row["graph_sha256"] for row in rows}
    expected = {row["world_index"]: row["graph"]["sha256"] for row in spec["graphs"]}
    if actual != expected:
        raise ValueError("cached score graph identities differ")
    return {row["world_index"]: row for row in rows}


def preflight_parent(fit, inputs, original, bank, target_root, protocol, modules, work, budget):
    study_io, value_graph, data_contract = modules
    count(work, budget, "gen_input_reader_calls")
    base, items = study_io.gen_items(original, inputs, fit)
    parent = data_contract.head(base)
    if (parent.shape != (4, 49) or not np.isfinite(parent).all()
            or len(items) != 32):
        raise ValueError("original five-parent profile")
    spec = original["fits"][str(fit)]
    manifest = source_manifest(spec, bank["parents"][str(fit)])
    expected_target = protocol["target_archive_sha256"][str(fit)]
    worlds, records = [], []
    with arrays(target_root / str(fit) / "ENVELOPE_ACTIONS.npz", expected_target) as archive:
        expected_keys = {str(row["world_index"]) + "/" + kind
            for row in spec["graphs"] for kind in ("terminal_winners", "fixed_b_actions", "all_actions")}
        if set(archive.files) != expected_keys:
            raise ValueError("complete original envelope action archive")
        for item in items:
            budget()
            index, graph, h = item["world_index"], item["graph"], item["H"]
            if (h.shape != (len(graph["states"]), 49) or not np.isfinite(h).all()
                    or not np.array_equal(h[:, 48], np.ones(len(h)))
                    or np.any(np.abs(h) > 1)):
                raise ValueError("original tanh48/bias1 hidden cache")
            count(work, budget, "parent_score_calls_attempted")
            scores, _, _ = value_graph.strict_scores(parent, h)
            count(work, budget, "parent_score_calls_completed")
            count(work, budget, "parent_score_rows_completed", len(h))
            score_sha = array_hash(scores)
            if score_sha != manifest[index]["scores_sha256"]["original_belief"]:
                raise ValueError("NUMERICAL_PROFILE_UNQUALIFIED: full six-score bit parity; "
                    + str(dict(world_index=int(index), observed_sha256=score_sha,
                        expected_sha256=manifest[index]["scores_sha256"]["original_belief"])))
            count(work, budget, "full_six_score_bit_parity_passes")
            raw_target = archive[str(index) + "/fixed_b_actions"]
            if raw_target.dtype != np.dtype("int8") or raw_target.shape != (len(h),):
                raise ValueError("original optimal action dtype/shape")
            target = raw_target.tolist()
            try:
                upper = fixed_b_optimum(graph, scores, target, work, budget)
            except ValueError as error:
                raise ValueError("world_index=" + str(index) + "; " + str(error)) from error
            count(work, budget, "parent_F64_DP_attempts")
            old_report, old_detail = value_graph.evaluate(graph, scores)
            count(work, budget, "parent_F64_DPs_completed")
            worlds.append(dict(graph=graph, H=h, original_scores=scores, desired=target,
                upper_initial=upper["initial"], optimal_actions=upper["optimal_actions"],
                target_support=upper["support"], support_unique=upper["support_unique"],
                old_report=old_report,
                old_actions=old_detail["actions"].tolist(), world_index=int(index),
                graph_sha256=item["graph_pin"]["sha256"]))
            records.append(dict(world_index=int(index), graph_sha256=item["graph_pin"]["sha256"],
                state_order_sha256=graph["state_order_sha256"], full_score_sha256=score_sha,
                target_action_sha256=array_hash(raw_target, "i1"),
                verified_upper_initial=upper["initial"],
                support_unique=upper["support_unique"], support_nodes=len(upper["support"]),
                optimal_actions_sha256=array_hash(np.asarray([[int(a in aa) for a in range(6)]
                    for aa in upper["optimal_actions"]], dtype=np.int8), "i1"),
                old_F64_utility=old_report["utility"]))
    return base, worlds, dict(fit=fit, original_model_sha256=spec["model"]["sha256"],
        hidden_cache_sha256=spec["hidden"]["sha256"], target_archive_sha256=expected_target,
        parent_head_sha256=array_hash(parent), records=records,
        full_six_score_bit_parity=True, exact_optimal_policy_rebuilt=True)
