"""Compact complete path records and comparisons, outside benchmark timers."""
import hashlib
import json

import numpy as np

ROUTES = ("", "T", "TI", "I", "IT")
ACTIONS = ("STOP", "T", "I")
DIFFERENCE_FIELDS = ("route", "token", "macs", "forced_stop", "trace",
                     "image_bytes", "score_bytes", "canonical_digest")


def allocate(shape):
    return dict(route_code=np.empty(shape, np.uint8), token=np.empty(shape, np.uint8),
                image=np.empty(shape+(64,), np.float32), macs=np.empty(shape, np.int32),
                forced_stop=np.empty(shape, np.bool_), trace_length=np.empty(shape, np.uint8),
                trace_token=np.full(shape+(2,), -1, np.int8),
                trace_action=np.full(shape+(2,), -1, np.int8),
                trace_spent_before=np.full(shape+(2,), -1, np.int32),
                trace_controller_macs=np.full(shape+(2,), -1, np.int16),
                trace_scores=np.zeros(shape+(2, 2), np.float64),
                trace_scores_count=np.zeros(shape+(2,), np.uint8))


def put(arrays, index, record):
    for name in ("token", "image", "macs", "forced_stop"):
        arrays[name][index] = record[name]
    arrays["route_code"][index] = ROUTES.index(record["route"])
    arrays["trace_length"][index] = len(record["trace"])
    for step, entry in enumerate(record["trace"]):
        key = index+(step,)
        for name in ("token", "spent_before", "controller_macs"):
            arrays["trace_"+name][key] = entry[name]
        arrays["trace_action"][key] = ACTIONS.index(entry["action"])
        if entry["scores"] is not None:
            scores = np.asarray(entry["scores"], np.float64)
            arrays["trace_scores"][key+(slice(0, len(scores)),)] = scores
            arrays["trace_scores_count"][key] = len(scores)


def get(arrays, index):
    trace = []
    for step in range(int(arrays["trace_length"][index])):
        key = index+(step,)
        count = int(arrays["trace_scores_count"][key])
        trace.append(dict(token=int(arrays["trace_token"][key]),
                          action=ACTIONS[int(arrays["trace_action"][key])],
                          spent_before=int(arrays["trace_spent_before"][key]),
                          controller_macs=int(arrays["trace_controller_macs"][key]),
                          scores=arrays["trace_scores"][key][:count].tolist() if count else None))
    return dict(route=ROUTES[int(arrays["route_code"][index])], token=int(arrays["token"][index]),
                image=arrays["image"][index], macs=int(arrays["macs"][index]),
                forced_stop=bool(arrays["forced_stop"][index]), trace=trace)


def canonical_digest(record):
    header = {key: record[key] for key in ("route", "token", "macs", "forced_stop", "trace")}
    raw = json.dumps(header, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw+b"\0"+np.asarray(record["image"], np.float32).tobytes()).digest()


def difference(candidate, reference):
    flags = [candidate[name] != reference[name] for name in ("route", "token", "macs", "forced_stop")]
    trace_changed = len(candidate["trace"]) != len(reference["trace"])
    score_changed, score_error = trace_changed, 0.0
    for a, b in zip(candidate["trace"], reference["trace"]):
        trace_changed |= any(a[name] != b[name] for name in ("token", "action", "spent_before", "controller_macs"))
        if a["scores"] is None or b["scores"] is None:
            score_changed |= (a["scores"] is None) != (b["scores"] is None)
        else:
            left, right = np.asarray(a["scores"], np.float64), np.asarray(b["scores"], np.float64)
            score_changed |= left.shape != right.shape or left.tobytes() != right.tobytes()
            if left.shape == right.shape:
                score_error = max(score_error, float(np.max(np.abs(left-right))))
    left, right = np.asarray(candidate["image"], np.float32), np.asarray(reference["image"], np.float32)
    image_error = float(np.max(np.abs(left.astype(np.float64)-right.astype(np.float64))))
    flags.extend([trace_changed, left.tobytes() != right.tobytes(), score_changed,
                  canonical_digest(candidate) != canonical_digest(reference)])
    return np.asarray(flags, np.bool_), np.asarray([score_error, image_error], np.float64)


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)
