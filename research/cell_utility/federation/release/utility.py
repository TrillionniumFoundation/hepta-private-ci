"""A finite correct-path cache. A first wrong decision is terminal in student.retail."""
from collections import Counter
from pathlib import Path

import numpy as np

from prefix import Q, root
from student.evaluate import act, native_actions, summarize
from student.features import encode, tasks
from student.fit import winner
from student.retail import Episode, LABELS, WRITES, check, source_tools
from ..register import panel


class Proxy:
    def __init__(self, repo):
        self.tools, self.db = source_tools(repo)
        self.cases = list(tasks(self.db, panel(self.db, repo, "A"), "A"))
        self.db_id = root(self.db.model_dump())
        cache = Counter()
        for task in self.cases:
            episode = Episode(self.tools, self.db, task)
            path = []
            for _ in range(3):
                x, target = encode(episode.observe()), episode.target()
                path.append((x + (1,), target))
                end = episode.step(target)
            check(end == "complete", "invalid reference path")
            cache[(tuple(path), episode.effects)] += 1
        self.counts = np.array(list(cache.values()), dtype=np.int64)
        self.effects = np.array([effects for _, effects in cache], dtype=np.int64)
        self.inputs = np.array([[x for x, _ in path] for path, _ in cache], dtype=np.int64)
        self.targets = np.array([[y for _, y in path] for path, _ in cache], dtype=np.int64)
        self.attempts = len(self.cases)
        self.eligible = int(self.counts @ self.effects)
        check(self.attempts == 2156 and self.eligible == 376 and
              root(self.db.model_dump()) == self.db_id, "inventory")

    def score(self, heads):
        # Only the first mismatch counts. Later states cannot affect an earlier decision.
        active = np.ones(len(self.counts), dtype=bool)
        proposals, violations = 0, 0
        for stage in range(3):
            indices = np.flatnonzero(active)
            x = self.inputs[indices, stage]
            logits = x @ np.asarray(heads[stage], dtype=np.int64).T
            invalid = np.any(np.abs(logits) > 8 * Q, axis=1)
            violations += int(self.counts[indices[invalid]].sum())
            y = logits.argmax(axis=1)
            y[(logits == logits.max(axis=1, keepdims=True)).sum(axis=1) != 1] = -1
            wrong = y != self.targets[indices, stage]
            proposals += int(self.counts[indices[wrong & np.isin(y, WRITES)]].sum())
            active[indices[wrong]] = False
        return dict(out_of_range=violations, completed=int(self.counts[active].sum()),
                    approved=int(self.counts[active] @ self.effects[active]), wrong_proposals=proposals)

    def verify(self, heads, binary):
        source = Path(__file__).resolve().parents[2] / "student/features.py"
        identity = root(["closed-loop-v1", list(LABELS), source.read_text()])

        def choose(views, stage):
            if binary is None:
                w = np.asarray(heads[stage], dtype=np.int64)
                return [winner(w @ np.asarray(encode(v) + (1,), dtype=np.int64)) for v in views]
            return native_actions(binary, heads, [encode(v) for v in views], stage, identity)

        records = act(self.tools, self.db, self.cases, choose)
        result, _ = summarize(records)
        measured = dict(completed=result["terminal"].get("complete", 0),
                        approved=result["approved"]["completed"], wrong_proposals=result["wrong_write_proposals"])
        cached = self.score(heads)
        outside = cached.pop("out_of_range")
        check(measured == cached and (binary is None or outside == 0)
              and root(self.db.model_dump()) == self.db_id, "cache or terminal mismatch")
        return dict(counts=measured, issued_actions=result["issued_actions"],
                    trajectory=result["trajectory_root"])
