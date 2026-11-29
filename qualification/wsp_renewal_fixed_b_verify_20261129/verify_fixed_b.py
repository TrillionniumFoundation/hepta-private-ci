"""Re-forward and certify only the already sealed five R2 Belief heads."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def head_sha(head):
    return hashlib.sha256(np.ascontiguousarray(head, dtype="<f8").tobytes()).hexdigest()


def save(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=1, allow_nan=False)
        handle.write("\n")


def run(args, state):
    protocol_path = ROOT / "PROTOCOL_FROZEN.json"
    protocol = json.loads(protocol_path.read_text())
    for name, pin in protocol["source_sha256"].items():
        if sha(ROOT / name) != pin:
            raise ValueError("verification source changed")
    if (sha(args.r2_result) != protocol["r2_result_sha256"]
            or sha(args.r2_heads) != protocol["r2_heads_sha256"]
            or sha(args.original_protocol) != protocol["original_protocol_sha256"]):
        raise ValueError("fixed original evidence changed")
    for item in protocol["loader_pins"]:
        if sha(args.pinned / item["path"]) != item["sha256"]:
            raise ValueError("original loader changed")
    exact_root = ROOT.parent / "wsp_renewal_exact_certificate_20261129"
    if sha(exact_root / "exact_dag_certificate.py") != protocol["exact_checker_sha256"]:
        raise ValueError("independent checker changed")
    sys.path[:0] = [str(args.pinned), str(exact_root)]
    import study_io as io
    import data_contract as dc
    import value_graph as vg
    import exact_dag_certificate as exact
    from absorption_certificate import certify_absorption, charge
    old = dc.read(args.r2_result)
    original = dc.read(args.original_protocol)
    if original["fit_ids"] != [row["fit"] for row in protocol["cases"]]:
        raise ValueError("original parent order")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    stat = args.output.stat()
    state.update(owned=True, identity=(stat.st_dev, stat.st_ino), original_work=vg.WORK)
    save(args.output / "PROTOCOL_COPY.json", protocol)
    work, parents = state["work"], state["parents"]
    def budget():
        if time.process_time() - state["cpu_start"] > protocol["cpu_seconds_total"]:
            raise TimeoutError("fixed read-only verification budget; no retries")
    with np.load(args.r2_heads, allow_pickle=False) as archive:
        for case in protocol["cases"]:
            budget()
            fit = case["fit"]
            record = old["parents"][str(fit)]["methods"]["B"]
            if ((record["world_index"], record["state"], record["target"]) !=
                    (case["world"], case["node"], case["target"])
                    or record["candidate_sha256"] != case["head_sha256"]):
                raise ValueError("fixed R2 target metadata changed")
            candidate = archive["fit" + str(fit) + "_B_chosen"].copy()
            if (candidate.shape != (4, 49) or candidate.dtype != np.dtype("float64")
                    or not np.isfinite(candidate).all() or head_sha(candidate) != case["head_sha256"]):
                raise ValueError("fixed candidate head changed")
            charge(work, "gen_input_reader_calls")
            base, items = io.gen_items(original, args.inputs, fit)
            parent = dc.head(base)
            if len(items) != 32 or candidate[:3].tobytes() != parent[:3].tobytes():
                raise ValueError("original Q rows or GEN world profile changed")
            charge(work, "exact_radius_checks")
            radius = dc.exact_radius(parent, candidate)
            if not radius["within_shared_ball"]:
                raise ValueError("sealed candidate violates original represented radius")
            worlds, bound_actions, changes, target_seen = [], {}, [], False
            for item in items:
                budget()
                h, graph = item["H"], item["graph"]
                if (h.shape != (len(graph["states"]), 49) or not np.isfinite(h).all()
                        or not np.array_equal(h[:, 48], np.ones(len(h)))):
                    raise ValueError("authenticated finite augmented H profile")
                scores, _, _ = vg.strict_scores(parent, h)
                old_report, old_detail = vg.evaluate(graph, scores)
                scores, _, _ = vg.strict_scores(candidate, h)
                new_report, new_detail = vg.evaluate(graph, scores, old_detail["occupancy"])
                old_actions, new_actions = old_detail["actions"].tolist(), new_detail["actions"].tolist()
                selected_world = int(item["world_index"]) == case["world"]
                target = case["node"] if selected_world else None
                if selected_world:
                    if target_seen or new_actions[target] != case["target"]:
                        raise ValueError("actual selected action or unique target world changed")
                    target_seen = True
                certificate = certify_absorption(
                    graph, old_actions, new_actions, target, exact, work, budget)
                delta = new_report["utility"] - old_report["utility"]
                changes.append(delta)
                world_key = str(item["world_index"])
                bound_actions[world_key + "/old"] = np.asarray(old_actions, dtype=np.int8)
                bound_actions[world_key + "/candidate"] = np.asarray(new_actions, dtype=np.int8)
                worlds.append(dict(world_index=item["world_index"],
                    graph_sha256=item["graph_pin"]["sha256"], f64_delta=delta,
                    original=old_report, candidate=new_report, certificate=certificate))
            if not target_seen:
                raise ValueError("fixed selected world missing")
            mean, worst = float(np.mean(changes)), min(changes)
            if mean != record["chosen"]["mean_utility_delta"] or worst != record["chosen"]["worst_world_delta"]:
                raise ArithmeticError("current ordered-F64 replay differs from sealed R2 summary")
            quality = mean > original["mean_improvement_threshold"] and worst >= -original["maximum_selection_world_loss"]
            pin = dc.save_arrays(args.output / ("ACTIONS_" + str(fit) + ".npz"), **bound_actions)
            save(args.output / ("WORLDS_" + str(fit) + ".json"), worlds)
            result = dict(status="EXACT_FIXED_B_ABSORPTION_VERIFIED", fit=fit,
                fixed_case=case, parent_model_sha256=original["fits"][str(fit)]["model"]["sha256"],
                actions_sha256=pin["sha256"], exact_radius=radius,
                f64_mean_utility_delta=mean, f64_worst_world_delta=worst,
                original_gen_gate=quality, actual_worlds_verified=len(worlds),
                new_candidates=0, new_model_parameters=0)
            parents[str(fit)] = result
            save(args.output / ("PARENT_" + str(fit) + ".json"), result)
    result = dict(status="READ_ONLY_FIXED_CANDIDATE_VERIFICATION_COMPLETE", parents=parents,
        protocol_sha256=sha(protocol_path), work=work, original_work=dict(vg.WORK),
        cpu_seconds=time.process_time() - state["cpu_start"],
        wall_seconds=time.monotonic() - state["wall_start"],
        new_candidates=0, neural_gradients=0, neural_backprop_steps=0, fresh_worlds=0, promotions=0)
    save(args.output / "RESULT.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "r2-result", "r2-heads", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    state = dict(owned=False, identity=None, parents={}, work={}, original_work={},
                 cpu_start=time.process_time(), wall_start=time.monotonic())
    try:
        run(args, state)
    except Exception:
        if state["owned"]:
            try:
                stat = args.output.stat()
                if (stat.st_dev, stat.st_ino) == state["identity"]:
                    save(args.output / "FAILURE.json", dict(status="VERIFICATION_FAILED_NO_RETRY",
                        traceback=traceback.format_exc(), completed_parents=state["parents"],
                        partial_work=state["work"], partial_original_work=dict(state["original_work"]),
                        cpu_seconds=time.process_time() - state["cpu_start"],
                        wall_seconds=time.monotonic() - state["wall_start"]))
            except Exception as failure:
                print("failure ledger could not be saved: " + repr(failure), file=sys.stderr)
        raise
