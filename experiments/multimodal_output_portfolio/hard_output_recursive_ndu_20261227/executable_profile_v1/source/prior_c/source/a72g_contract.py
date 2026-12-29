"""Independent actual hard-generation contract; old tariff gates stay closed."""
from fractions import Fraction

PROFILE = "ndu.actor72.hard-generation.train-N2.v1"
ROOT = "/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1"
INDICES = (8, 9)
CONTEXT_IDS = ("original-bank-train-8", "original-bank-train-9")
ORIGINAL_OWNER = "d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
BANK_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
BANK_ROOT = "/home/qian-qi/work/ndu-risk-418b8fb2-20261225/natural_local_cpu600_v1/inputs/bank_v1"
PATHS = ((),) + tuple(((a, s),) for a in (1, 2) for s in (-1, 1)) + tuple(
    ((a, s), (b, t)) for a in (1, 2) for s in (-1, 1) for b in (1, 2) for t in (-1, 1))
UNIT_PRICE = Fraction(1, 2000)
EXTRA_UNITS = 3
EXTRA_FEE = EXTRA_UNITS * UNIT_PRICE
EXTRA_FEE_F64 = (float(EXTRA_FEE), float(EXTRA_FEE))
FEE_SCOPE = "frozen_exact_path_tariff_plus_fixed_root_extra_research_not_measured"
TARGET_SCOPE = "singleton_original_target_quartet_per_row"
FEE_CONTRACT = {
    "schema": "ndu.actor72.normative-cost.v1", "unit_price": UNIT_PRICE,
    "legacy_static_units": 15, "legacy_dynamic_units_by_depth": (16, 34, 52),
    "new_prepaid_initial_readout_routing_units": EXTRA_UNITS,
    "new_static_units": 18, "new_dynamic_units_by_depth": (19, 37, 55),
    "abstract_path_budget_units": 55, "setup": Fraction(1, 1024),
    "visible_copy_sample_price": Fraction(1, 1 << 24),
    "extra_fee_placement": "after physical-path CE, once per row",
    "legacy_path_fees_already_inside_singleton_M": True,
    "clock_reference_cap_in_unmodified_core": 52,
    "measured_time_tariff": False, "work_or_actual_recursive_NDU_admission": False,
    "hardware_calibration_claimed": False,
}
INPUTS = {
    "compact_binding": {"path": "/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/first_qualification_q1/science/N2_INPUT_BINDING.json",
        "bytes": 1708666, "sha256": "2c7f22109ae534fe1407e57e786e470995fbb4ca643889460927d65ea4fec2e1"},
    "compact_words": {"path": "/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v2/first_qualification_q1/science/N2_INPUT_WORDS.npz",
        "bytes": 6668430, "sha256": "baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff"},
    "walsh_words": {"path": "/home/qian-qi/work/ndu-walsh-initial-qualification-29c21622-20261226-v1/first_qualification_q1/science/numerical/NUMERICAL_WORDS.original.npz",
        "bytes": 5515964, "sha256": "7feb6da80fb6c8a013c3eba32c601518152fc941793e97860819b360b59c53e2"},
}
WALSH_ARRAYS = {name: "fwd_002_input_" + name for name in ("gain", "bias", "mix")}
RESOURCES = {
    "generation_work_seconds": 180, "generation_child_wait_seconds": 188,
    "generation_normal_seconds": 300, "consumer_work_seconds": 60,
    "consumer_child_wait_seconds": 68, "consumer_normal_seconds": 150,
    "cpu_count": 1, "nice": 15, "address_space_bytes": 2 << 30,
    "generation_raw_cap_bytes": 768 << 20, "consumer_raw_cap_bytes": 384 << 20,
    "science_archive_cap_bytes": 1536 << 20, "outer_archive_cap_bytes": 2 << 30,
    "minimum_free_disk_bytes": 3 << 30,
    "normal_stdout_cap_bytes": 1 << 20, "normal_stderr_cap_bytes": 1 << 20,
    "automatic_retry": False,
}
GENERATION_CALLS = {
    "load_fixed_input": 1, "tree_forward": 2, "input_forward": 2,
    "initial_forward": 2, "initial_project": 2,
    "composed_forward": 22, "readout_forward": 22, "legacy_readout_forward": 22,
    "actor": 22, "kernel_forward": 10, "q_rollout": 20, "q_step": 320,
    "emit_all": 2, "compose": 44, "serialize": 176, "decode": 360,
    "target_release": 1, "score_tree": 2, "score_leaf": 44,
    "exact_reward": 44, "conditional_actual": 44,
    "terminal_exp": 44, "terminal_log": 44, "terminal_fsum": 88,
}
COUNTS = {
    "input_rows": 2, "dynamic_trees": 1, "static_trees": 1,
    "dynamic_conditional_nodes": 21, "static_conditional_nodes": 1,
    "actual_generated_bundles": 44, "actual_generated_payloads": 176,
    "actual_hard_scored_bundles": 44,
    "generation_decodes": 176, "target_decodes": 8, "scoring_decodes": 176,
    "serializations": 176, "qvi_tick_batch_calls": 320, "qvi_tick_examples": 640,
    "physical_edge_examples": 40, "actual_head_example_blocks": 176,
    "active_actor_batch_calls": 5, "forced_actor_batch_calls": 17,
    "new_target_file_reads": 8, "new_target_law_rows": 2,
    "new_foundation_encoder_calls": 0, "new_C0_or_native_calls": 0,
    "new_full_VJP_or_FD_calls": 0, "parameter_updates": 0, "new_eval_reads": 0,
    "cached_leaf_GM_arrays_decoded": 0, "fixed_compact_arrays_decoded": 21,
    "qualified_Walsh_arrays_decoded": 3, "new_cache_consumer_named_calls": 35,
}
