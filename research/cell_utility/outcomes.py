"""Retrospective, within-task outcome ranking. Never executes an action."""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from prefix import DOMAINS, project, read, root, split, task_root

LOCK = "ec5b241dd7014e63ede94402e15501a33eb94ef732fc3599317bbd9d1891785d"


def observations(archive, d, teacher):
    tasks, episodes = read(archive, d, teacher)
    selected = set(split(tasks)[int(teacher == "o4")])
    for ep in episodes:
        task = task_root(d, ep["task_id"])
        if task not in selected:
            continue
        # Strip terminal information before constructing scoring inputs.
        proxy = dict(messages=ep["messages"], task_id=ep["task_id"], trial=ep["trial"],
                     reward_info={"reward": 0})
        steps = list(project(d, teacher, proxy))
        if not steps or ep["reward_info"]["reward"] not in (0, 1):
            raise ValueError("unsupported episode")
        x = np.asarray([s.x for s in steps], dtype=np.int64)
        y = np.asarray([s.y for s in steps], dtype=np.int64)
        yield task, x, y, int(ep["reward_info"]["reward"])


def features(x, y):
    if x.shape != (len(y), 64) or not len(y) or y.min() < 0 or y.max() >= 16:
        raise ValueError("profile")
    return np.r_[x.mean(axis=0), np.bincount(y, minlength=16) / len(y), len(y) / 32, 1.]


def fit(records):
    x = np.stack([features(a, b) for _, a, b, _ in records])
    y = np.array([r for *_, r in records])
    gram = x.T @ x + 4 * np.eye(x.shape[1])
    rhs = x.T @ y
    w = np.linalg.solve(gram, rhs)
    if not np.allclose(gram @ w, rhs, rtol=0., atol=1e-9):
        raise ValueError("critic residual")
    return w


def score(x, y, heads, critic):
    design = np.column_stack([x, np.ones(len(y), dtype=np.int64)])
    logits = {k: design @ np.array(w, dtype=np.int64).T for k, w in heads.items()}
    logits["candidate"] = np.where(x[:, :1], logits.pop("after_tool"), logits.pop("after_user"))
    result = {}
    for name, v in logits.items():
        if np.any((v == v.max(axis=1, keepdims=True)).sum(axis=1) != 1):
            raise ValueError("ambiguous action")
        result[name] = Fraction(int(np.sum(v.argmax(axis=1) == y)), len(y))
    result["replies"] = Fraction(int(np.sum(y == 0)), len(y))
    result["shorter"] = -len(y)
    value = float(features(x, y) @ critic)
    if not np.isfinite(value):
        raise ValueError("invalid prediction")
    result["critic"] = value
    return result


def evaluate(groups, key):
    acc, selected, wins, losses, pairs, ties = [], [], 0, 0, 0, 0
    for group in groups:
        if len(group) != 4 or any(y not in (0, 1) for y, _ in group):
            raise ValueError("incomplete group")
        pos = [s[key] for y, s in group if y]
        neg = [s[key] for y, s in group if not y]
        if pos and neg:
            pairs += len(pos)*len(neg)
            acc.append(sum(Fraction(1 if a == b else 2*int(a > b), 2)
                           for a in pos for b in neg) / (len(pos)*len(neg)))
        best = max(s[key] for _, s in group)
        top = [y for y, s in group if s[key] == best]
        ties += len(top) > 1
        result = Fraction(sum(top), len(top))
        baseline = Fraction(len(pos), 4)
        wins += result > baseline
        losses += result < baseline
        selected.append(result)
    return dict(mixed_tasks=len(acc), pairs=pairs,
                within_task_auc=float(sum(acc)/len(acc)) if acc else None,
                top_reward=float(sum(selected)/len(groups)), wins=wins, losses=losses,
                same=len(groups)-wins-losses, multiple_top=ties)


def study(archive, cache):
    freeze = json.loads(Path(__file__).with_name("freeze.json").read_bytes())
    weights = json.loads((cache / "weights.json").read_bytes())
    if root(freeze) != LOCK or root(weights) != freeze["weights"]:
        raise ValueError("unfrozen model")
    out = {}
    for d in DOMAINS:
        train = [r for teacher in ("gpt", "claude") for r in observations(archive, d, teacher)]
        seen = {g for g, *_ in train}
        if not seen.issubset(freeze["exposure"]["training"]):
            raise ValueError("new exposure")
        critic = fit(train)
        by_task = defaultdict(list)
        steps = 0
        for g, x, y, reward in observations(archive, d, "o4"):
            if g in seen:
                raise ValueError("task contamination")
            by_task[g].append((reward, score(x, y, weights[d], critic)))
            steps += len(y)
        groups = list(by_task.values())
        out[d] = dict(train=len(train), train_positive=sum(r[-1] for r in train),
                      tasks=len(groups), steps=steps,
                      uniform=sum(y for g in groups for y, _ in g)/(4*len(groups)),
                      oracle=sum(max(y for y, _ in g) for g in groups)/len(groups),
                      results={k: evaluate(groups, k) for k in groups[0][0][1]})
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.archive, args.cache), sort_keys=True, indent=2))
