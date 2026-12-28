"""Deterministic typed V1 consumer cases, including original error precedence."""

import copy
import random

MAX = (1 << 64) - 1


def item(name, role, tokens, **extra):
    return {"id": name, "role": role, "tokens": tokens, **extra}


def consumer_cases():
    cases = []

    def add(name, items, budget=10, mode="compile", groups=None, **extra):
        row = {"name": name, "mode": mode, "budget": budget,
               "items": copy.deepcopy(items), **extra}
        if mode in ("requirements", "candidate-requirements"):
            row["groups"] = copy.deepcopy(groups if groups is not None else [])
        cases.append(row)
        return row

    patterns = [
        ("empty", []),
        ("one-required", [item("required", 0, 1)]),
        ("required-max", [item("required", 0, MAX)]),
        ("carry-zero", [item("b", 0, 1), item("a", 0, MAX)]),
        ("two-max", [item("b", 0, MAX), item("a", 0, MAX)]),
        ("second-carry", [item("c", 0, 2), item("a", 0, MAX), item("b", 0, MAX)]),
        ("skip-then-fit", [item("c", 1, 7), item("a", 1, MAX),
                           item("i", 0, 1), item("b", 1, 2)]),
        ("role-before-id", [item("a", 1, 9), item("z", 0, 2), item("b", 1, 1)]),
    ]
    for mode in ("compile", "requirements", "candidate", "candidate-requirements"):
        for label, items in patterns:
            for budget in (1, 3, 10, 1_000_000):
                add(f"{mode}-{label}-{budget}", items, budget, mode)
    maximum = [item(f"required:{index:04}", 0, MAX) for index in range(4096)]
    add("all-4096-u64-max-required", maximum, 1_000_000)
    add("all-4096-u64-max-optional", [dict(row, role=1) for row in maximum], 1_000_000)
    add("4096-small-ordered", [item(f"item:{index:04}", 1, 1) for index in reversed(range(4096))])
    mixed = [item("i", 0, 2), item("a", 1, 4), item("z", 1, 3)]
    group = {"id": "group", "items": [mixed[2]]}
    add("required-late-item-reserved-first", mixed, 5, "requirements", [group])
    add("overlap-charged-once", mixed, 5, "requirements",
        [group, {"id": "second", "items": [mixed[2]]}])
    add("overlap-reversed", list(reversed(mixed)), 5, "requirements",
        [{"id": "second", "items": [mixed[2]]}, group])
    max_evidence = [item("a", 1, MAX), item("b", 1, MAX), item("c", 1, 2)]
    add("full-width-explicit-floor", max_evidence, 1, "candidate-requirements",
        [{"id": "all", "items": max_evidence}, {"id": "overlap", "items": max_evidence[:1]}])
    add("candidate-omitted-max", [item("a", 1, MAX), item("b", 1, 2)], 2, "candidate")
    add("candidate-omitted-max-minus-one", [item("a", 1, MAX-1), item("b", 1, 2)], 2, "candidate")

    # Each original error class, plus collisions that enforce its old precedence.
    add("item-limit-before-budget-and-digests", [item(f"i:{i}", 1, 1) for i in range(4097)],
        0, snapshot="ZERO", objective="ZERO")
    for budget in (0, 1_000_001, MAX):
        add(f"invalid-budget-{budget}", [], budget, snapshot="ZERO", objective="ZERO")
    add("run-digest-before-objective", [], snapshot="ZERO", objective="ZERO")
    add("objective-before-item-validation", [item("x", 1, 0, secret=True)], objective="ZERO")
    add("item-digest-before-zero-and-secret", [item("x", 1, 0, content="ZERO", secret=True)])
    add("item-source-zero", [item("x", 1, 1, source="ZERO")])
    add("duplicate-before-second-zero", [item("same", 1, 1), item("same", 1, 0, secret=True)])
    add("zero-before-secret", [item("zero", 1, 0, secret=True)])
    add("secret-before-insufficient", [item("secret", 0, MAX, secret=True)])
    add("sorted-zero-before-later-secret", [item("z", 1, 1, secret=True), item("a", 1, 0)])
    add("requirements-snapshot-before-objective", mixed, mode="requirements", groups=[group],
        requirements_snapshot="other", requirements_objective="other")
    add("requirements-objective-before-empty-group", mixed, mode="requirements",
        groups=[{"id": "empty", "items": []}], requirements_objective="other")
    add("group-limit-before-empty-group", mixed, mode="requirements",
        groups=[{"id": "same", "items": []} for _ in range(4097)])
    add("reference-limit-before-duplicate-member", mixed, mode="requirements",
        groups=[{"id": "group", "items": [mixed[2]] * 4097}])
    add("empty-group", mixed, mode="requirements", groups=[{"id": "empty", "items": []}])
    add("duplicate-group-before-second-empty", mixed, mode="requirements",
        groups=[group, {"id": "group", "items": []}])
    add("duplicate-required-item", mixed, mode="requirements",
        groups=[{"id": "group", "items": [mixed[2], mixed[2]]}])
    add("unknown-required-item", mixed, mode="requirements",
        groups=[{"id": "group", "items": [item("missing", 1, 3)]}])
    for field, value in (("role", 0), ("tokens", MAX), ("content", "changed"),
                         ("source", "changed"), ("secret", True)):
        changed = dict(mixed[2], **{field: value})
        add("required-mismatch-" + field, mixed, mode="requirements",
            groups=[{"id": "group", "items": [changed]}])
    add("item-error-before-requirement-mismatch", [item("x", 0, 0)], mode="requirements",
        groups=[], requirements_snapshot="other")

    rng = random.Random(0x56315F434F4E54455854)
    for index in range(512):
        budget = rng.choice((1, 3, 10, 100, 1_000_000))
        rows = [item(f"row:{n:04}", int(rng.randrange(8) != 0),
                     rng.choice((1, MAX, rng.randrange(1, budget*2+1))))
                for n in range(rng.randrange(65))]
        rng.shuffle(rows)
        groups = []
        for number in range(rng.randrange(5)):
            if rows:
                members = rng.sample(rows, rng.randrange(1, min(len(rows), 8)+1))
                groups.append({"id": f"group:{number:03}", "items": copy.deepcopy(members)})
        mode = rng.choice(("compile", "candidate", "requirements", "candidate-requirements"))
        add(f"random-{index}", rows, budget, mode, groups)
    return cases
