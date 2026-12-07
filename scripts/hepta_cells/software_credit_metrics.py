"""Descriptive full-source metrics and selected-feedback identification bounds."""

import time

import numpy as np

from experiments.verification_cell_verify1.masked_credit import (
    finite_policy_risk_interval,
)

from .software_credit_fit import predict


def evaluate(weights, pairs):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    records = []
    for pair in pairs:
        value = predict(weights, pair["features"], pair["decision"]["task_ids"])
        selected = value["selected_index"]
        actions = ("left", "right")
        probabilities = {
            name: float(index == selected) for index, name in enumerate(actions)
        }
        known = dict(zip(actions, pair["selected_visible_outcomes"]))
        interval = finite_policy_risk_interval(probabilities, known)
        records.append(
            dict(
                source_group=pair["decision"]["source_group"],
                context=pair["context"],
                original_logging_index=pair["decision"]["selected_index"],
                **value,
                observed_mask=pair["selected_mask"],
                known_outcomes=known,
                actual_original_outcomes=pair["actual_outcomes"],
                partial_feedback_risk=interval,
                actual_selected_goal_error=pair["actual_outcomes"][selected],
            )
        )
    squared = [
        (score - float(target)) ** 2
        for row in records
        for score, target in zip(row["raw_scores"], row["actual_original_outcomes"])
    ]
    metrics = dict(
        pairs=len(records),
        original_candidate_outcomes=2 * len(records),
        raw_mse=float(np.mean(squared)),
        selected_goal_error=float(
            np.mean([r["actual_selected_goal_error"] for r in records])
        ),
        changed_logging_actions=sum(
            r["selected_index"] != r["original_logging_index"] for r in records
        ),
        partial_feedback_risk={
            key: float(np.mean([r["partial_feedback_risk"][key] for r in records]))
            for key in ("lower", "upper", "unsupported_policy_mass")
        },
        selected_goal_error_by_context={
            context: float(
                np.mean(
                    [
                        r["actual_selected_goal_error"]
                        for r in records
                        if r["context"] == context
                    ]
                )
            )
            for context in ("numeric", "sequence", "text")
            if any(r["context"] == context for r in records)
        },
        score_range=[
            min(min(r["raw_scores"]) for r in records),
            max(max(r["raw_scores"]) for r in records),
        ],
        full_source_metrics="Descriptive complete original outcomes; not identified from selected-only feedback",
        interval_scope="Finite-context bounds under original logging mask; not a confidence interval",
        cost=dict(
            cpu_ns=time.process_time_ns() - cpu,
            wall_ns=time.perf_counter_ns() - started,
            dense_dot_multiplications=len(records) * 14,
        ),
    )
    return metrics, records
