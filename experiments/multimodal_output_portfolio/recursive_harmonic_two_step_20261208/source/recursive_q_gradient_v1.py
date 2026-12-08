"""Draft two-step positive-flow harmonic generator interface; no optimizer.

Target i0=i1=beta0=beta1=1/2. Capped positive-geometric N<=12 estimates
C12(q1)=1-sum(n=1..12)((1-q1)/2)**n, not exact C(q1)=2*q1/(1+q1).
Every tree shares one live prefix graph and owns independent suffix streams.
The unchanged v1 leaf helper supplies full-text reciprocal RB and codec/CV law.
"""

import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

import harmonic_q_gradient_v1 as leaf


PROFILE = "hepta.harmonic-real-generator.two-step-capped12.v1"
STREAM_PROFILE = PROFILE + ".generation-stream"
LEAF_MODULE_SHA256 = "7c46bb68101f73ac37395d5f83044461cb8ed3648a94237250622804682dd82a"
QUALIFICATION_NAMESPACE = "hepta-two-step-positive-harmonic-20261208-v1/qualification"
J = K = 12
require, digest, tensor_digest = leaf.require, leaf.digest, leaf.tensor_digest
write_json, sha, save_packet = leaf.write_json, leaf.sha, leaf._save_packet


def qualification_case(source_id, subset):
    require((source_id, subset) == (0, 9)
            and type(source_id) is type(subset) is int, "Only one declared new-namespace case per ancestor")
    observation, receipt = leaf.source(source_id, QUALIFICATION_NAMESPACE)
    public, _ = leaf.tensor_task(observation, subset)
    return public, observation, {"namespace": QUALIFICATION_NAMESPACE,
        "source_id": source_id, "subset": subset, "source_receipt": receipt,
        "formal_TRAIN_DEV_TEST_constructed": False}


def condition_identity(model, public, target, schedule, source_manifest):
    require(sha(leaf.__file__) == LEAF_MODULE_SHA256, "The sealed v1 leaf helper changed")
    require(type(schedule) in (list, tuple) and len(schedule) == 2,
            "Exactly one prefix and one suffix generation action are required")
    terminal = leaf.condition_identity(model, public, target, schedule, source_manifest)
    return {"profile": PROFILE, "module_sha256": sha(__file__),
        "leaf_module_sha256": LEAF_MODULE_SHA256, "terminal_condition": terminal,
        "instant": [.5, .5], "beta": [.5, .5], "inner_J": J, "root_K": K,
        "inner_estimator": "1-.5*sum(n=1..min(positive_geometric_half,J)) product(j<=n)(1-Cj)",
        "inner_population": "C_J(q1)=1-sum(n=1..J)((1-q1)/2)^n",
        "exact_inner_population": "C(q1)=2*q1/(1+q1)",
        "root_population": "U0_J=.5+.5/E_prefix[C_J(q1(prefix))]",
        "finite_gradient_primitive": "U0_JK=.5+.5*sum(n=0..13)(1-q0_J)^n",
        "finite_primitive_is_normalized_certainty_equivalent": False,
        "tree_X_bounds": [.5 + 2. ** (-J - 1), 1.], "root_q_bounds": [2./3., 1.],
        "native_dt_or_event_semantics_modified": False}


def generation_binding(condition):
    base = leaf.generation_stream_binding(condition["terminal_condition"])
    return {"profile": STREAM_PROFILE, "terminal_generation_binding": base,
        "module_sha256": condition["module_sha256"],
        "leaf_module_sha256": condition["leaf_module_sha256"],
        "inner_J": J, "coins": "eleven owned fair Bernoulli bits; first zero ends positive geometric"}


def owned_trees(binding_sha256, role, count, draw_id):
    require(type(binding_sha256) is str and len(binding_sha256) == 64,
            "Target-free generation binding is required")
    require(role in ("D", "NORMALIZER") and type(count) is int and 1 <= count <= 64
            and type(draw_id) is int and 0 <= draw_id < 2**63, "Invalid declared tree population")
    plans = []
    for index in range(count):
        def seed(address):
            return int(digest([STREAM_PROFILE, binding_sha256, role, draw_id, index, address])[:16], 16) % 2**63
        plans.append({"index": index, "role": role, "draw_id": draw_id,
            "coin_seed": seed(["coins"]), "prefix_core_seed": seed(["prefix", "core"]),
            "leaves": [{"index": j, "core_seed": seed(["leaf", j, "core"]),
                        "emission_seed": seed(["leaf", j, "emission"])} for j in range(J)]})
    seeds = [value for row in plans for value in seed_values(row)]
    require(len(seeds) == len(set(seeds)), "Owned tree stream collision; no reseeding")
    return plans


def seed_values(plan):
    return [plan["coin_seed"], plan["prefix_core_seed"]] + [row[key] for row in plan["leaves"]
        for key in ("core_seed", "emission_seed")]


def capped_combination(values):
    """Same realized roulette polynomial and own-leaf-free detached weights."""
    require(1 <= len(values) <= J, "The declared cap must be respected")
    require(all(torch.is_tensor(x) and x.dtype == torch.float64 and x.ndim == 0
                and x.device.type == "cpu" and bool(torch.isfinite(x))
                and .5 <= float(x.detach()) <= 1. for x in values), "Invalid leaf reciprocal")
    product, products = values[0].new_ones(()), []
    for value in values:
        product = product * (1 - value)
        products.append(product)
    combined = 1 - .5 * torch.stack(products).sum()
    weights = []
    for j in range(len(values)):
        terms = []
        for n in range(j, len(values)):
            term = values[0].new_ones(())
            for k in range(n + 1):
                if k != j:
                    term = term * (1 - values[k].detach())
            terms.append(term)
        weights.append(.5 * torch.stack(terms).sum())
    require(.5 + 2.**(-J-1) <= float(combined.detach()) <= 1.
            and all(0 <= float(w) <= 2.**(1-j) for j, w in enumerate(weights, 1))
            and sum(float(w) for w in weights) <= 2., "Recursive sample/weight bound failed")
    return combined, weights, products


def tree_surrogate(combined, values, leaf_surrogates, weights, prefix_log_mass):
    require(len(values) == len(leaf_surrogates) == len(weights), "Incomplete leaf graph")
    return (combined + torch.stack([w.detach() * (s - c)
            for w, s, c in zip(weights, leaf_surrogates, values, strict=True)]).sum()
            + combined.detach() * prefix_log_mass)


def _leaf_from_prefix(model, prefix, public, target, action, plan, root, gradient):
    started, cpu = time.perf_counter(), time.process_time()
    root.mkdir(parents=True, exist_ok=False)
    prefix_sha = tensor_digest(prefix.tensors())
    core = torch.Generator(device="cpu").manual_seed(plan["core_seed"])
    emission = torch.Generator(device="cpu").manual_seed(plan["emission_seed"])
    initial = {"core": tensor_digest(core.get_state()), "emission": tensor_digest(emission.get_state())}
    save_packet(root / "START.pt", {"prefix_sha256": prefix_sha,
                                   "core_rng": core.get_state(), "emission_rng": emission.get_state()})
    state, aux = model.advance(prefix, action, public, core_generator=core)
    require(tensor_digest(prefix.tensors()) == prefix_sha, "Suffix mutated the shared prefix")
    save_packet(root / "TRACE.pt", aux["trace"])
    particle = leaf.registered_emission_particle(model.outputs(state), emission)
    probabilities = particle["text_probabilities"]
    target_text = [int(x) for x in target["text"]]
    distance = torch.tensor(leaf.continuous_squared_distance(particle["observation"], target), dtype=torch.float64)
    canonical, groups = leaf.reciprocal_text_rb(distance, probabilities, target_text)
    proxy_fixed = proxy_path = hit = gaussian = surrogate = None
    if gradient:
        proxy_fixed, _ = leaf.reciprocal_text_rb(leaf._proxy_distance(
            particle["fixed_continuous_media"], target), probabilities, target_text)
        proxy_path, _ = leaf.reciprocal_text_rb(leaf._proxy_distance(
            particle["pathwise_continuous_media"], target), probabilities, target_text)
        hit, gaussian = aux["kernel_log_mass"].sum(), particle["media_gaussian_log_probability"]
        require(bool(torch.isfinite(hit)) and float(hit.detach()) <= 0 and bool(torch.isfinite(gaussian)),
                "Invalid leaf-exclusive native-H or raw Gaussian score")
        require(torch.allclose(proxy_fixed.detach(), proxy_path.detach(),
                               atol=16*torch.finfo(torch.float64).eps, rtol=0), "Same-raw CV proxy changed")
        surrogate = leaf.reciprocal_surrogate(canonical, proxy_fixed, proxy_path, hit, gaussian)
        require(bool(torch.isfinite(surrogate)), "Nonfinite leaf surrogate")
    recovered, hashes = leaf.write_observation(particle["observation"], root / "MEDIA")
    require(leaf.array_identity(recovered) == leaf.array_identity(particle["observation"]), "Codec readback changed")
    packet = save_packet(root / "LEAF.pt", {"terminal_state": state.tensors(),
        "raw_latents": particle["raw_latents"], "text_probabilities": probabilities, "text_groups": groups,
        "fixed_continuous_media": particle["fixed_continuous_media"],
        "pathwise_continuous_media": particle["pathwise_continuous_media"],
        "canonical_X": canonical, "proxy_fixed_X": proxy_fixed, "proxy_pathwise_X": proxy_path,
        "suffix_only_H_log_mass": hit, "raw_media_gaussian_log_probability": gaussian})
    receipt = {"profile": PROFILE + ".leaf", "plan": plan, "prefix_sha256": prefix_sha,
        "initial_rng": initial, "final_rng": {"core": tensor_digest(core.get_state()),
            "emission": tensor_digest(emission.get_state())}, "X": float(canonical.detach()),
        "text_outcomes_integrated": 1071, "text_equivalence_groups": 4,
        "actual_core_transitions": 1, "actual_media_files": 4, "files": hashes,
        "observation_sha256": leaf.array_identity(recovered), "packet": packet,
        "terminal_state_sha256": tensor_digest(state.tensors()), "transition": aux["sampled_receipt"],
        "prefix_H_included_in_leaf_surrogate": False,
        "prefix_unchanged_live_graph_retained": True, "gradient_enabled": gradient,
        "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
    write_json(root / "LEAF.json", receipt)
    return canonical, surrogate, receipt


def _draw_tree(model, public, target, schedule, plan, root, gradient):
    started, cpu = time.perf_counter(), time.process_time()
    root.mkdir(parents=True, exist_ok=False)
    coins = torch.Generator(device="cpu").manual_seed(plan["coin_seed"])
    coin_before = coins.get_state().clone()
    bits = torch.randint(0, 2, (J-1,), dtype=torch.int64, generator=coins)
    zeros = (bits == 0).nonzero(as_tuple=False)
    count = int(zeros[0, 0]) + 1 if len(zeros) else J
    save_packet(root / "COINS.pt", {"before": coin_before, "bits": bits, "after": coins.get_state()})
    write_json(root / "STARTED.json", {"plan": plan, "cap": J, "N": count,
        "all_coin_bits": bits.tolist(), "coin_draw_count": J-1, "unused_coin_suffix_retained": True,
        "complete_prefix_restarted_from_public_input": True})
    core = torch.Generator(device="cpu").manual_seed(plan["prefix_core_seed"])
    prefix_rng_before = tensor_digest(core.get_state())
    with torch.set_grad_enabled(gradient):
        initial = model.encode(public)
        require(len(initial.shared) == 1, "One public condition per tree")
        save_packet(root / "PREFIX_START.pt", {"state": initial.tensors(), "core_rng": core.get_state()})
        prefix, aux = model.advance(initial, schedule[0], public, core_generator=core)
        save_packet(root / "PREFIX_TRACE.pt", aux["trace"])
        save_packet(root / "PREFIX_END.pt", prefix.tensors())
        prefix_sha = tensor_digest(prefix.tensors())
        prefix_mass = aux["kernel_log_mass"].sum() if gradient else None
        if gradient:
            require(bool(torch.isfinite(prefix_mass)) and float(prefix_mass.detach()) <= 0,
                    "Invalid single prefix native-H score")
        values, surrogates, leaves = [], [], []
        for row in plan["leaves"][:count]:
            c, s, receipt = _leaf_from_prefix(model, prefix, public, target, schedule[1], row,
                                             root / f"LEAF-{row['index']:02d}", gradient)
            values.append(c); surrogates.append(s); leaves.append(receipt)
        combined, weights, products = capped_combination(values)
        surrogate = tree_surrogate(combined, values, surrogates, weights, prefix_mass) if gradient else None
        require(surrogate is None or bool(torch.isfinite(surrogate)), "Nonfinite complete tree surrogate")
        require(tensor_digest(prefix.tensors()) == prefix_sha, "Shared prefix changed during branching")
    packet = save_packet(root / "TREE.pt", {"leaf_X": values, "products": products, "weights": weights,
        "combined_X": combined, "prefix_H_log_mass": prefix_mass, "tree_surrogate": surrogate})
    receipt = {"profile": PROFILE + ".tree", "plan": plan, "N": count, "coin_draw_count": J-1,
        "coin_rng_before_sha256": tensor_digest(coin_before), "coin_rng_after_sha256": tensor_digest(coins.get_state()),
        "prefix_rng_before_sha256": prefix_rng_before, "prefix_rng_after_sha256": tensor_digest(core.get_state()),
        "prefix_sha256": prefix_sha, "prefix_transition": aux["sampled_receipt"],
        "leaves": leaves, "X": float(combined.detach()), "weights": [float(w) for w in weights],
        "prefix_H_coefficient": float(combined.detach()) if gradient else None,
        "prefix_H_occurrences_in_surrogate": 1 if gradient else 0,
        "actual_encoded_prefixes": 1, "actual_terminal_emissions": count,
        "actual_core_transitions": 1+count, "actual_media_files": 4*count,
        "declared_unused_leaf_streams_consumed": False, "packet": packet,
        "gradient_enabled": gradient, "cpu_seconds": time.process_time()-cpu,
        "wall_seconds_before_receipt": time.perf_counter()-started}
    write_json(root / "TREE.json", receipt)
    return combined, surrogate, receipt


def estimate_recursive_q(model, public, target, schedule, *, source_manifest, role, count, draw_id, output):
    """D targets grad(q0,J); NORMALIZER returns independent tree reciprocals."""
    started, cpu = time.perf_counter(), time.process_time()
    global_rng = torch.get_rng_state().clone()
    target = leaf.validate_observation(target)
    condition = condition_identity(model, public, target, schedule, source_manifest)
    binding = generation_binding(condition)
    plans = owned_trees(digest(binding), role, count, draw_id)
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(p).resolve()) for p in
                (Path(source_manifest).parent, Path(leaf.__file__).parent, Path(__file__).parent)),
            "Output must not modify any immutable source")
    require(all(p.grad is None for p in model.parameters()), "Accumulated gradients must be absent")
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", {"profile": PROFILE, "condition": condition,
        "condition_sha256": digest(condition), "generation_binding": binding,
        "generation_sha256": digest(binding), "role": role, "plans": plans, "optimizer_updates": 0})
    save_packet(root / "MODEL_BEFORE.pt", {"model": model.state_dict(), "config": model.config})
    save_packet(root / "PUBLIC.pt", public)
    with (root / "TARGET.npz").open("xb") as stream:
        np.savez_compressed(stream, **target)
    trees, values, surrogates, raw = [], [], [], None
    try:
        for plan in plans:
            value, surrogate, receipt = _draw_tree(model, public, target, schedule, plan,
                root / f"TREE-{plan['index']:03d}", role == "D")
            trees.append(receipt); values.append(float(value.detach()))
            if role == "D":
                surrogates.append(surrogate)
        gradient_packet = None
        if role == "D":
            named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
            with torch.enable_grad():
                grads = torch.autograd.grad(torch.stack(surrogates).mean(), [p for _, p in named], allow_unused=True)
            raw = {n: None if g is None else g.detach().clone() for (n, _), g in zip(named, grads, strict=True)}
            require(all(g is None or bool(torch.isfinite(g).all()) for g in raw.values()), "Nonfinite tree D")
            gradient_packet = save_packet(root / "RAW_D.pt", raw)
        require(all(p.grad is None for p in model.parameters()), "Autograd modified accumulated/None gradients")
        require(condition_identity(model, public, target, schedule, source_manifest) == condition,
                "Model, frozen heads, input, target, numerical environment or source changed")
        require(torch.equal(torch.get_rng_state(), global_rng), "Global Torch RNG was polluted")
        counts = {name: sum(t[name] for t in trees) for name in
            ("actual_encoded_prefixes", "actual_terminal_emissions", "actual_core_transitions", "actual_media_files")}
        receipt = {"profile": PROFILE, "status": "complete", "role": role, "condition": condition,
            "condition_sha256": digest(condition), "generation_binding": binding,
            "generation_sha256": digest(binding), "plans": plans, "trees": trees, "X": values,
            "sample_q0_J": math.fsum(values)/count, "gradient_packet": gradient_packet,
            **counts, "actual_trees": count, "actual_coin_draws": count*(J-1),
            "global_torch_rng_before_sha256": tensor_digest(global_rng),
            "global_torch_rng_after_sha256": tensor_digest(torch.get_rng_state()),
            "global_RNG_unchanged_owned_streams_consumed": True,
            "prefix_shared_once_leaf_suffixes_conditionally_independent": True,
            "live_prefix_graph_retained": role == "D", "None_preserved_no_zero_fill": True,
            "actor_and_learned_critics_frozen_and_not_called": True, "model_unchanged": True,
            "optimizer_updates": 0, "root_gradient_computed": False,
            "exact_inner_recursive_profile_unbiasedness_claimed": False,
            "inner_mean_tail_bound": "1/50331648", "inner_scalar_derivative_relative_tail": "40/67108864",
            "full_generator_gradient_error_bound_claimed": False,
            "binary64_exact_unbiasedness_claimed": False, "finite_PRNG_independence_certified": False,
            "dynamic_policy_or_training_benefit_claimed": False,
            "files": {p.relative_to(root).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size}
                      for p in sorted(root.rglob("*")) if p.is_file()},
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        write_json(root / "RESULT.json", receipt)
        return {"X": values, "D": raw, "receipt": receipt,
                "result_path": str(root / "RESULT.json"), "result_sha256": sha(root / "RESULT.json")}
    except BaseException as exc:
        write_json(root / "FAILED.json", {"profile": PROFILE, "condition_sha256": digest(condition),
            "generation_sha256": digest(binding), "role": role, "planned_trees": plans,
            "completed_trees": len(trees), "exception": type(exc).__name__, "message": str(exc),
            "traceback": traceback.format_exc(), "optimizer_updates": 0,
            "partial_population_admissible": False, "drop_resample_or_automatic_retry": False})
        raise


def check_independent_tree_packets(d_result, n_result):
    for result in (d_result, n_result):
        path = Path(result["result_path"])
        receipt = result["receipt"]
        require(sha(path) == result["result_sha256"] and json.loads(path.read_bytes()) == receipt,
                "Original complete tree receipt changed")
        require(receipt["profile"] == PROFILE and result["X"] == receipt["X"], "Changed tree values/profile")
        files = receipt["files"]
        require({p.relative_to(path.parent).as_posix() for p in path.parent.rglob("*") if p.is_file()}
                == set(files) | {"RESULT.json"}, "Unsealed or incomplete recursive tree")
        for name, item in files.items():
            member = path.parent/name
            require(not Path(name).is_absolute() and ".." not in Path(name).parts
                    and not member.is_symlink() and member.resolve().is_relative_to(path.parent.resolve())
                    and member.stat().st_size == item["bytes"] and sha(member) == item["sha256"],
                    "Retained tree bytes changed")
        require(receipt["generation_binding"] == generation_binding(receipt["condition"])
                and receipt["generation_sha256"] == digest(receipt["generation_binding"])
                and receipt["condition_sha256"] == digest(receipt["condition"]), "Condition binding changed")
        require(receipt["condition"]["profile"] == PROFILE
                and receipt["condition"]["module_sha256"] == sha(__file__)
                and receipt["condition"]["leaf_module_sha256"] == LEAF_MODULE_SHA256
                and receipt["condition"]["inner_J"] == J and receipt["condition"]["root_K"] == K
                and receipt["condition"]["instant"] == receipt["condition"]["beta"] == [.5, .5]
                and receipt["optimizer_updates"] == 0, "Different source or recursive preference profile")
        require(len(receipt["plans"]) == len(receipt["trees"]) == len(receipt["X"]) == receipt["actual_trees"],
                "Incomplete root population")
        require(receipt["plans"] == owned_trees(receipt["generation_sha256"], receipt["role"],
                receipt["actual_trees"], receipt["plans"][0]["draw_id"]), "Stream addresses changed")
        for index, (plan, tree, x) in enumerate(zip(receipt["plans"], receipt["trees"], receipt["X"], strict=True)):
            tree_root = path.parent / f"TREE-{index:03d}"
            started = json.loads((tree_root / "STARTED.json").read_bytes())
            bits = started["all_coin_bits"]
            require(len(bits) == J-1 and all(type(bit) is int and bit in (0, 1) for bit in bits),
                    "Invalid capped geometric coin plan")
            count = bits.index(0)+1 if 0 in bits else J
            require(tree == json.loads((tree_root / "TREE.json").read_bytes())
                    and tree["plan"] == started["plan"] == plan and tree["N"] == started["N"] == count
                    and len(tree["leaves"]) == count and tree["X"] == x,
                    "Recursive tree differs from its retained plan or leaves")
            require(tree["actual_encoded_prefixes"] == 1 and tree["actual_terminal_emissions"] == count
                    and tree["actual_core_transitions"] == 1+count and tree["actual_media_files"] == 4*count,
                    "A prefix or leaf was counted more than once")
            for j, row in enumerate(tree["leaves"]):
                require(row == json.loads((tree_root / f"LEAF-{j:02d}" / "LEAF.json").read_bytes())
                        and row["plan"] == plan["leaves"][j] and row["prefix_sha256"] == tree["prefix_sha256"]
                        and row["actual_core_transitions"] == 1 and row["actual_media_files"] == 4,
                        "A leaf reused a different prefix or stream")
        actual_leaves = sum(t["N"] for t in receipt["trees"])
        require(receipt["actual_encoded_prefixes"] == receipt["actual_trees"]
                and receipt["actual_terminal_emissions"] == actual_leaves
                and receipt["actual_core_transitions"] == receipt["actual_trees"]+actual_leaves
                and receipt["actual_media_files"] == 4*actual_leaves, "Changed actual invocation counts")
    d, n = d_result["receipt"], n_result["receipt"]
    require(d["status"] == n["status"] == "complete" and d["role"] == "D" and n["role"] == "NORMALIZER"
            and d["condition"] == n["condition"] and d["generation_binding"] == n["generation_binding"],
            "Different complete recursive laws or roles")
    d_seeds = {v for row in d["plans"] for v in seed_values(row)}
    n_seeds = {v for row in n["plans"] for v in seed_values(row)}
    require(d_seeds.isdisjoint(n_seeds), "Root D and normalizer share prefix/leaf/coin streams")
    require(d_result["D"] is not None and n_result["D"] is None
            and tensor_digest(d_result["D"]) == d["gradient_packet"]["payload_sha256"], "Changed raw D")
    return {"condition_sha256": d["condition_sha256"], "generation_sha256": d["generation_sha256"],
        "all_declared_prefix_leaf_coin_streams_disjoint": True,
        "conditional_iid_is_ideal_law_assumption_not_PRNG_certificate": True}


def multiply_recursive_fixed12(d_result, n_result, output):
    admission = check_independent_tree_packets(d_result, n_result)
    require(n_result["receipt"]["actual_trees"] == K and len(n_result["X"]) == K,
            "Exactly twelve independently restarted root-normalizer trees are required")
    require(all(type(x) is float and math.isfinite(x) and .5+2.**(-J-1) <= x <= 1.
                for x in n_result["X"]), "Invalid normalizer tree sample")
    root = Path(output).resolve()
    require(all(not root.is_relative_to(Path(p).resolve()) for p in
        (Path(__file__).parent, Path(d_result["result_path"]).parent, Path(n_result["result_path"]).parent)),
        "Multiplier output cannot mutate source or admitted input trees")
    root.mkdir(parents=True, exist_ok=False)
    inputs = {"D_result_sha256": d_result["result_sha256"], "normalizer_result_sha256": n_result["result_sha256"]}
    write_json(root / "PLAN.json", {"profile": PROFILE+".root-gradient", "inputs": inputs, "J": J, "K": K})
    try:
        product, terms = 1., [{"n": 0, "X": None, "product": 1., "weight": 1, "term": 1.}]
        for n, x in enumerate(n_result["X"], 1):
            product *= 1-x
            terms.append({"n": n, "X": x, "product": product, "weight": n+1, "term": (n+1)*product})
        coefficient = math.fsum(row["term"] for row in terms)
        require(math.isfinite(coefficient) and 1 <= coefficient <= 4., "Invalid root coefficient")
        with torch.no_grad():
            raw = {name: None if value is None else -.5*coefficient*value for name, value in d_result["D"].items()}
        require(all(g is None or (g.dtype == torch.float64 and g.device.type == "cpu"
                    and not g.requires_grad and bool(torch.isfinite(g).all())) for g in raw.values()), "Invalid recursive G")
        packet = save_packet(root / "RAW_G_JK.pt", raw)
        require(check_independent_tree_packets(d_result, n_result) == admission, "Input changed during multiplication")
        receipt = {"profile": PROFILE+".root-gradient", "status": "complete", "inputs": inputs,
            "admission": admission, "normalizer_terms": terms, "A_K": coefficient, "J": J, "K": K,
            "gradient_definition": "G_JK=-.5*stopgrad(A_K)*D0_J", "root_beta_factor": .5,
            "exact_recursive_target": "U0=.5+.5/E_prefix[2*q1/(1+q1)]",
            "inner_approximation_target": "U0_J=.5+.5/q0_J, q0_J=E_prefix[C_J(q1)]",
            "finite_gradient_primitive": "U0_JK=.5+.5*sum(n=0..13)(1-q0_J)^n",
            "ideal_unbiased_gradient_of_finite_primitive_requires_valid_D0_J": True,
            "finite_primitive_is_normalized_certainty_equivalent": False,
            "ideal_root_coefficient_relative_tail": "29/4782969", "inner_reciprocal_mean_tail": "1/50331648",
            "root_value_inner_approximation_absolute_gap": "(9/8)*(1/50331648)",
            "full_generator_gradient_error_bound_claimed": False, "exact_recursive_NDU_unbiasedness_claimed": False,
            "normalizer_detached": True, "additional_generator_calls": 0, "optimizer_updates": 0,
            "None_preserved_no_zero_fill": True, "packet": packet}
        write_json(root / "RESULT.json", receipt)
        return {"gradient": raw, "receipt": receipt,
                "result_path": str(root / "RESULT.json"), "result_sha256": sha(root / "RESULT.json")}
    except BaseException as exc:
        write_json(root / "FAILED.json", {"profile": PROFILE+".root-gradient", "inputs": inputs,
            "exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
            "optimizer_updates": 0, "partial_gradient_admissible": False, "automatic_retry": False})
        raise
