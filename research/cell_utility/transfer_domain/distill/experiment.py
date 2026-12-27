"""Can a single fixed-width head reproduce the exposed assistant-view circuit?"""
from collections import deque
import json
from pathlib import Path
import sys

import numpy as np

from moments import quantize, solve
from prefix import Q, root
from ..freeze import HERE, matrix
from ..plastic import fit, stack
from ..score import decide, extract, read_target, readout
from ..switch import FILES, ORDER, update
from ..visibility import agent_view, check, visible_fit, visible_groups

UNIFORM = np.full(6, 1/6)
CUTOFF = 196
SEED = 24122610


def soft(logits):
    z = np.asarray(logits) / Q
    e = np.exp(z - z.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def key_rows(x):
    check(x.shape[1] == 65 and np.all(x[:, -1] == 1) and np.all((x == 0) | (x == 1)),
          "input schema")
    return np.packbits(x[:, :64].astype(np.uint8), axis=1).view("<u8").ravel().tolist()


def streams(folder, agent, exclude):
    saved = json.loads((HERE / "switch.json").read_bytes())[agent]["blocks"]
    tasks = []
    for variant, pins in FILES.items():
        raw, sha = read_target(folder, agent, pins, "_telecom-workflow_"+variant+"_")
        rows, keys, audit = extract(agent_view(raw))
        roster = sorted(set(keys)-exclude)
        check(sha == saved[variant]["archive"] and root(roster) == saved[variant]["task_set"] and
              len(roster) == 98 and audit["user_invocations"] == 0, "cohort mismatch")
        x, y = matrix(rows)
        names = np.asarray(keys)
        for k in roster:
            m = names == k
            tasks.append((x[m], y[m, 1]))
    return tasks


def initial_batches(folder, keys):
    groups = visible_groups(folder)
    batches = []
    for k in keys:
        if groups[k]:
            x, y = matrix(groups[k])
            batches.append((x, y[:, 1]))
    check(sum(len(y) for _, y in batches) == 741, "initial fit")
    return batches


class Circuit:
    """Fixed readouts. Cache keys are scoped to one model and one training stream."""
    def __init__(self, binary, model):
        self.binary = binary
        self.model = model
        self.cache = {}
        self.calls = 0
        self.heads = np.asarray([model[k] if len(model[k]) == 2 else model[k]*2
                                 for k in ORDER], dtype=np.int64)
        check(self.heads.shape == (6, 2, 2, 65), "policy order")

    def _native(self, x):
        result = np.stack([readout(self.binary, self.model[k], x) for k in ORDER], axis=1)
        self.calls += 6*len(x)
        return result

    def training_scores(self, x):
        # Query teachers only for exact keys absent from the preceding history.
        keys = key_rows(x)
        missing = {}
        for i, k in enumerate(keys):
            if k not in self.cache:
                missing.setdefault(k, i)
        if missing:
            scores = self._native(x[list(missing.values())])
            self.cache.update(zip(missing, scores, strict=True))
        return np.stack([self.cache[k] for k in keys])

    def reference_scores(self, x):
        return self._native(x)

    def merge(self, p):
        role = np.tensordot(p, self.heads, axes=1)
        folded = np.rint(role).astype(np.int64).tolist()
        mean = np.rint(self.heads.mean(axis=(0, 1))).astype(np.int64).tolist()
        return role, folded, [mean]


class History:
    def __init__(self):
        self.g = np.zeros((65, 65), dtype=np.int64)
        self.targets = np.zeros((6, 65, 2))
        self.supervised = np.zeros((65, 2), dtype=np.int64)
        self.window = deque(maxlen=16)

    def add(self, x, y, s):
        check(s.shape == (len(x), 6, 2) and len(y) == len(x), "targets")
        self.g += x.T @ x
        self.supervised += x.T @ np.eye(2, dtype=np.int64)[y]
        self.targets += x.T @ s.transpose(1, 0, 2)
        self.window.append((x, y))

    def project(self, p):
        return solve(self.g, np.tensordot(p, self.targets, axes=1))

    def students(self, p):
        weighted = np.tensordot(p, self.targets, axes=1)
        return dict(student=[quantize(self.project(p))],
                    equal_student=[quantize(self.project(UNIFORM))],
                    hybrid=[quantize(solve(self.g, (self.supervised+weighted)/2))],
                    full_label=[quantize(solve(self.g, self.supervised))],
                    last16=fit(stack(self.window, False), ()),
                    balanced16=fit(stack(self.window, True), ()))

    def verify(self, p, inputs, outputs):
        # Expensive replay of all past targets at the final freeze only.
        x = np.concatenate(inputs)
        s = np.concatenate(outputs)
        rhs = x.T @ (s * p[None, :, None]).sum(axis=1)
        direct = solve(x.T @ x, rhs)
        actual = self.project(p)
        delta = np.max(np.abs(direct-actual))
        rounded = int(np.max(np.abs(np.asarray(quantize(direct))-quantize(actual))))
        check(delta < 1/Q and rounded <= 1, "explicit distillation mismatch")
        return dict(max_abs=float(delta), max_q24=rounded, historical_rows=len(x))


def serve(binary, weights, x):
    return {k: readout(binary, w, x) for k, w in weights.items()}


def evaluate(x, p, z, role, services):
    teacher_outputs = soft(z)
    target = (teacher_outputs * p[None, :, None]).sum(axis=1)
    linear = (z * p[None, :, None]).sum(axis=1)
    composed = np.einsum("ij,ikj->ik", x, role[x[:, 0]])
    check(np.max(np.abs(composed-linear)) < 1e-5, "role fold")
    rounding = np.max(np.abs(services["fold"]-linear), axis=1)
    check(np.all(rounding <= x.sum(axis=1)*.5 + 1e-5), "rounding bound")
    predictions = {k: decide(v) for k, v in services.items()}
    predictions.update(teacher=decide(target), equal_probability=decide(teacher_outputs.mean(axis=1)),
                       top_one=decide(z[:, p.argmax()]), linear=decide(linear))
    class_predictions = np.stack([decide(z[:, j]) for j in range(6)], axis=1)
    return predictions, teacher_outputs, class_predictions, rounding


def task_stats(y, preds):
    counts = np.bincount(y, minlength=2)
    minority = counts[y] == counts.min()
    stats = {}
    for name, pred in preds.items():
        ok = pred == y
        stats[name] = [ok.mean(), ok[minority].mean() if minority.any() else np.nan,
                       (pred == preds["teacher"]).mean(), float(ok.all()), int((pred == -1).sum())]
    return stats


def delta(a, b):
    n = len(a)
    if n == 0:
        return None
    idx = np.random.default_rng(SEED).integers(0, n, size=(5000, n))
    d = a-b
    return dict(mean=float(d.mean()), interval=np.quantile(d[idx].mean(axis=1), [.025, .975]).tolist(),
                win=int((d>0).sum()), tie=int((d==0).sum()), loss=int((d<0).sum()))


def panel(stats, final=False):
    t = {k: np.asarray([v[k] for v in stats]) for k in stats[0]}
    mixed = np.isfinite(t["teacher"][:, 1])
    rows = {}
    for name, v in t.items():
        rows[name] = dict(macro=float(v[:, 0].mean()),
                          minority=float(v[mixed, 1].mean()) if mixed.any() else None,
                          teacher_agreement=float(v[:, 2].mean()), perfect=int(v[:, 3].sum()),
                          ties=int(v[:, 4].sum()))
    out = dict(tasks=len(stats), mixed=int(mixed.sum()), methods=rows)
    if final:
        out["student_minus"] = {
            k: dict(macro=delta(t["student"][:, 0], t[k][:, 0]),
                    minority=delta(t["student"][mixed, 1], t[k][mixed, 1]))
            for k in ("teacher", "equal_student", "top_one", "full_label", "last16", "balanced16")}
        d = out["student_minus"]["teacher"]
        check(mixed.any(), "no mixed tasks")
        out["maintained"] = d["macro"]["mean"] >= -.01 and d["minority"]["mean"] >= -.02
        out["intervals_inside"] = (d["macro"]["interval"][0] >= -.01 and
                                   d["minority"]["interval"][0] >= -.02)
    return out


def work(seed, seen, terminal, train_unique, all_unique, physical, policies):
    u = set(key_rows(seen))
    v = set(key_rows(terminal))
    m, n = len(seen), len(terminal)
    check(all_unique == len(u | v), "distinct workload")
    return dict(initial_rows=seed, train_rows=m, terminal_rows=n, unique_training_with_initial=train_unique,
                unique_training=len(u), unique_terminal=len(v), novel_terminal=len(v-u),
                fresh=dict(teacher=6*(m+n), student=6*(seed+m)+m+n, label=m+n,
                           one_branch_frozen=6*m+n),
                memo=dict(teacher=6*all_unique, student=6*train_unique+m+n, label=m+n),
                compiled_terminal=dict(student=n, teacher=6*n, linear_fold=n, top_one=n,
                                       teacher_allow_all_memo=6*len(v-u)),
                physical=dict(teacher_heads=physical, evaluated_single_or_fold_heads=policies*(m+n)))


def experiment(tasks, seed, model, binary):
    check(len(tasks) == 294, "schedule")
    gate = UNIFORM.copy()
    circuit = Circuit(binary, model)
    history = History()
    inputs, targets, stats, events = [], [], [], []
    for x, y in seed:
        s = soft(circuit.training_scores(x))
        history.add(x, y, s)
        inputs.append(x)
        targets.append(s)
    check(history.students(gate)["full_label"] == model["local"], "initial local fit")
    initial = sum(len(x) for x, _ in seed)
    diffs = []
    for i in range(CUTOFF+1):
        # Every head and the gate are fixed before the next block's inputs.
        models = history.students(gate)
        role, folded, equal = circuit.merge(gate)
        models.update(initial=model["local"], equal_weights=equal, fold=folded)
        events.append(root([gate.tolist(), models]))
        if i == CUTOFF:
            break
        x = tasks[i][0]
        services = serve(binary, models, x)
        z = circuit.training_scores(x)
        predictions, s, candidates, rounding = evaluate(x, gate, z, role, services)
        # First consumption of current labels for any update.
        y = tasks[i][1]
        stats.append(task_stats(y, predictions))
        losses = (candidates != y[:, None]).mean(axis=0)
        gate = update(gate, losses)
        history.add(x, y, s)
        inputs.append(x)
        targets.append(s)
        diffs.append(int((predictions["linear"] != predictions["fold"]).sum()))
    proof = history.verify(gate, inputs, targets)
    train_unique = len(circuit.cache)
    seen = np.concatenate([x for x, _ in tasks[:CUTOFF]])
    terminal = np.concatenate([x for x, _ in tasks[CUTOFF:]])
    # Run the actual frozen student in a separate Rust process, given only one
    # head and input rows. Neither the labels nor other heads are in that packet.
    student = readout(binary, models["student"], terminal)
    controls = serve(binary, {k:v for k, v in models.items() if k != "student"}, terminal)
    z = circuit.reference_scores(terminal)
    preds, _, _, rounding = evaluate(terminal, gate, z, role, dict(student=student, **controls))
    cursor = 0
    for x, y in tasks[CUTOFF:]:
        end = cursor + len(x)
        stats.append(task_stats(y, {k:v[cursor:end] for k, v in preds.items()}))
        cursor = end
    check(cursor == len(terminal) and circuit.calls == 6*(train_unique+len(terminal)), "coverage")
    all_unique = len(set(key_rows(seen)) | set(key_rows(terminal)))
    return dict(history=panel(stats[:CUTOFF]), final=panel(stats[CUTOFF:], final=True),
                by_variant={name:panel(stats[i*98:(i+1)*98]) for i,name in enumerate(FILES)},
                freeze=dict(gate=gate.tolist(), models={k:root(v) for k,v in models.items()},
                            trajectory=root(events), student_scores=root(student.tolist()), proof=proof),
                fold=dict(history_flips=sum(diffs), max_abs_q24=float(rounding.max()),
                          terminal_flips=int((preds["fold"] != preds["linear"]).sum()),
                          differs_from_soft=int((preds["fold"] != preds["teacher"]).sum())),
                cost=work(initial, seen, terminal, train_unique, all_unique, circuit.calls, len(models)))


def run(folder, source_file, binary):
    source = json.loads(Path(source_file).read_bytes())
    fit = visible_fit(folder, source)
    check(root(fit) == json.loads((HERE / "visible_stream.json").read_bytes())["model"], "model drift")
    keys = fit["keys"][:16]
    seed = initial_batches(folder, keys)
    results = {}
    for agent in ("o4", "gpt"):
        tasks = streams(folder, agent, set(keys))
        results[agent] = experiment(tasks, seed, fit["models"]["16"], binary)
    return dict(model=root(fit), teacher_order=list(ORDER), streams=results,
                maintained=all(r["final"]["maintained"] for r in results.values()),
                intervals_inside=all(r["final"]["intervals_inside"] for r in results.values()))


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":"), allow_nan=False))
