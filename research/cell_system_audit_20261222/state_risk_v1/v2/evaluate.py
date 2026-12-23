"""Evaluator-only truth and metrics, independent of policy transitions."""
import numpy as np
from belief_kernel import Q, COST_Q24
from original.memory import trace_pair
from original.observations import PAYLOAD_VARIANCE_CODE

METRICS = ["objective", "normalized_memory_loss", "nmse", "validity_error_rate",
           "event_error_rate", "projected_mem_calls_per_step"]


def evaluate_actions(actions, payload_code, event, expected_calls=None):
    selected, payload, truth = map(np.asarray, (actions, payload_code, event))
    if selected.ndim != 3 or selected.shape[:2] != payload.shape or payload.shape != truth.shape:
        raise ValueError("evaluator trace shape")
    target = trace_pair(truth, payload)
    batch, horizon, count = selected.shape
    metrics = np.empty((batch, count, len(METRICS)), dtype=np.float64)
    first_step_error = np.empty((batch, count), dtype=np.uint8)
    for j in range(count):
        actual = trace_pair(selected[:, :, j], payload)
        squared_code_error = (actual["value"].astype(np.float64) - target["value"]) ** 2
        valid_error = actual["valid"] != target["valid"]
        numeric = squared_code_error / 2048 ** 2
        loss = (numeric + valid_error).sum(axis=2) / 10.
        # Independent evaluator accounting, using pre-action first-slot flags.
        previous_valid = np.concatenate((np.zeros((batch, 1), dtype=bool), actual["valid"][:, :-1, 0]), axis=1)
        w, r = selected[:, :, j] == 1, selected[:, :, j] == 2
        calls = 2 + 2 * w + 2 * r + (w & ~previous_valid)
        if expected_calls is not None:
            np.testing.assert_array_equal(calls.sum(axis=1), expected_calls[:, j])
        cost = (COST_Q24 / Q) * calls / 5.
        metrics[:, j, 0] = (loss + cost).mean(axis=1)
        metrics[:, j, 1] = loss.mean(axis=1)
        metrics[:, j, 2] = squared_code_error.mean(axis=(1, 2)) / PAYLOAD_VARIANCE_CODE
        metrics[:, j, 3] = valid_error.mean(axis=(1, 2))
        metrics[:, j, 4] = (selected[:, :, j] != truth).mean(axis=1)
        metrics[:, j, 5] = calls.mean(axis=1)
        first_step_error[:, j] = selected[:, 0, j] != truth[:, 0]
    return {"metrics": metrics, "metric_names": METRICS,
            "first_step_event_error": first_step_error,
            "initial_event": truth[:, 0].copy()}
