"""Fixed four-case K4 readout of every registered initial/final model.

Two frozen no-grad K2 draw calls produce four independent complete paths.
The reported score is recomputed across all six K4 pairs, including cross-call
pairs. The two auxiliary K2 scores are retained but never averaged into a K4
substitute. No endpoint selection, TEST, optimizer or hypothesis test occurs.
"""

import math
from pathlib import Path
import resource
import time
import traceback

import torch

import paired_global_objective_v1 as q
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import read_observation
from paired_diagnostic_contract_v1 import PROFILE, READOUT_COUNTS, SCHEDULE, VALIDATION_CASES, require, sha, write_json
from paired_diagnostic_checkpoint_v1 import durable_packet


READOUT_SEED = 2026120817


def readout_streams(case, pair):
    return [{"particle": particle, **{kind + "_seed": q.seed_identity(
        READOUT_SEED, case, "BASELINE", "registered-validation-K4", pair, particle, kind)
        for kind in ("core", "emission")}} for particle in range(2)]


def run_readout(model, *, base_source_manifest, model_identity, global_completion_gate,
                original_execution_key, output):
    began, cpu = time.perf_counter(), time.process_time()
    root = Path(output).resolve(); root.mkdir(parents=True, exist_ok=False)
    require(not root.is_relative_to(Path(base_source_manifest).resolve().parent)
            and not root.is_relative_to(Path(q.__file__).resolve().parent)
            and not root.is_relative_to(Path(__file__).resolve().parent), "Readout cannot alter a frozen source")
    require(global_completion_gate["all_18_original_updates_complete_and_admitted"] is True,
            "Every registered initial/final readout waits for the same complete training cohort")
    law = q.data_law("DIAGNOSTIC_VALIDATION", VALIDATION_CASES)
    before = q.condition_identity(model, law, SCHEDULE, base_source_manifest)
    global_rng = torch.get_rng_state().clone()
    require(all(p.grad is None for p in model.parameters()), "Readout cannot inherit accumulated gradients")
    plan = [{"case_index": i, "source_id": s, "subset": mask,
             "pair_streams": [readout_streams(i, pair) for pair in range(2)]}
            for i, (s, mask) in enumerate(VALIDATION_CASES)]
    seeds = [row[k] for case in plan for pair in case["pair_streams"] for row in pair for k in ("core_seed", "emission_seed")]
    require(len(seeds) == len(set(seeds)), "Readout reused a complete path innovation stream")
    write_json(root / "CLAIM.json", {"schema": PROFILE + ".readout-claim", "model_identity": model_identity,
        "completion_gate": global_completion_gate, "execution_key": original_execution_key,
        "condition": before, "plan": plan, "planned_counts": READOUT_COUNTS,
        "common_innovations_across_registered_models_are_intentional": True,
        "target_model_endpoint_and_score_excluded_from_generation_seeds": True})
    durable_packet(root / "MODEL_BEFORE.pt", {"model": model.state_dict(), "config": model.config})
    records = []
    try:
        for case in plan:
            case_root = root / f"CASE-{case['case_index']:02d}"; case_root.mkdir()
            target, data = q.source(case["source_id"], law["namespace"])
            public, _ = q.tensor_task(target, case["subset"])
            observations, laws, particles, groups = [], [], [], []
            for pair, streams in enumerate(case["pair_streams"]):
                pair_root = case_root / f"PAIR-{pair:02d}"
                _, surrogate, group = q.draw_group(model, public, target, SCHEDULE, streams, 0, pair_root)
                require(surrogate is None, "Readout unexpectedly built a gradient surrogate")
                groups.append(group)
                for index in range(2):
                    particle_root = pair_root / f"PARTICLE-{index:02d}"
                    observation, media_hashes = read_observation(particle_root / "MEDIA")
                    generation = torch.load(particle_root / "GENERATION.pt", map_location="cpu", weights_only=True)
                    require(generation["whole_H_log_mass"] is None and media_hashes == group["particles"][index]["media"],
                            "Readout changed no-grad H-score semantics or actual media bytes")
                    observations.append(observation); laws.append(generation["text_probabilities"])
                    particles.append(group["particles"][index])
            with torch.no_grad():
                score = q.canonical_terms(observations, laws, target)
                x = (5-score["objective"])/6
                require(torch.isfinite(x).item() and .5 <= float(x) <= 1., "K4 readout reciprocal score range failed")
                target_terms = [float(p) for p in score["target_expectations"]]
                pair_terms = [[float(p) for p in row] for row in score["offdiagonal_pair_expectations"]]
                off_target = [[float(torch.cat((p[:int(t)], p[int(t)+1:])).sum())
                               for p, t in zip(law_, target["text"], strict=True)] for law_ in laws]
            packet = durable_packet(case_root / "FULL_K4_SCORE.pt", {"canonical": score, "X": x})
            record = {"case": case, "source_receipt": data, "target_sha256": q.array_identity(target),
                "public_sha256": q.tensor_digest(public), "K": 4, "all_six_offdiagonal_pairs_used": True,
                "proper_score": float(score["objective"]), "X": float(x),
                "target_kernel_mean": math.fsum(target_terms)/4,
                "pair_kernel_mean": math.fsum(sum(pair_terms, []))/12,
                "target_kernel_terms": target_terms, "ordered_offdiagonal_pair_kernel_terms": pair_terms,
                "explicit_text_off_target_masses_by_path_and_head": off_target,
                "off_target_is_not_called_illegal_ontology_support": True,
                "particles": particles, "auxiliary_K2_groups_retained_not_used_as_K4_substitute": groups,
                "full_K4_score_packet": packet, "counts": {"generator_particles": 4, "gradient_graphs": 0,
                    "core_transitions": 12, "media_files": 16, "optimizer_updates": 0}}
            write_json(case_root / "CASE.json", record); records.append(record)
        counts = {name: sum(row["counts"][name] for row in records) for name in READOUT_COUNTS}
        require(counts == READOUT_COUNTS and q.condition_identity(model, law, SCHEDULE, base_source_manifest) == before
                and all(p.grad is None for p in model.parameters()) and torch.equal(global_rng, torch.get_rng_state()),
                "Readout population, model/flags, gradients or global RNG changed")
        result = {"schema": PROFILE + ".readout", "status": "complete", "execution_key": original_execution_key,
            "model_identity": model_identity, "completion_gate": global_completion_gate, "condition": before,
            "counts": counts, "source_constructor_calls": 4, "owned_data_case_index_draws": 0,
            "cases": records, "mean_proper_score_over_four_fixed_cases": math.fsum(r["proper_score"] for r in records)/4,
            "mean_X_over_four_fixed_cases": math.fsum(r["X"] for r in records)/4,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "all_registered_endpoints_reported_without_selection": True, "TEST_opened": False,
            "generalization_calibration_or_training_superiority_claimed": False,
            "finite_PRNG_independence_certificate": False, "optimizer_updates": 0,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-began,
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "files": {p.relative_to(root).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p)}
                      for p in sorted(root.rglob("*")) if p.is_file()}}
        write_json(root / "READOUT.json", result)
        return result
    except BaseException as error:
        write_json(root / "FAILED.json", {"schema": PROFILE + ".failed-readout", "execution_key": original_execution_key,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "completed_cases": len(records), "failed_prefix_retained": True, "partial_population_admissible": False,
            "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise
