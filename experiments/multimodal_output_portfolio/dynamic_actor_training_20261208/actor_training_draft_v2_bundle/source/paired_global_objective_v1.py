"""Paired canonical generator objective under an explicit global data law.

q=E_data E_two_independent_trajectories[(5-S)/6], with the complete proper
joint kernel score S. NORMALIZER samples whole independent data cases, not a
fixed target. BASELINE differentiates two of eight iid paths and scales by 4.
No optimizer, actor, critic, STOP choice or recursive NDU is implemented here.
"""

import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_model_v3
from experiments.multimodal_output_portfolio.joint_hepta_20261029.conditional_mechanism_v4 import (
    PROFILE as DATA_PROFILE, array_identity, source, tensor_task,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.contract import digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.joint_kernel_v4 import (
    BANDWIDTHS, PROFILE as KERNEL_PROFILE, continuous_squared_distance,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_control_variate_v4 import (
    continuous_proxy_terms, control_variate_surrogate, registered_emission_particle,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_score_torch_v4 import _probability
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import ACTIONS, CLASSES, tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import (
    PROFILE as CODEC_PROFILE, validate_observation, write_observation,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import (
    sha, validate_model, write_json,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import verify_source
from experiments.multimodal_output_portfolio.joint_hepta_20261029.temporal_fitting_contract_v1 import runtime_identity


PROFILE = "hepta.proper-pair.global-data-law-gradient.v1"
STREAM_PROFILE = "hepta.proper-pair.target-free-owned-streams.v1"
BASE_SOURCE_SHA256 = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
NAMESPACE = "hepta-proper-pair-global-20261208-candidate-v1"
ROLES = {"D": (4, 2, 2), "NORMALIZER": (12, 2, 0), "BASELINE": (4, 8, 2)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def data_law(role, cases):
    require(role in ("QUALIFICATION", "DIAGNOSTIC_TRAIN", "DIAGNOSTIC_VALIDATION"), "Unregistered data role")
    require(type(cases) in (tuple, list) and 1 <= len(cases) <= 1024, "Explicit finite data population required")
    rows = []
    for row in cases:
        require(type(row) in (tuple, list) and len(row) == 2 and type(row[0]) is int
                and 0 <= row[0] < 2**31 and type(row[1]) is int and 1 <= row[1] <= 15,
                "Each case is one complete source and one public mask")
        rows.append(list(row))
    require(len({tuple(row) for row in rows}) == len(rows), "Duplicate declarations would change the uniform data law")
    return {"profile": DATA_PROFILE, "role": role, "namespace": NAMESPACE + "/" + role.lower(),
            "cases": rows, "sampling": "iid_uniform_with_replacement_complete_case",
            "target_is_averaged_inside_global_reciprocal_moment": True}


def seed_identity(study_seed, counter, role, *parts):
    require(type(study_seed) is int and 0 <= study_seed < 2**63 and type(counter) is int
            and 0 <= counter < 2**63 and role in ROLES, "Invalid predeclared stream counter")
    return int(digest([STREAM_PROFILE, study_seed, counter, role, *parts])[:16], 16) % 2**63


def sampling_plan(law, role, study_seed, counter):
    require(law == data_law(law["role"], law["cases"]), "Data law fields changed")
    require(role in ROLES, "Unknown gradient/normalizer/baseline role")
    count, particles, active = ROLES[role]
    data_role = "D" if role == "BASELINE" else role
    data_seed = seed_identity(study_seed, counter, data_role, "data")
    rng = torch.Generator(device="cpu").manual_seed(data_seed)
    before = tensor_digest(rng.get_state())
    indices = torch.randint(len(law["cases"]), (count,), generator=rng, dtype=torch.int64).tolist()
    groups = [{"index": i, "case_index": index, "source_id": law["cases"][index][0],
               "subset": law["cases"][index][1], "active_paths": active,
               "streams": [{"particle": j, "core_seed": seed_identity(study_seed, counter, role, i, j, "core"),
                            "emission_seed": seed_identity(study_seed, counter, role, i, j, "emission")}
                           for j in range(particles)]} for i, index in enumerate(indices)]
    seeds = [data_seed, *[s[k] for g in groups for s in g["streams"] for k in ("core_seed", "emission_seed")]]
    require(len(seeds) == len(set(seeds)), "Owned stream identity collision")
    return {"role": role, "study_seed": study_seed, "counter": counter, "data_seed": data_seed,
            "data_rng_before_sha256": before, "data_rng_after_sha256": tensor_digest(rng.get_state()),
            "groups": groups, "data_draws": count, "replacement_and_repeated_cases_allowed": True,
            "generation_seed_excludes_data_case_target_model_and_score": True,
            "baseline_uses_same_D_data_draws_for_comparison": role == "BASELINE"}


def stable_text_terms(distances, pairs, laws, target_text):
    """Exact full text RB algebra; explicit off-target/off-diagonal support."""
    count = len(laws)
    require(tuple(BANDWIDTHS) == (.1, .3, 1.), "The external kernel is fixed, not a generator parameter")
    require(2 <= count <= 8 and len(target_text) == 2, "Two complete text heads and 2..8 paths required")
    for value, shape in ((distances, (count,)), (pairs, (count, count))):
        require(torch.is_tensor(value) and value.dtype == torch.float64 and value.device.type == "cpu"
                and value.shape == shape and bool(torch.isfinite(value).all())
                and bool(((value >= 0) & (value <= 6+1e-12)).all()), "Invalid registered media distances")
    checked, target_masses, pair_masses = [], [], {}
    for law in laws:
        require(len(law) == 2, "Missing complete text head")
        checked.append(tuple(_probability(p, n) for p, n in zip(law, CLASSES, strict=True)))
    for law in checked:
        row = []
        for p, n, t in zip(law, CLASSES, target_text, strict=True):
            require(type(t) is int and 0 <= t < n, "Target outside full text alphabet")
            row.append((p[t], torch.cat((p[:t], p[t+1:])).sum()))
        target_masses.append(row)
    for i in range(count):
        for j in range(i+1, count):
            row = []
            for left, right, n in zip(checked[i], checked[j], CLASSES, strict=True):
                joint = left[:, None]*right[None, :]
                diagonal = torch.eye(n, dtype=torch.bool)
                row.append((joint[diagonal].sum(), joint[~diagonal].sum()))
            pair_masses[i, j] = pair_masses[j, i] = row
    def k(distance, masses):
        terms = []
        for h in BANDWIDTHS:
            c = math.exp(-1/(2*h*h))
            factors = [equal+c*unequal for equal, unequal in masses]
            terms.append(torch.exp(-distance/(2*h*h))*factors[0]*factors[1])
        return torch.stack(terms).mean()
    a = torch.stack([k(distances[i], target_masses[i]) for i in range(count)])
    b = torch.stack([torch.stack([a.new_zeros(()) if i == j else k(pairs[i, j], pair_masses[i, j])
                                 for j in range(count)]) for i in range(count)])
    return {"objective": 2*a.mean()-b.sum()/(count*(count-1)), "target_expectations": a,
            "offdiagonal_pair_expectations": b, "score_coefficients": (2/count)*(a-b.sum(1)/(count-1))}


def canonical_terms(observations, probabilities, target):
    target = validate_observation(target)
    observations = [validate_observation(x) for x in observations]
    distances = torch.tensor([continuous_squared_distance(x, target) for x in observations], dtype=torch.float64)
    pairs = torch.tensor([[continuous_squared_distance(x, y) for y in observations] for x in observations], dtype=torch.float64)
    return stable_text_terms(distances, pairs, probabilities, [int(t) for t in target["text"]])


def save_packet(path, value):
    with Path(path).open("xb") as stream:
        torch.save(value, stream)
    return {"file_sha256": sha(path), "payload_sha256": tensor_digest(value), "bytes": Path(path).stat().st_size}


def condition_identity(model, law, schedule, source_manifest):
    require(type(model) is sampled_model_v3.SampledJointGeneratorV3, "Exact immutable sampled generator required")
    require(tuple(BANDWIDTHS) == (.1, .3, 1.), "External characteristic kernel parameters must remain frozen")
    verify_source(source_manifest, BASE_SOURCE_SHA256)
    require(Path(sampled_model_v3.__file__).resolve().is_relative_to(Path(source_manifest).resolve().parent),
            "Imported generator is outside the declared base source")
    require(law == data_law(law["role"], law["cases"]), "Changed global data population")
    require(type(schedule) in (tuple, list) and 1 <= len(schedule) <= 8
            and all(a in ACTIONS[:5] for a in schedule), "Only a fixed public content schedule")
    environment = runtime_identity()
    require(environment["torch_threads"] == environment["torch_interop_threads"] == 1
            and environment["deterministic_algorithms"], "Single-thread deterministic diagnostic runtime required")
    return {"profile": PROFILE, "module_sha256": sha(__file__), "base_source_sha256": BASE_SOURCE_SHA256,
            "model_execution_sha256": digest(validate_model(model)), "data_law": law,
            "schedule": list(schedule), "codec_profile": CODEC_PROFILE, "kernel_profile": KERNEL_PROFILE,
            "external_kernel_parameters": {"bandwidths": list(BANDWIDTHS), "generator_optimized": False},
            "payoff": "G=6/(5-S); S=k(Y1,T)+k(Y2,T)-k(Y1,Y2)",
            "population": "q=E_complete_data_case E_iid_Y1_Y2_given_public[(5-S)/6]",
            "sample_X_bounds": [.5, 1.], "population_q_bounds": [2/3, 1.], "environment": environment}


def draw_group(model, public, target, schedule, streams, active_paths, output):
    """A pair, or K8/r2 reference group; can also be replayed for target isolation."""
    require((len(streams), active_paths) in ((2, 0), (2, 2), (8, 2)), "Undeclared paired/partial-graph pattern")
    seeds = [row[k] for row in streams for k in ("core_seed", "emission_seed")]
    require(all(type(s) is int and 0 <= s < 2**63 for s in seeds) and len(set(seeds)) == len(seeds)
            and all(row["particle"] == i for i, row in enumerate(streams)), "Independent complete path streams required")
    target = validate_observation(target)
    public_sha, target_sha = tensor_digest(public), array_identity(target)
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "STARTED.json", {"public_sha256": public_sha, "target_sha256": target_sha,
               "streams": streams, "active_paths": active_paths, "optimizer_updates": 0})
    save_packet(root / "PUBLIC.pt", public)
    with (root / "TARGET.npz").open("xb") as out:
        np.savez_compressed(out, **target)
    particles, hit_masses, receipts = [], [], []
    for index, stream in enumerate(streams):
        path = root / f"PARTICLE-{index:02d}"
        path.mkdir()
        active_graph = index < active_paths
        core = torch.Generator(device="cpu").manual_seed(stream["core_seed"])
        emission = torch.Generator(device="cpu").manual_seed(stream["emission_seed"])
        initial = {"core": tensor_digest(core.get_state()), "emission": tensor_digest(emission.get_state())}
        write_json(path / "STARTED.json", {"stream": stream, "initial_rng": initial, "active_graph": active_graph})
        traces, logs = [], []
        with torch.set_grad_enabled(active_graph):
            state = model.encode(public)
            require(len(state.shared) == 1, "Exactly one complete public case per group")
            for step, action in enumerate(schedule):
                before = save_packet(path / f"STEP-{step:02d}-START.pt", {"state": state.tensors(), "core_rng": core.get_state()})
                state, aux = model.advance(state, action, public, core_generator=core)
                trace = save_packet(path / f"STEP-{step:02d}-TRACE.pt", aux["trace"])
                traces.append({"before": before, "trace": trace, "receipt": aux["sampled_receipt"]})
                require(all(t["training_gradient_representation_available"] is active_graph
                            and (t["observed_global_hit_log_mass"] is not None) == active_graph
                            for t in aux["trace"]), "Native trace gradient representation changed")
                mass = aux["kernel_log_mass"]
                if active_graph:
                    require(torch.is_tensor(mass) and bool(torch.isfinite(mass).all()), "Missing active H score")
                    logs.append(mass.sum())
                else:
                    require(mass is None, "Forward-only native H score must remain unavailable, not zero")
            particle = registered_emission_particle(model.outputs(state), emission)
            hit = torch.stack(logs).sum() if active_graph else None
        actual, files = write_observation(particle["observation"], path / "MEDIA")
        require(array_identity(actual) == array_identity(particle["observation"]), "Actual canonical media changed")
        packet = save_packet(path / "GENERATION.pt", {"state": state.tensors(), "raw_latents": particle["raw_latents"],
            "text_probabilities": particle["text_probabilities"], "fixed_media": particle["fixed_continuous_media"],
            "pathwise_media": particle["pathwise_continuous_media"], "whole_H_log_mass": hit,
            "raw_gaussian_log_probability": particle["media_gaussian_log_probability"]})
        receipt = {"stream": stream, "active_graph": active_graph, "initial_rng": initial,
            "final_rng": {"core": tensor_digest(core.get_state()), "emission": tensor_digest(emission.get_state())},
            "transitions": traces, "actual_core_transitions": len(traces), "actual_media_files": 4,
            "training_gradient_representation_available": active_graph,
            "whole_H_log_mass_available": hit is not None, "unavailable_H_score_stored_as_None": not active_graph,
            "media": files, "observation_sha256": array_identity(actual), "generation_packet": packet}
        write_json(path / "PARTICLE.json", receipt)
        receipts.append(receipt); particles.append(particle); hit_masses.append(hit)
    with torch.set_grad_enabled(active_paths > 0):
        observations = [p["observation"] for p in particles]
        laws = [p["text_probabilities"] for p in particles]
        canonical = canonical_terms(observations, laws, target)
        x = (5-canonical["objective"])/6
        require(bool(torch.isfinite(x)) and .5 <= float(x.detach()) <= 1., "Reciprocal range failed; no clipping")
        surrogate, fixed, pathwise, cv, cv_hit_slots = None, None, None, None, None
        multiplier = len(streams)/active_paths if active_paths else None
        if active_paths:
            fixed = continuous_proxy_terms([p["fixed_continuous_media"] for p in particles], laws, target)
            pathwise = continuous_proxy_terms([p["pathwise_continuous_media"] for p in particles], laws, target)
            require(torch.allclose(fixed["objective"].detach(), pathwise["objective"].detach(), rtol=0.,
                                   atol=64*torch.finfo(torch.float64).eps), "Same-raw proxy values disagree")
            # Inactive paths carry no autograd score. These detached arithmetic
            # zeros only fill CV slots; their unavailable native log mass is None.
            cv_hit_slots = torch.stack([hit if hit is not None else x.new_zeros(()).detach() for hit in hit_masses])
            cv = control_variate_surrogate(canonical, fixed, pathwise, cv_hit_slots,
                torch.stack([p["media_gaussian_log_probability"] for p in particles]))
            surrogate = multiplier*(5-cv["surrogate"])/6
            require(bool(torch.isfinite(surrogate)), "Nonfinite complete q surrogate")
    payoff = save_packet(root / "PAYOFF.pt", {"canonical": canonical, "fixed_proxy": fixed,
        "pathwise_proxy": pathwise, "cv": cv, "cv_H_arithmetic_slots": cv_hit_slots, "X": x, "q_surrogate": surrogate})
    require(tensor_digest(public) == public_sha and array_identity(target) == target_sha, "Public/target bytes changed")
    receipt = {"profile": PROFILE + ".group", "public_sha256": public_sha, "target_sha256": target_sha,
        "X": float(x.detach()), "proper_score": float(canonical["objective"].detach()), "particles": receipts,
        "generation_count": len(receipts), "gradient_graph_count": active_paths, "direct_gradient_multiplier": multiplier,
        "actual_core_transitions": sum(p["actual_core_transitions"] for p in receipts),
        "actual_media_files": sum(p["actual_media_files"] for p in receipts), "payoff_packet": payoff,
        "normalizer_value_is_canonical_not_surrogate": True, "full_text_outcomes_per_output": 1071,
        "CV_constructed": bool(active_paths),
        "inactive_CV_H_placeholder_indices": list(range(active_paths, len(streams))) if active_paths else [],
        "inactive_CV_H_slots_detached_zero_not_probability": True,
        "forward_only_native_H_score_preserved_as_None": True,
        "pair_text_support_not_truncated": True, "partial_graph_unbiasedness_uses_conditional_iid_and_symmetry": len(streams) == 8,
        "target_used_only_after_generation": True}
    write_json(root / "GROUP.json", receipt)
    return x, surrogate, receipt


def estimate_global_q(model, law, schedule, *, source_manifest, role, study_seed, counter, output):
    started, cpu = time.perf_counter(), time.process_time()
    global_rng = torch.get_rng_state().clone()
    condition = condition_identity(model, law, schedule, source_manifest)
    require(all(p.grad is None for p in model.parameters()), "No preexisting accumulated gradients")
    plan = sampling_plan(law, role, study_seed, counter)
    root = Path(output).resolve()
    require(not root.is_relative_to(Path(source_manifest).resolve().parent)
            and not root.is_relative_to(Path(__file__).resolve().parent), "Output cannot alter immutable source")
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", {"condition": condition, "condition_sha256": digest(condition), "sampling": plan,
        "global_torch_rng_before_sha256": tensor_digest(global_rng), "optimizer_updates": 0})
    save_packet(root / "MODEL_BEFORE.pt", {"model": model.state_dict(), "config": model.config})
    groups, values, surrogates, raw = [], [], [], None
    try:
        for row in plan["groups"]:
            target, data_receipt = source(row["source_id"], law["namespace"])
            public, _ = tensor_task(target, row["subset"])
            x, surrogate, receipt = draw_group(model, public, target, schedule, row["streams"], row["active_paths"],
                                               root / f"GROUP-{row['index']:02d}")
            groups.append({"sampling": row, "data_receipt": data_receipt, "group": receipt})
            values.append(float(x.detach()))
            if surrogate is not None:
                surrogates.append(surrogate)
        gradient_packet = None
        if role != "NORMALIZER":
            named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
            with torch.enable_grad():
                gradients = torch.autograd.grad(torch.stack(surrogates).mean(), [p for _, p in named], allow_unused=True)
            raw = {name: None if grad is None else grad.detach().clone() for (name, _), grad in zip(named, gradients, strict=True)}
            require(all(g is None or bool(torch.isfinite(g).all()) for g in raw.values()), "Nonfinite global q gradient")
            gradient_packet = save_packet(root / "RAW_D.pt", raw)
        require(all(p.grad is None for p in model.parameters()), "Autograd changed accumulated/None gradients")
        require(condition_identity(model, law, schedule, source_manifest) == condition, "Model/source/data/runtime changed")
        require(torch.equal(torch.get_rng_state(), global_rng), "Global Torch RNG polluted")
        counts = {"data_draws": len(groups), "generator_particles": sum(g["group"]["generation_count"] for g in groups),
                  "gradient_graphs": sum(g["group"]["gradient_graph_count"] for g in groups),
                  "core_transitions": sum(g["group"]["actual_core_transitions"] for g in groups),
                  "media_files": sum(g["group"]["actual_media_files"] for g in groups)}
        expected, particles, active = ROLES[role]
        require(counts == {"data_draws": expected, "generator_particles": expected*particles,
                "gradient_graphs": expected*active, "core_transitions": expected*particles*len(schedule),
                "media_files": 4*expected*particles}, "Complete population/cost differs")
        receipt = {"profile": PROFILE, "status": "complete", "condition": condition, "condition_sha256": digest(condition),
            "role": role, "sampling": plan, "X": values, "sample_q": math.fsum(values)/len(values),
            "groups": groups, "counts": counts, "gradient_packet": gradient_packet,
            "global_torch_rng_before_sha256": tensor_digest(global_rng),
            "global_torch_rng_after_sha256": tensor_digest(torch.get_rng_state()),
            "global_rng_unchanged_owned_streams_consumed": True, "model_unchanged": True, "optimizer_updates": 0,
            "actor_critic_frozen_and_never_called": True, "None_preserved": True,
            "normalizer_and_root_gradient_computed": False, "fixed_target_harmonic_objective_used": False,
            "first_order_ideal_law_conditions_required": True, "binary64_exact_unbiasedness_claimed": False,
            "finite_PRNG_independence_certified": False, "dynamic_NDU_or_training_benefit_claimed": False,
            "files": {p.relative_to(root).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size}
                      for p in sorted(root.rglob("*")) if p.is_file()},
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        write_json(root / "RESULT.json", receipt)
        return {"X": values, "D": raw, "receipt": receipt, "result_path": str(root / "RESULT.json"),
                "result_sha256": sha(root / "RESULT.json")}
    except BaseException as exc:
        write_json(root / "FAILED.json", {"profile": PROFILE, "condition_sha256": digest(condition), "role": role,
            "planned_sampling": plan, "completed_groups": len(groups), "exception": type(exc).__name__,
            "message": str(exc), "traceback": traceback.format_exc(), "optimizer_updates": 0,
            "partial_population_admissible": False, "partial_group_outputs_retained": True,
            "automatic_retry_or_resample": False})
        raise
