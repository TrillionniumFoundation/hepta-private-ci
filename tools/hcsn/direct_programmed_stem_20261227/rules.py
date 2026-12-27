"""Literal, typed affine knowledge rules for a CPU-compiled HCSN experiment.

Inputs are admitted engineered quantities, not text or inferred semantics.
Outputs are advisory numbers; no rule grants execution or adoption authority.
"""

import numpy as np


INPUT_NAMES = (
    "observed_value", "predicted_value", "immediate_reward", "next_value",
    "risk_cost", "resource_cost", "uncertainty", "prior_log_odds",
    "evidence_log_likelihood_ratio", "deadline_seconds", "clock_seconds",
    "predicted_duration_seconds", "budget_limit_units", "spent_budget_units",
    "proposed_cost_units", "sent_count", "acknowledged_count",
    "predicted_probability", "observed_frequency", "current_value",
    "safety_limit", "predicted_hazard", "old_probe_score", "new_probe_score",
    "select_channel_bias", "select_boundary_rate", "select_ready_recovery_rate",
    "select_steady_call_weight", "select_steady_put_weight",
    "select_steady_ready_hit_weight", "select_default_dt_min", "select_default_dt_max",
)
RULE_NAMES = (
    "prediction_residual", "continuation_value", "chosen_ndu_score",
    "posterior_log_odds", "deadline_slack", "budget_slack",
    "unacknowledged_count", "calibration_residual", "bellman_residual",
    "safety_margin", "retention_delta", "hcsn_constant_lookup",
)
_UNITS = (
    "normalized_observation", "normalized_observation", "utility_point",
    "utility_point", "risk_unit", "resource_unit", "unit_interval", "nat",
    "nat", "second_from_common_origin", "second_from_common_origin", "second",
    "budget_unit", "budget_unit", "budget_unit", "count", "count",
    "probability", "frequency", "utility_point", "hazard_unit", "hazard_unit",
    "same_probe_score_unit", "same_probe_score_unit",
) + ("selector",) * 8
_NONNEGATIVE = (4, 5, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21)
_UNIT_INTERVAL = (6, 17, 18)
_SOURCE = (
    "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/"
    "143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/"
)
_CONSTANTS = (33 / 40, 3 / 4, 1 / 2, 3 / 16, 9 / 16, 1 / 4, 1 / 20, 1.0)
_CONSTANT_UNITS = (
    "internal_drive_unit", "inverse_internal_time", "inverse_internal_time",
    "dimensionless", "dimensionless", "dimensionless", "internal_time", "internal_time",
)


def validate_inputs(x):
    """Return float64 (..., 32), rejecting invalid numeric or declared domains.

This checks numbers only. The caller must authenticate source, units, timing,
scope and generation according to make_rules() metadata before inference.
"""
    values = np.asarray(x)
    if values.dtype.kind not in "fiu":
        raise ValueError("inputs must be real numeric values, not bool/string/object")
    if not isinstance(x, np.ndarray) and any(
        isinstance(v, (bool, np.bool_)) for v in np.asarray(x, dtype=object).flat
    ):
        raise ValueError("boolean coordinates are not numeric measurements")
    if values.ndim < 1 or values.shape[-1] != 32 or values.size == 0:
        raise ValueError("inputs must have nonempty shape (..., 32)")
    values = values.astype(np.float64, copy=False)
    if not np.isfinite(values).all() or np.any(np.abs(values) > 8):
        raise ValueError("inputs must be finite and within [-8, 8]")
    if np.any(values[..., _NONNEGATIVE] < 0):
        raise ValueError("costs, durations, counts, probabilities and hazards must be nonnegative")
    if np.any(values[..., _UNIT_INTERVAL] > 1):
        raise ValueError("uncertainty, probability and frequency must be within [0, 1]")
    counts = values[..., 15:17]
    if np.any(counts != np.floor(counts)) or np.any(counts[..., 1] > counts[..., 0]):
        raise ValueError("counts must be integers with acknowledged_count <= sent_count")
    selectors = values[..., 24:]
    if np.any((selectors != 0) & (selectors != 1)) or np.any(selectors.sum(axis=-1) > 1):
        raise ValueError("constant selectors must be all-zero or exactly one-hot")
    return values


def make_rules():
    """Return B[12,32], bias[12], and a serializable, source-tagged contract."""
    terms = (
        {0: 1, 1: -1}, {2: 1, 3: 0.95},
        {2: 1, 3: 0.95, 4: -0.25, 5: -0.1, 6: -0.5},
        {7: 1, 8: 1}, {9: 1, 10: -1, 11: -1}, {12: 1, 13: -1, 14: -1},
        {15: 1, 16: -1}, {18: 1, 17: -1}, {2: 1, 3: 0.95, 19: -1},
        {20: 1, 21: -1}, {23: 1, 22: -1},
        {24 + i: value for i, value in enumerate(_CONSTANTS)},
    )
    matrix = np.zeros((len(RULE_NAMES), len(INPUT_NAMES)), dtype=np.float64)
    for row, coefficients in enumerate(terms):
        for column, value in coefficients.items():
            matrix[row, column] = value
    output_units = (
        "normalized_observation", "utility_point", "utility_point", "nat",
        "second", "budget_unit", "count", "probability_difference", "utility_point",
        "hazard_unit", "same_probe_score_unit", "selected_constant_tagged_unit",
    )
    support = (
        "observed and predicted quantities share normalization and availability scope",
        "one-step additive value with fixed gamma=0.95 and matching utility units",
        "chosen demo objective; penalty coefficients carry utility per input unit",
        "binary Bayes odds; evidence LLR is conditional on the admitted prior history",
        "deadline and clock share an origin; negative slack is retained",
        "limit, spent and proposed costs share budget units; overspend is retained",
        "complete same-window sent and acknowledged counts",
        "matched probability and independently observed outcome frequency; not a calibration proof",
        "same declared one-step value profile; not a general recursive NDU residual",
        "limit and predicted hazard use the same risk definition and units",
        "same independent probe, units and orientation; higher score is preferable",
        "all-zero selectors mean unrequested; numeric zero is then not a measured constant",
    )
    inputs = []
    for index, (name, unit) in enumerate(zip(INPUT_NAMES, _UNITS)):
        low = 0 if index in _NONNEGATIVE or index >= 24 else -8
        high = 1 if index in _UNIT_INTERVAL or index >= 24 else 8
        inputs.append(dict(index=index, name=name, units=unit, minimum=low, maximum=high))
    metadata = dict(
        schema="hepta.hcsn.direct-affine-knowledge.v1", construction="literal_cpu_programming",
        coefficient_dtype="float64", optimizer_steps=0, gpu_training=False,
        inputs=inputs, outputs=[dict(index=i, name=name, units=output_units[i],
            support=support[i], advisory=True) for i, name in enumerate(RULE_NAMES)],
        objective=dict(name="demo_additive_utility_v1", gamma=0.95, risk_penalty=0.25,
            resource_penalty=0.1, uncertainty_penalty=0.5, universal_ndu_claim=False),
        constant_slots=[dict(input=INPUT_NAMES[24 + i], value=value, units=_CONSTANT_UNITS[i],
            source=_SOURCE + ("model.py" if i < 6 else "config.py"))
            for i, value in enumerate(_CONSTANTS)],
        provenance_required_fields=["source_frontier", "principal", "run", "generation",
            "observation_time", "availability_time", "input_schema_digest", "normalization_digest"],
        provenance_authenticated_here=False, source="explicit task equations and pinned HCSN source",
        probability_semantics="first-hit, ever-hit and endpoint targets require distinct external schemas",
        output_interpretation="named typed scalars only; raw output can exceed legacy Q24 [-8,8]",
        effect_authority="none", production_adoption=False, language_understanding_claim=False,
    )
    return matrix, np.zeros(len(RULE_NAMES), dtype=np.float64), metadata


def scalar_reference(x):
    """Independent scalar formulas; does not call make_rules or matrix products."""
    values = validate_inputs(x)
    result = np.empty(values.shape[:-1] + (len(RULE_NAMES),), dtype=np.float64)
    for v, out in zip(values.reshape(-1, 32), result.reshape(-1, len(RULE_NAMES))):
        out[0] = float(v[0]) - float(v[1])
        out[1] = float(v[2]) + (19 / 20) * float(v[3])
        out[2] = (float(v[2]) + (19 / 20) * float(v[3]) - float(v[4]) / 4
                  - float(v[5]) / 10 - float(v[6]) / 2)
        out[3] = float(v[7]) + float(v[8])
        out[4] = float(v[9]) - float(v[10]) - float(v[11])
        out[5] = float(v[12]) - float(v[13]) - float(v[14])
        out[6] = float(v[15]) - float(v[16])
        out[7] = float(v[18]) - float(v[17])
        out[8] = float(v[2]) + (19 / 20) * float(v[3]) - float(v[19])
        out[9] = float(v[20]) - float(v[21])
        out[10] = float(v[23]) - float(v[22])
        out[11] = (float(v[24]) * 0.825 + float(v[25]) * 0.75 + float(v[26]) * 0.5
                   + float(v[27]) * 0.1875 + float(v[28]) * 0.5625 + float(v[29]) * 0.25
                   + float(v[30]) * 0.05 + float(v[31]))
    return result
