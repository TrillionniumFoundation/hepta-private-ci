"""Deterministic qualification inputs, kept out of the compiler and editor."""

import random

SPLITS = {"development": tuple(range(4100, 4112)),
          "future_combinations": tuple(range(9200, 9232)),
          "future_lengths": tuple(range(15000, 15012))}


def make_case(split, seed):
    if seed not in SPLITS[split]:
        raise ValueError("case outside fixed protocol")
    rng = random.Random(seed)
    ordinal = SPLITS[split].index(seed)
    length = 1 + ordinal % 3 if split == "development" else 4 + ordinal % 2
    if split == "future_lengths":
        length = 6 + ordinal % 5
    count = max(6, length + 1)
    domains = {"Node": tuple(f"place_{seed}_{i}" for i in range(count)),
               "User": tuple(f"actor_{seed}_{i}" for i in range(3)),
               "Task": tuple(f"job_{seed}_{i}" for i in range(3))}
    nodes, users, tasks = (domains[k] for k in ("Node", "User", "Task"))
    if split == "development":
        pattern = ["road" if ordinal % 2 == 0 else "bridge"] * length
    else:
        pattern = ["road" if (i + ordinal) % 2 == 0 else "bridge" for i in range(length)]
        if ordinal % 3 == 1:
            pattern = [rng.choice(("road", "bridge")) for _ in range(length)]
            pattern[0], pattern[-1] = "road", "bridge"
    facts = [("available", n) for n in nodes]
    facts += [(relation, nodes[i], nodes[i + 1]) for i, relation in enumerate(pattern)]
    if ordinal % 3 == 0:
        facts.append((pattern[0], nodes[1], nodes[0]))
    facts += [("at", users[0], nodes[0]), ("assigned", users[0], tasks[0]),
              ("location", tasks[0], nodes[length]), ("request", users[0], tasks[0])]
    if split == "development":
        facts += [("grant", users[1], nodes[length]), ("delegates", users[0], users[1])]
    else:
        facts += [("grant", users[2], nodes[length]), ("delegates", users[0], users[1]),
                  ("delegates", users[1], users[2])]
    if ordinal % 3 == 0:
        facts.append(("root_task", tasks[0]))
    else:
        facts += [("prerequisite", tasks[0], tasks[1], tasks[2]), ("completed", tasks[1])]
        if ordinal % 7 != 2:
            facts.append(("execution_ack", users[1], tasks[2]))
    if ordinal % 5 == 0:
        facts.append(("blocked", nodes[max(1, length // 2)]))
    if ordinal % 4 == 0:
        facts.append(("risk_seed", nodes[0]))
        if ordinal % 8 == 0:
            facts.append(("isolated", nodes[max(1, length // 2)]))
    modes = ("safe", "risk_history", "no_evidence", "short_interval", "safe", "safe")
    mode = modes[ordinal % len(modes)]
    last = ([0.0, 1.0, 0.0, 0.0], 2.0)
    histories = {
        "safe": [last],
        "risk_history": [([1.0, 1.0, 0.0, 0.0], 12.0), last],
        "no_evidence": [([0.0, 0.0, 0.0, 1.0], 2.0)],
        "short_interval": [([0.0, 1.0, 0.0, 0.0], .1)],
    }
    rng.shuffle(facts)
    return dict(id=f"{split}-{seed}", split=split, seed=seed, domains=domains,
                path_length=length, relation_pattern=pattern, facts=facts,
                events=histories[mode], history_mode=mode,
                target=("action_proposal", users[0], tasks[0]))


def remap_case(case, *, reorder_domains=False):
    rng = random.Random(case["seed"] + 70000)
    mapping, domains = {}, {}
    for kind, values in case["domains"].items():
        for i, name in enumerate(values):
            mapping[name] = f"renamed_{kind}_{case['seed']}_{37 * i + 19}"
        rewritten = [mapping[name] for name in values]
        if reorder_domains:
            rng.shuffle(rewritten)
        domains[kind] = tuple(rewritten)
    facts = [(f[0], *(mapping.get(t, t) for t in f[1:])) for f in case["facts"]]
    rng.shuffle(facts)
    return {**case, "id": case["id"] + ("-permuted" if reorder_domains else "-renamed"),
            "domains": domains, "facts": facts,
            "target": tuple(mapping.get(t, t) for t in case["target"])}, mapping
