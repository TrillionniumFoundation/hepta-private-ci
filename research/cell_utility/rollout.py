"""Finite, local tool simulator. No external tool or task data is consumed."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import itertools
import json
import math
import random

import numpy as np

ACTIONS = ("query_A", "query_B", "refresh", "unlock", "reindex", "redirect",
           "read", "verify", "answer_0", "answer_1")
FIX = ACTIONS[2:6]
CREDIT = 0.02
BUDGET = 4


@dataclass(frozen=True)
class Case:
    serial: int
    left: int
    right: int
    status: int
    payload: int


def panel(part):
    """Exhaust all 128 cases in each disjoint serial range."""
    offset = {"fit": 0, "collect": 128, "new": 256, "old": 384}[part]
    for i, (left, variant, status, nonce) in enumerate(itertools.product(range(2), range(4), range(4), range(4))):
        mismatch = variant < {"fit": 1, "collect": 1, "new": 2, "old": 0}[part]
        yield Case(offset + i, left, left ^ int(mismatch), status, (nonce + status + left) % 2)


class Session:
    def __init__(self, case):
        self.case = case
        self.phase = "query"
        self.complete = False

    def observation(self):
        if self.phase == "query":
            return self.phase, self.case.left, self.case.right
        if self.phase == "repair":
            return self.phase, self.case.status
        if self.phase == "answer":
            return self.phase, self.case.payload
        if self.phase in ("read", "verify"):
            return (self.phase,)
        raise ValueError("terminal state")

    def step(self, action):
        if self.phase == "end":
            raise ValueError("terminal state")
        next_phase = "end"
        if self.phase == "query" and action in ACTIONS[:2]:
            target = "query_A" if self.case.left == self.case.right else "query_B"
            next_phase = "read" if action == target else "repair"
        elif self.phase == "repair" and action == FIX[self.case.status]:
            next_phase = "read"
        elif self.phase == "read" and action == "read":
            next_phase = "verify"
        elif self.phase == "verify" and action == "verify":
            next_phase = "answer"
        elif self.phase == "answer":
            self.complete = action == f"answer_{self.case.payload}"
        self.phase = next_phase


def teacher(obs):
    if obs[0] == "query":
        return ACTIONS[obs[1] ^ obs[2]]
    if obs[0] == "repair":
        return FIX[obs[1]]
    if obs[0] == "answer":
        return ACTIONS[8 + obs[1]]
    return obs[0]


def episode(case, policy, limit=5, guard=False):
    session = Session(case)
    history = []
    for t in range(limit):
        observation = session.observation()
        if guard and observation[0] == "repair" and limit - t < 4:
            action = "abstain"
        else:
            action = policy(observation)
        history.append((observation, action))
        session.step(action)
        if session.phase == "end":
            break
    return session.complete, history


def features(obs, interaction):
    x = np.zeros(12)
    if obs[0] == "query":
        x[:3] = (1, 2 * obs[1] - 1, 2 * obs[2] - 1)
        if interaction:
            x[3] = x[1] * x[2]
    elif obs[0] == "repair":
        x[4 + obs[1]] = 1
    elif obs[0] in ("read", "verify"):
        x[8 + int(obs[0] == "verify")] = 1
    elif obs[0] == "answer":
        x[10 + obs[1]] = 1
    else:
        raise ValueError("unknown observation")
    return x


def fit(records, interaction=False):
    x = np.array([features(o, interaction) for o, _ in records])
    y = np.eye(len(ACTIONS))[[ACTIONS.index(a) for _, a in records]]
    w = np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ y)

    @lru_cache(None)
    def policy(observation):
        scores = features(observation, interaction) @ w
        top = np.flatnonzero(scores == scores.max())
        return ACTIONS[int(top[0])] if len(top) == 1 else "abstain"

    return policy


def demonstrations(cases):
    return [row for case in cases for row in episode(case, teacher)[1]]


def correct(initial):
    """Query on an encountered abstention and let the updated student act."""
    records = list(initial)
    student = fit(records)
    versions = [student]
    labels, collection_cost = [], []
    decisions = 0

    def act(obs):
        nonlocal student, decisions
        decisions += 1
        action = student(obs)
        if action == "abstain" and len(labels) < BUDGET:
            label = (obs, teacher(obs))
            labels.append(label)
            records.append(label)
            student = fit(records)
            versions.append(student)
            collection_cost.append(decisions)
            action = student(obs)
        return action

    cases = list(panel("collect"))
    random.Random(241224).shuffle(cases)
    for i, case in enumerate(cases):
        episode(case, act)
        if len(labels) == BUDGET:
            break
    return versions, labels, dict(decisions=decisions, episodes=i + 1, label_at=collection_cost)


def evaluate(policy, cases, limit=5, guard=False):
    success = decisions = labels = errors = 0
    for case in cases:
        _, clean = episode(case, teacher)
        labels += len(clean)
        errors += sum(policy(obs) != action for obs, action in clean)
        won, trajectory = episode(case, policy, limit, guard)
        success += int(won)
        decisions += len(trajectory)
    n = len(cases)
    return dict(cases=n, success=success / n, decisions=decisions / n,
                utility=(success - CREDIT * decisions) / n, clean_error=errors / labels)


def expected(pool, budget, outcomes):
    """Without-replacement expectation via exact counts for reachable status sets."""
    counts = Counter(obs[1] for obs, _ in pool if obs[0] == "repair")
    other = len(pool) - sum(counts.values())
    mass = Counter()
    for take in itertools.product(range(budget + 1), repeat=4):
        remaining = budget - sum(take)
        if remaining < 0:
            continue
        ways = math.comb(other, remaining) * math.prod(math.comb(counts[k], v) for k, v in enumerate(take))
        key = tuple(k for k in range(4) if take[k])
        mass[key] += ways
    denominator = math.comb(len(pool), budget)
    if sum(mass.values()) != denominator:
        raise ValueError("sample partition mismatch")
    return {k: sum(outcomes[subset][k] * n for subset, n in mass.items()) / denominator
            for k in ("success", "decisions", "utility", "clean_error")}


def retained(reference, candidate, cases):
    # No fitting or interpolation with this arm.
    return all(episode(case, reference) == episode(case, candidate) for case in cases)


def collection_mean(n):
    # Expected last first occurrence of the four disjoint groups of eight
    # under a uniform permutation of n positions, by inclusion-exclusion.
    return sum((-1) ** (j + 1) * math.comb(4, j) * (n + 1) / (8 * j + 1)
               for j in range(1, 5))


def study():
    initial = demonstrations(panel("fit"))
    versions, labels, cost = correct(initial)
    base = versions[0]
    pool = [row for c in panel("collect") for row in episode(c, base)[1]]
    misses = [row for row in pool if row[1] == "abstain"]
    corrections = {o[1]: (o, teacher(o)) for o, _ in misses}
    if len(corrections) != 4 or len(labels) != BUDGET:
        raise ValueError("uncovered repair states")
    extra = demonstrations([next(panel("collect"))])
    corrupted = labels.copy()
    observation, original = corrupted[0]
    corrupted[0] = (observation, FIX[(FIX.index(original) + 1) % len(FIX)])
    frozen = {"baseline": base, "clean_more": fit(initial + extra),
              "one_bad_label": fit(initial + corrupted),
              "interaction": fit(initial + extra, interaction=True),
              "targeted": versions[-1], "coverage": fit(initial + list(corrections.values())),
              "teacher": teacher}
    # Passive comparisons freeze the deployed ordinary phases and update only
    # the repair subspace. A positive count on a one-hot status fixes its action.
    subset_models = {subset: fit(initial + [corrections[i] for i in subset])
                     for size in range(5) for subset in itertools.combinations(range(4), size)}

    panels = {"new": tuple(panel("new")), "old": tuple(panel("old"))}
    old_identical = retained(base, versions[-1], panels["old"])
    if not old_identical:
        raise ValueError("retention conflict")
    arms = {arm: {name: evaluate(policy, cases) for name, policy in frozen.items()}
            for arm, cases in panels.items()}
    arms["deadline"] = {name: evaluate(policy, panels["new"], limit=4) for name, policy in frozen.items()}
    for name in ("old", "new", "deadline"):
        cases = panels["old" if name == "old" else "new"]
        arms[name]["guarded"] = evaluate(versions[-1], cases, limit=4 if name == "deadline" else 5, guard=True)
    outcomes = {key: evaluate(policy, panels["new"]) for key, policy in subset_models.items()}
    curve = [{"labels": i, "student": evaluate(policy, panels["new"]),
              "random_visited": expected(pool, i, outcomes),
              "random_abstentions": expected(misses, i, outcomes)} for i, policy in enumerate(versions)]
    cost["uniform_order_mean_episodes"] = collection_mean(128)
    cost["uniform_order_mean_decisions"] = 4 * collection_mean(128) + collection_mean(32)
    return dict(fit_labels=len(initial), price_per_decision=CREDIT, old_identical=old_identical,
                additional_labels=[list(obs) for obs, _ in labels], collection=cost,
                passive_collection=dict(decisions=len(pool), abstentions=len(misses), episodes=128),
                arms=arms, learning_curve=curve)


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2, allow_nan=False))
