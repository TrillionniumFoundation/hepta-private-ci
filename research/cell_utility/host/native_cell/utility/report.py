"""Paired task bootstrap, fixed-price diagnostics and aggregate IPC timing."""
import numpy as np

from prefix import DOMAINS, Q
from stream_owner import require

PROBS = ("pool", "two", "cell", "local", "blend_two", "blend_cell")
ACTIONS = ("host", "never", "always", *PROBS)
PRICES = (0, 0.001, 0.01, 0.05)


def errors(rows):
    probs = np.asarray([[r[2][k] for k in PROBS] for r in rows], dtype=np.float64)/Q
    hints = np.array([r[1] for r in rows])
    y = np.array([r[3] for r in rows])
    pred = np.column_stack([hints == 1, np.zeros(len(rows)), np.ones(len(rows)), probs > .5])
    return np.column_stack([pred != y[:, None], (probs-y[:, None])**2])


def pooled(rows):
    require(rows, "empty report")
    vals = errors(rows).sum(axis=0)
    counts = dict(zip(ACTIONS, vals[:len(ACTIONS)].astype(int).tolist()))
    gain = counts["host"]-counts["cell"]
    require(counts["cell"] == sum(r[-1] for r in rows), "different errors")
    return dict(decisions=len(rows), calls=sum(r[3] for r in rows),
                abstained=sum(r[1] < 0 for r in rows), errors=counts,
                brier=dict(zip(PROBS, (vals[len(ACTIONS):]/len(rows)).tolist())),
                saved=gain, break_even=gain/len(rows),
                net={str(price): gain-price*len(rows) for price in PRICES})


def task_summary(mean, draws):
    k = ACTIONS.index("host")
    diff = draws[:, k]-draws[:, ACTIONS.index("cell")]
    return dict(error_rate=dict(zip(ACTIONS, mean[:len(ACTIONS)].tolist())),
                brier=dict(zip(PROBS, mean[len(ACTIONS):].tolist())),
                saved_rate=float(mean[k]-mean[ACTIONS.index("cell")]),
                paired_95=np.quantile(diff, [.025, .975]).tolist())


def summarize(data):
    rng = np.random.default_rng(731029)
    report, means, draws, rows = {}, [], [], []
    for domain in DOMAINS:
        task = np.asarray([errors(t).mean(axis=0) for t in data[domain]])
        means.append(task.mean(axis=0))
        weights = rng.multinomial(len(task), [1/len(task)]*len(task), size=10000)
        draws.append(weights@task/len(task))
        batch = [row for group in data[domain] for row in group]
        report[domain] = dict(tasks=len(task), task_mean=task_summary(means[-1], draws[-1]),
                              total=pooled(batch))
        rows.extend(batch)
    report["task_mean"] = task_summary(np.mean(means, axis=0), np.mean(draws, axis=0))
    report["total"] = pooled(rows)
    report["start"] = pooled([r for r in rows if r[0] == 0])
    report["after"] = pooled([r for r in rows if r[0] != 0])
    report["states"] = [pooled(batch) if (batch := [r for r in rows if r[0] == i]) else None
                        for i in range(5)]
    return report


def timing(samples):
    ms = np.asarray(samples)/1e6
    return dict(total_s=float(ms.sum()/1000), mean_ms=float(ms.mean()),
                median_ms=float(np.median(ms)), p95_ms=float(np.quantile(ms, .95)))
