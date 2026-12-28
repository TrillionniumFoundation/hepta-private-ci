"""Public archive benchmark. All versions freeze before opening the scoring panel."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

from ..policy import Inputs, PINS, Panel, fit, load, packet
from ..selector import N as TRIALS, RIDGE, check, decode
from ..study import task_scores
from ..scaling.optimize import full
from ..scaling.study import interval, shard
from .actor import execute
from .fields import INDEX, N, SLOTS, bucket, narrow, quantized
from .protocols import MODES, TREE, central, direct, fixed, previous, priors
from .version import Traffic


ARMS = (*MODES, "solo", "calibrated", "refit")
VERSIONS = ("start80", "repeat80", "extra81", "all92")


def reachable(panel):
    check((INDEX[panel.inputs.bins] >= 0).all(), "illegal context")
    return panel


def omit_last(panel):
    p = panel.inputs
    keep = p.task < p.n - 1
    check(p.n >= 2 and keep.any() and not keep.all(), "reserve one task")
    x = Inputs(tuple(p.raw[k] for k in np.flatnonzero(keep)), p.bins[keep],
               p.task[keep], p.n-1)
    return Panel(x, panel.y[keep])


def versioned(training, stage):
    check(0 <= stage < len(VERSIONS), "version")
    result = []
    for r in range(4):
        for base, validation in training:
            panel = reachable(shard(base, 4, r))
            if stage < 2 or (stage == 2 and len(result) >= 4):
                panel = omit_last(panel)
            result.append((panel, reachable(shard(validation, 4, r))))
    check(len(result) == N, "cohort size")
    return result


@dataclass(frozen=True)
class Frozen:
    models: tuple
    refitted: tuple
    packets: tuple
    received: np.ndarray

    def predict(self, i, inputs):
        slots = INDEX[inputs.bins]
        check((slots >= 0).all(), "unreachable context")
        model = self.models[i]
        q, s = model.predict(inputs)
        delta = (self.received[i] - model.prior[SLOTS])[:, slots].T
        values = np.column_stack((q[:, None] + s[:, None] * delta,
                                  self.refitted[i].predict(inputs)[0]))
        check(values.shape == (len(q), len(ARMS)) and
              (values >= -1e-12).all() and (values <= 1 + 1e-12).all(), "forecast")
        return values


def freeze(rows, links):
    models = tuple(fit(x) for x, _ in rows)
    refitted = tuple(fit(*pair) for pair in rows)
    packets = tuple(packet(m, pair[1]) for m, pair in zip(models, rows, strict=True))
    wide = list(map(decode, packets))
    local = list(map(narrow, wide))
    values, summary = {}, {}
    for name in MODES:
        if name == "direct":
            result, data = direct(local, links[name])
        elif name in TREE or name == "star":
            result, data = fixed(local, name, links[name])
        elif name.startswith("central"):
            result, data = central(local, int(name[7:]), links[name])
        else:
            check(name == "previous", "protocol")
            result, data = previous(wide)
        values[name], summary[name] = result, data
    p, u, b = map(np.stack, zip(*local, strict=True))
    values["solo"] = p
    values["calibrated"] = np.clip(p + u / (b + RIDGE), 0., 1.)
    error = float(np.abs(priors(full(wide))[:, SLOTS] - values["direct"]).max())
    check(error < 1e-7, "32-slot reduction")
    check(np.array_equal(values["star"], values["tree6"]), "star/tree disagreement")
    check(np.abs(values["central16"] - values["direct"]).max() <= 1 / 131070 + 1e-12,
          "central precision")
    for name in ARMS[len(MODES):]:
        summary[name] = dict(wire=dict(frames=0, cold=0, bytes=0))
    table = np.stack([values[k] for k in ARMS[:-1]], axis=1)
    return Frozen(models, refitted, packets, table), dict(
        protocols=summary, tasks=sum(pair[0].inputs.n for pair in rows[::4]),
        actions=sum(len(pair[0].y) for pair in rows), max_slot_error=error,
        active_validation_slots=int(np.count_nonzero(b)), star_equal=True)


def changed(before, after):
    def slots(frame):
        return frame.received[:, ARMS.index("solo")]
    p, q = slots(before), slots(after)
    def precision(bits):
        return int(sum(np.count_nonzero(quantized(x, bits) != quantized(y, bits))
                       for x, y in zip(p, q, strict=True)))
    return dict(priors=int((p != q).any(axis=1).sum()), slots=int((p != q).sum()),
                quantized_slots={str(bits): precision(bits) for bits in (4, 6, 8)},
                changed_buckets=sum(bucket(x, 8) != bucket(y, 8) for x, y in zip(p, q, strict=True)),
                packets=sum(x != y for x, y in zip(before.packets, after.packets, strict=True)))


def score(policy, tests):
    domains = {}
    for d, key in enumerate(PINS):
        trials = []
        for j in range(4*d, 4*d+4):
            (test,) = tests[j]
            outcomes = []
            for i in range(j, N, TRIALS):
                forecasts = policy.predict(i, test.inputs)
                alternate = Panel(test.inputs, 1 - test.y)
                check(np.array_equal(forecasts, policy.predict(i, alternate.inputs)), "label dependency")
                outcomes.append(task_scores(test.inputs, test.y, forecasts))
            trials.append(np.stack(outcomes).mean(axis=0))
        average = np.stack(trials).mean(axis=0)
        check(np.isfinite(average).all(), "empty score task")
        metrics = {}
        for k, name in enumerate(ARMS):
            loss, hit = average[:, k].mean(axis=0)
            delta = average[:, k] - average[:, 0]
            metrics[name] = dict(brier=float(loss), hit=float(hit),
                                 within=bool(delta[:, 0].mean() <= .001 and
                                             delta[:, 1].mean() >= -.005))
        domains[key] = dict(tasks=len(average), metrics=metrics,
                            tree6_vs_direct=interval(average[:, 1] - average[:, 0]))
    return domains


def run(repo):
    training, _ = load(repo, "fit")
    links = {k: Traffic() for k in MODES if k != "previous"}
    frozen, stats, snapshots = {}, {}, []
    last = None
    for stage, name in enumerate(VERSIONS):
        model, report = freeze(versioned(training, stage), links)
        if last:
            report["changes"] = changed(last, model)
        frozen[name], stats[name] = model, report
        snapshots.append((model.packets, model.received[:, 1], report["protocols"]["tree6"]["wire"]))
        last = model
    check(np.array_equal(frozen["start80"].received, frozen["repeat80"].received), "version replay")
    ipc = execute(snapshots)
    del training
    tests, _ = load(repo, "score")
    scores = {k: score(frozen[k], tests) for k in VERSIONS}
    check(scores["start80"] == scores["repeat80"], "replay changed scores")
    comparison = json.loads(Path(__file__).parents[1].joinpath("scaling/results.json").read_text())
    prior = comparison["scores"]["fixed48"]
    final = scores["all92"]
    error = max(abs(final[key]["metrics"][new][metric] - prior[key]["metrics"][old][metric])
                for key in PINS for new, old in (("direct", "full"), ("previous", "g16"),
                                                ("solo", "solo"), ("refit", "refit"))
                for metric in ("brier", "hit"))
    check(error < 1e-7, "different end panel")
    rows = {}
    for mode in ARMS:
        wire = [stats[v]["protocols"][mode]["wire"] for v in VERSIONS]
        rows[mode] = dict(final_cold=wire[-1]["cold"], four_cold=sum(x["cold"] for x in wire),
                          four_actual=sum(x["bytes"] for x in wire),
                          failed_domains=[d for d in PINS if not final[d]["metrics"][mode]["within"]])
    cost = rows["tree6"]["final_cold"]
    cheaper = {k: cost < rows[k]["final_cold"] for k in ("central16", "central8", "previous", "star")}
    return dict(stages=stats, pipe=ipc, scores=scores, totals=rows,
                primary_cheaper=cheaper, earlier_study_error=error,
                passes=not rows["tree6"]["failed_domains"] and cheaper["central16"] and cheaper["previous"])


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
