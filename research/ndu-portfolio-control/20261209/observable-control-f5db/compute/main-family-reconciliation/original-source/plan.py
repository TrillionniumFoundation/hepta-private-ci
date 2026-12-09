"""Four fixed post-exploration hypotheses and fresh IID confirmation blocks."""

from pathlib import Path
import secrets

from common import identity, read, require


def protocol():
    return read(Path(__file__).with_name("PROTOCOL.json"))


def original_models():
    return read(Path(__file__).with_name("ORIGINAL_MODELS.json"))


def hypotheses():
    return [
        {"index": 1, "hypothesis_id": "cv701-minus-ancestor", "candidate": "cv-lr0.0001-seed202612090701", "reference": "ancestor"},
        {"index": 2, "hypothesis_id": "cv702-minus-ancestor", "candidate": "cv-lr0.0001-seed202612090702", "reference": "ancestor"},
        {"index": 3, "hypothesis_id": "cv701-minus-matched-raw701", "candidate": "cv-lr0.0001-seed202612090701", "reference": "raw-lr0.0001-seed202612090701"},
        {"index": 4, "hypothesis_id": "cv702-minus-matched-raw702", "candidate": "cv-lr0.0001-seed202612090702", "reference": "raw-lr0.0001-seed202612090702"},
    ]


def jobs():
    maximum, size = protocol()["maximum_blocks"], protocol()["maximum_blocks_per_shard"]
    return [{"job_id": f"CONFIRMATION/shard-{start // size:03d}", "shard": start // size,
             "block_indices": list(range(start + 1, min(start + size, maximum) + 1)),
             "previous": None if start == 0 else f"CONFIRMATION/shard-{start // size - 1:03d}"}
            for start in range(0, maximum, size)]


def population_definition():
    p = protocol()
    return {"schema": p["schema"] + ".population", "mask_weights": ["1/15"] * 15,
            "mask_sampler": "secrets.randbelow(15)+1 independently for every block; no fixed rotation",
            "public_input_law": "Original TargetTable.public(mask, fresh uniform 63-bit seed)",
            "data_result_sha256": p["data_result_sha256"], "posterior_sha256": p["posterior_sha256"],
            "within_model_complete_particles": 4, "models_per_block": 5,
            "cross_model_common_random_innovations": True,
            "independent_new_PRNG_seed_vectors_are_an_explicit_random_source_assumption": True,
            "kernel_totality_is_a_separate_unresolved_assumption": True,
            "unchanged_fixed_schedule": ["shared", "shared", "shared", "stop"],
            "core_profile": p["core_profile"], "kernel_profile": p["kernel_profile"],
            "finite_known_population_not_new_natural_data": True}


def objective_definition():
    p = protocol()
    return {"schema": p["schema"] + ".objective", "kernel": "original native joint multimodal Gaussian mixture kernel",
            "kernel_source_sha256": p["native_kernel_interval_source_sha256"],
            "proper_arithmetic_source_sha256": p["proper_kernel_source_sha256"],
            "student_term": "six native PP pairs each1/6 minus sum_four_full_Q_terms each1/2; common QQ cancels",
            "text": "actually delivered discrete text, without smooth or probability-head substitution",
            "targets": "complete original conditional rational Q after all20 deliveries",
            "difference_envelope": ["-3", "3"], "test_null": "E[candidate-reference] >= 0",
            "hypotheses": hypotheses()}


def registration():
    """Deterministic scientific addresses; no input or innovation is drawn."""
    p = protocol()
    return {"schema": p["schema"] + ".registration", "hypotheses": hypotheses(),
            "population_definition": population_definition(), "objective_definition": objective_definition(),
            "jobs": jobs(), "model_order": [row["endpoint"] for row in original_models()["models"]],
            "maximum_blocks": p["maximum_blocks"], "maximum_shards": p["maximum_shards"],
            "maximum_paths": p["maximum_paths"], "maximum_core": p["maximum_core"],
            "maximum_media": p["maximum_media"], "maximum_service_credits": p["maximum_service_credits"],
            "registered_OS_mask_draws_at_maximum": p["maximum_blocks"],
            "registered_OS_63bit_draws_at_maximum": 19 * p["maximum_blocks"],
            "actual_scientific_OS_draws_in_this_registration": 0}


def case_from_primitives(freeze_sha256, index, mask, input_seed, target_seeds, particles):
    require(type(index) is int and 1 <= index <= protocol()["maximum_blocks"], "Unregistered confirmation block")
    require(type(mask) is int and 1 <= mask <= 15, "A fresh IID mask in1..15 is required")
    require(len(freeze_sha256) == 64 and len(target_seeds) == 2 and len(particles) == 4,
            "The frozen family or complete primitive population differs")
    seeds = [input_seed, *target_seeds]
    for i, particle in enumerate(particles):
        require(particle["index"] == i and len(particle["core_seeds"]) == 3
                and set(particle) == {"index", "core_seeds", "emission_seed"}, "Incomplete owned particle seeds")
        seeds.extend([*particle["core_seeds"], particle["emission_seed"]])
    require(len(seeds) == 19 and all(type(value) is int and 0 <= value < 2**63 for value in seeds),
            "Primitive seeds must be the original uniform63-bit draws")
    # A collision is recorded and never silently replaced. The original data
    # guard can still reject equal target coordinates; such a failure stops the
    # study rather than conditioning the sample on a replacement draw.
    row = {"freeze_sha256": freeze_sha256, "block_index": index, "mask": mask,
           "input_seed": input_seed, "target_seeds": target_seeds, "particles": particles,
           "primitive_seed_collision_count": len(seeds) - len(set(seeds)),
           "role": "fresh_post_selection_fixed_model_confirmation",
           "old_results_or_nominal_intervals_used_as_observations": False}
    return {**row, "case_id": identity(row)}


def issue_fresh_case(freeze_sha256, index):
    """Only called after actual five-checkpoint freeze and preceding shard gate."""
    return case_from_primitives(freeze_sha256, index, secrets.randbelow(15) + 1,
        secrets.randbits(63), [secrets.randbits(63) for _ in range(2)],
        [{"index": i, "core_seeds": [secrets.randbits(63) for _ in range(3)],
          "emission_seed": secrets.randbits(63)} for i in range(4)])
