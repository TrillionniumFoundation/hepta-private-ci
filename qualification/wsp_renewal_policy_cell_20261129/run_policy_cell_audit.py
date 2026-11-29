"""Independent TRAIN-only audit; never imports old process admission as a pass."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from policy_geometry import pair_boundary, promoting_delta, numerical_checks

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=1, allow_nan=False)
        handle.write("\n")


def old_policy_q(graph, values):
    q = np.asarray(graph["terminal"], dtype=np.float64).copy()
    masks = np.asarray(graph["masks"], dtype=bool)
    for index, actions in enumerate(graph["edges"]):
        for offset, edges in enumerate(actions):
            if masks[index, offset + 1]:
                q[index, offset + 1] = sum(
                    p * (float(values[after]) - fee) for p, after, fee in edges if p)
    return q


def run(args, attempt):
    protocol_path = ROOT / "PROTOCOL_FROZEN.json"
    protocol = json.loads(protocol_path.read_text())
    def budget():
        if time.process_time() - attempt["cpu_start"] > protocol["cpu_seconds_cap"]:
            raise TimeoutError("fixed cooperative CPU cap; no adaptive replacement")
    work = attempt["work"]
    def counted(key, amount=1):
        work[key] = work.get(key, 0) + amount
    if protocol["schema"] != "hepta-renewal-policy-cell-audit-v1":
        raise ValueError("protocol schema")
    for path, expected in protocol["source_sha256"].items():
        budget(); counted("new_source_pin_checks")
        if sha(ROOT / path) != expected:
            raise ValueError("new source pin changed: " + path)
    budget(); counted("original_protocol_pin_checks")
    if sha(args.original_protocol) != protocol["original_protocol_sha256"]:
        raise ValueError("original input selection changed")
    for spec in protocol["loader_source_pins"]:
        budget(); counted("loader_source_pin_checks")
        if sha(args.pinned / spec["path"]) != spec["sha256"]:
            raise ValueError("pinned loader changed")
    sys.path.insert(0, str(args.pinned))
    import study_io
    import value_graph as vg
    import data_contract as dc
    attempt["original_work"] = vg.WORK

    original = dc.read(args.original_protocol)
    if original["fit_ids"] != protocol["fit_ids"]:
        raise ValueError("fit order changed")
    args.output.mkdir(parents=True, exist_ok=False)
    attempt["owned"] = True
    stat = args.output.stat()
    attempt["directory_identity"] = (stat.st_dev, stat.st_ino)
    save(args.output / "ATTEMPT_CLAIM.json", dict(protocol_sha256=sha(protocol_path),
        owner="this process created this directory exclusively"))
    budget(); counted("numeric_preflight_calls")
    numeric = numerical_checks(work)
    save(args.output / "NUMERICAL_PREFLIGHT.json", numeric)
    parents, world_records, saved_heads = {}, [], {}
    for fit in protocol["fit_ids"]:
        budget(); counted("gen_input_reader_calls")
        base, items = study_io.gen_items(original, args.inputs, fit)
        if len(items) != protocol["worlds_per_fit"]:
            raise ValueError("GEN count changed")
        anchor = dc.head(base)
        counted("exact_radius_checks")
        radius = dc.exact_radius(anchor)["numeric_radius"]
        cache, occupied_hidden, pair_rows = [], [], []
        best = {"Q": None, "B": None}
        unknown = ties = 0
        min_any = min_profitable = None
        for item_index, item in enumerate(items):
            budget()
            H, graph = item["H"], item["graph"]
            if H.shape != (len(graph["states"]), 49) or not np.isfinite(H).all():
                raise ValueError("complete H layout")
            if not np.array_equal(H[:, 48], np.ones(len(H))):
                raise ValueError("bias column")
            masks = np.asarray(graph["masks"], dtype=bool)
            if not masks[:, [0, 4, 5]].all():
                raise ValueError("terminal legality assumption")
            scores, _, logits = vg.strict_scores(anchor, H)
            if float(np.max(np.abs(scores[:, 5] - np.tanh(logits[:, 3] / 2)))) > 1e-12:
                raise ArithmeticError("sigmoid/tanh functional mismatch")
            report, detail = vg.evaluate(graph, scores)
            counted("incumbent_q_sweeps")
            q = old_policy_q(graph, detail["values"])
            advantage = q - detail["values"][:, None]
            positive = np.flatnonzero(detail["occupancy"] > 0)
            occupied_hidden.append(H[positive])
            cache.append((item, scores, logits, report, detail, advantage))
            for index in positive:
                budget()
                winner = int(detail["actions"][index])
                hnorm = float(np.linalg.norm(H[index]))
                pairs = []
                for target in np.flatnonzero(masks[index]):
                    target = int(target)
                    if target == winner:
                        continue
                    if scores[index, target] == scores[index, winner]:
                        ties += 1
                    boundary = pair_boundary(logits[index], winner, target, work)
                    adv = float(advantage[index, target])
                    if boundary is None:
                        unknown += 1
                    else:
                        distance = boundary["distance"] / hnorm
                        pairs.append(dict(action=target, distance=distance,
                            advantage=adv, kind=boundary["kind"],
                            root_residual=boundary["root_residual"],
                            competitor_wins_pair_tie=boundary["competitor_wins_pair_tie"]))
                        min_any = distance if min_any is None else min(min_any, distance)
                        if adv > protocol["positive_advantage_tolerance"]:
                            min_profitable = distance if min_profitable is None else min(min_profitable, distance)
                    if adv <= protocol["positive_advantage_tolerance"]:
                        continue
                    proposed = promoting_delta(logits[index], scores[index], masks[index], target, H[index], work)
                    if proposed is None:
                        continue
                    delta, family, row = proposed
                    norm = float(np.linalg.norm(delta))
                    if norm > radius * (1 - protocol["radius_interior_fraction"]):
                        continue
                    counted("within_numeric_radius_promotions")
                    gain = float(detail["occupancy"][index]) * adv
                    key = (norm, -gain, int(item["world_index"]), int(index), target)
                    record = dict(key=key, delta=delta, row=row, item_index=item_index,
                                  state=int(index), target=target, ideal_gain=gain)
                    if best[family] is None or key < best[family]["key"]:
                        best[family] = record
                pair_rows.append(dict(world_index=int(item["world_index"]), state=int(index),
                    winner=winner, occupancy=float(detail["occupancy"][index]), pairs=pairs))
        budget(); counted("occupied_hidden_svd_calls")
        counted("occupied_hidden_svd_rows", sum(len(h) for h in occupied_hidden))
        spectrum = np.linalg.svd(np.concatenate(occupied_hidden), compute_uv=False)
        budget()
        result = dict(radius=radius, geometry_unknown_pairs=unknown, winner_pair_ties=ties,
            minimum_available_boundary_norm=min_any, minimum_profitable_pair_boundary_norm=min_profitable,
            complete_first_divergence_estimate=unknown == 0,
            outward_rounded_certificate=False, occupied_hidden_singular_values=spectrum.tolist(),
            occupied_hidden_rank_at_relative_1e_10=int(np.count_nonzero(spectrum > spectrum[0] * 1e-10)),
            methods={})
        save(args.output / f"PAIR_ROWS_{fit}.json", pair_rows)
        for family in ("Q", "B"):
            budget()
            selected = best[family]
            if selected is None:
                result["methods"][family] = dict(status="ABSTAIN_NO_ADMISSIBLE_POSITIVE_TARGET")
                continue
            item, scores, logits, old_report, old_detail, advantage = cache[selected["item_index"]]
            chosen, reverse = anchor.copy(), anchor.copy()
            row, delta = selected["row"], selected["delta"]
            chosen[row] = anchor[row] + delta[row]
            reverse[row] = anchor[row] - delta[row]
            counted("exact_radius_checks")
            _, exact = dc.model_with_head(base, chosen, family)
            counted("exact_radius_checks")
            _, reverse_exact = dc.model_with_head(base, reverse, family)
            point_scores, _, _ = vg.strict_scores(chosen, item["H"][selected["state"]:selected["state"] + 1])
            mask = np.asarray(item["graph"]["masks"], dtype=bool)[selected["state"]]
            actual = int(np.where(mask, point_scores[0], -np.inf).argmax())
            if actual != selected["target"]:
                raise ArithmeticError("prescribed local argmax failed; no adaptive dose")
            oracle_scores = scores.copy()
            oracle_scores[selected["state"], selected["target"]] = float(scores[selected["state"]].max()) + 1
            oracle_report, _ = vg.evaluate(item["graph"], oracle_scores)
            oracle_gain = oracle_report["utility"] - old_report["utility"]
            if abs(oracle_gain - selected["ideal_gain"]) > 1e-10:
                raise ArithmeticError("single DAG node causal identity")
            method = dict(status="EVALUATED_DIAGNOSTIC_ONLY", world_index=int(item["world_index"]),
                state=selected["state"], target=selected["target"], exact_radius=exact,
                reverse_exact_radius=reverse_exact, selection_key=list(selected["key"]),
                node_oracle_gain=oracle_gain, local_argmax=actual,
                candidate_sha256=hashlib.sha256(chosen.astype("<f8").tobytes()).hexdigest(),
                reverse_sha256=hashlib.sha256(reverse.astype("<f8").tobytes()).hexdigest())
            for name, rows in (("chosen", chosen), ("reverse", reverse)):
                changes, changed_old, changed_all = [], 0, 0
                for entry in cache:
                    budget()
                    ci, _, _, cr, cd, ca = entry
                    cs, _, _ = vg.strict_scores(rows, ci["H"])
                    nr, nd = vg.evaluate(ci["graph"], cs, cd["occupancy"])
                    change = nr["utility"] - cr["utility"]
                    changes.append(change)
                    different = nd["actions"] != cd["actions"]
                    changed_old += int(np.count_nonzero(different & (cd["occupancy"] > 0)))
                    changed_all += int(np.count_nonzero(different))
                    advantage_sum = float(nd["occupancy"] @ ca[np.arange(len(ca)), nd["actions"]])
                    if abs(advantage_sum - change) > 1e-10 * (1 + abs(change)):
                        raise ArithmeticError("incumbent-policy performance difference")
                    world_records.append(dict(fit=fit, family=family, variant=name,
                        world_index=int(ci["world_index"]), utility_delta=change,
                        original=cr, candidate=nr, incumbent_advantage_sum=advantage_sum,
                        minimum_selected_incumbent_advantage=float(ca[np.arange(len(ca)), nd["actions"]].min())))
                mean = float(np.mean(changes))
                method[name] = dict(mean_utility_delta=mean, worst_world_delta=min(changes),
                    worlds_losing_more_than_point05=sum(x < -0.05 for x in changes),
                    changed_originally_occupied_actions=changed_old, changed_all_actions=changed_all,
                    actual_minus_node_oracle_mean=mean - (oracle_gain / len(cache) if name == "chosen" else 0))
                saved_heads[f"fit{fit}_{family}_{name}"] = rows
            result["methods"][family] = method
        parents[str(fit)] = result
        save(args.output / f"PARENT_{fit}.json", result)
        budget()
    save(args.output / "WORLD_RECORDS.json", world_records)
    with (args.output / "CANDIDATE_HEADS.npz").open("xb") as handle:
        np.savez_compressed(handle, **saved_heads)
    result = dict(status="COMPLETED_TRAIN_DIAGNOSTIC", protocol_sha256=sha(protocol_path),
        execution_scope="independent current-runtime ordered F64; old numeric admission not rerun",
        numeric_preflight=numeric, parents=parents,
        work={"original_forward_and_dp": dict(vg.WORK), "audit": dict(work)},
        neural_optimizer_steps=0, neural_objective_gradients=0, fresh_worlds=0, production_promotions=0,
        wall_seconds=time.monotonic() - attempt["wall_start"],
        cpu_seconds=time.process_time() - attempt["cpu_start"],
        raw_heads_sha256=sha(args.output / "CANDIDATE_HEADS.npz"))
    save(args.output / "RESULT.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("output", "inputs", "pinned", "original-protocol"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    attempt = dict(owned=False, directory_identity=None, work={}, original_work={},
                   wall_start=time.monotonic(), cpu_start=time.process_time())
    try:
        run(args, attempt)
    except Exception:
        error = traceback.format_exc()
        if attempt["owned"]:
            try:
                stat = args.output.stat()
                if (stat.st_dev, stat.st_ino) == attempt["directory_identity"]:
                    save(args.output / "FAILURE.json", dict(status="FAILED_NO_ADOPTION",
                        traceback=error, partial_work=dict(attempt["work"]),
                        partial_original_work=dict(attempt["original_work"]),
                        wall_seconds=time.monotonic() - attempt["wall_start"],
                        cpu_seconds=time.process_time() - attempt["cpu_start"]))
            except Exception as ledger_error:
                print("failure ledger could not be saved: " + repr(ledger_error), file=sys.stderr)
        raise
