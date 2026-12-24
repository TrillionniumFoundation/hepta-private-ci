"""Replay the exposed assistant stream in one persistent Rust process."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

from prefix import root
from ..adapt import blocks, update
from ..freeze import HERE, matrix
from ..score import extract, read_target
from ..switch import FILES, ORDER, panel, route
from ..visibility import agent_view, check, visible_fit, visible_groups

IDS = np.asarray([[0, 1, 2, 3, 5, 7], [0, 1, 2, 4, 6, 7]])
ARMS = ("Single", "Split", "Both", "Serve", "Six", "Eight", "Cycle", "CycleEight")
MODES = ("Cache", "Wide", "Narrow")
PAIRS = (("Both", "Split"), ("Six", "Serve"), ("Eight", "Serve"),
         ("CycleEight", "Cycle"), ("Split", "Single"))
CHUNKS = (1, 256)


def encode(x):
    check(x.shape[1] == 65 and np.all(x[:, -1] == 1) and np.all((x == 0) | (x == 1)),
          "non-binary prefix")
    return np.packbits(x[:, :64].astype(np.uint8), axis=1, bitorder="little").view("<u8").reshape(-1)


def reference(x, y, weights):
    """All eight Q24 outputs, including off-role heads, and the six actual errors."""
    check(weights.shape == (8, 2, 65) and np.all(np.abs(weights) <= (8 << 24)), "Q24 schema")
    logits = (x @ weights.reshape(16, 65).T).reshape(len(x), 8, 2)
    selected = logits[np.arange(len(x))[:, None], IDS[x[:, 0]]]
    d = selected[:, :, 1] - selected[:, :, 0]
    pred = np.where(d == 0, -1, d > 0)
    return logits, (pred != y[:, None]).sum(axis=0)


def package(folder, source):
    fitted = visible_fit(folder, source)
    published = json.loads((HERE / "visible_stream.json").read_bytes())
    check(root(fitted) == published["model"], "filtered model changed")
    model = fitted["models"]["16"]
    check(tuple(len(model[k]) for k in ORDER) == (1, 1, 1, 2, 2, 1), "arm order")
    weights = np.asarray([w for k in ORDER for w in model[k]], dtype=np.int64)
    exclude = set(fitted["keys"][:16])
    original = json.loads((HERE / "switch.json").read_bytes())
    choices, errors, tasks = [], [], []
    audit = {}
    for teacher in ("o4", "gpt"):
        origin = len(tasks)
        digests = {}
        for variant, pins in FILES.items():
            raw, sha = read_target(folder, teacher, pins, "_telecom-workflow_" + variant + "_")
            rows, names, counts = extract(agent_view(raw))
            keep = sorted(set(names) - exclude)
            baseline = original[teacher]["blocks"][variant]
            check(counts["user_invocations"] == 0 and len(keep) == 98 and
                  root(keep) == baseline["task_set"] and sha == baseline["archive"], "workload drift")
            x, labels = matrix(rows)
            y = labels[:, 1]
            digests[variant] = sha
            keys = np.asarray(names)
            start = len(tasks)
            for key in keep:
                mask = keys == key
                xv, yv = x[mask], y[mask]
                exact, err = reference(xv, yv, weights)
                tasks.append(dict(reset=len(tasks) == origin, bits=encode(xv).tolist(),
                                  labels=yv.tolist(), exact=exact.tolist()))
                errors.append(err.tolist())
            check(sum(len(t["bits"]) for t in tasks[start:]) ==
                  published[teacher]["inputs"][variant]["evaluated"], "coverage")
        lengths = np.array([len(t["bits"]) for t in tasks[origin:]])
        loss = np.asarray(errors[origin:]) / lengths[:, None]
        metrics = panel(loss)
        prior = published[teacher]["gate"]
        check(metrics["fixed"] == prior["fixed"] and metrics["top_one"] == prior["top_one"],
              "stored metrics disagree")
        pick = route(loss).argmax(1)
        choices.extend(pick.tolist())
        audit[teacher] = dict(archives=digests, rows=int(lengths.sum()), tasks=len(pick),
                              choices=np.bincount(pick, minlength=6).tolist(),
                              policy_switches=int((pick[1:] != pick[:-1]).sum()),
                              fixed=metrics["fixed"], top_one=metrics["top_one"])
    packet = dict(encoder=root(["binary-visible-actions", 1]), weights=weights.tolist(), tasks=tasks)
    meta = dict(model=root(fitted), source=root(source), order=list(ORDER), audit=audit,
                rows=sum(len(t["bits"]) for t in tasks), tasks=len(tasks))
    return packet, meta, choices, errors


def refit_ns(folder, source, expected):
    grouped = visible_groups(folder)
    pieces = [blocks(grouped[k]) for k in sorted(grouped)[:16]]
    total = sum(pieces)
    samples = []
    for i in range(8):
        start = perf_counter_ns()
        for _ in range(64):
            model = update(total, source)
        elapsed = perf_counter_ns() - start
        check([w for k in ORDER for w in model[k]] == expected, "refit changed existing model")
        if i:
            samples.append(elapsed / 64)
    return dict(rows=int(total[:, -1, 64].sum()), solve_ns=samples)


def invoke(packet, binary):
    raw = json.dumps(packet, separators=(",", ":"), allow_nan=False).encode()
    output = subprocess.run([str(Path(binary).resolve())], input=raw, stdout=subprocess.PIPE, check=True)
    return json.loads(output.stdout), dict(packet_bytes=len(raw), packet_sha256=hashlib.sha256(raw).hexdigest(),
                                          executable=hashlib.sha256(Path(binary).read_bytes()).hexdigest())


def verify_paths(packet, picks, observed):
    n = sum(len(t["bits"]) for t in packet["tasks"])
    expected = {k: [] for k in ("Single", "Split", "Serve", "Cycle")}
    boundaries = set()
    for t, pick in zip(packet["tasks"], picks, strict=True):
        if t["reset"]:
            boundaries.add(len(expected["Single"]))
        for bits in t["bits"]:
            expected["Single"].append(2)
            expected["Split"].append(5 + (bits & 1))
            expected["Serve"].append(int(IDS[bits & 1, pick]))
            expected["Cycle"].append(len(expected["Cycle"]) % 8)
    check(set(observed) == set(ARMS), "unrecognized arm")
    same = dict(Both="Split", Six="Serve", Eight="Serve", CycleEight="Cycle")
    for name, calls in zip(ARMS, [1, 1, 2, 1, 6, 8, 1, 8], strict=True):
        seq = expected[same.get(name, name)]
        switches = sum(i not in boundaries and seq[i] != seq[i-1] for i in range(n))
        counts = np.bincount(seq, minlength=8).tolist()
        check(observed[name] == dict(switches=switches, calls=calls, visits=counts),
              "wrong physical selection")


def run(folder, source_file, binary):
    source = json.loads(Path(source_file).read_bytes())
    packet, meta, picks, errors = package(folder, source)
    fit = refit_ns(folder, source, packet["weights"])
    result, receipt = invoke(packet, binary)
    check(result.pop("choices") == picks and result.pop("errors") == errors, "feedback mismatch")
    verify_paths(packet, picks, result["paths"])
    check(len(result["rounds"]) == 7 and all(len(r) == 99 for r in result["rounds"]), "missing run")
    return dict(meta=meta, receipt=receipt, fit=fit, python=platform.python_version(),
                numpy=np.__version__, machine=platform.machine(), os=platform.system(),
                reference=root([picks, errors]), **result)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":"), allow_nan=False))
