#!/usr/bin/env python3
"""Reject direct Codex harness dependencies from Hepta cell/decision crates.

A source-only architectural gate; it does not grant runtime, model, tool or
promotion authority. Reviewed Cell owners retain their contract, numeric and
journal-file APIs. Codex model/tool execution enters through the typed adapter
owner. Conditional HIA/Bellman edges require exact feature and source-API review;
this source check does not attest the complete compiled dependency graph.
"""

import argparse
from pathlib import Path
import re
import hashlib
import sys
import tomllib
from typing import Any

CELL_CRATES = (
    "hepta-neuron",
    "hepta-intuition",
    "hepta-ndu",
    "hepta-plasticity",
    "hepta-infer-core",
    "hepta-cognitive-types",
    "hepta-types",
)
DEPENDENCY_SECTIONS = frozenset(
    ("dependencies", "dev-dependencies", "build-dependencies")
)
# Keep the existing Cell/Cognitive contract edges. HIA and Bellman require the
# separate reviewed profiles below. Broad package-prefix allowances could admit
# agentd, tool/PTY, governance or production writer dependencies.
ALLOWED_PACKAGES = frozenset(
    (
        "codex-hepta-types",
        "codex-hepta-contracts",
        "codex-hepta-infer-core",
        "codex-hepta-neuron",
        "codex-hepta-ndu",
        "codex-hepta-intuition",
        "codex-hepta-plasticity",
        "codex-hepta-cognitive-types",
        "codex-utils-absolute-path",
    )
)


# Reviewed source composition at d30133358585b61749030771e8984fdf656ac6ef.
# HIA has both arithmetic kernels and owner-retained file-descriptor operations;
# Bellman also exports authoritative APIs. Neither package is generally allowed.
# These exact dependency/feature edges and per-file API paths preserve the
# existing source owners while keeping their other capabilities outside this gate.
# The reviewed main353c extension adds only the explicit Gaussian frame/forecast
# profiles and the existing Phase numeric step. Their fixed buffer APIs do not
# grant file, owner, model-dispatch or FinalUse authority. The owned link helper
# admits only its two named calloc/free objects; its complete include closure is
# pinned below together with every original main helper.
REVIEWED_PROFILE = {
    "bellman_features": [
        "codex-hepta-types/hia-native",
        "dep:codex-utils-hia-native",
        "codex-utils-hia-native/tabular-statistics",
        "codex-utils-hia-native/tabular-cell-bounds",
        "codex-utils-hia-native/tabular-grid-lookup",
        "codex-utils-hia-native/joint-action-table-owner",
        "codex-utils-hia-native/world-model-probabilities",
    ],
    "hia_declarations": {
        "hepta-infer-core": {"optional": True, "workspace": True},
        "hepta-intuition": {"optional": True, "workspace": True},
        "hepta-ndu": {"optional": True, "workspace": True},
        "hepta-neuron": {"optional": True, "path": "../utils/hia-native"},
        "hepta-types": {"optional": True, "workspace": True},
    },
    "hia_features": {
        "hepta-infer-core": {
            "hia-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/fd-transfer",
                "codex-utils-hia-native/fd-sync",
                "codex-utils-hia-native/inference-journal-budget",
                "codex-utils-hia-native/native-reserve-admission",
                "codex-utils-hia-native/native-dispatch-admission",
                "codex-utils-hia-native/native-event-admission",
                "codex-utils-hia-native/native-observation-admission",
            ]
        },
        "hepta-intuition": {
            "hia-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/intuition-calibrated",
                "codex-utils-hia-native/intuition-encoding",
                "codex-utils-hia-native/intuition-profile-encoding",
            ],
            "hia-oracle-components": [
                "codex-utils-hia-native/intuition-selection",
                "codex-utils-hia-native/intuition-assignment",
                "codex-utils-hia-native/intuition-distribution",
                "codex-utils-hia-native/intuition-request-admission",
            ],
        },
        "hepta-ndu": {
            "hia-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/ndu-pareto",
                "codex-utils-hia-native/ndu-scalarization",
                "codex-utils-hia-native/ndu-preference",
                "codex-utils-hia-native/ndu-aggregation",
                "codex-utils-hia-native/ndu-candidate-admission",
                "codex-utils-hia-native/ndu-coefficient-profile",
                "codex-utils-hia-native/ndu-recursive",
                "codex-utils-hia-native/types-fixed",
            ]
        },
        "hepta-neuron": {
            "gaussian-pairwise-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/gaussian-pairwise-frame",
            ],
            "gaussian-pairwise-forecast-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/gaussian-pairwise-forecast",
            ],
            "hia-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/neuron-sparse",
                "codex-utils-hia-native/neuron-plasticity",
                "codex-utils-hia-native/neuron-temporal-credit",
                "codex-utils-hia-native/neuron-temporal-trace",
                "codex-utils-hia-native/neuron-interval-plan",
                "codex-utils-hia-native/neuron-calibration",
                "codex-utils-hia-native/neuron-runtime-config",
                "codex-utils-hia-native/neuron-output-plan",
                "codex-utils-hia-native/neuron-calibration-profile",
                "codex-utils-hia-native/neuron-tick-input",
                "codex-utils-hia-native/neuron-f32-q24",
                "codex-utils-hia-native/neuron-f32le-q24",
                "codex-utils-hia-native/neuron-multimodal-affine",
                "codex-utils-hia-native/binary64-affine",
                "codex-utils-hia-native/neuron-phase-belief",
                "codex-utils-hia-native/memory-cell-q12",
            ],
        },
        "hepta-types": {
            "hia-native": [
                "dep:codex-utils-hia-native",
                "codex-utils-hia-native/types-fixed",
                "codex-utils-hia-native/types-identity",
                "codex-utils-hia-native/numeric-rescale",
            ]
        },
    },
    "source_apis": {
        "codex-rs/hepta-infer-core/src/durable_control.rs": [
            "codex_utils_hia_native::fd_sync::sync_all"
        ],
        "codex-rs/hepta-infer-core/src/journal_budget.rs": [
            "codex_utils_hia_native::inference_journal_budget"
        ],
        "codex-rs/hepta-infer-core/src/journal_budget_io.rs": [
            "codex_utils_hia_native::fd_sync::sync_all",
            "codex_utils_hia_native::fd_transfer::write_all",
        ],
        "codex-rs/hepta-infer-core/src/native_dispatch_admission.rs": [
            "codex_utils_hia_native::native_dispatch_admission"
        ],
        "codex-rs/hepta-infer-core/src/native_event_admission.rs": [
            "codex_utils_hia_native::native_event_admission"
        ],
        "codex-rs/hepta-infer-core/src/native_journal_reader.rs": [
            "codex_utils_hia_native::fd_transfer::read"
        ],
        "codex-rs/hepta-infer-core/src/native_observation_admission.rs": [
            "codex_utils_hia_native::native_observation_admission"
        ],
        "codex-rs/hepta-infer-core/src/native_reserve_admission.rs": [
            "codex_utils_hia_native::native_reserve_admission"
        ],
        "codex-rs/hepta-intuition/src/calibrated_admission_native.rs": [
            "codex_utils_hia_native::intuition_admission"
        ],
        "codex-rs/hepta-intuition/src/calibrated_assignment.rs": [
            "codex_utils_hia_native::intuition_assignment"
        ],
        "codex-rs/hepta-intuition/src/calibrated_distribution.rs": [
            "codex_utils_hia_native::intuition_distribution"
        ],
        "codex-rs/hepta-intuition/src/calibrated_encoding_reply_tests.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::intuition_encoding",
        ],
        "codex-rs/hepta-intuition/src/calibrated_encoding_transport.rs": [
            "codex_utils_hia_native::intuition_encoding"
        ],
        "codex-rs/hepta-intuition/src/calibrated_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::intuition_calibrated",
        ],
        "codex-rs/hepta-intuition/src/calibrated_native_reply_tests.rs": [
            "codex_utils_hia_native::intuition_calibrated"
        ],
        "codex-rs/hepta-intuition/src/calibrated_request_admission.rs": [
            "codex_utils_hia_native::intuition_request_admission"
        ],
        "codex-rs/hepta-intuition/src/calibrated_selection.rs": [
            "codex_utils_hia_native::intuition_selection"
        ],
        "codex-rs/hepta-intuition/src/profile_encoding_native.rs": [
            "codex_utils_hia_native::intuition_profile_encoding"
        ],
        "codex-rs/hepta-intuition/src/profile_encoding_reply_tests.rs": [
            "codex_utils_hia_native::intuition_profile_encoding"
        ],
        "codex-rs/hepta-ndu/src/aggregation_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_aggregation",
        ],
        "codex-rs/hepta-ndu/src/aggregation_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_aggregation",
        ],
        "codex-rs/hepta-ndu/src/candidate_admission_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_candidate_admission",
        ],
        "codex-rs/hepta-ndu/src/coefficient_profile_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_coefficient_profile",
        ],
        "codex-rs/hepta-ndu/src/coefficient_profile_native_tests.rs": [
            "codex_utils_hia_native::ndu_coefficient_profile"
        ],
        "codex-rs/hepta-ndu/src/fixed_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::types_fixed",
        ],
        "codex-rs/hepta-ndu/src/fixed_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError"
        ],
        "codex-rs/hepta-ndu/src/hia_native_fixed.rs": [
            "codex_utils_hia_native::NativeAbiError"
        ],
        "codex-rs/hepta-ndu/src/hia_native_fixed_tests.rs": [
            "codex_utils_hia_native::NativeAbiError"
        ],
        "codex-rs/hepta-ndu/src/modality_portfolio_joint_protocol.rs": [
            "codex_hepta_bellman_operator::FrozenJointEntropicTargetV1",
            "codex_hepta_bellman_operator::JointActionTableError",
            "codex_hepta_bellman_operator::JointEntropicError",
            "codex_hepta_bellman_operator::WorkControlError",
            "codex_hepta_bellman_operator::WorkControlV1",
            "codex_hepta_bellman_operator::WorldModelError",
            "codex_hepta_bellman_operator::WorldModelSampleV1",
            "codex_hepta_bellman_operator::evaluate_joint_action_table_controlled_v1",
            "codex_hepta_bellman_operator::fit_joint_transition_model_controlled_v1",
        ],
        "codex-rs/hepta-ndu/src/pareto_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_pareto",
        ],
        "codex-rs/hepta-ndu/src/pareto_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError"
        ],
        "codex-rs/hepta-ndu/src/preference_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_preference",
        ],
        "codex-rs/hepta-ndu/src/preference_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_preference",
        ],
        "codex-rs/hepta-ndu/src/recursive_native.rs": [
            "codex_utils_hia_native::ndu_recursive"
        ],
        "codex-rs/hepta-ndu/src/scalarization_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::ndu_scalarization",
        ],
        "codex-rs/hepta-ndu/src/scalarization_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError"
        ],
        "codex-rs/hepta-neuron/src/continuous_time_native.rs": [
            "codex_utils_hia_native::neuron_interval_plan"
        ],
        "codex-rs/hepta-neuron/src/f32_q24_input_native.rs": [
            "codex_utils_hia_native::neuron_f32_q24"
        ],
        "codex-rs/hepta-neuron/src/gaussian_pairwise_forecast_native.rs": [
            "codex_utils_hia_native::GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256",
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::gaussian_pairwise_forecast",
        ],
        "codex-rs/hepta-neuron/src/gaussian_pairwise_forecast_native_tests.rs": [
            "codex_utils_hia_native::GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256",
            "codex_utils_hia_native::gaussian_pairwise_forecast",
        ],
        "codex-rs/hepta-neuron/src/gaussian_pairwise_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::gaussian_pairwise_frame",
        ],
        "codex-rs/hepta-neuron/src/gaussian_pairwise_native_tests.rs": [
            "codex_utils_hia_native::gaussian_pairwise_frame",
        ],
        "codex-rs/hepta-neuron/src/hcsn_shadow_readout_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::binary64_affine",
        ],
        "codex-rs/hepta-neuron/src/hcsn_shadow_readout_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::NativeBuffer",
        ],
        "codex-rs/hepta-neuron/src/memory_model_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::memory_cell_q12_clip",
            "codex_utils_hia_native::memory_cell_q12_dot",
            "codex_utils_hia_native::memory_cell_q12_logits",
        ],
        "codex-rs/hepta-neuron/src/memory_model_native_tests.rs": [
            "codex_utils_hia_native::memory_cell_q12_clip",
            "codex_utils_hia_native::memory_cell_q12_dot",
            "codex_utils_hia_native::memory_cell_q12_logits",
        ],
        "codex-rs/hepta-neuron/src/multimodal_f32_input_native.rs": [
            "codex_utils_hia_native::neuron_f32le_q24"
        ],
        "codex-rs/hepta-neuron/src/multimodal_stem_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::neuron_multimodal_affine",
        ],
        "codex-rs/hepta-neuron/src/multimodal_stem_native_tests.rs": [
            "codex_utils_hia_native::neuron_multimodal_affine"
        ],
        "codex-rs/hepta-neuron/src/phase_belief_native.rs": [
            "codex_utils_hia_native::NEURON_PHASE_BELIEF_ARCHIVE_SHA256",
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::neuron_phase_belief",
        ],
        "codex-rs/hepta-neuron/src/plasticity/real_time_credit_native.rs": [
            "codex_utils_hia_native::neuron_temporal_credit"
        ],
        "codex-rs/hepta-neuron/src/plasticity/temporal_credit_native.rs": [
            "codex_utils_hia_native::neuron_temporal_credit"
        ],
        "codex-rs/hepta-neuron/src/plasticity_native.rs": [
            "codex_utils_hia_native::neuron_plasticity"
        ],
        "codex-rs/hepta-neuron/src/runtime_calibration_native.rs": [
            "codex_utils_hia_native::neuron_calibration"
        ],
        "codex-rs/hepta-neuron/src/runtime_calibration_profile_native.rs": [
            "codex_utils_hia_native::neuron_calibration_profile"
        ],
        "codex-rs/hepta-neuron/src/runtime_config_native.rs": [
            "codex_utils_hia_native::neuron_runtime_config"
        ],
        "codex-rs/hepta-neuron/src/runtime_output_native.rs": [
            "codex_utils_hia_native::neuron_output_plan"
        ],
        "codex-rs/hepta-neuron/src/runtime_output_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::neuron_output_plan",
        ],
        "codex-rs/hepta-neuron/src/runtime_tick_input_native.rs": [
            "codex_utils_hia_native::neuron_tick_input"
        ],
        "codex-rs/hepta-neuron/src/sparse_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::neuron_sparse",
        ],
        "codex-rs/hepta-neuron/src/sparse_native_tests.rs": [
            "codex_utils_hia_native::NativeBuffer",
            "codex_utils_hia_native::neuron_sparse",
        ],
        "codex-rs/hepta-neuron/src/temporal_trace_native.rs": [
            "codex_utils_hia_native::neuron_temporal_trace"
        ],
        "codex-rs/hepta-neuron/src/temporal_trace_native_tests.rs": [
            "codex_utils_hia_native::neuron_temporal_trace"
        ],
        "codex-rs/hepta-types/src/hia_native_fixed.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::types_fixed",
        ],
        "codex-rs/hepta-types/src/identity_native.rs": [
            "codex_utils_hia_native::types_identity"
        ],
        "codex-rs/hepta-types/src/numeric_conversion_native.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::numeric_rescale",
        ],
        "codex-rs/hepta-types/src/numeric_conversion_native_tests.rs": [
            "codex_utils_hia_native::NativeAbiError",
            "codex_utils_hia_native::NativeBuffer",
            "codex_utils_hia_native::numeric_rescale",
        ],
    },
}
SPECIAL_PACKAGES = frozenset(("codex-utils-hia-native", "codex-hepta-bellman-operator"))
HIA_DEPENDENCY = "codex-utils-hia-native"
BELLMAN_DEPENDENCY = "codex-hepta-bellman-operator"
FOUNDATION_ASM_TARGET = (
    'cfg(all(target_os = "linux", target_arch = "x86_64", target_env = "gnu"))'
)


def reviewed_dependency_errors(
    alias: str,
    declaration: Any,
    package: str,
    crate: str,
    section: tuple[str, ...],
    workspace_dependencies: dict[str, Any] | None,
) -> list[str]:
    """Permit only the existing explicit dependency edge, never its package name."""
    place = ".".join((*section, alias))
    expected = (
        REVIEWED_PROFILE["hia_declarations"].get(crate)
        if package == HIA_DEPENDENCY
        else ({"path": "../hepta-bellman-operator"} if crate == "hepta-ndu" else None)
    )
    if (
        alias != package
        or section != ("dependencies",)
        or expected is None
        or declaration != expected
    ):
        return [f"{crate}: {place} is not a reviewed {package} dependency edge"]
    if declaration.get("workspace") is True and (
        workspace_dependencies is None
        or workspace_dependencies.get(alias) != {"path": "utils/hia-native"}
    ):
        return [f"{crate}: {place} does not inherit the reviewed HIA source path"]
    return []


def reviewed_feature_errors(manifest: dict[str, Any], crate: str) -> list[str]:
    """Reject extra, inherited, optional, or default-activated native capabilities."""
    errors: list[str] = []
    features = manifest.get("features", {})
    if not isinstance(features, dict):
        return [f"{crate}: feature definitions must be a table"]
    dependencies = manifest.get("dependencies", {})
    dependencies = dependencies if isinstance(dependencies, dict) else {}
    hia_present = HIA_DEPENDENCY in dependencies
    bellman_present = BELLMAN_DEPENDENCY in dependencies
    hia_seen: dict[str, list[str]] = {}
    bellman_seen: dict[str, list[str]] = {}
    for name, edges in features.items():
        if not isinstance(edges, list) or any(
            not isinstance(edge, str) for edge in edges
        ):
            errors.append(f"{crate}: malformed feature {name}")
            continue
        hia = [edge for edge in edges if HIA_DEPENDENCY in edge]
        bellman = [edge for edge in edges if BELLMAN_DEPENDENCY in edge]
        if hia:
            hia_seen[name] = hia
        if bellman:
            bellman_seen[name] = bellman
    expected_hia = (
        REVIEWED_PROFILE["hia_features"].get(crate, {}) if hia_present else {}
    )
    if hia_seen != expected_hia:
        errors.append(f"{crate}: unreviewed HIA feature requests")
    expected_bellman = (
        {"hia-native": ["codex-hepta-bellman-operator/hia-native"]}
        if crate == "hepta-ndu" and bellman_present
        else {}
    )
    if bellman_seen != expected_bellman:
        errors.append(f"{crate}: unreviewed Bellman feature requests")
    visited: set[str] = set()
    pending = ["default"]
    while pending:
        feature = pending.pop()
        if feature in visited:
            continue
        visited.add(feature)
        edges = features.get(feature, [])
        if not isinstance(edges, list):
            continue
        for edge in edges:
            if not isinstance(edge, str):
                continue
            if HIA_DEPENDENCY in edge or BELLMAN_DEPENDENCY in edge:
                errors.append(
                    f"{crate}: default feature closure enables a reviewed native dependency"
                )
            elif edge in features:
                pending.append(edge)
    return errors


# Keep exactly the existing Linux GNU sha2 assembly implementation profile.
# The optional HIA edge is separately checked against its features and API uses.
def reviewed_foundation_dependencies(dependencies: Any) -> bool:
    if not isinstance(dependencies, dict):
        return False
    expected = {"sha2": {"workspace": True}}
    if HIA_DEPENDENCY in dependencies:
        expected[HIA_DEPENDENCY] = REVIEWED_PROFILE["hia_declarations"]["hepta-types"]
    return dependencies == expected


def reviewed_foundation_target(target: str, section: str, dependencies: Any) -> bool:
    return (
        target == FOUNDATION_ASM_TARGET
        and section == "dependencies"
        and dependencies == {"sha2": {"workspace": True, "features": ["asm"]}}
    )


RAW_STRING_START = re.compile(r'r(#{0,255})"')


def _looks_like_char_literal(source: str, index: int) -> bool:
    if index + 2 >= len(source):
        return False
    if source[index + 1] == "\\":
        return index + 3 < len(source) and source[index + 3] == "'"
    return source[index + 2] == "'"


def _strip_rust_non_code(source: str) -> str:
    """Replace Rust comments and literals with spaces while preserving newlines."""

    output = list(source)
    length = len(source)
    index = 0
    state = "code"
    block_depth = 0
    raw_hashes = 0
    while index < length:
        char = source[index]
        next_char = source[index + 1] if index + 1 < length else ""
        if state == "code":
            if char == "/" and next_char == "/":
                output[index] = output[index + 1] = " "
                index += 2
                state = "line_comment"
                continue
            if char == "/" and next_char == "*":
                output[index] = output[index + 1] = " "
                index += 2
                block_depth = 1
                state = "block_comment"
                continue
            if char == '"':
                output[index] = " "
                index += 1
                state = "string"
                continue
            if char == "'" and _looks_like_char_literal(source, index):
                output[index] = " "
                index += 1
                state = "char"
                continue
            if char == "r":
                raw_match = RAW_STRING_START.match(source, index)
                if raw_match is not None:
                    raw_hashes = len(raw_match.group(1))
                    for offset in range(index, raw_match.end()):
                        output[offset] = " "
                    index = raw_match.end()
                    state = "raw_string"
                    continue
            index += 1
            continue
        if state == "line_comment":
            if char == "\n":
                state = "code"
            else:
                output[index] = " "
            index += 1
            continue
        if state == "block_comment":
            if char == "/" and next_char == "*":
                output[index] = output[index + 1] = " "
                block_depth += 1
                index += 2
            elif char == "*" and next_char == "/":
                output[index] = output[index + 1] = " "
                block_depth -= 1
                index += 2
                if block_depth == 0:
                    state = "code"
            else:
                if char != "\n":
                    output[index] = " "
                index += 1
            continue
        if state in {"string", "char"}:
            delimiter = '"' if state == "string" else "'"
            if char == "\\":
                output[index] = " "
                if index + 1 < length:
                    if source[index + 1] != "\n":
                        output[index + 1] = " "
                    index += 2
                else:
                    index += 1
            elif char == delimiter:
                output[index] = " "
                index += 1
                state = "code"
            else:
                if char != "\n":
                    output[index] = " "
                index += 1
            continue
        if state == "raw_string":
            terminator = '"' + ("#" * raw_hashes)
            if source.startswith(terminator, index):
                for offset in range(len(terminator)):
                    output[index + offset] = " "
                index += len(terminator)
                state = "code"
            else:
                if char != "\n":
                    output[index] = " "
                index += 1
            continue
        raise AssertionError(f"unknown scanner state: {state}")
    return "".join(output)


def reviewed_api_errors(relative: str, source: str) -> list[str]:
    """Check explicit imports, qualified calls and macro tokens against exact APIs.

    This lexical source check is not transitive binary attestation. Crate aliases,
    glob/group imports and unreviewed associated/module paths are refused instead
    of being guessed. Comments and literals cannot grant or fake an API use.
    """
    source = _strip_rust_non_code(source)
    errors: list[str] = []
    expected = set(REVIEWED_PROFILE["source_apis"].get(relative, []))
    namespace = re.compile(
        r"\b(?:codex_utils_hia_native|codex_hepta_bellman_operator)\b"
    )
    for match in namespace.finditer(source):
        path = re.match(
            r"\s*::\s*([A-Za-z_]\w*(?:\s*::\s*[A-Za-z_]\w*)*)", source[match.end() :]
        )
        full = (
            match.group() + "::" + re.sub(r"\s+", "", path.group(1))
            if path is not None
            else match.group()
        )
        if full not in expected:
            errors.append(f"{relative}: unreviewed native capability path {full}")
    return errors


def reviewed_library_dependency_tables(
    manifest: dict[str, Any], expected: dict[tuple[str, ...], dict[str, Any]]
) -> bool:
    """Include dev/build/target tables when checking the reviewed source edge."""
    actual: dict[tuple[str, ...], dict[str, Any]] = {}

    def visit(value: Any, path: tuple[str, ...]) -> None:
        if not isinstance(value, dict):
            return
        for key, item in value.items():
            if key in DEPENDENCY_SECTIONS:
                actual[(*path, key)] = item
            elif isinstance(item, dict):
                visit(item, (*path, key))

    visit(manifest, ())
    return actual == expected


def source_path_redirected(root: Path, path: Path) -> bool:
    parts = path.relative_to(root).parts
    return any(
        root.joinpath(*parts[:count]).is_symlink() for count in range(1, len(parts) + 1)
    )


REVIEWED_NATIVE_BUILD_INPUTS = {
    "codex-rs/utils/hia-native/build.rs": "5e1391dc87151e25a15611335b5fb75fd8d864f20e6300ebd83f9ba2309e1245",
    "hia/cargo_build.rs": "14c86695afacc5b2698738c206e3a4b5e069da525c378aa76b76700d39eeb48b",
    "hia/cargo_fd_build.rs": "59598a1985657c4a7463dbd27d424117109923d8332fa5919d03246735257ff5",
    "hia/cargo_fd_elf.rs": "6504e442acb9b0220143e44618b3befbcb7a29b590dc12b769efb45f71348027",
    "hia/cargo_native_archive.rs": "d629bc56ef0d0f298657ed4e33884cd43b7bd14a0930d1e0b4b8f56ff28550e5",
    "hia/cargo_native_elf_naming.rs": "3f8e135a039c57c3ee553a9ddf1be5645a819e91e4542b46e53a0fe5c9c7e1cb",
    "hia/cargo_native_elf_remainders.rs": "ce86211dd5b8fa8c7f1f40e565a9ac4ad2a19efdfa6eb3e5978bc215be31b92d",
    "hia/cargo_native_elf_shared.rs": "3d5639a01c6051d8256639741a1c19d8bfedb72b2dfe392f749e917cc1174ced",
    "hia/cargo_native_elf_shared_fd.rs": "848579b914394ec555c7e65d08f771b10649a6e6ab61ce940785e011ed2fbd4f",
    "hia/cargo_native_fd_link_receipt.rs": "da277fb09c50020a8d16045db7633fe907caaef69a796ac0e08c3f75fa3f3a18",
    "hia/cargo_native_link_receipt.rs": "2d97acd912bf41aaba2d52a777d118e026fd1b39d88c80431f792b319b01ca88",
    "hia/cargo_native_producer.rs": "e4ab9faccf203572c01af0ad2b934c8d775d54438959f6d45e42701ead339d9b",
    "hia/cargo_native_source_batches.rs": "3c2e5e33d43ff4316e2d6b73ebd99d5fdd690a5ec8c60f3c4610f70e307fd631",
    "hia/cargo_native_source_transport.rs": "722e685ed6d33697531bed0703742f5cdd03c23275132e5006ba976c47f223fe",
    "hia/cargo_owned_build.rs": "cdc3a0b3295a45c1fe9547b0123c616dc0e419e35e8d18a84c7bb1c7cbe2f0e6",
    "hia/cargo_owned_object.rs": "b7a1826b10b4e2f24261093171571534eebf3b0dc94421a0da04ee35e9c61638",
    "hia/cargo_sqlite_durable_session_v6.rs": "4f1599e0c9316a6165c89f5d47d15c11a3cf82de2a2b9d1578ad250899a1bdb2",
    "hia/cargo_sqlite_owned_resource_v7.rs": "612b456c4ae036d3635d102359d9ea65ed383f3aa1c59d62f6503d460827ac01",
}


def check_reviewed_native_build(root: Path, manifest: dict[str, Any]) -> list[str]:
    """Preserve the original main HIA linker build and its complete include closure.

    This is an exact source-identity check, not permission for arbitrary native
    builds or a proof of compiled artifact contents. Cell build-script bans remain
    separate and unchanged.
    """
    package = manifest.get("package", {})
    library = manifest.get("lib", {})
    if "build" in package or "links" in package or library.get("proc-macro") is True:
        return ["HIA utility: unreviewed build entrypoint or linking declaration"]
    errors: list[str] = []
    for relative, expected in REVIEWED_NATIVE_BUILD_INPUTS.items():
        path = root / relative
        try:
            if source_path_redirected(root, path):
                raise ValueError("redirected source")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("source identity differs from original main")
        except (OSError, ValueError) as exc:
            errors.append(
                f"HIA utility: unreviewed native build input {relative}: {exc}"
            )
    return errors


def check_reviewed_native_inputs(
    root: Path, manifests: dict[str, dict[str, Any]]
) -> list[str]:
    """Bind conditional edges to their existing library features and source APIs."""
    errors: list[str] = []
    active: set[str] = set()
    for crate, manifest in manifests.items():
        dependencies = manifest.get("dependencies", {})
        if isinstance(dependencies, dict) and SPECIAL_PACKAGES.intersection(
            dependencies
        ):
            active.add(crate)
    if active:
        path = root / "codex-rs/utils/hia-native/Cargo.toml"
        try:
            native = tomllib.loads(path.read_text(encoding="utf-8"))
            if (
                source_path_redirected(root, path)
                or source_path_redirected(root, path.parent / "src/lib.rs")
                or not (path.parent / "src/lib.rs").is_file()
            ):
                raise ValueError("HIA source path is missing or redirected")
            if native.get("lib", {}).get("path", "src/lib.rs") != "src/lib.rs":
                raise ValueError("HIA library source path drift")
            if native.get("package", {}).get("name") != HIA_DEPENDENCY:
                raise ValueError("HIA package identity drift")
            feature_map = native.get("features", {})
            if feature_map.get("default") != [] or feature_map.get("hia-native") != []:
                raise ValueError("HIA default/base feature drift")
            requested = {
                edge.split("/", 1)[1]
                for crate in active
                for edges in REVIEWED_PROFILE["hia_features"].get(crate, {}).values()
                for edge in edges
                if edge.startswith(HIA_DEPENDENCY + "/")
            }
            if "hepta-ndu" in active:
                requested.update(
                    edge.split("/", 1)[1]
                    for edge in REVIEWED_PROFILE["bellman_features"]
                    if edge.startswith(HIA_DEPENDENCY + "/")
                )
            for feature in sorted(requested):
                if feature_map.get(feature) != ["hia-native"]:
                    raise ValueError(
                        f"HIA feature {feature} gained unreviewed dependencies"
                    )
            if not reviewed_library_dependency_tables(
                native,
                {
                    ("dependencies",): {
                        "libc": {"workspace": True, "optional": True},
                        "sha2": {"workspace": True, "optional": True},
                    }
                },
            ):
                raise ValueError("HIA dependency table drift")
            errors.extend(check_reviewed_native_build(root, native))
        except (
            OSError,
            UnicodeError,
            tomllib.TOMLDecodeError,
            TypeError,
            ValueError,
        ) as exc:
            errors.append(
                f"workspace: cannot validate reviewed HIA source profile: {exc}"
            )
    if "hepta-ndu" in active:
        path = root / "codex-rs/hepta-bellman-operator/Cargo.toml"
        try:
            bellman = tomllib.loads(path.read_text(encoding="utf-8"))
            if (
                source_path_redirected(root, path)
                or source_path_redirected(root, path.parent / "src/lib.rs")
                or not (path.parent / "src/lib.rs").is_file()
            ):
                raise ValueError("Bellman source path is missing or redirected")
            if bellman.get("lib", {}).get("path", "src/lib.rs") != "src/lib.rs":
                raise ValueError("Bellman library source path drift")
            if bellman.get("package", {}).get("name") != BELLMAN_DEPENDENCY:
                raise ValueError("Bellman package identity drift")
            features = bellman.get("features", {})
            if (
                features.get("default") != []
                or features.get("hia-native") != REVIEWED_PROFILE["bellman_features"]
            ):
                raise ValueError("Bellman default/native feature drift")
            if not reviewed_library_dependency_tables(
                bellman,
                {
                    ("dependencies",): {
                        "codex-hepta-learning-ledger": {
                            "path": "../hepta-learning-ledger"
                        },
                        "codex-hepta-types": {"path": "../hepta-types"},
                        HIA_DEPENDENCY: {"workspace": True, "optional": True},
                    },
                    ("dev-dependencies",): {
                        "pretty_assertions": {"workspace": True},
                        "ed25519-dalek": {"workspace": True},
                    },
                },
            ):
                raise ValueError("Bellman dependency table drift")
            errors.extend(
                check_foundation_build_boundary(
                    bellman, path.parent, "Bellman operator"
                )
            )
        except (
            OSError,
            UnicodeError,
            tomllib.TOMLDecodeError,
            TypeError,
            ValueError,
        ) as exc:
            errors.append(
                f"workspace: cannot validate reviewed Bellman source profile: {exc}"
            )
    for crate in CELL_CRATES:
        source_root = root / "codex-rs" / crate
        if source_path_redirected(root, source_root):
            errors.append(f"{crate}: reviewed source directory is redirected")
            continue
        for path in sorted(source_root.rglob("*.rs")):
            relative = path.relative_to(root).as_posix()
            try:
                if source_path_redirected(root, path):
                    raise ValueError("symbolic-link source")
                raw = path.read_text(encoding="utf-8")
                if (
                    "codex_utils_hia_native" not in raw
                    and "codex_hepta_bellman_operator" not in raw
                ):
                    continue
                errors.extend(reviewed_api_errors(relative, raw))
                if crate not in active and re.search(
                    r"\b(?:codex_utils_hia_native|codex_hepta_bellman_operator)\b",
                    _strip_rust_non_code(raw),
                ):
                    errors.append(f"{relative}: native API has no reviewed dependency")
            except (OSError, UnicodeError, ValueError) as exc:
                errors.append(f"{relative}: cannot inspect native API source: {exc}")
        if crate in active:
            for relative in REVIEWED_PROFILE["source_apis"]:
                if relative.startswith("codex-rs/" + crate + "/"):
                    path = root / relative
                    if not path.is_file() or source_path_redirected(root, path):
                        errors.append(f"{relative}: reviewed native source is missing")
    return errors


def normalized_package(name: str) -> str:
    return name.lower().replace("_", "-")


def prohibited_package(package: str) -> bool:
    package = normalized_package(package)
    return package.startswith("codex-") and package not in ALLOWED_PACKAGES


def check_manifest(
    manifest: dict[str, Any],
    crate: str,
    workspace_dependencies: dict[str, Any] | None = None,
) -> list[str]:
    """Inspect every Cargo dependency table, including target-specific tables.

    Resolve package renaming, so an innocuous dependency alias cannot silently
    bring codex-core back into a cell's compile-time type graph.
    """
    violations: list[str] = []

    def visit(value: Any, keys: tuple[str, ...]) -> None:
        if not isinstance(value, dict):
            return
        for key, child in value.items():
            if key in DEPENDENCY_SECTIONS and isinstance(child, dict):
                for alias, declaration in child.items():
                    package = (
                        declaration.get("package", alias)
                        if isinstance(declaration, dict)
                        else alias
                    )
                    if (
                        isinstance(package, str)
                        and normalized_package(package) in SPECIAL_PACKAGES
                    ):
                        violations.extend(
                            reviewed_dependency_errors(
                                alias,
                                declaration,
                                normalized_package(package),
                                crate,
                                (*keys, key),
                                workspace_dependencies,
                            )
                        )
                        continue
                    if isinstance(package, str) and prohibited_package(package):
                        location = ".".join((*keys, key))
                        violations.append(
                            f"{crate}: {location}.{alias} directly depends on "
                            f"the Codex execution crate {package}"
                        )
                        continue
                    # Cargo workspace = true inherits the root declaration,
                    # including its real package name. A harmless-looking local
                    # alias can otherwise point directly at codex-core.
                    if (
                        isinstance(declaration, dict)
                        and declaration.get("workspace") is True
                    ):
                        if workspace_dependencies is not None:
                            inherited = workspace_dependencies.get(alias)
                            if inherited is None:
                                violations.append(
                                    f"{crate}: {key}.{alias} has no root workspace dependency"
                                )
                                continue
                            package = (
                                inherited.get("package", alias)
                                if isinstance(inherited, dict)
                                else alias
                            )
                    if (
                        isinstance(package, str)
                        and normalized_package(package) in SPECIAL_PACKAGES
                    ):
                        violations.extend(
                            reviewed_dependency_errors(
                                alias,
                                declaration,
                                normalized_package(package),
                                crate,
                                (*keys, key),
                                workspace_dependencies,
                            )
                        )
                        continue
                    if isinstance(package, str) and prohibited_package(package):
                        location = ".".join((*keys, key))
                        violations.append(
                            f"{crate}: {location}.{alias} directly depends on "
                            f"the Codex execution crate {package}"
                        )
            elif isinstance(child, dict):
                visit(child, (*keys, key))

    visit(manifest, ())
    violations.extend(reviewed_feature_errors(manifest, crate))
    return violations


CARGO_CONFIG_NAMES = ("config", "config.toml")
# Existing reviewed Windows target flags in codex-rs/.cargo/config.toml.
# This is a closed source-profile allowlist: arbitrary flags can alter cfg,
# linking, and the generated binary even with a correct Cargo.lock.
APPROVED_WINDOWS_RUSTFLAGS = {
    'cfg(all(windows, target_env = "msvc"))': [
        "-C",
        "link-arg=/STACK:8388608",
        "-C",
        "target-feature=+crt-static",
    ],
    "aarch64-pc-windows-msvc": [
        "-C",
        "link-arg=/STACK:8388608",
        "-C",
        "link-arg=/arm64hazardfree",
    ],
    'cfg(all(windows, target_env = "gnu"))': [
        "-C",
        "link-arg=-Wl,--stack,8388608",
    ],
}


def check_cargo_configuration_sources(root: Path) -> list[str]:
    """Deny repo-configured source rebinding, compiler flags and executable hooks.

    Cargo may load .cargo/config.toml from ancestors of its invocation. Check
    the repo, workspace and protected members. User CARGO_HOME, process env and
    command-line --config remain outside this *source-only* static check.
    """
    violations: list[str] = []
    workspace_root = root / "codex-rs"
    # All seven Cell owners, including the pure contract crate, are checked.
    configuration_crates = CELL_CRATES
    directories = (
        root,
        workspace_root,
        *(workspace_root / name for name in configuration_crates),
    )
    for directory in directories:
        cargo_dir = directory / ".cargo"
        rel = cargo_dir.relative_to(root).as_posix()
        if cargo_dir.is_symlink():
            violations.append(f"workspace: {rel} is a symbolic link")
            continue
        if not cargo_dir.exists():
            continue
        if not cargo_dir.is_dir():
            violations.append(f"workspace: {rel} must be a directory")
            continue
        for filename in CARGO_CONFIG_NAMES:
            config_file = cargo_dir / filename
            place = config_file.relative_to(root).as_posix()
            if config_file.is_symlink():
                violations.append(f"workspace: {place} is a symbolic link")
                continue
            if not config_file.exists():
                continue
            if not config_file.is_file():
                violations.append(f"workspace: {place} must be a regular config file")
                continue
            try:
                config = tomllib.loads(config_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
                violations.append(
                    f"workspace: unreadable Cargo configuration {place}: {exc}"
                )
                continue
            # Unknown tables may add credential providers, shell aliases,
            # proxies, or unstable build features; deny rather than guessing.
            known_top_level = {
                "source",
                "registry",
                "registries",
                "env",
                "build",
                "target",
            }
            for key in sorted(set(config) - known_top_level):
                violations.append(
                    f"workspace: {place} has unreviewed Cargo configuration [{key}]"
                )
            for key in ("source", "registry", "registries"):
                if key in config:
                    violations.append(
                        f"workspace: {place} has unreviewed [{key}] source override"
                    )
            configured_env = config.get("env", {})
            if not isinstance(configured_env, dict):
                violations.append(
                    f"workspace: {place} has malformed [env] configuration"
                )
            else:
                # LD_PRELOAD, PATH, CC, RUSTUP_TOOLCHAIN etc can alter build
                # semantics without a CARGO_ or RUSTC_ prefix.
                for key in configured_env:
                    # Preserve only the reviewed root SQLite fdatasync profile.
                    entry = configured_env[key]
                    if (
                        place == ".cargo/config.toml"
                        and key == "LIBSQLITE3_FLAGS"
                        and isinstance(entry, dict)
                        and set(entry) == {"value", "force"}
                        and entry["value"] == "-DHAVE_FDATASYNC=__linux__"
                        and entry["force"] is False
                    ):
                        continue
                    violations.append(
                        f"workspace: {place} configures unreviewed build environment {key!r}"
                    )
            build = config.get("build", {})
            if not isinstance(build, dict):
                violations.append(
                    f"workspace: {place} has malformed [build] configuration"
                )
            else:
                for key in sorted(build):
                    violations.append(
                        f"workspace: {place} defines unreviewed [build] setting {key}"
                    )
            targets = config.get("target", {})
            if not isinstance(targets, dict):
                violations.append(
                    f"workspace: {place} has malformed [target] configuration"
                )
            else:
                for triple, definition in targets.items():
                    if not isinstance(definition, dict):
                        violations.append(
                            f"workspace: {place} has malformed target {triple!r}"
                        )
                    else:
                        for key in sorted(set(definition) - {"rustflags"}):
                            violations.append(
                                f"workspace: {place} defines unreviewed target {triple!r} {key}"
                            )
                        if "rustflags" in definition and (
                            place != "codex-rs/.cargo/config.toml"
                            or triple not in APPROVED_WINDOWS_RUSTFLAGS
                            or definition["rustflags"]
                            != APPROVED_WINDOWS_RUSTFLAGS[triple]
                        ):
                            violations.append(
                                f"workspace: {place} defines unreviewed target {triple!r} rustflags"
                            )
    return violations


def reviewed_assertion_helpers(dependencies: Any) -> bool:
    """Retain the current development-only assertion dependency exception.

    Workspace package inheritance is checked by check_pure_cell_contract.
    This helper never admits production or build dependencies.
    """
    if not isinstance(dependencies, dict) or set(dependencies) - {"pretty_assertions"}:
        return False
    if not dependencies:
        return True
    declaration = dependencies["pretty_assertions"]
    return isinstance(declaration, str) or (
        isinstance(declaration, dict)
        and declaration.get("package", "pretty_assertions") == "pretty_assertions"
    )


def check_foundation_manifest(manifest: dict[str, Any]) -> list[str]:
    """Keep production Cell contracts on reviewed sha2/HIA and test-helper edges.

    A non-Codex runtime such as tokio/rmcp/reqwest could bypass the normal
    codex-* denylist without this strict foundational dependency check.
    """
    violations: list[str] = []
    dependencies = manifest.get("dependencies")
    if not reviewed_foundation_dependencies(dependencies):
        violations.append(
            "hepta-types: foundation dependencies must be exactly sha2 (workspace = true), apart from the reviewed optional HIA edge"
        )
    for key in ("dev-dependencies", "build-dependencies"):
        if key == "dev-dependencies" and reviewed_assertion_helpers(
            manifest.get(key, {})
        ):
            continue
        if manifest.get(key):
            violations.append(f"hepta-types: unreviewed {key} dependencies")
    targets = manifest.get("target")
    if isinstance(targets, dict):
        for target, configuration in targets.items():
            if isinstance(configuration, dict):
                for key in DEPENDENCY_SECTIONS:
                    if key == "dev-dependencies" and reviewed_assertion_helpers(
                        configuration.get(key, {})
                    ):
                        continue
                    if configuration.get(key) and not reviewed_foundation_target(
                        target, key, configuration[key]
                    ):
                        violations.append(
                            f"hepta-types: target.{target}.{key} may not add dependencies"
                        )
    return violations


def check_foundation_build_boundary(
    manifest: dict[str, Any], crate_root: Path, crate: str = "hepta-types"
) -> list[str]:
    """Deny compile-time effects even without extra Cargo dependencies.

    Cargo automatically executes an adjacent build.rs unless explicitly disabled.
    An imported contract crate cannot become an authority path by adding a build
    script, proc macro or custom native linking declaration.
    """
    violations: list[str] = []
    package = manifest.get("package")
    package = package if isinstance(package, dict) else {}
    if "build" in package and package["build"] is not False:
        violations.append(f"{crate}: explicit build script is forbidden")
    if "links" in package:
        violations.append(f"{crate}: native linking declaration is forbidden")

    lib = manifest.get("lib")
    lib = lib if isinstance(lib, dict) else {}
    if lib.get("proc-macro") is True:
        violations.append(f"{crate}: proc-macro entry point is forbidden")

    implicit_build = crate_root / "build.rs"
    if implicit_build.is_symlink() or implicit_build.exists():
        violations.append(f"{crate}: implicit build.rs is forbidden")
    return violations


def check_workspace(root: Path) -> list[str]:
    violations: list[str] = []
    workspace_file = root / "codex-rs" / "Cargo.toml"
    try:
        workspace = tomllib.loads(workspace_file.read_text(encoding="utf-8"))
        workspace_deps = workspace["workspace"]["dependencies"]
        if not isinstance(workspace_deps, dict):
            raise ValueError("workspace.dependencies must be a table")
    except (
        OSError,
        UnicodeError,
        tomllib.TOMLDecodeError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        return [f"workspace: cannot resolve dependency inheritance: {exc}"]
    violations.extend(check_cargo_configuration_sources(root))
    reviewed_manifests: dict[str, dict[str, Any]] = {}
    for name in CELL_CRATES:
        manifest_file = root / "codex-rs" / name / "Cargo.toml"
        try:
            manifest = tomllib.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
            violations.append(f"{name}: cannot parse pinned Cargo manifest: {exc}")
            continue
        reviewed_manifests[name] = manifest
        package_info = manifest.get("package")
        package_name = (
            package_info.get("name") if isinstance(package_info, dict) else None
        )
        if package_name != f"codex-{name}":
            violations.append(
                f"{name}: crate identity differs from expected codex-{name}"
            )
        violations.extend(check_manifest(manifest, name, workspace_deps))
        violations.extend(
            check_foundation_build_boundary(manifest, manifest_file.parent, name)
        )
        if name == "hepta-types":
            violations.extend(check_foundation_manifest(manifest))
    violations.extend(check_reviewed_native_inputs(root, reviewed_manifests))
    return violations


PURE_NATIVE_EXPORTS = (
    "EXECUTION_CONTRACT_VERSION_V1",
    "CellExecutionIntentV1",
    "CodexTurnBindingV1",
    "ExecutionContractError",
    "ExecutionIntentKindV1",
    "ExecutionReceiptV1",
    "ExecutionStatusV1",
    "FinalPayloadDigestV1",
    "GenerationFenceWitnessV1",
    "NativeExecutionAdapter",
    "RecoveryDispositionV1",
    "RuntimeExecutionError",
    "RuntimeReceiptV1",
    "RuntimeToolIntentV1",
    "ToolOutcomeV1",
)


def check_native_facade_exports(facade_source: str) -> list[str]:
    """Source-only ABI custody guard; Rust compilation remains mandatory."""
    import re

    violations: list[str] = []
    for name in PURE_NATIVE_EXPORTS:
        expected = rf"(?m)^[ \t]*pub[ \t]+use[ \t]+codex_hepta_types[ \t]*::[ \t]*{re.escape(name)}[ \t]*;[ \t]*(?://.*)?$"
        if not re.search(expected, facade_source):
            violations.append(
                f"hepta-codex-adapter: missing direct pure ABI re-export {name}"
            )

    protected_names = "|".join(re.escape(name) for name in PURE_NATIVE_EXPORTS)
    local_definition = (
        rf"\b(?:pub(?:\s*\([^)]*\))?\s+)?"
        rf"(?:struct|enum|trait|type|union|const|static)\s+"
        rf"(?:{protected_names})\b"
    )
    if re.search(local_definition, facade_source):
        violations.append(
            "hepta-codex-adapter: duplicate execution contract definition"
        )
    return violations


def check_pure_cell_contract(root: Path) -> list[str]:
    """Keep the execution-contract ABI independent of Codex and effects.

    This is only a closed-world direct-source and manifest check, not binary
    transitive attestation or a runtime FinalUse grant.
    """
    import re

    errors: list[str] = []
    manifest_path = root / "codex-rs" / "hepta-types" / "Cargo.toml"
    workspace_path = root / "codex-rs" / "Cargo.toml"
    try:
        manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        workspace = tomllib.loads(workspace_path.read_text(encoding="utf-8"))
        root_deps = workspace["workspace"]["dependencies"]
        if manifest.get("package", {}).get("name") != "codex-hepta-types":
            errors.append("hepta-types: crate identity changed")
        inherited = root_deps.get("sha2")
        if inherited is None or (
            isinstance(inherited, dict) and inherited.get("package", "sha2") != "sha2"
        ):
            errors.append("hepta-types: sha2 root dependency is absent or renamed")
    except (
        OSError,
        UnicodeError,
        tomllib.TOMLDecodeError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        return [f"hepta-types: cannot validate pure manifest: {exc}"]

    def visit(value: Any, scope: tuple[str, ...]) -> None:
        if not isinstance(value, dict):
            return
        for name, child in value.items():
            if name in DEPENDENCY_SECTIONS and isinstance(child, dict):
                for alias, item in child.items():
                    package = (
                        item.get("package", alias) if isinstance(item, dict) else alias
                    )
                    # Production and build dependencies retain only sha2.
                    # The assertion helper is confined to dev-dependencies,
                    # including target-specific development tables.
                    reviewed_hia = (
                        scope == ()
                        and name == "dependencies"
                        and alias == HIA_DEPENDENCY
                        and item == REVIEWED_PROFILE["hia_declarations"]["hepta-types"]
                    )
                    allowed = (
                        alias == "sha2"
                        or reviewed_hia
                        or (name == "dev-dependencies" and alias == "pretty_assertions")
                    )
                    location = ".".join((*scope, name))
                    if not allowed or package != alias:
                        errors.append(
                            f"hepta-types: {location}.{alias} "
                            f"introduces non-pure dependency {package}"
                        )
                        continue
                    if reviewed_hia and root_deps.get(alias) != {
                        "path": "utils/hia-native"
                    }:
                        errors.append("hepta-types: unreviewed HIA workspace source")
                        continue
                    if isinstance(item, dict) and item.get("workspace") is True:
                        inherited = root_deps.get(alias)
                        if inherited is None:
                            errors.append(
                                f"hepta-types: {location}.{alias} "
                                "has no root workspace dependency"
                            )
                            continue
                        inherited_package = (
                            inherited.get("package", alias)
                            if isinstance(inherited, dict)
                            else alias
                        )
                        if inherited_package != alias:
                            errors.append(
                                f"hepta-types: {location}.{alias} "
                                f"introduces non-pure dependency {inherited_package}"
                            )
            if isinstance(child, dict):
                visit(child, (*scope, name))

    visit(manifest, ())
    errors.extend(reviewed_feature_errors(manifest, "hepta-types"))
    pure = root / "codex-rs" / "hepta-types" / "src" / "execution_contract.rs"
    facade = root / "codex-rs" / "hepta-codex-adapter" / "src" / "execution_contract.rs"
    try:
        pure_source = pure.read_text(encoding="utf-8")
        facade_source = facade.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return errors + [f"hepta-types: missing source/facade: {exc}"]
    if re.search(r"\bcodex_[a-z0-9_]+::|\bextern\s+crate\s+codex_", pure_source):
        errors.append("hepta-types: pure execution contract imports a Codex crate")
    if "pub trait NativeExecutionAdapter" not in pure_source:
        errors.append("hepta-types: native execution contract missing")
    errors.extend(check_native_facade_exports(facade_source))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    args = parser.parse_args(argv)
    violations = check_workspace(args.root)
    violations.extend(check_pure_cell_contract(args.root))
    for violation in violations:
        print(violation, file=sys.stderr)
    if violations:
        return 1
    print(
        f"Cell/Codex crate isolation: {len(CELL_CRATES)} owners checked; "
        "no direct harness dependencies"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
