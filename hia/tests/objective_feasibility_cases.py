"""Deterministic original-public-API cases; expected results come only from Rust."""
import copy
import itertools
import random


def axis(kind="scalar", identity="x", **extra):
    result = {"id": identity, "unit": "u", "kind": kind}
    if kind == "scalar":
        result.update(lower=-(1 << 63), upper=(1 << 63) - 1)
    result.update(extra)
    return result


def atom(kind="scalar", identity="a", target="x", **extra):
    result = {"id": identity, "axis": target, "unit": "u", "evidence": "e",
              "precedence": 3, "kind": kind}
    if kind == "scalar":
        result.update(lower=-(1 << 63), upper=(1 << 63) - 1)
    result.update(extra)
    return result


def case(axes=None, atoms=None, **extra):
    result = {"axes": [axis()] if axes is None else axes,
              "atoms": [] if atoms is None else atoms, "evidence": ["e"]}
    result.update(extra)
    return result


def payload_bytes(value):
    size = sum(len(e.encode()) + 8 for e in set(value["evidence"]))
    for item in value["axes"]:
        size += len(item["id"]) + len(item["unit"]) + 64
        if item["kind"] == "enum":
            size += sum(len(v) + 8 for v in set(item["values"]))
        if item["kind"] == "scope":
            size += len(item["value"])
    for item in value["atoms"]:
        size += sum(len(item[key]) for key in ("id", "axis", "unit", "evidence")) + 256
        if item["kind"] in ("include", "exclude"):
            size += sum(len(v) + 8 for v in set(item["values"]))
    return size


def corpus():
    yield "empty-registry", case(axes=[], evidence=[])
    yield "empty-atoms", case()
    extrema = [-(1 << 63), -(1 << 63) + 1, -1, 0, 1, (1 << 63) - 2, (1 << 63) - 1]
    for lo, hi in itertools.product(extrema, repeat=2):
        yield f"signed-{lo}-{hi}", case(atoms=[atom(lower=lo, upper=hi)])
    for generation in (0, 1, (1 << 63) - 1, 1 << 63, (1 << 64) - 1):
        for equal in (True, False):
            yield f"generation-{generation}-{equal}", case(
                axes=[axis("generation", value=generation)],
                atoms=[atom("generation", value=generation if equal else generation ^ 1)])
    for a, b in itertools.product(("a", "a-b", "a.b", "a:b", "a_b", "a" * 128), repeat=2):
        yield f"scope-{a}-{b}", case(axes=[axis("scope", value=a)], atoms=[atom("scope", value=b)])
    for size in (0, 1, 2, 63, 64, 65, 127, 128, 129):
        values = [f"v{i:03}" for i in range(size)]
        for kind in ("include", "exclude"):
            for selected in ([], values, values[::2], ["absent"]):
                yield f"enum-{size}-{kind}-{len(selected)}", case(
                    axes=[axis("enum", values=values)], atoms=[atom(kind, values=selected)])
    for count in (128, 129, 256, 257):
        yield f"axis-count-{count}", case(axes=[axis(identity=f"x{i:03}") for i in range(count)])
        yield f"atom-count-{count}", case(atoms=[atom(identity=f"a{i:03}") for i in range(count)])
        yield f"evidence-count-{count}", case(evidence=[f"e{i:03}" for i in range(count)])
        yield f"actions-{count}", case(axes=[axis("action", identity=f"x{i:03}") for i in range(count)])
    values129 = [f"v{i:03}" for i in range(129)]
    invalid = [
        ("schema-zero", case(schema_zero=True)),
        ("invalid-interval", case(axes=[axis(lower=2, upper=1)])),
        ("soft-unsupported", case(atoms=[atom("unsupported", value="label", precedence=4)])),
        ("missing-axis", case(atoms=[atom(target="absent")])),
        ("missing-evidence", case(atoms=[atom(evidence="absent")])),
        ("wrong-unit", case(atoms=[atom(unit="absent")])),
        ("origin-zero", case(atoms=[atom(origin_zero=True)])),
        ("wrong-predicate", case(atoms=[atom("require")])),
        ("duplicate-before-enum", case(atoms=[atom(), atom("include", values=values129)])),
        ("registry-before-duplicate", case(axes=[axis(lower=1, upper=0)], atoms=[atom(), atom()])),
        ("registry-before-enum", case(axes=[axis("enum", values=[])], atoms=[atom("include", values=values129)])),
        ("enum-before-unsupported", case(atoms=[atom("unsupported", value="label"), atom("include", identity="b", values=values129)])),
    ]
    for name, value in invalid:
        for calls, zero in ((257, False), (0, False), (257, True), (0, True)):
            yield f"{name}-budget-{calls}-{zero}", dict(value, max_calls=calls, wall_zero=zero)
    for calls in (0, 1, 2, 3, 256, 257, 65535):
        yield f"budget-minimal-{calls}", case(
            atoms=[atom(identity="low", lower=5), atom(identity="high", upper=4)], max_calls=calls)
    yield "wall-zero-valid", case(wall_zero=True)
    keys = ["Z", "a", "a-", "a.", "a:", "a_", "aa", "a" * 128]
    unsupported = [atom("unsupported", identity=k, value="nope") for k in reversed(keys)]
    yield "unsupported-byte-order", case(atoms=unsupported)
    for count in (2, 3, 8, 64, 128):
        axes = [axis("action", identity=f"x{i:03}") for i in range(count)]
        edges = [atom("implies", identity=f"edge{i:03}", target=f"x{i:03}", value=f"x{i+1:03}")
                 for i in range(count - 1)]
        yield f"reverse-horn-{count}", case(axes=axes, atoms=edges + [
            atom("forbid", identity="forbid", target=f"x{count-1:03}")])
        yield f"forward-conflict-{count}", case(axes=axes, atoms=edges + [
            atom("require", identity="require", target="x000"),
            atom("forbid", identity="forbid", target=f"x{count-1:03}")])
    yield "delete-index-does-not-skip", case(atoms=[
        atom(identity="A", lower=-9), atom(identity="B", lower=-8),
        atom(identity="C", lower=-7), atom(identity="D", lower=5),
        atom(identity="E", upper=4)])
    full = case(
        axes=[axis("enum", identity=f"x{i:03}", values=[f"v{j:03}" + "z" * 124 for j in range(128)])
              for i in range(14)],
        atoms=[atom("exclude", identity=f"a{i:03}", target="x000", values=[]) for i in range(64)])
    remaining = 262144 - payload_bytes(full)
    assert remaining >= 0
    for item in full["atoms"]:
        add = min(128 - len(item["id"]), remaining)
        item["id"] += "q" * add
        remaining -= add
    assert remaining == 0 and payload_bytes(full) == 262144
    yield "payload-exact", full
    over = copy.deepcopy(full)
    next(item for item in over["atoms"] if len(item["id"]) < 128)["id"] += "q"
    assert payload_bytes(over) == 262145
    yield "payload-over", over
    for label, value in (("exact", full), ("over", over)):
        changed = copy.deepcopy(value)
        changed["atoms"][0].update(kind="unsupported", value="not-supported")
        changed["max_calls"] = 0
        yield f"payload-{label}-unsupported-priority", changed
    yield "source-maximum-capped-invalid-lists", case(
        axes=[axis("enum", identity=f"x{i:03}", values=[f"r{i:03}v{j:03}" for j in range(129)])
              for i in range(256)],
        atoms=[atom("include", identity=f"a{i:03}", target=f"missing{i:03}",
                    unit=f"unit{i:03}", evidence=f"evidence{i:03}",
                    values=[f"a{i:03}v{j:03}" for j in range(129)]) for i in range(256)],
        evidence=[f"registered-evidence{i:03}" for i in range(256)])
    names = ["x0", "x1", "x2"]
    arcs = [(a, b) for a in names for b in names if a != b]
    for bits in range(64):
        edges = [atom("implies", identity=f"e{i}", target=a, value=b)
                 for i, (a, b) in enumerate(arcs) if bits & (1 << i)]
        for required, forbidden in itertools.product(range(8), repeat=2):
            atoms = edges + [atom("require", identity=f"r{i}", target=a)
                             for i, a in enumerate(names) if required & (1 << i)]
            atoms += [atom("forbid", identity=f"f{i}", target=a)
                      for i, a in enumerate(names) if forbidden & (1 << i)]
            value = case(axes=[axis("action", identity=a) for a in names], atoms=atoms)
            yield f"horn-{bits}-{required}-{forbidden}", value
            yield f"horn-permuted-{bits}-{required}-{forbidden}", dict(value, atoms=list(reversed(atoms)))
    rng = random.Random(0x0B1EC7)
    for number in range(600):
        axes = [axis(identity="number"), axis("enum", identity="enum", values=["a", "b", "c"]),
                axis("scope", identity="scope", value="scope"), axis("generation", identity="generation", value=9)]
        atoms = []
        for i in range(rng.randrange(0, 25)):
            kind = rng.choice(["scalar", "include", "exclude", "scope", "generation"])
            extra = {"lower": rng.randrange(-5, 6), "upper": rng.randrange(-5, 6)} if kind == "scalar" else (
                {"values": rng.sample(["a", "b", "c"], rng.randrange(4))} if kind in ("include", "exclude") else
                {"value": rng.choice(["scope", "wrong"])} if kind == "scope" else {"value": rng.randrange(8, 11)})
            target = {"scalar": "number", "include": "enum", "exclude": "enum"}.get(kind, kind)
            atoms.append(atom(kind, identity=f"atom{i:03}", target=target, precedence=rng.randrange(5), **extra))
        rng.shuffle(atoms)
        yield f"mixed-{number}", case(axes=axes, atoms=atoms)
