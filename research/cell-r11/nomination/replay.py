"""Instrument only the nominate call of a private in-memory copy of evolve.series."""
import collections
import csv
from fractions import Fraction
import gzip
import hashlib
import json
import os
import sys
from types import FunctionType

from kern import HERE, digest

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
SRC = HERE.parent / "evolution"
PINS = {
    "evolve.py": "1510ac5c0ec8438ed780a6f2468ea0b8c5f87f7c179cc8c6f9e2b3a18e203b0a",
    "../circuit/online.py": "38f23767e64c5315b9ad78e58d54a599a9a3da4c663c9a4a1db0757a373d1ea6",
    "../circuit/adapt.py": "d1e2fe735916d5d25274de4e5d8069ff2f05b77fec3cb9036b649c2986812572",
    "Weekly.csv": "a67d133774fe02df1a4cf8b10d789d52f1f05f305dd3094c5c18c18594a75765",
    "Daily.csv": "e73fc01418f9030af529346dc8fc9b898d3bac47369410621324b06e303f5907",
    "Weekly.json.gz": "493a49c769bcb15e260cc8908ca5d372efc7d4425cdec27894f19deabb30053b",
    "Daily.json.gz": "a9caf3e345030c3b0710dec5303a7283a8569abdc98d4bd9003f148ccf67c2af",
    "tests.csv": "f5c58a83d986e366cf42cd5461d2539082e153cdd40c08503123ffc311b9ffbb",
}
assert all(digest(SRC / p) == sha for p, sha in PINS.items())
sys.path.insert(0, str(SRC))
import evolve as e
from evolve import np

ROLES = ("inherited", "reset_worker", "direct")
MARK = collections.namedtuple("Mark", "prev old exact ties margin numerator denom")
TRACE = collections.namedtuple("Trace", "row marks actions parents candidates")
FIELDS = ["frequency", "series", "window", "population", "original_incumbent",
          "original", "exact_given_original_path", "exact_incumbent", "float_given_exact_path",
          "exact", "top_ties_original", "old_minus_exact_float", "top_numerator", "denominator",
          "parent_changed", "worker_changed", "actions_changed", "net_hits"]


class Credit:
    def __init__(self, f):
        self.f = f
        self.history = []
        self.d = 1
        self.num = [0] * 16
        self.rational = [Fraction(0)] * 16
        self.uniform = Fraction(0)

    def update(self, n, raw, base):
        assert len(self.history) < 6 and 1 <= n <= 240
        assert len(raw) == 16 and 0 <= base <= n and all(0 <= h <= n for h in raw)
        self.history.append((n, raw, base))
        self.num = [self.f["accumulate"](v, self.d, h, n) for v, h in zip(self.num, raw)]
        self.d *= n
        self.rational = [r + Fraction(h - base, n) for r, h in zip(self.rational, raw)]
        self.uniform += Fraction(base, n)
        assert all(Fraction(u, self.d) == v + self.uniform for u, v in zip(self.num, self.rational))

    def inspect(self, a, scores, local):
        assert len(scores) == len(self.history)
        if not scores:
            assert a == 0
            return MARK(a, 0, 0, 0, 0.0, 0, 1)
        n, raw, base = self.history[-1]
        # Check the floating input from evolve.py without using it to compute an integer.
        assert np.array_equal(scores[-1], np.array(raw) / n - base/n)
        old = int(e.nominate(a, scores, local))
        pool = [a] + ([a ^ b for b in (1, 2, 4, 8)] if local else [b for b in range(16) if b != a])
        if a & 8:
            ratios = [Fraction(h - base, n) for h in raw]
            z, d = raw, n
            matrix = scores[-1]
        else:
            ratios = self.rational
            z, d = self.num, self.d
            matrix = np.mean(scores, axis=0)
        # Equal weighting of windows, so scaling all sums by 1/j cancels.
        sel = self.f["choose" + str(len(pool))](*(z[i] for i in pool))
        assert 0 <= sel < len(pool)
        native = pool[sel]
        exact = max(pool, key=ratios.__getitem__)
        assert native == exact
        ties = sum(ratios[i] == ratios[exact] for i in pool)
        diff = float(matrix[old] - matrix[exact])
        if old != exact:
            # Record a tie-resolution discrepancy, never silently conflate a rank inversion.
            assert ratios[old] == ratios[exact] and ties > 1 and diff > 0
            assert not (a & 8)
        return MARK(a, old, native, ties, diff, z[exact], d)


def instrument(windows, f, native):
    book = [Credit(f) for _ in ROLES]
    marks = []
    def nominate(a, scores, local):
        k = len(marks)
        assert local == (k != 2)
        mark = book[k].inspect(int(a), scores, local)
        marks.append(mark)
        return mark.exact if native else mark.old
    fn = FunctionType(e.series.__code__, dict(e.series.__globals__, nominate=nominate))
    gen = fn(windows)
    trace = []
    for j, row in enumerate(gen):
        assert len(marks) == 3
        state = gen.gi_frame.f_locals
        actions = state["yhat"]
        y = state["y"]
        n = len(y)
        assert n == row[1] and row[0] == j + 1
        assert np.array_equal(y, np.frombuffer(bytes.fromhex(windows[j][1]), dtype="u1")[windows[j][0]:] >> 7)
        assert (actions == y).sum(1).tolist() == row[13:21]
        assert (actions != actions[0]).sum(1).tolist() == row[5:13]
        assert row[2:5] == [(m.exact if native else m.old) for m in marks]
        for k, role in enumerate(ROLES):
            siblings = state["siblings"][k]
            assert np.array_equal(actions[e.NAMES.index(role)], siblings[row[2+k]])
            assert marks[k].prev == (trace[-1].row[2+k] if trace else 0)
            book[k].update(n, (siblings == y).sum(1).tolist(), int((actions[5] == y).sum()))
        # reset_worker explicitly ignores the stored previous candidate.
        parents = (state["parents"][0], e.ROOT, state["parents"][2])
        trace.append(TRACE(row, tuple(marks), actions, parents, tuple(state["candidates"])))
        marks.clear()
    assert len(trace) == len(windows) == 6
    return trace


def panel(name, f, tmp, changed):
    with (SRC / (name + ".csv")).open() as fp:
        header, *original = list(csv.reader(fp))
    stat = {role: collections.Counter() for role in ROLES}
    out, old = [], []
    actions = {}
    for key in e.NAMES[:8]:
        actions[key] = collections.Counter()
    old_hash, new_hash = hashlib.sha256(), hashlib.sha256()
    data = json.loads(gzip.decompress((SRC / (name + ".json.gz")).read_bytes()))
    for sid, _, _, windows in data:
        floating = instrument(windows, f, False)
        native = instrument(windows, f, True)
        diverged = [False] * 3
        for before, after in zip(floating, native, strict=True):
            j, n = before.row[:2]
            assert original[len(old)] == [sid] + list(map(str, before.row))
            assert before.row[:2] == after.row[:2] and before.row[21:] == after.row[21:]
            old.append([sid, *before.row])
            out.append([sid, *after.row])
            old_hash.update(before.actions.astype("u1").tobytes())
            new_hash.update(after.actions.astype("u1").tobytes())
            for ix, key in enumerate(e.NAMES[:8]):
                change = int(np.count_nonzero(before.actions[ix] != after.actions[ix]))
                net = after.row[13 + ix] - before.row[13 + ix]
                actions[key].update(dict(changed_points=change, changed_windows=int(change > 0),
                                         net_hits=net, old_hits=before.row[13 + ix],
                                         exact_hits=after.row[13 + ix]))
            for k, role in enumerate(ROLES):
                stats = stat[role]
                ix = e.NAMES.index(role)
                left, right = before.marks[k], after.marks[k]
                p = not np.array_equal(before.parents[k], after.parents[k])
                c = not np.array_equal(before.candidates[k], after.candidates[k])
                a = int(np.count_nonzero(before.actions[ix] != after.actions[ix]))
                delta = after.row[13 + ix] - before.row[13 + ix]
                diff = left.old != right.exact
                fault = left.old != left.exact
                stats.update(dict(nominations=int(j > 1), old_recent=int(left.prev & 8 != 0),
                                  exact_recent=int(right.prev & 8 != 0),
                                  original_ties=int(left.ties > 1), exact_ties=int(right.ties > 1),
                                  float_tie_break=int(fault),
                                  float_tie_break_exact_path=int(right.old != right.exact),
                                  author_changed=int(diff), propagation_only=int(diff and not fault),
                                  divergent_series=int(diff and not diverged[k]),
                                  parent_changed=int(p), worker_changed=int(c),
                                  actions_changed=a, hit_difference=delta))
                if not diverged[k]:
                    assert not p and left == right
                diverged[k] |= diff
                if diff or p or c or a or fault or right.old != right.exact:
                    changed.writerow([name, sid, j, role, left.prev, left.old, left.exact,
                                      right.prev, right.old, right.exact, left.ties, left.margin,
                                      left.numerator, left.denom, int(p), int(c), a, delta])
    assert len(out) == len(old) == len(original)
    with (tmp / (name + ".exact.csv")).open("w", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(out)
    return dict(series=len(data), windows=len(out), points=sum(r[2] for r in out),
                authors=stat, actions=actions, float_actions_sha256=old_hash.hexdigest(),
                exact_actions_sha256=new_hash.hexdigest()), old, out
