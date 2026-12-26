"""wsp_toolkit: Audit-safe compiler primitives and tool interfaces for Weight-Space Programming (WSP)."""
from __future__ import annotations

from .forensics import (
    delta_svd_forensics,
    gram_spectral_profile,
    ov_qk_composition_matrix,
    rope_positional_kernel,
)
from .hardware_ops import (
    analytical_scale_migrate,
    block_2_4_obs_prune,
    build_dead_prune_deltas,
    crown_dead_neurons,
    ibp_dead_neurons,
    residual_channel_rms,
    residual_covariance_matrix,
    residual_second_moment_diag,
    swiglu_block4_covariance,
)
from .io_ops import (
    list_weight_shapes,
    load_layered_states,
    load_state_matrix,
    load_weight_tensors,
    resolve_swiglu_layer_keys,
    resolve_token_id_from_text,
    resolve_token_unembedding,
    save_delta_npz,
)
from .linear_patch import attention_head_patch, nullspace_linear_patch
from .prompts import HINTS_ONLY_GUIDE, WSP_CLI_GUIDE, WSP_MCP_GUIDE, WSP_STDLIB_GUIDE
from .rank1_steer import (
    rank1_steering_from_states,
    rank_layers_by_contrast,
    residual_rank1_edit,
)
from .saliency import (
    contrast_residual_profile,
    micro_reap_saliency,
    rms_norm,
    select_dark_silicon_slots,
)
from .swiglu_compiler import compile_zero_leak_swiglu, fit_zero_leak_gate
from .verify_ops import check_scale_migration, inspect_delta_patch

__all__ = [
    # Saliency & contrast profiling
    "rms_norm",
    "micro_reap_saliency",
    "select_dark_silicon_slots",
    "contrast_residual_profile",
    # Static weight forensics
    "rope_positional_kernel",
    "ov_qk_composition_matrix",
    "gram_spectral_profile",
    "delta_svd_forensics",
    # Surgical patching & zero-leak SwiGLU compilation
    "residual_rank1_edit",
    "rank1_steering_from_states",
    "rank_layers_by_contrast",
    "fit_zero_leak_gate",
    "compile_zero_leak_swiglu",
    "nullspace_linear_patch",
    "attention_head_patch",
    # Static hardware compilation
    "ibp_dead_neurons",
    "crown_dead_neurons",
    "build_dead_prune_deltas",
    "residual_channel_rms",
    "residual_covariance_matrix",
    "residual_second_moment_diag",
    "swiglu_block4_covariance",
    "analytical_scale_migrate",
    "block_2_4_obs_prune",
    # Audit-safe I/O & pre-flight verification
    "list_weight_shapes",
    "load_weight_tensors",
    "load_state_matrix",
    "load_layered_states",
    "save_delta_npz",
    "resolve_swiglu_layer_keys",
    "resolve_token_id_from_text",
    "resolve_token_unembedding",
    "inspect_delta_patch",
    "check_scale_migration",
    # Matched prompt guides (Arms 1-4)
    "WSP_STDLIB_GUIDE",
    "HINTS_ONLY_GUIDE",
    "WSP_CLI_GUIDE",
    "WSP_MCP_GUIDE",
]
