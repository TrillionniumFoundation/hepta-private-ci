"""Literal fixed forward and descriptive metrics from the PEN probe."""
import numpy as np

def forward(lib, rows, blob):
    values = np.frombuffer(blob, "<f4", offset=8).copy()
    inputs = np.ascontiguousarray(rows[:, :16], dtype=np.uint8)
    features = np.empty((len(rows), 48), dtype=np.float32)
    logits = np.empty((len(rows), 10), dtype=np.float32)
    spikes = np.empty(len(rows), dtype=np.uint16)
    lib.pen_forward(values.ctypes.data, inputs.ctypes.data, len(rows), features.ctypes.data,
                    logits.ctypes.data, spikes.ctypes.data)
    assert np.all(np.isfinite(logits))
    return features, logits, spikes


def summarize(logits, labels, groups):
    scores = logits.astype(np.float64)
    shifted = scores - scores.max(1, keepdims=True)
    exponentials = np.exp(shifted)
    probabilities = exponentials / exponentials.sum(1, keepdims=True)
    nll = np.log(exponentials.sum(1)) - shifted[np.arange(len(labels)), labels]
    brier = np.sum((probabilities - np.eye(10)[labels]) ** 2, axis=1)
    correct = scores.argmax(1) == labels
    def part(mask):
        return {"rows": int(mask.sum()), "correct": int(correct[mask].sum()),
                "accuracy": float(correct[mask].mean()), "nll": float(nll[mask].mean()),
                "brier": float(brier[mask].mean())}
    return {"pooled": part(np.ones(len(labels), dtype=bool)),
            "groups": {str(g): part(groups == g) for g in sorted(set(groups))}}, correct


def compare(reference, candidate, groups):
    rows = []
    for group in sorted(set(groups)):
        mask = groups == group
        fixed = int((~reference[mask] & candidate[mask]).sum())
        broken = int((reference[mask] & ~candidate[mask]).sum())
        rows.append({"source_group_token": int(group), "rows": int(mask.sum()), "fixed": fixed,
                     "broken": broken, "net_correct": fixed - broken,
                     "accuracy_delta": (fixed - broken) / int(mask.sum())})
    deltas = np.asarray([row["accuracy_delta"] for row in rows])
    counts = np.asarray([row["rows"] for row in rows])
    nets = np.asarray([row["net_correct"] for row in rows])
    worst = min(rows, key=lambda row: (row["accuracy_delta"], row["source_group_token"]))
    replication = []
    for copies in (10, 100):
        weights = np.ones(len(rows), dtype=np.int64)
        weights[[row["source_group_token"] == worst["source_group_token"] for row in rows]] = copies
        replication.append({"worst_group_copies": copies, "selected_group": worst["source_group_token"],
                            "apparent_rows": int(weights @ counts), "distinct_rows": len(reference),
                            "pooled_accuracy_delta": float((weights @ nets) / (weights @ counts)),
                            "equal_group_accuracy_delta": float(deltas.mean())})
    return {"groups": rows, "pooled_accuracy_delta": float(nets.sum() / counts.sum()),
            "equal_group_accuracy_delta": float(deltas.mean()), "worst_group": worst,
            "median_group_accuracy_delta": float(np.median(deltas)),
            "improving_groups": int((deltas > 0).sum()), "tied_groups": int((deltas == 0).sum()),
            "regressing_groups": int((deltas < 0).sum()),
            "uniform_tenfold_replication_pooled_delta": float((10 * nets.sum()) / (10 * counts.sum())),
            "worst_group_replication_sensitivity": replication}


