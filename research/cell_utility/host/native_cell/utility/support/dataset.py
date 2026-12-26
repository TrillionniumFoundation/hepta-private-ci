"""Approved numerical replay. No content features or cross-trial local history."""
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from host import LEARN, SHADOW
from prefix import ACTIONS, Prefix, read, split, task_root
from stream_owner import require
from ..reader import catalog
from ..replay import enroll
from ..windows import window

TEACHERS = ("gpt","claude","o4")
FINE = 5*5*5*2


class Approval:
    """Width uses the host's existing visible batch count, subject to extra explicit approval."""

    def __init__(self, owner, *, width=False, feedback=False):
        require(width is True and feedback is True, "separate visible-width and feedback consent")
        self.owner = owner
        self.sources = {k:enroll(owner, LEARN) for k in TEACHERS}
        self.readers = [enroll(owner, SHADOW) for _ in range(2)]
        self.local = [enroll(owner, LEARN, grant[0], native=False) for grant in self.readers]
        self.epoch = self.owner._epoch()

    def check(self):
        with self.owner.host._transaction():
            for key in self.sources.values():
                self.owner._authorize(key, LEARN)
            for grant, lease in zip(self.readers, self.local, strict=True):
                self.owner._authorize(grant, SHADOW)
                self.owner._base(grant[0], lease, LEARN)
            require(self.epoch == self.owner._epoch(), "approval change")

    def close(self):
        require(self.owner.revoke(self.readers[0][2]) == 1, "withdraw")
        try:
            self.check()
        except PermissionError:
            pass
        else:
            raise ValueError("released after withdrawal")
        for grant in (*self.sources.values(), *self.readers):
            self.owner.host.withdraw(grant[0])
        require(self.owner.db.execute("SELECT count(*) FROM leases").fetchone()[0] == 0, "lease cleanup")


def windows(messages, report):
    starts = [i for i, m in enumerate(messages) if m["role"] == "user"]
    for i,j in zip(starts, starts[1:]+[len(messages)]):
        clipped = window(messages[i:j])
        if clipped is None:
            report["dropped"] += 1
            continue
        batches = tuple(len(m["tool_calls"]) for m in messages[i:j] if m["role"] == "assistant"
                        and m.get("tool_calls"))
        require(tuple(min(b,2) for b in batches) == clipped, "projection mismatch")
        report["windows"] += 1
        report["decisions"] += len(batches)+1
        report["parallel"] += sum(b>1 for b in batches)
        yield batches


def keys(before):
    depth = len(before)
    previous = before[-1] if depth else 0
    state = 0 if not depth else min(previous, 2)+2*int(depth > 1)
    length = min(depth,3)+int(depth >= 5)
    prior = int(any(v > 1 for v in before[:-1]))
    fine = ((state*5+length)*5+min(previous,4))*2+prior
    return state, fine


def episode(windows, alias, key, history=None):
    # A trial is the largest boundary within which earlier windows are visible.
    local = np.zeros((5,2), dtype=np.int64)
    for batches in windows:
        prefix = Prefix()
        delta = np.zeros_like(local)
        for i, count in enumerate((*batches,0)):
            before = batches[:i]
            state, fine = keys(before)
            x = (*prefix.before("tool" if i else "user"),1)
            y = int(count > 0)
            if history is not None and state in (2,4):
                history[before][y] += 1
            yield (state, fine, x, y, key, *local[state])
            delta[state, y] += 1
            prefix.observe_action(alias if count else 0, count > 1)
        local += delta


@dataclass
class Rows:
    state: np.ndarray
    fine: np.ndarray
    x: np.ndarray
    y: np.ndarray
    task: np.ndarray
    no: np.ndarray
    yes: np.ndarray

    @classmethod
    def pack(cls, data):
        require(bool(data), "empty partition")
        return cls(*(np.asarray(col, dtype=np.int64) for col in zip(*data)))

    @property
    def parallel(self):
        return (self.state == 2) | (self.state == 4)


def load(archive, domain, teacher, permit, *, test=False, roster=None):
    permit.check()
    require(not test or teacher == "gpt", "GPT target only")
    tasks, epochs = read(archive, domain, teacher)
    require(roster is None or tasks == roster, "roster")
    train, held = split(tasks)
    require(not set(train).intersection(held), "task overlap")
    selected = held if test else train
    groups, history, rows = defaultdict(list), defaultdict(Counter), defaultdict(list)
    report = Counter(tasks=len(selected))
    for record in epochs:
        groups[task_root(domain, record["task_id"])].append(record)
    alias = ACTIONS[domain].index(next(iter(catalog(domain).values())))
    for i, task in enumerate(selected):
        trials = sorted(groups[task], key=lambda r:r["trial"])
        require(len(trials) == 4, "trial count")
        for j, trial in enumerate(trials):
            key = j%2 if test else (i%2, j%2)
            valid = windows(trial["messages"], report)
            rows[key].extend(episode(valid, alias, i, history if test else None))
    permit.check()
    arrays = {key:Rows.pack(values) for key, values in rows.items()}
    require(sum(len(v.y) for v in arrays.values()) == report["decisions"], "partial records")
    return tasks, arrays, dict(report), history


def ambiguity(history):
    coarse, detail, exact = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for trajectory, counts in history.items():
        state, fine = keys(trajectory)
        coarse[state].update(counts)
        detail[fine].update(counts)
        exact[trajectory].update(counts)
    def conflicts(groups):
        return dict(groups=len(groups), mixed=sum(min(c[0],c[1]) > 0 for c in groups.values()),
                    minimum_errors=sum(min(c[0],c[1]) for c in groups.values()))
    first = {str(k[0]):[v[0],v[1]] for k,v in sorted(history.items()) if len(k) == 1 and sum(v.values()) >= 3}
    return dict(five=conflicts(coarse), structural=conflicts(detail), all_widths=conflicts(exact),
                first_batch_reply_call_counts=first)
