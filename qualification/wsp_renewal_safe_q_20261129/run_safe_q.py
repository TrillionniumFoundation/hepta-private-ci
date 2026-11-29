"""Real fixed-profile execution; private inputs/heads never belong in public CI."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_value(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def save(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, default=json_value, sort_keys=True, indent=1, allow_nan=False)
        handle.write("\n")


def from_pair(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def array_hash(array):
    return hashlib.sha256(memoryview(np.ascontiguousarray(array, dtype="<f8"))).hexdigest()


def one_parent(fit, inputs, original, directory, modules, state, protocol):
    io, vg, dc, exact, core = modules
    work = state["work"]
    def budget():
        if time.process_time() - state["cpu_start"] > protocol["cpu_seconds_per_parent"]:
            raise TimeoutError("fixed per-parent cooperative CPU budget; no retry")
    core.charge(work, "gen_input_reader_calls")
    base, items = io.gen_items(original, inputs, fit)
    parent = dc.head(base)
    if parent.shape != (4, 49) or len(items) != 32 or not np.isfinite(parent).all():
        raise ValueError("original fixed head/GEN profile")
    worlds = []
    for item in items:
        budget()
        graph, h = item["graph"], item["H"]
        masks = np.asarray(graph["masks"], bool)
        if (h.shape != (len(graph["states"]), 49) or not np.isfinite(h).all()
                or not np.array_equal(h[:, 48], np.ones(len(h)))
                or masks.shape != (len(h), 6) or not masks[:, [0, 4, 5]].all()):
            raise ValueError("complete augmented hidden/terminal profile")
        scores, _, _ = vg.strict_scores(parent, h)
        old_report, old_detail = vg.evaluate(graph, scores)
        actions = old_detail["actions"].tolist()
        core.charge(work, "exact_graph_validation_calls")
        checked = exact.validate(graph, actions, actions)
        context = core.old_context(checked, actions, work, budget)
        worlds.append(dict(graph=graph, H=h, masks=masks, scores=scores,
            actions=actions, context=context, old_report=old_report,
            world_index=int(item["world_index"]), graph_sha256=item["graph_pin"]["sha256"]))
    selected = core.select_target(worlds, work, budget)
    if selected is None:
        return dict(status="NO_REACHABLE_POSITIVE_TARGET", work=work)
    matrix, rhs, identities, path = core.constraints(worlds, selected, work, budget)
    delta, multipliers, solver = core.solve_dual(matrix, rhs, work, budget)
    dual = core.exact_dual(matrix, rhs, multipliers, parent[:3], work, budget)
    core.charge(work, "dual_artifact_writes")
    dual_pin = dc.save_arrays(directory / "DUAL_AND_DELTAS.npz",
        multipliers=multipliers, constraint_identities=np.asarray(identities, dtype=np.int64),
        delta=delta.reshape(3, 49), local_delta=selected["local_delta"])
    target_world = worlds[selected["world"]]
    target_advantage = target_world["context"]["advantage"][selected["node"]][selected["target"]]
    target = {key: selected[key] for key in ("world", "node", "target", "path_gain_bound")}
    target.update(world_index=target_world["world_index"], path_predecessors=path,
        graph_sha256=target_world["graph_sha256"],
        state_order_sha256=target_world["graph"]["state_order_sha256"],
        target_advantage=target_advantage,
        path_weight=target_world["context"]["path_weights"][selected["node"]],
        isolated_delta_norm=float(np.linalg.norm(selected["local_delta"])))
    records, sealed = {}, {}
    proposals = {"unprotected_local": selected["local_delta"], "safe_qp": delta.reshape(3, 49)}
    for name, change in proposals.items():
        budget()
        candidate = parent.copy()
        candidate[:3] = parent[:3] + change
        core.charge(work, "exact_radius_checks")
        radius = dc.exact_radius(parent, candidate)
        records[name] = dict(radius=radius)
        if name == "safe_qp" and dual["recorded_constraint_ball_excluded"]:
            records[name]["status"] = "RECORDED_HALFSPACE_BALL_EXCLUDED"
            continue
        if not radius["within_shared_ball"]:
            records[name]["status"] = "REPRESENTED_RADIUS_REJECTED"
            continue
        core.charge(work, "exact_radius_checks")
        model, _ = dc.model_with_head(base, candidate, "Q")
        pin = dc.save(directory / (name + ".model.json.gz"), model)
        restored = dc.head(dc.read(pin["path"]))
        if restored.tobytes() != candidate.tobytes():
            raise ArithmeticError("serialized model changed represented head bytes")
        sealed[name] = pin
        records[name].update(status="SEALED_FOR_GENERATION_AUDIT", model_sha256=pin["sha256"])
    save(directory / "CANDIDATES_SEALED.json", dict(target=target, candidates=sealed,
        solver=solver, dual=dual, matrix_sha256=array_hash(matrix), rhs_sha256=array_hash(rhs),
        dual_artifact=dual_pin, method_sha256=protocol["method_sha256"], held_loaded=False))
    for name, pin in sealed.items():
        budget()
        if digest(pin["path"]) != pin["sha256"]:
            raise ValueError("sealed model changed")
        candidate = dc.head(dc.read(pin["path"]))
        changes, certificates, all_safe, bound_actions = [], [], True, {}
        target_ok = path_ok = False
        target_delta = target_f64_delta = None
        for world_index, item in enumerate(worlds):
            budget()
            scores, _, _ = vg.strict_scores(candidate, item["H"])
            report, detail = vg.evaluate(item["graph"], scores)
            actions = detail["actions"].tolist()
            core.charge(work, "exact_certificate_calls")
            certificate = exact.certify(item["graph"], item["actions"], actions)
            core.charge(work, "independent_exact_policy_DPs", 2)
            core.charge(work, "independent_exact_occupancy_passes")
            safe = certificate["all_graph_selected_advantages_nonnegative"]
            all_safe = all_safe and safe
            change = report["utility"] - item["old_report"]["utility"]
            changes.append(change)
            key = str(item["world_index"])
            bound_actions[key + "/old"] = np.asarray(item["actions"], dtype=np.int8)
            bound_actions[key + "/candidate"] = np.asarray(actions, dtype=np.int8)
            certificates.append(dict(world_index=item["world_index"], f64_delta=change,
                graph_sha256=item["graph_sha256"], parent_action_sha256=item["old_report"]["action_sha256"],
                f64_parent_utility=item["old_report"]["utility"], f64_candidate_utility=report["utility"],
                exact=certificate, deployed_action_sha256=report["action_sha256"]))
            if world_index == selected["world"]:
                target_ok = actions[selected["node"]] == selected["target"]
                path_ok = all(actions[node] == item["actions"][node] for node in path)
                target_delta = from_pair(certificate["initial_delta"])
                target_f64_delta = change
        condition = all_safe and target_ok and path_ok
        if condition and target_delta < selected["path_gain_bound"]:
            raise ArithmeticError("exact preserved-path improvement bound failed")
        mean, worst = float(np.mean(changes)), min(changes)
        quality = mean > original["mean_improvement_threshold"] and worst >= -original["maximum_selection_world_loss"]
        witnessed = condition and quality and worst >= -1e-10 and target_f64_delta > 0
        status = ("PATH_SAFE_STRICT_TRAIN_REPAIR" if witnessed else
                  "EXACT_PATH_CERTIFICATE_BELOW_TRAIN_GATE" if condition else "NO_PATH_SAFE_CERTIFICATE")
        core.charge(work, "bound_action_array_writes")
        actions_pin = dc.save_arrays(directory / (name + "_BOUND_ACTIONS.npz"), **bound_actions)
        records[name].update(status=status, bound_actions_sha256=actions_pin["sha256"],
            all_graph_actions_nonnegative_advantage=all_safe, target_action_realized=target_ok,
            all_path_predecessors_preserved=path_ok, exact_target_delta=target_delta,
            target_world_f64_delta=target_f64_delta,
            mean_f64_utility_delta=mean, worst_f64_world_delta=worst,
            original_generation_quality_gate=quality,
            f64_nonnegative_within_1e_10=worst >= -1e-10,
            no_adoption=True, minimum_norm_numerically_converged=solver["converged"] if name == "safe_qp" else None)
        save(directory / (name + "_WORLD_CERTIFICATES.json"), certificates)
    source = original["fits"][str(fit)]
    return dict(status="GENERATION_AUDIT_COMPLETE", target=target, solver=solver, dual=dual,
        parent_model_sha256=source["model"]["sha256"], hidden_cache_sha256=source["hidden"]["sha256"],
        methods=records, work=work, held_loaded=False, neural_backprop_steps=0,
        neural_loss_gradients=0, numerical_optimization_used=True, production_promotions=0)


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    protocol = json.loads((ROOT / "DRIVER_PROTOCOL.json").read_text())
    for name, expected in protocol["source_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("new source changed: " + name)
    if digest(ROOT / "METHOD_FROZEN.json") != protocol["method_sha256"]:
        raise ValueError("fixed mathematical method changed")
    if digest(args.original_protocol) != protocol["original_protocol_sha256"]:
        raise ValueError("original source protocol changed")
    for item in protocol["loader_source_pins"]:
        if digest(args.pinned / item["path"]) != item["sha256"]:
            raise ValueError("pinned source loader changed")
    exact_root = ROOT.parent / "wsp_renewal_exact_certificate_20261129"
    if digest(exact_root / "exact_dag_certificate.py") != protocol["exact_certificate_sha256"]:
        raise ValueError("independent exact checker changed")
    sys.path[:0] = [str(args.pinned), str(exact_root)]
    import study_io
    import value_graph
    import data_contract
    import exact_dag_certificate
    import safe_q
    original = data_contract.read(args.original_protocol)
    if original["fit_ids"] != protocol["fits"]:
        raise ValueError("fixed parent order")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    save(args.output / "PROTOCOL_COPY.json", protocol)
    modules = study_io, value_graph, data_contract, exact_dag_certificate, safe_q
    parents = {}
    for fit in protocol["fits"]:
        directory = args.output / str(fit)
        directory.mkdir(mode=0o700)
        identity = directory.stat()
        owned = identity.st_dev, identity.st_ino
        before = dict(value_graph.WORK)
        state = dict(work={}, cpu_start=time.process_time(), wall_start=time.monotonic())
        try:
            result = one_parent(fit, args.inputs, original, directory, modules, state, protocol)
        except Exception:
            result = dict(status="FAILED_OWNED_PARENT_ATTEMPT", traceback=traceback.format_exc(),
                          work=state["work"], no_retry=True, production_promotions=0)
        result.update(cpu_seconds=time.process_time() - state["cpu_start"],
            wall_seconds=time.monotonic() - state["wall_start"],
            original_work={key: value_graph.WORK[key] - before[key] for key in before})
        current = directory.stat()
        if (current.st_dev, current.st_ino) != owned:
            raise RuntimeError("owned parent evidence directory was replaced")
        save(directory / "RESULT.json", result)
        parents[str(fit)] = result
    result = dict(schema="hepta-safe-q147-generation-audit-v1", parents=parents,
        method_sha256=protocol["method_sha256"], driver_protocol_sha256=digest(ROOT / "DRIVER_PROTOCOL.json"),
        wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu,
        fresh_worlds=0, neural_backprop_steps=0, production_promotions=0,
        scope="Original GEN only; exact stored nonnegative weighted graphs plus actual F64 readouts.")
    save(args.output / "RESULT.json", result)
    print(json.dumps({fit: row["status"] for fit, row in parents.items()}, sort_keys=True))
    if any(row["status"] == "FAILED_OWNED_PARENT_ATTEMPT" for row in parents.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
