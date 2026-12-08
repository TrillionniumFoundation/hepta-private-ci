"""One global proper-pair root with the real Hepta full-state actor.

Candidate only: no CLI, optimizer or provider launch. The encoder/generator and
the actor's first layer are frozen. Five content actions are sampled from the
last-layer policy; a fixed horizon is the terminal boundary. Private targets
are absent from the path function and enter only the final proper-pair score.
"""

import math
from pathlib import Path
import time
import traceback

import torch

import paired_global_objective_v1 as q
from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_model_v3
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_model_v3 import SampledJointGeneratorV3


PROFILE = "hepta.proper-pair.dynamic-last-layer-actor-root.v1"
ACTOR_PARAMETERS = ("actor.2.weight", "actor.2.bias")
QUALIFIED_OBJECTIVE_SHA = "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9"
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"


def configure_last_layer_actor(model):
    q.require(type(model) is SampledJointGeneratorV3 and model.observation == "full_public"
              and len(model.actor) == 3 and type(model.actor[0]) is torch.nn.Linear
              and type(model.actor[1]) is torch.nn.Tanh and type(model.actor[2]) is torch.nn.Linear,
              "This candidate requires the unchanged native full-public Linear/tanh/Linear actor")
    model.eval()
    q.require(all(parameter.grad is None for parameter in model.parameters()),
              "Do not erase preexisting accumulated gradients")
    for name, parameter in model.named_parameters():
        parameter.requires_grad_(name in ACTOR_PARAMETERS)
    q.require(tuple(name for name, p in model.named_parameters() if p.requires_grad) == ACTOR_PARAMETERS,
              "Actor parameter scope changed")


def model_identity(model):
    q.require(type(model) is SampledJointGeneratorV3 and model.observation == "full_public",
              "A different generator or control observation was substituted")
    q.require(all(not module.training for module in model.modules())
              and tuple(n for n, p in model.named_parameters() if p.requires_grad) == ACTOR_PARAMETERS
              and all(p.grad is None and p.dtype == torch.float64 and p.device.type == "cpu"
                      and bool(torch.isfinite(p).all()) for p in model.parameters()),
              "Frozen-generator, last-layer-only, CPU float64 or None-gradient scope changed")
    return {"config": dict(model.config), "parameters_sha256": q.tensor_digest(model.state_dict()),
        "all_buffers_sha256": q.tensor_digest(dict(model.named_buffers())),
        "trainable_parameters": list(ACTOR_PARAMETERS), "eval_mode": True,
        "actor_uniform_score_square_bound": 2 * (model.actor[2].in_features + 1)}


def root_streams(study_seed, root_index):
    q.require(type(study_seed) is int and 0 <= study_seed < 2**63
              and type(root_index) is int and 0 <= root_index < 2**63, "Predeclare owned root identity")
    def seed(*parts):
        return int(q.digest([PROFILE, study_seed, root_index, *parts])[:16], 16) % 2**63
    plan = {"study_seed": study_seed, "root_index": root_index, "data_seed": seed("data"),
        "paths": [{"particle": j, **{kind + "_seed": seed(j, kind)
                    for kind in ("action", "core", "emission")}} for j in range(2)]}
    seeds = [plan["data_seed"], *[r[k] for r in plan["paths"] for k in ("action_seed", "core_seed", "emission_seed")]]
    q.require(len(seeds) == len(set(seeds)), "Owned stream seed collision; no reseeding")
    return plan


def _draw_path(model, public, stream, horizon, directory):
    """The native deployment proposal; it has no private target argument."""
    root = Path(directory); root.mkdir(parents=True, exist_ok=False)
    streams = {kind: torch.Generator(device="cpu").manual_seed(stream[kind + "_seed"])
               for kind in ("action", "core", "emission")}
    initial = {kind: q.tensor_digest(rng.get_state()) for kind, rng in streams.items()}
    q.write_json(root / "STARTED.json", {"stream": stream, "initial_rng": initial, "horizon": horizon,
        "legal_content_actions": list(q.ACTIONS[:5]), "learned_STOP_or_verification": False,
        "control_clocks": "fixed_unit_action_credits; physical CPU/wall costs measured only in the planner ledger"})
    with torch.no_grad():
        state = model.encode(public)
    q.require(len(state.shared) == 1, "One complete public condition per trajectory")
    scores, transitions = [], []
    analytic = {name: torch.zeros_like(parameter) for name, parameter in model.named_parameters()
                if name in ACTOR_PARAMETERS}
    for step in range(horizon):
        before_sha = q.tensor_digest(state.tensors())
        q.save_packet(root / f"STEP-{step:02d}-START.pt", {"state": state.tensors(),
            "rng": {kind: rng.get_state() for kind, rng in streams.items()}})
        control = ControlContext(remaining=float(horizon-step), initial=float(horizon), horizon=horizon)
        with torch.no_grad():
            features = model.features(state, control)
            legal = model.action_mask(state, control, legal_mask=[True] * 5 + [False, False])
            hidden = model.actor[1](model.actor[0](features))
        with torch.enable_grad():
            logits = model.actor[2](hidden)
            log_probs = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
            probabilities = log_probs.detach().exp()
            q.save_packet(root / f"STEP-{step:02d}-POLICY.pt", {"features": features,
                "hidden": hidden, "legal": legal, "logits": logits.detach(),
                "log_probabilities": log_probs.detach(), "probabilities": probabilities})
            q.require(bool(torch.isfinite(log_probs[legal]).all()) and bool((probabilities[legal] > 0).all())
                      and bool((probabilities[~legal] == 0).all()), "Invalid action law; no clipping or support repair")
            index = int(torch.multinomial(probabilities[0], 1, generator=streams["action"]).item())
            score = log_probs[0, index]
        with torch.no_grad():
            local = -probabilities[0].clone(); local[index] += 1
            analytic["actor.2.weight"] += local[:, None] * hidden[0][None, :]
            analytic["actor.2.bias"] += local
        action = q.ACTIONS[index]
        q.require(action in q.ACTIONS[:5], "A non-content action escaped the frozen support")
        with torch.no_grad():
            following, auxiliary = model.advance(state, action, public, core_generator=streams["core"])
        q.require(q.tensor_digest(state.tensors()) == before_sha, "The original parent state was mutated")
        q.require(auxiliary["kernel_log_mass"] is None and all(
            record["training_gradient_representation_available"] is False
            and record["observed_global_hit_log_mass"] is None for record in auxiliary["trace"]),
            "Actor-only forward core must preserve unavailable H-score as None")
        trace = q.save_packet(root / f"STEP-{step:02d}-TRACE.pt", auxiliary["trace"])
        transitions.append({"step": step, "action": action, "action_index": index,
            "log_probability": float(score.detach()), "before_state_sha256": before_sha,
            "after_state_sha256": q.tensor_digest(following.tensors()),
            "trace": trace, "transition": auxiliary["sampled_receipt"]})
        scores.append(score); state = following
    with torch.no_grad():
        particle = q.registered_emission_particle(model.outputs(state), streams["emission"])
    actual, media = q.write_observation(particle["observation"], root / "MEDIA")
    q.require(q.array_identity(actual) == q.array_identity(particle["observation"]), "Canonical codec readback differs")
    generation = q.save_packet(root / "GENERATION.pt", {"state": state.tensors(),
        "raw_latents": particle["raw_latents"], "text_probabilities": particle["text_probabilities"],
        "whole_H_log_mass": None, "actor_selected_log_probabilities": torch.stack(scores).detach()})
    receipt = {"profile": PROFILE + ".path", "stream": stream, "initial_rng": initial,
        "final_rng": {kind: q.tensor_digest(rng.get_state()) for kind, rng in streams.items()},
        "transitions": transitions, "media": media, "generation": generation,
        "actual_core_transitions": horizon, "actual_actor_scored_decisions": horizon,
        "actual_media_files": 4, "public_sha256": q.tensor_digest(public),
        "observation_sha256": q.array_identity(actual), "private_target_used_in_path": False}
    q.write_json(root / "PATH.json", receipt)
    with torch.enable_grad():
        joint_score = torch.stack(scores).sum()
    return actual, particle["text_probabilities"], joint_score, analytic, receipt


def draw_actor_pair_root(model, law, *, source_manifest, study_seed, root_index, horizon, output):
    started, cpu = time.perf_counter(), time.process_time()
    q.require(q.sha(q.__file__) == QUALIFIED_OBJECTIVE_SHA, "Canonical proper-pair source changed")
    q.verify_source(source_manifest, q.BASE_SOURCE_SHA256)
    q.require(Path(sampled_model_v3.__file__).resolve().is_relative_to(Path(source_manifest).resolve().parent),
              "The imported native model is outside its immutable source snapshot")
    q.require(law == q.data_law("QUALIFICATION", law["cases"]), "This candidate opens only the qualification data role")
    q.require(type(horizon) is int and 1 <= horizon <= 8, "A finite fixed terminal horizon is required")
    before = model_identity(model); environment = q.runtime_identity()
    q.require(q.digest(environment) == ENVIRONMENT_SHA, "Qualified numerical execution profile changed")
    global_rng = torch.get_rng_state().clone(); plan = root_streams(study_seed, root_index)
    root = Path(output).resolve()
    q.require(not root.is_relative_to(Path(source_manifest).resolve().parent)
              and not root.is_relative_to(Path(q.__file__).resolve().parent)
              and not root.is_relative_to(Path(__file__).resolve().parent), "Output cannot modify source")
    root.mkdir(parents=True, exist_ok=False)
    q.write_json(root / "CLAIM.json", {"profile": PROFILE, "model": before, "law": law, "plan": plan,
        "horizon": horizon, "environment": environment, "generator_encoder_and_first_actor_layer_frozen": True,
        "targets_excluded_from_generation_seeds_and_path_function": True, "optimizer_updates": 0})
    observations, laws, score_terms, analytic_scores, paths = [], [], [], [], []
    try:
        data_rng = torch.Generator(device="cpu").manual_seed(plan["data_seed"])
        data_before = q.tensor_digest(data_rng.get_state())
        case_index = int(torch.randint(len(law["cases"]), (1,), generator=data_rng).item())
        source_id, subset = law["cases"][case_index]
        target, source_receipt = q.source(source_id, law["namespace"])
        public, _ = q.tensor_task(target, subset)
        q.save_packet(root / "PUBLIC.pt", public)
        with (root / "TARGET.npz").open("xb") as out:
            q.np.savez_compressed(out, **target)
        for stream in plan["paths"]:
            observed, text_law, score, analytic, receipt = _draw_path(model, public, stream, horizon,
                root / f"PARTICLE-{stream['particle']:02d}")
            observations.append(observed); laws.append(text_law); score_terms.append(score)
            analytic_scores.append(analytic); paths.append(receipt)
        with torch.no_grad():
            proper = q.canonical_terms(observations, laws, target)
            value = float((5-proper["objective"]) / 6)
        q.require(math.isfinite(value) and .5 <= value <= 1., "Canonical paired X is outside the proved range")
        named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
        with torch.enable_grad():
            scores = torch.autograd.grad(torch.stack(score_terms).sum(), [p for _, p in named])
        gradient = {n: g.detach().clone() for (n, _), g in zip(named, scores, strict=True)}
        q.require(all(bool(torch.isfinite(g).all()) for g in gradient.values()), "Nonfinite complete two-path actor score")
        analytic = {name: sum(row[name] for row in analytic_scores) for name in ACTOR_PARAMETERS}
        tolerance = 128 * horizon * torch.finfo(torch.float64).eps
        q.require(all(torch.allclose(gradient[name], analytic[name], rtol=0, atol=tolerance)
                      for name in ACTOR_PARAMETERS), "Autograd differs from the independent last-layer softmax score sum")
        packet = q.save_packet(root / "ROOT_SCORE.pt", {"canonical_X": value, "proper_score": proper,
            "joint_actor_score": gradient, "analytic_last_layer_score": analytic,
            "raw_q_gradient": {n: value * g for n, g in gradient.items()}})
        q.require(model_identity(model) == before and torch.equal(global_rng, torch.get_rng_state()),
                  "Pair query changed frozen parameters, buffers, flags, gradients or global RNG")
        result = {"profile": PROFILE, "status": "complete_original_pair_root", "model": before,
            "law": law, "plan": plan, "horizon": horizon, "case_index": case_index,
            "source_id": source_id, "subset": subset, "source_receipt": source_receipt,
            "data_rng_before_sha256": data_before, "data_rng_after_sha256": q.tensor_digest(data_rng.get_state()),
            "canonical_X": value, "score_packet": packet, "paths": paths,
            "counts": {"data_draws": 1, "source_constructor_calls": 1, "encoded_initial_states": 2,
                "generator_particles": 2, "core_transitions": 2*horizon, "actor_scored_decisions": 2*horizon,
                "core_gradient_representation_calls": 0, "media_files": 8, "optimizer_updates": 0},
            "D_identity": "canonical_X_times_complete_joint_actor_score",
            "independent_analytic_score_max_absolute_error": max(
                float((gradient[name]-analytic[name]).abs().max()) for name in ACTOR_PARAMETERS),
            "successful_root_log_H_gradient": "negative_complete_joint_actor_score",
            "root_acceptance_or_optimizer_executed_here": False,
            "positive_flow_recursive_NDU_or_operational_cost_optimum_claimed": False,
            "finite_PRNG_independence_or_binary64_exact_unbiasedness_claimed": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        q.write_json(root / "RESULT.json", result)
        return {"X": value, "score": gradient, "receipt": result, "result_sha256": q.sha(root / "RESULT.json")}
    except BaseException as error:
        q.write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(), "completed_paths": len(paths),
            "all_existing_failed_prefix_bytes_retained": True, "partial_pair_admissible": False,
            "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise
