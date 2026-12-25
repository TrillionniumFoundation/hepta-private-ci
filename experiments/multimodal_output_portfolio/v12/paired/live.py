"""Read actual V10 synthetic packets on demand, render, and check final bytes."""
import json
import sys
from pathlib import Path
import time

from panel import np, draft, refine, labels, instance, CHECKPOINT
from planner import plan, execute, fit, MASK
from evaluate import load
from request import phrase
from deliver import render
from verify import audit


def live(model, packets):
    calls = []
    coarse = np.array([draft(raw) for raw in packets]).reshape(1, 2, 4, 4)
    def buy(rows, job, k):
        assert rows.tolist() == [0]
        calls.append([job, int(k)])
        return refine(packets[job], k)[None]
    table = plan(model, coarse)
    mask, detail = execute(model, table["dynamic"], buy)
    if sorted(k for j, k in calls) != list(range(4)):
        raise ValueError("unbalanced allocation")
    choose = MASK[mask[0]]
    out = np.where(np.stack([choose, ~choose])[:, :, None], detail[0], coarse[0])
    return out.argmax(-1), calls, int(mask[0])


def timing(model, x):
    timings = []
    draft_scores = x[:512, 0].reshape(-1, 2, 4, 4)
    for i in range(11):
        run = {}
        for flag in ([False, True] if i % 2 else [True, False]):
            t = time.perf_counter_ns()
            plan(model, draft_scores, commit_only=flag)
            run["commit" if flag else "feedback"] = (time.perf_counter_ns()-t)/256000
        if i:
            timings.append(run)
    return {name:float(np.median([r[name] for r in timings])) for name in timings[0]}


def demo(folder, output):
    samples = load(folder)
    model = fit(*samples[0])
    output.mkdir(parents=True, exist_ok=False)
    report = dict(checkpoint=CHECKPOINT, deliveries=[])
    for split in (1, 2):
        x, y = samples[split]
        np.testing.assert_array_equal(y, labels(split))
        low, fine = (x[:128, t].reshape(64, 2, 4, 4) for t in (0, 1))
        policy = plan(model, low)
        mask, update = execute(model, policy["dynamic"], lambda rows, j, k: fine[rows, j, k])
        take = MASK[mask]
        expected = np.where(np.stack([take, ~take], 1)[..., None], update[:, None], low).argmax(-1)
        row = dict(split=split, median_plan_us_per_pair=timing(model, x), pairs=64, readings=0,
                   rendered=[], exact=0)
        for i in range(64):
            packets = [instance(y[j], split, j) for j in (2*i, 2*i+1)]
            pred, visits, m = live(model, packets)
            assert mask[i] == m
            np.testing.assert_array_equal(pred, expected[i])
            row["readings"] += len(visits)
            row["exact"] += int((pred == y[2*i:2*i+2]).all(-1).sum())
            if i < 2:
                for j in range(2):
                    num = 4*(split-1)+2*i+j
                    code = pred[j].tolist()
                    text, source = phrase(code)
                    record = render((num, tuple(code), text), output, 480, 12)
                    delivered = audit(output/str(num))
                    assert delivered["decoded"] == code and delivered["valid"]
                    row["rendered"].append(dict(pair=i, job=j, reads=visits, code=code, language=source,
                                                target=y[2*i+j].tolist(), caption=text, media=delivered,
                                                sha256=record[-1]))
        report["deliveries"].append(row)
    return report


if __name__ == "__main__":
    print(json.dumps(demo(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))
