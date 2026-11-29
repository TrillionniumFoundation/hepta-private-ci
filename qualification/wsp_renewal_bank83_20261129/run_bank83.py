"""Actual-source bank83 mechanism diagnostic; no parameter edits or training."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import numpy as np
import bank_mechanism as bm

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=1, allow_nan=False)
        handle.write("\n")


def instrument(ctx, policy, work):
    raw = ctx.checked_mm
    def counted(a, b):
        bm.charge(work, "checked_matrix_calls_attempted")
        shape = (np.shape(a), np.shape(b))
        kind = ("transition" if shape == ((33,), (33, 33)) else
                "emission" if shape == ((2, 2), (2, 2)) else "other")
        bm.charge(work, kind + "_matrix_calls_attempted")
        result = raw(a, b)
        bm.charge(work, "checked_matrix_calls_completed")
        bm.charge(work, kind + "_matrix_calls_completed")
        return result
    # The original arithmetic function and its return value are unchanged.
    ctx.NumpyPolicy.represent.__globals__["checked_mm"] = counted
    represent = policy.represent
    def counted_represent(public, state):
        bm.charge(work, "physical_represent_calls_attempted")
        result = represent(public, state)
        bm.charge(work, "physical_represent_calls_completed")
        bm.charge(work, "completed_history_observation_updates", len(state["history"]))
        return result
    policy.represent = counted_represent


def run_parent(fit, args, original, protocol, modules, directory, state):
    io, vg, dc, exact, ctx = modules
    work = state["work"]
    def budget():
        if time.process_time() - state["cpu_start"] > protocol["cost"]["cpu_seconds_cooperative_cap_per_parent"]:
            raise TimeoutError("fixed cooperative per-parent budget; no retry")
    bm.charge(work, "gen_input_reader_calls_attempted")
    base, items = io.gen_items(original, args.inputs, fit)
    if len(items) != 32 or base["family"] != "renewal" or base["head_dimensions"] != [85, 48, 4]:
        raise ValueError("authenticated Renewal profile required")
    if len({int(item["world_index"]) for item in items}) != 32:
        raise ValueError("original GEN world identities are not unique")
    policy, head = ctx.NumpyPolicy(base), dc.head(base)
    instrument(ctx, policy, work)
    worlds, arrays = [], {}
    for item in items:
        budget()
        graph, cached = item["graph"], item["H"]
        state["current_world_index"] = int(item["world_index"])
        state["phase"] = "REBUILD_X_H"
        bm.charge(work, "semantic_inputs_calls_attempted")
        x, features = vg.semantic_inputs(ctx, graph["public"], policy, graph["states"], budget)
        budget()
        bm.charge(work, "hidden_forward_calls_attempted")
        rebuilt = vg.strict_hidden(base, x)
        budget()
        bank, replay = bm.replay_check(x, rebuilt, cached, np.asarray(graph["posterior"]),
                                      protocol["preflight"])
        masks = np.asarray(graph["masks"], bool)
        bm.charge(work, "original_readout_calls_attempted")
        scores, _, _ = vg.strict_scores(head, cached)
        budget()
        variants = bm.interventions(scores, bank, masks)
        bm.charge(work, "original_policy_dp_calls_attempted")
        report, detail = vg.evaluate(graph, scores)
        budget()
        index = int(item["world_index"])
        key = str(index)
        arrays[key + "/bank"] = bank
        worlds.append(dict(graph=graph, masks=masks, world_index=index, scores=variants,
            old_report=report, old_detail=detail, graph_sha256=item["graph_pin"]["sha256"],
            replay=replay, feature_counts=features))
        state.setdefault("reconstruction_receipts", []).append(dict(world_index=index, **replay))
        bm.charge(work, "verified_reconstructed_rows", len(x))
    if work["verified_reconstructed_rows"] != protocol["gen_rows"][str(fit)]:
        raise ValueError("complete original GEN row count differs")
    state["phase"] = "FIXED_NODE_SELECTION_AND_SCORE_SEAL"
    selected = bm.choose_node(worlds, work, budget)
    manifest = []
    for wi, world in enumerate(worlds):
        variants = world["scores"]
        local = variants[bm.ARMS[0]].copy()
        if selected is not None and wi == selected["world"]:
            local[selected["node"], 4:] = variants[bm.ARMS[1]][selected["node"], 4:]
        variants[bm.ARMS[3]] = local
        hashes = {}
        for name, value in variants.items():
            if value[:, :4].tobytes() != variants[bm.ARMS[0]][:, :4].tobytes():
                raise ArithmeticError("sealed intervention escaped Q/STOP mask")
            arrays[str(world["world_index"]) + "/" + name] = value
            hashes[name] = bm.array_hash(value)
            bm.charge(work, "intervention_score_values_constructed", value.size)
        manifest.append(dict(world_index=world["world_index"], graph_sha256=world["graph_sha256"],
            scores_sha256=hashes, reconstruction=world["replay"], features=world["feature_counts"]))
    bm.charge(work, "sealed_score_archive_writes")
    archive = dc.save_arrays(directory / "SEALED_SCORES.npz", **arrays)
    save(directory / "SCORE_SEAL.json", dict(protocol_sha256=digest(ROOT / "PROTOCOL_FROZEN.json"),
        implementation_sha256=digest(ROOT / "IMPLEMENTATION_SEAL.json"), selected_node=selected,
        parent_model_sha256=original["fits"][str(fit)]["model"]["sha256"],
        hidden_cache_sha256=original["fits"][str(fit)]["hidden"]["sha256"],
        scores_archive_sha256=archive["sha256"], worlds=manifest, parameters_changed=False))
    del arrays
    state["phase"] = "SEALED_COMPLETE_POLICY_EVALUATION"
    records = {name: [] for name in bm.ARMS}
    changes = {name: [] for name in bm.ARMS}
    action_arrays, swaps, witness = {}, [], None
    state["partial_reports"], state["partial_swap_checks"] = records, swaps
    with np.load(archive["path"], allow_pickle=False) as sealed:
        for wi, world in enumerate(worlds):
            budget()
            key = str(world["world_index"])
            observed = {}
            for name in bm.ARMS:
                score = sealed[key + "/" + name]
                if bm.array_hash(score) != manifest[wi]["scores_sha256"][name]:
                    raise ValueError("sealed scored bytes changed")
                reused = score.tobytes() == world["scores"][bm.ARMS[0]].tobytes()
                if reused:
                    report, detail = world["old_report"], world["old_detail"]
                    bm.charge(work, "byte_identical_original_result_reuses")
                else:
                    bm.charge(work, "intervention_policy_dp_calls_attempted")
                    report, detail = vg.evaluate(world["graph"], score, world["old_detail"]["occupancy"])
                    budget()
                change = report["utility"] - world["old_report"]["utility"]
                breakdown = bm.pdi_breakdown(world["graph"], world["old_report"],
                    world["old_detail"], report, detail, work, budget)
                error = (.5 * (score[:, 5] + 1) - np.asarray(world["graph"]["posterior"])) ** 2
                bm.charge(work, "full_state_belief_error_rows", len(error))
                row = dict(world_index=world["world_index"], graph_sha256=world["graph_sha256"],
                    score_sha256=manifest[wi]["scores_sha256"][name], reused_original=reused,
                    utility_delta=change, report=report, old_policy_PDI_breakdown=breakdown,
                    belief_squared_error_all_state_mean=float(error.mean()),
                    belief_squared_error_all_state_max=float(error.max()))
                records[name].append(row)
                state["completed_world_reports"] += 1
                changes[name].append(change)
                observed[name] = report, detail
                action_arrays[key + "/" + name + "/actions"] = detail["actions"].astype(np.int8)
                action_arrays[key + "/" + name + "/occupancy"] = detail["occupancy"]
            swaps.append(dict(world_index=world["world_index"],
                **bm.swap_check(world["graph"], observed[bm.ARMS[1]], observed[bm.ARMS[2]])))
            if selected is not None and wi == selected["world"]:
                old = observed[bm.ARMS[0]][1]["actions"].tolist()
                candidate = observed[bm.ARMS[3]][1]["actions"].tolist()
                witness = bm.exact_single(exact, world["graph"], old, candidate,
                    selected["node"], work, budget)
                witness.update(world_index=world["world_index"], graph_sha256=world["graph_sha256"],
                    old_action_sha256=observed[bm.ARMS[0]][0]["action_sha256"],
                    candidate_action_sha256=observed[bm.ARMS[3]][0]["action_sha256"])
    bm.charge(work, "bound_action_occupancy_archive_writes")
    action_pin = dc.save_arrays(directory / "BOUND_ACTIONS_OCCUPANCY.npz", **action_arrays)
    save(directory / "WORLD_REPORTS.json", dict(arms=records, bank_reverse_checks=swaps,
        selected_single_node=selected, single_node_exact=witness))
    return dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",
        arms={name: bm.summary(changes[name], original) for name in bm.ARMS},
        bank_reverse_all_invariants_pass=True, selected_single_node=selected,
        single_node_exact_identity=None if selected is None else witness["exact_old_occupancy_identity"],
        source_reconstruction=manifest, scores_archive_sha256=archive["sha256"],
        actions_occupancy_sha256=action_pin["sha256"], parameter_edits=0,
        neural_gradients=0, neural_training_steps=0, new_worlds=0, production_promotions=0)


def load_modules(args):
    protocol = json.loads((ROOT / "PROTOCOL_FROZEN.json").read_text())
    seal = json.loads((ROOT / "IMPLEMENTATION_SEAL.json").read_text())
    if digest(ROOT / "PROTOCOL_FROZEN.json") != seal["protocol_sha256"]:
        raise ValueError("frozen mechanism protocol changed")
    for name, expected in seal["source_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("implementation source changed: " + name)
    if digest(args.original_protocol) != protocol["source"]["protocol_sha256"]:
        raise ValueError("original source protocol changed")
    for item in protocol["source"]["pins"]:
        path = args.pinned / item["path"]
        if path.stat().st_size != item["bytes"] or digest(path) != item["sha256"]:
            raise ValueError("original reconstruction source changed")
    exact_root = ROOT.parent / "wsp_renewal_exact_certificate_20261129"
    if digest(exact_root / "exact_dag_certificate.py") != protocol["independent_certificate"]["sha256"]:
        raise ValueError("independent exact checker changed")
    sys.path[:0] = [str(args.pinned), str(exact_root)]
    import study_io
    import value_graph
    import data_contract
    import exact_dag_certificate
    original = data_contract.read(args.original_protocol)
    if original["fit_ids"] != protocol["fits"]:
        raise ValueError("fixed parent order differs")
    return protocol, original, (study_io, value_graph, data_contract, exact_dag_certificate,
                                study_io.context(original))


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    start, cpu = time.monotonic(), time.process_time()
    protocol, original, modules = load_modules(args)
    preflight = time.process_time() - cpu
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    save(args.output / "PROTOCOL_COPY.json", protocol)
    results = {}
    for fit in protocol["fits"]:
        directory = args.output / str(fit)
        directory.mkdir(mode=0o700)
        identity = directory.stat()
        before = dict(modules[1].WORK)
        arithmetic_count = modules[4].arithmetic_audit["count"]
        state = dict(cpu_start=time.process_time(), wall_start=time.monotonic(),
                     work={}, phase="INPUT_AUTHENTICATION", completed_world_reports=0)
        try:
            row = run_parent(fit, args, original, protocol, modules, directory, state)
        except Exception:
            row = dict(status="FAILED_OWNED_PARENT_ATTEMPT", traceback=traceback.format_exc(),
                no_retry=True, no_tolerance_change=True, production_promotions=0,
                partial_world_reports=state.get("partial_reports"),
                partial_bank_reverse_checks=state.get("partial_swap_checks"),
                reconstruction_receipts=state.get("reconstruction_receipts"),
                current_world_index=state.get("current_world_index"))
        row.update(work=state["work"], last_phase=state["phase"],
            completed_world_reports=state["completed_world_reports"],
            source_work={k: modules[1].WORK[k] - before[k] for k in before},
            checked_arithmetic_completed_calls=modules[4].arithmetic_audit["count"] - arithmetic_count,
            checked_arithmetic_cumulative_maxima=dict(modules[4].arithmetic_audit),
            cpu_seconds=time.process_time() - state["cpu_start"],
            wall_seconds=time.monotonic() - state["wall_start"],
            interrupted_internal_call_exact_prefix=(
                "UNKNOWN; attempted counts and elapsed cost retained" if row["status"] == "FAILED_OWNED_PARENT_ATTEMPT"
                else "All declared calls completed"))
        current = directory.stat()
        if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino):
            raise RuntimeError("owned evidence directory changed")
        save(directory / "RESULT.json", row)
        results[str(fit)] = row
    save(args.output / "RESULT.json", dict(schema="hepta-bank83-mechanism-results-v1",
        protocol_sha256=digest(ROOT / "PROTOCOL_FROZEN.json"),
        implementation_sha256=digest(ROOT / "IMPLEMENTATION_SEAL.json"),
        parents=results, shared_preflight_cpu_seconds=preflight,
        cpu_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - start,
        raw_X_H_persisted=False, reconstruction_arrays_identified_by_sha=True,
        scope="Historical own-law GEN decoder diagnostic; not a weight edit or external-law improvement.",
        production_promotions=0))
    print(json.dumps({fit: row["status"] for fit, row in results.items()}, sort_keys=True))
    if any(row["status"] == "FAILED_OWNED_PARENT_ATTEMPT" for row in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
