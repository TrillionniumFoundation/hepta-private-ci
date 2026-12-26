"""Prospective single-fit continuation edit and law-gap audit.

This program imports only the pinned finite synthetic task. Model weights stay
in private/; no packet, market, runtime, or deployment I/O occurs. The frozen
protocol defines all arms before any forward evaluation.
"""
from pathlib import Path
import copy
import datetime
import gzip
import hashlib
import json
import platform
import sys
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "fit53_historical" / "value_edit"
sys.path.insert(0, str(SOURCE))
from artifact_io import canonical, save, sha
from vendor import planning as p
from task_graph import TrainWorld, backward_values, forward_occupancy

TERMINAL = (0, 4, 5)

def read_gzip(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def load_bound_inputs(protocol):
    for relative, expected in protocol["source_sha256"].items():
        assert sha((SOURCE / relative).read_bytes()) == expected, relative
    models = {}
    for arm, expected in protocol["model_identities"].items():
        compressed = (SOURCE / f"inputs/fit_53_{arm}.json.gz").read_bytes()
        data = gzip.decompress(compressed)
        assert sha(compressed) == expected["gzip_sha256"]
        assert sha(data) == expected["decompressed_sha256"]
        assert len(data) == expected["decompressed_bytes"]
        models[arm] = json.loads(data)
    # Head-sharing must be demonstrated, not inferred from the filenames.
    frozen = copy.deepcopy(models["A"])
    del frozen["network"]["w2"]
    del frozen["network"]["b2"]
    for arm in ("C", "M"):
        other = copy.deepcopy(models[arm])
        del other["network"]["w2"]
        del other["network"]["b2"]
        assert frozen == other, "non-head historical parameter change"
        assert models[arm]["network"]["w2"][3] == models["A"]["network"]["w2"][3]
        assert models[arm]["network"]["b2"][3] == models["A"]["network"]["b2"][3]
    return models

def schedule_signature(public):
    return canonical({k: v for k, v in public.items() if k not in ("id", "packets", "packet_sha256")})

def generate_schedules(protocol, ctx, original_train):
    declaration = protocol["fresh_schedules"]
    schedules = []
    known = {schedule_signature(x) for x in original_train}
    # Old files contain already disclosed audit schedules, never new TRAIN.
    for split in ("iid", "ood"):
        old = read_gzip(SOURCE / f"inputs/history/fit_53_{split}_WORLDS.json.gz")
        for item in old:
            public = item.get("public", item)
            known.add(schedule_signature(public))
    new_signatures = set()
    for split in ("iid", "ood"):
        domain = declaration[split + "_domain"]
        seed = declaration["seed"] + (declaration["ood_seed_offset"] if split == "ood" else 0)
        rng = np.random.default_rng(seed)
        for i in range(declaration["count_per_split"]):
            public = dict(
                schema=ctx.ns["SCHEMA"], id=f'{declaration["namespace"]}/{split}/{i}',
                deadline=6, initial_budget=3, target_tick=6,
                duration=rng.choice(domain["durations"], 6).tolist(),
                drive=rng.choice(domain["drives"], 6).tolist(),
                reliability=rng.choice(domain["reliabilities"], 6).tolist(),
                read_price=rng.choice(domain["prices"], 6).tolist(),
                read_delay=rng.choice(domain["delays"], 6).tolist(),
                prior_distance=float(rng.choice(declaration["prior_distances"])),
                latency_price=domain["latency_price"], repair_price=domain["repair_price"],
                failure_probability=domain["failure_probability"],
                packets=[f"not_read_{j}.json" for j in range(6)], packet_sha256=["0" * 64] * 6)
            ctx.ns["validate_public"](public)
            signature = schedule_signature(public)
            assert signature not in known, "frozen fresh schedule duplicates existing law schedule"
            assert signature not in new_signatures, "no redraw allowed after duplicate"
            new_signatures.add(signature)
            schedules.append(dict(split=split, public=public))
    return schedules

def fit_candidates(ctx, models, train_worlds, protocol):
    base = ctx.head(models["A"])
    H = np.vstack([world.H for world in train_worlds])
    targets = np.vstack([world.targets for world in train_worlds])
    W = np.vstack([world.W for world in train_worlds])
    lam = protocol["optimization"]["ridge_lambda"]
    cpu, wall = time.process_time(), time.perf_counter()
    systems = []
    for j in range(3):
        matrix = H.T @ (W[:, j, None] * H) + lam * np.eye(H.shape[1])
        rhs = H.T @ (W[:, j] * (targets[:, j] - H @ base[j]))
        assert np.isfinite(matrix).all() and np.isfinite(rhs).all()
        eigen = np.linalg.eigvalsh(matrix)
        assert eigen[0] > 0
        systems.append((matrix, rhs, eigen))
    preparation = dict(cpu_seconds=time.process_time() - cpu, wall_seconds=time.perf_counter() - wall,
                       rows=len(H), legal_pair_weight_sum=float(W.sum()), H_sha256=sha(H.tobytes()),
                       targets_sha256=sha(targets.tobytes()), weights_sha256=sha(W.tobytes()),
                       H_numerical_rank=int(np.linalg.matrix_rank(H)),
                       system_eigen_bounds=[[float(e[0]), float(e[-1])] for _, _, e in systems])
    heads = {arm: ctx.head(model) for arm, model in models.items()}
    fits = {}
    cpu, wall = time.process_time(), time.perf_counter()
    delta_direct = np.array([np.linalg.solve(matrix, rhs) for matrix, rhs, _ in systems])
    heads["direct_ridge"] = base.copy()
    heads["direct_ridge"][:3] += delta_direct
    fits["direct_ridge"] = dict(cpu_seconds=time.process_time() - cpu,
                                 wall_seconds=time.perf_counter() - wall, gradient_updates=0)
    for steps in protocol["optimization"]["gradient_steps"]:
        cpu, wall = time.process_time(), time.perf_counter()
        delta = np.zeros((3, base.shape[1]))
        for j, (matrix, rhs, eigen) in enumerate(systems):
            eta = 1. / float(eigen[-1])
            for _ in range(steps):
                delta[j] += eta * (rhs - matrix @ delta[j])
        name = f"gd_{steps}"
        heads[name] = base.copy()
        heads[name][:3] += delta
        fits[name] = dict(cpu_seconds=time.process_time() - cpu,
                         wall_seconds=time.perf_counter() - wall, gradient_updates=steps * 3)
    for name, theta in heads.items():
        assert np.isfinite(theta).all()
        assert np.array_equal(theta[3].view(np.uint64), base[3].view(np.uint64))
        delta = theta[:3] - base[:3]
        predictions = H @ theta[:3].T
        loss = 0.5 * float(np.sum(W * (predictions - targets) ** 2)) + 0.5 * lam * float(np.sum(delta ** 2))
        grad = np.array([matrix @ delta[j] - rhs for j, (matrix, rhs, _) in enumerate(systems)])
        fits.setdefault(name, dict(historical_or_baseline=True))
        fits[name].update(objective=loss, gradient_residual_linf=float(np.max(np.abs(grad))),
                          delta_frobenius=float(np.linalg.norm(delta)),
                          changed_binary64_words=int(np.count_nonzero(theta.view(np.uint64) != base.view(np.uint64))),
                          coefficient_max_abs_to_direct=float(np.max(np.abs(theta[:3] - heads["direct_ridge"][:3]))),
                          train_prediction_max_abs_to_direct=float(np.max(np.abs(predictions - H @ heads["direct_ridge"][:3].T))),
                          theta_sha256=sha(theta.tobytes()))
        # A real JSON checkpoint encode/decode round trip, with a strict support guard.
        artifact = copy.deepcopy(models["A"])
        artifact["network"]["w2"] = theta[:, :-1].tolist()
        artifact["network"]["b2"] = theta[:, -1].tolist()
        encoded = canonical(artifact).encode()
        reloaded = json.loads(encoded)
        recovered = ctx.head(reloaded)
        assert np.array_equal(recovered.view(np.uint64), theta.view(np.uint64))
        if name in ("direct_ridge", "gd_2000", "gd_20000"):
            private = HERE / "private" / f"{name}_checkpoint.json.gz"
            private.parent.mkdir(exist_ok=True)
            with private.open("xb") as stream:
                stream.write(gzip.compress(encoded, mtime=0))
            fits[name]["serialized_checkpoint_sha256"] = sha(encoded)
            fits[name]["serialization_roundtrip_binary64_exact"] = True
    return heads, dict(system_preparation=preparation, arms=fits)

def law_graph(ctx, public, states, indices, oracle):
    terminal_rewards = np.zeros((len(states), 6))
    posterior = np.zeros(len(states))
    edges = []
    max_error = 0.
    for index, state in enumerate(states):
        posterior[index] = oracle.posterior(state)
        terminal_rewards[index, 4:6] = [1 - 2 * posterior[index], 2 * posterior[index] - 1]
        row = []
        for action in (1, 2, 3):
            outgoing = []
            if ctx.legal(public, state)[action]:
                total = 0.
                for probability, completion in ctx.outcomes(public, state, action, oracle):
                    after = ctx.successor(public, state, action, completion)
                    fee = after["charges"] - state["charges"]
                    assert after["tick"] == state["tick"] + 1 and fee >= 0
                    assert np.isfinite(probability) and probability >= 0
                    outgoing.append((float(probability), indices[canonical(after)], float(fee)))
                    total += probability
                max_error = max(max_error, abs(total - 1))
            row.append(outgoing)
        edges.append(row)
    assert max_error < 2e-11
    return dict(posterior=posterior, terminal_rewards=terminal_rewards, edges=edges,
                probability_sum_error_max=max_error)

def optimal_values(order, masks, graph):
    q = graph["terminal_rewards"].copy()
    values = np.zeros(len(order))
    actions = np.zeros(len(order), dtype=np.int64)
    for index in reversed(order):
        for a, outgoing in enumerate(graph["edges"][index]):
            total = 0.
            for probability, after, fee in outgoing:
                if probability:
                    total += probability * (float(values[after]) - fee)
            q[index, a + 1] = total
        actions[index] = int(np.argmax(np.where(masks[index], q[index], -np.inf)))
        values[index] = q[index, actions[index]]
    return values, actions

def evaluate_world(ctx, public, split, policy, heads, protocol):
    cpu, wall = time.process_time(), time.perf_counter()
    state_map = p.enumerate_states(ctx, public, True, protocol["state_caps"]["full_per_world"])
    keys, states = list(state_map), list(state_map.values())
    indices = {key: i for i, key in enumerate(keys)}
    initial_index = indices[canonical(ctx.initial(public))]
    order = sorted(range(len(states)), key=lambda i: states[i]["tick"])
    masks = np.asarray([ctx.legal(public, state) for state in states])
    world = p.WorldPolicy(ctx, public, policy, None)
    features = [world.feature(state) for state in states]
    H = np.asarray([row[0] for row in features])
    analytic = np.asarray([row[1] for row in features])
    graphs = {
        "learned": law_graph(ctx, public, states, indices, ctx.Oracle(public, p.OwnTableLaw(policy, ctx), policy.confusion)),
        "independent": law_graph(ctx, public, states, indices, ctx.Oracle(public, ctx.law, policy.confusion)),
    }
    own_posterior_error = float(np.max(np.abs(graphs["learned"]["posterior"] - analytic)))
    assert own_posterior_error < 2e-12
    policies, posteriors = {}, {}
    for name, theta in heads.items():
        rows = [ctx.predicted(theta, h) for h in H]
        scores = np.asarray([row[0] for row in rows])
        beliefs = np.asarray([row[1] for row in rows])
        policies[name + "/learned_head"] = np.argmax(np.where(masks, scores, -np.inf), axis=1)
        posteriors[name + "/learned_head"] = beliefs
        scores[:, 4] = 1 - 2 * analytic
        scores[:, 5] = 2 * analytic - 1
        policies[name + "/analytic_own_bank7"] = np.argmax(np.where(masks, scores, -np.inf), axis=1)
        posteriors[name + "/analytic_own_bank7"] = analytic
    own_optimal, own_optimal_actions = optimal_values(order, masks, graphs["learned"])
    policies["own_law_exact_DP"] = own_optimal_actions
    posteriors["own_law_exact_DP"] = analytic
    results = {}
    all_values = {}
    for law_name, graph in graphs.items():
        base_values = backward_values(order, policies["A/learned_head"], graph["terminal_rewards"], graph["edges"])
        optimum, _ = optimal_values(order, masks, graph)
        law_results = {}
        for name, actions in policies.items():
            values = backward_values(order, actions, graph["terminal_rewards"], graph["edges"])
            delta = values - base_values
            occupancy, terminal_mass = forward_occupancy(order, initial_index, actions, graph["edges"])
            mse = (posteriors[name] - graph["posterior"]) ** 2
            law_results[name] = dict(
                root_utility=float(values[initial_index]), root_delta_from_A=float(delta[initial_index]),
                all_state_min_delta=float(delta.min()), all_state_negative_count=int(np.count_nonzero(delta < -1e-10)),
                all_state_zero_tolerance=1e-10,
                all_state_mean_delta=float(delta.mean()),
                changed_actions_from_A=int(np.count_nonzero(actions != policies["A/learned_head"])),
                selected_actions_sha256=sha(actions.tobytes()),
                all_state_values_sha256=sha(values.tobytes()),
                all_state_posterior_mse=float(mse.mean()),
                on_policy_posterior_mse=float(occupancy @ mse / occupancy.sum()),
                root_regret_to_evaluator_law_DP=float(optimum[initial_index] - values[initial_index]),
                occupied_states=int(np.count_nonzero(occupancy)), terminal_probability=terminal_mass)
            all_values[(law_name, name)] = values
        results[law_name] = dict(arms=law_results, evaluator_law_DP_root_utility=float(optimum[initial_index]),
                                probability_sum_error_max=graph["probability_sum_error_max"])
    # A separate original recursive execution checks the newly written DAG.
    for law_name, law in (("learned", p.OwnTableLaw(policy, ctx)), ("independent", ctx.law)):
        oracle = ctx.Oracle(public, law, policy.confusion)
        recursive, nodes = ctx.policy_value(public, heads["A"], lambda _p, s: world.feature(s)[0], oracle)
        assert recursive == results[law_name]["arms"]["A/learned_head"]["root_utility"]
        results[law_name]["A_recursive_exact_match"] = True
        results[law_name]["A_recursive_visited_nodes"] = nodes
    assert np.max(np.abs(all_values[("learned", "own_law_exact_DP")] - own_optimal)) < 2e-12
    own_belief = graphs["learned"]["posterior"]
    independent_belief = graphs["independent"]["posterior"]
    return dict(world_id=public["id"], split=split, full_states=len(states),
                state_order_sha256=sha(canonical(keys).encode()),
                public_sha256=sha(canonical(public).encode()),
                features_sha256=sha(H.tobytes()),
                own_bank_posterior_identity_max=own_posterior_error,
                law_posterior_gap_max=float(np.max(np.abs(own_belief - independent_belief))),
                law_posterior_gap_mse=float(np.mean((own_belief - independent_belief) ** 2)),
                arms_root_law_gap={name: results["independent"]["arms"][name]["root_utility"] -
                                        results["learned"]["arms"][name]["root_utility"] for name in policies},
                results=results, feature_cpu_seconds=world.feature_cpu_seconds,
                cpu_seconds=time.process_time() - cpu, wall_seconds=time.perf_counter() - wall)

def aggregate(rows):
    result = {}
    for split in ("iid", "ood"):
        group = [row for row in rows if row["split"] == split]
        result[split] = dict(worlds=len(group), full_states=sum(x["full_states"] for x in group), laws={})
        for law in ("learned", "independent"):
            arms = {}
            for name in group[0]["results"][law]["arms"]:
                data = [x["results"][law]["arms"][name] for x in group]
                arms[name] = dict(
                    mean_root_utility=float(np.mean([x["root_utility"] for x in data])),
                    mean_root_delta_from_A=float(np.mean([x["root_delta_from_A"] for x in data])),
                    min_world_root_delta_from_A=min(x["root_delta_from_A"] for x in data),
                    negative_root_worlds=sum(x["root_delta_from_A"] < -1e-10 for x in data),
                    min_all_state_delta=min(x["all_state_min_delta"] for x in data),
                    all_state_negative_count=sum(x["all_state_negative_count"] for x in data),
                    changed_actions_from_A=sum(x["changed_actions_from_A"] for x in data),
                    mean_all_state_posterior_mse=float(np.mean([x["all_state_posterior_mse"] for x in data])),
                    all_state_nonregression_pass=all(x["all_state_negative_count"] == 0 for x in data))
            result[split]["laws"][law] = dict(arms=arms, mean_evaluator_law_DP_root_utility=float(np.mean(
                [x["results"][law]["evaluator_law_DP_root_utility"] for x in group])))
    return result

def main():
    begin_cpu, begin_wall = time.process_time(), time.perf_counter()
    protocol_data = (HERE / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_data)
    save(HERE / "RUN_STARTED.json", dict(protocol_sha256=sha(protocol_data),
        run_source_sha256=sha(Path(__file__).read_bytes()), utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        python=platform.python_version(), numpy=np.__version__, platform=platform.platform()))
    models = load_bound_inputs(protocol)
    ctx = p.load_context(SOURCE / "vendor/frozen_joint")
    train_publics = read_gzip(SOURCE / "inputs/fit_53_TRAIN_PUBLICS.json.gz")
    schedules = generate_schedules(protocol, ctx, train_publics)
    schedules_hash = save(HERE / "FRESH_SCHEDULES.json", schedules)
    policy = ctx.NumpyPolicy(models["A"])
    base = ctx.head(models["A"])
    worlds = []
    for index in protocol["training"]["selected_indices"]:
        world = TrainWorld(ctx, train_publics[index], policy, base,
                           len(protocol["training"]["selected_indices"]), protocol)
        worlds.append(world)
        print(json.dumps(dict(stage="train_preparation", id=train_publics[index]["id"],
                              states=len(world.states), cpu_seconds=world.report["total_preparation_cpu_seconds"])), flush=True)
    save(HERE / "TRAIN_PREPARATION.json", [world.report for world in worlds])
    heads, fitting = fit_candidates(ctx, models, worlds, protocol)
    fitting_hash = save(HERE / "FITTING.json", fitting)
    print(json.dumps(dict(stage="fitting_complete", sha256=fitting_hash,
                          direct_objective=fitting["arms"]["direct_ridge"]["objective"])), flush=True)
    results = []
    for item in schedules:
        row = evaluate_world(ctx, item["public"], item["split"], policy, heads, protocol)
        results.append(row)
        save(HERE / "worlds" / (item["split"] + "_" + item["public"]["id"].rsplit("/", 1)[1] + ".json"), row)
        print(json.dumps(dict(stage="evaluation", id=row["world_id"], states=row["full_states"],
                              cpu_seconds=row["cpu_seconds"])), flush=True)
    summary = dict(protocol_sha256=sha(protocol_data), schedules_sha256=schedules_hash,
                   fitting_sha256=fitting_hash, aggregate=aggregate(results),
                   total_cpu_seconds=time.process_time() - begin_cpu,
                   total_wall_seconds=time.perf_counter() - begin_wall,
                   arithmetic_audit=ctx.arithmetic_audit,
                   status="completed_without_protocol_changes",
                   scope=protocol["fresh_schedules"]["qualification"])
    save(HERE / "RESULTS.json", summary)
    print(json.dumps(dict(stage="complete", cpu_seconds=summary["total_cpu_seconds"],
                          wall_seconds=summary["total_wall_seconds"])), flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException:
        failure = HERE / "FAILURE.txt"
        with failure.open("x") as stream:
            stream.write(traceback.format_exc())
        raise
