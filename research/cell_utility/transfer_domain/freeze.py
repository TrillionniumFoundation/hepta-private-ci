"""Fit only on the two original source domains. Does not open the target."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from moments import quantize, solve
from prefix import DOMAINS, PINS, read, root, split, task_root

HERE = Path(__file__).parent
TEACHERS = ("gpt", "claude")
TARGETS = {"o4": "17d091253fb096b00dfa62a1e8858cdbdae1e007",
           "gpt": "bce33ce98057cb58d22815d328396d41bf9ef1ba",
           "claude": "25242a9374cc025c219fbd7b8eec94d48acd8ac5"}


def category(action):
    if not action:
        return 0
    for i, verbs in enumerate((("get", "list", "find", "search", "check", "look", "read"),
                               ("change", "modify", "update", "set", "edit"),
                               ("cancel", "return", "exchange", "remove"),
                               ("book", "add", "create", "send"),
                               ("transfer", "escalate"), ("calculate", "compute")), 1):
        if action.split("_")[0] in verbs:
            return i
    return 7


def features(role, actions, users, tools, streak, parallel):
    if role not in ("tool", "user"):
        raise ValueError("ambiguous prefix")
    last = actions[-1] if actions else None
    cls = [category(a) for a in actions]
    calls = [a for a in actions if a]
    bits = [role == "tool", not actions, bool(last), parallel, bool(last and last in actions[:-1]),
            len(actions) >= 2 and actions[-2] == last, len(actions) >= 2 and bool(actions[-2]),
            len(actions) >= 3 and bool(actions[-3])]
    for n in (len(actions), len(calls), len(actions)-len(calls), users, tools,
              streak, len(set(calls)), len(calls)-len(set(calls))):
        bits.extend(n >= k for k in (1, 2, 3, 5, 9))
    bits.extend(bool(cls and cls[-1] == i) for i in range(8))
    bits.extend(i in cls for i in range(8))
    return tuple(map(int, bits))


def project(ep, audit):
    """Do not treat a simulated user's own tool request as the assistant label."""
    prev = None
    actions = []
    users = tools = streak = 0
    parallel = False
    for msg in ep["messages"]:
        role = msg.get("role")
        if role == "user":
            users += 1
            audit["user_invocations"] += int(bool(msg.get("tool_calls")))
        elif role == "tool":
            tools += 1
        elif role == "assistant":
            x = (features(prev, actions, users, tools, streak, parallel)
                 if prev in ("user", "tool") else None)
            calls = msg.get("tool_calls") or []
            name = calls[0]["name"] if calls else ""
            if not isinstance(name, str) or (calls and not name):
                raise ValueError("empty action name")
            if x is None:
                audit["unscored_assistant"] += 1
            else:
                yield x, int(bool(calls))
            actions.append(name)
            parallel = len(calls) > 1
        else:
            audit["null_role" if role is None else "other_role"] += 1
        streak = streak + 1 if role == "tool" else 0
        prev = role


def empty_audit():
    return dict(user_invocations=0, unscored_assistant=0, null_role=0, other_role=0,
                empty_episodes=0)


def matrix(rows):
    x = np.array([(*a, 1) for a, _ in rows], dtype=np.int64)
    y = np.eye(2, dtype=np.int64)[[b for _, b in rows]]
    if x.shape != (len(rows), 65) or not len(rows):
        raise ValueError("invalid training matrix")
    return x, y


def fit(rows, routed):
    x, y = matrix(rows)
    out = []
    for role in ((0, 1) if routed else (None,)):
        mask = np.ones(len(rows), bool) if role is None else x[:, 0] == role
        if not mask.any():
            raise ValueError("empty route")
        u, v = x[mask], y[mask]
        out.append(quantize(solve(u.T @ u, u.T @ v)))
    return out


def train(archive):
    groups, tasks, audit = {}, set(), empty_audit()
    for domain in DOMAINS:
        for teacher in TEACHERS:
            ids, episodes = read(archive, domain, teacher)
            allowed = set(split(ids)[0])
            tasks.update(allowed)
            rows = []
            for ep in episodes:
                if task_root(domain, ep["task_id"]) in allowed and ep["reward_info"]["reward"] == 1:
                    batch = list(project(ep, audit))
                    audit["empty_episodes"] += int(not batch)
                    rows.extend(batch)
            groups[domain, teacher] = rows
    all_rows = sum(groups.values(), [])
    if len(tasks) != 109 or len(all_rows) != 7725:
        raise ValueError("source drift")
    weights = {"pooled": fit(all_rows, False), "routed": fit(all_rows, True)}
    for key in (*TEACHERS, *DOMAINS):
        weights[key] = fit(sum((v for k, v in groups.items() if key in k), []), True)
    x, y = matrix(all_rows)
    counts = [y[x[:, 0] == k].sum(axis=0).tolist() for k in (0, 1)]
    return weights, dict(inputs={k: v for k, v in PINS.items() if not k.startswith("o4-")},
                         target_git_blobs=TARGETS, charged_tasks=len(tasks),
                         task_commitment=root(sorted(tasks)), role_counts=counts,
                         history_audit=audit, sizes={d+"_"+t: len(v) for (d,t),v in groups.items()},
                         source_code={f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in
                                      [HERE / "freeze.py", HERE.parent / "prefix.py",
                                       HERE.parent / "moments.py", HERE / "PLAN.md"]},
                         head_commitments={k: list(map(root, v)) for k,v in weights.items()},
                         model=root(weights), ensemble="equal domain logits",
                         no_prior_action="reply", ties="abstain and count as error")


if __name__ == "__main__":
    weights, proof = train(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(weights))
    print(json.dumps(proof, indent=2, sort_keys=True))
