"""Deterministic full-domain fixtures; no optimizer implementation lives here."""
from copy import deepcopy
from itertools import combinations
import random
import struct

U64_MAX = (1 << 64) - 1
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1


def digest(value):
    return bytes([value]) * 32


def factor(index):
    return dict(candidate=f"candidate:{index:03}", factor=f"factor:{index:03}",
                realization=f"realization:{index:03}", admitted=True, legal=True,
                gain=100 - index, cost=1, registry=digest(3), support=digest(5))


def case(label, count=3, maximum=2, budget=1_000_000, complete=True):
    result = dict(label=label, decision="local.shadow.fixture", objective=digest(1),
                  state=digest(2), registry=digest(3), budget=budget, maximum=maximum,
                  baseline="local-no-intervention", baseline_registry=digest(3),
                  baseline_support=digest(4), factors=[factor(i) for i in range(count)],
                  edges=[], constraints=[])
    if complete:
        result["edges"] = [dict(left=result["factors"][i]["candidate"],
                                right=result["factors"][j]["candidate"], gain=0,
                                support=digest(6)) for i, j in combinations(range(count), 2)]
    return result


def constraint(kind, left, right):
    return dict(kind=kind, left=left, right=right, support=digest(7))


def changed(original, label, change):
    result = deepcopy(original)
    result["label"] = label
    change(result)
    return result


def cases():
    values = []
    add = values.append
    base = case("base")
    add(base)
    add(case("empty-zero-limit", 0, 0))
    add(case("empty-sixteen-limit", 0, 16))
    add(case("zero-limit-complete-input", 3, 0))
    add(case("zero-budget", 3, 16, 0))
    add(case("full-127-single-factor", 127, 1, complete=False))
    add(case("full-32-496-16-selected", 32, 16))
    for count in (1, 2, 16, 31, 32, 33, 126, 127, 128, 129):
        add(case(f"factor-count-{count}-single", count, 1, complete=False))
    for maximum in (0, 1, 2, 15, 16, 17, 128, U64_MAX):
        add(case(f"selected-limit-{maximum}", maximum=maximum))
    for budget in (0, 1, 2, 3, 999_999, 1_000_000, 1_000_001, U64_MAX):
        add(case(f"budget-{budget}", budget=budget))
    for count in (511, 512, 513):
        value = case(f"pair-count-{count}", 33, 1)
        value["edges"] = value["edges"][:count]
        add(value)
        value = case(f"constraint-count-{count}", 33, 1, complete=False)
        value["constraints"] = [constraint(1, left["candidate"], right["candidate"])
                                for left in value["factors"] for right in value["factors"]
                                if left is not right][:count]
        add(value)
    for field in ("objective", "state", "registry", "baseline_registry", "baseline_support"):
        add(changed(base, "empty-" + field, lambda v, field=field: v.__setitem__(field, digest(0))))
    add(changed(base, "baseline-identity", lambda v: v.__setitem__("baseline", "other-baseline")))
    add(changed(base, "baseline-registry-mismatch", lambda v: v.__setitem__("baseline_registry", digest(9))))
    for index in (0, 1, 2):
        for field, value in (("registry", digest(9)), ("support", digest(0)),
                             ("admitted", False), ("legal", False), ("cost", 0)):
            add(changed(base, f"factor-{index}-{field}",
                        lambda v, i=index, f=field, x=value: v["factors"][i].__setitem__(f, x)))
        add(changed(base, f"factor-{index}-baseline-duplicate",
                    lambda v, i=index: v["factors"][i].__setitem__("candidate", v["baseline"])))
    for field in ("candidate", "factor", "realization"):
        add(changed(base, "duplicate-" + field,
                    lambda v, f=field: v["factors"][2].__setitem__(f, v["factors"][0][f])))
    add(changed(base, "candidate-order", lambda v: v["factors"].reverse()))
    for field in ("candidate", "factor", "realization"):
        value = case("full-id-128-" + field, 1, 1)
        value["factors"][0][field] = "a" * 128
        add(value)
    add(changed(base, "full-decision-id-128", lambda v: v.__setitem__("decision", "._-:" * 32)))
    for index in (0, 1, 2):
        add(changed(base, f"edge-{index}-reversed", lambda v, i=index: v["edges"][i].update(
            left=v["edges"][i]["right"], right=v["edges"][i]["left"])))
        add(changed(base, f"edge-{index}-equal", lambda v, i=index: v["edges"][i].__setitem__("right", v["edges"][i]["left"])))
        add(changed(base, f"edge-{index}-empty-support", lambda v, i=index: v["edges"][i].__setitem__("support", digest(0))))
        for side, text in (("left", "aaa-unknown"), ("right", "zzz-unknown"), ("right", "local-no-intervention")):
            add(changed(base, f"edge-{index}-{side}-{text}", lambda v, i=index, s=side, t=text: v["edges"][i].__setitem__(s, t)))
    add(changed(base, "edge-duplicate", lambda v: v["edges"].append(deepcopy(v["edges"][0]))))
    add(changed(base, "edge-order", lambda v: v["edges"].reverse()))
    for omitted in range(3):
        add(changed(base, f"missing-pair-{omitted}", lambda v, i=omitted: v["edges"].pop(i)))
    add(case("missing-complete-pairs-127", 127, 16, complete=False))
    a, b, c = (row["candidate"] for row in base["factors"])
    for kind in (0, 1):
        value = case(f"constraint-kind-{kind}")
        value["constraints"] = [constraint(kind, a, b)]
        add(value)
        for label, delta in (
            ("equal", lambda v: v["constraints"][0].__setitem__("right", a)),
            ("reverse", lambda v: v["constraints"][0].update(left=b, right=a)),
            ("unknown-left", lambda v: v["constraints"][0].__setitem__("left", "aaa-unknown")),
            ("unknown-right", lambda v: v["constraints"][0].__setitem__("right", "zzz-unknown")),
            ("baseline", lambda v: v["constraints"][0].__setitem__("right", "local-no-intervention")),
            ("empty-support", lambda v: v["constraints"][0].__setitem__("support", digest(0))),
            ("duplicate", lambda v: v["constraints"].append(deepcopy(v["constraints"][0]))),
        ):
            add(changed(value, f"constraint-{kind}-{label}", delta))
    value = case("constraints-order")
    value["constraints"] = [constraint(1, b, c), constraint(0, a, b)]
    add(value)
    value = case("requirements-cycle", maximum=16)
    value["constraints"] = [constraint(1, a, b), constraint(1, b, c), constraint(1, c, a)]
    add(value)
    value = case("requirements-chain", maximum=16)
    value["constraints"] = [constraint(1, a, b), constraint(1, b, c)]
    add(value)
    value = case("cross-kind-same-pair", maximum=16)
    value["constraints"] = [constraint(0, a, b), constraint(1, a, b)]
    add(value)
    for gain in (I64_MIN, I64_MIN + 1, -1, 0, 1, I64_MAX - 1, I64_MAX):
        value = case(f"signed-factor-{gain}", 1, 1)
        value["factors"][0]["gain"] = gain
        add(value)
    for gain in (I64_MIN, -100, -1, 0, 1, I64_MAX):
        value = case(f"signed-pair-{gain}", 2, 2)
        value["edges"][0]["gain"] = gain
        add(value)
    for cost in (0, 1, 999_999, 1_000_000, 1_000_001, 1 << 63, U64_MAX):
        value = case(f"full-cost-{cost}", 1, 1)
        value["factors"][0]["cost"] = cost
        add(value)
    value = case("total-gain-overflow", 2, 2)
    value["factors"][0]["gain"] = I64_MAX
    value["factors"][1]["gain"] = 1
    add(value)
    value = case("id-peer-order-intermediate-overflow", 3, 3)
    value["factors"][0]["gain"] = 1
    value["factors"][1]["gain"] = 1
    value["factors"][2]["gain"] = 2
    value["edges"][0]["gain"] = I64_MAX
    value["edges"][1]["gain"] = -2
    value["edges"][2]["gain"] = 1
    add(value)
    for costs in ((1, 1, 1), (2, 1, 3), (3, 2, 1)):
        value = case("gain-cost-id-" + "-".join(map(str, costs)), maximum=3, budget=3)
        for row, cost in zip(value["factors"], costs):
            row.update(gain=1, cost=cost)
        add(value)
    # Multiple simultaneous failures retain the original first-error order.
    value = case("all-prefix-failures", 128, U64_MAX, U64_MAX, complete=False)
    value["edges"] = [deepcopy(base["edges"][0]) for _ in range(513)]
    value["constraints"] = [constraint(0, a, b) for _ in range(513)]
    value["objective"] = digest(0)
    add(value)
    for first in range(5):
        value = case(f"prefix-first-{first}")
        if first <= 0:
            value["maximum"] = U64_MAX
        if first <= 1:
            value["edges"] = [deepcopy(base["edges"][0]) for _ in range(513)]
        if first <= 2:
            value["constraints"] = [constraint(0, a, b) for _ in range(513)]
        if first <= 3:
            value["budget"] = U64_MAX
        value["objective"] = digest(0)
        add(value)
    value = deepcopy(base)
    value["label"] = "duplicate-before-factor-registry-support-flags-cost"
    value["factors"][1].update(candidate=a, factor=value["factors"][0]["factor"],
                                 registry=digest(0), support=digest(0), admitted=False, legal=False, cost=0)
    add(value)
    value = deepcopy(base)
    value["label"] = "candidate-loop-before-global-order"
    value["factors"].reverse()
    value["factors"][2]["legal"] = False
    add(value)
    value = deepcopy(base)
    value["label"] = "edge-before-constraint-before-completeness"
    value["edges"][0]["support"] = digest(0)
    value["edges"].pop()
    value["constraints"] = [constraint(0, a, a)]
    add(value)
    rng = random.Random(0x4C4F43414C534844)
    for index in range(96):
        n = rng.randrange(9)
        maximum = rng.randrange(17)
        value = case(f"deterministic-mixture-{index:03}", n, maximum, rng.choice((0, 1, 3, 50, 1_000_000)))
        for row in value["factors"]:
            row["gain"] = rng.choice((I64_MIN, -40, -1, 0, 1, 10, 100, I64_MAX))
            row["cost"] = rng.choice((1, 2, 10, 1_000_000, U64_MAX))
        for edge in value["edges"]:
            edge["gain"] = rng.choice((I64_MIN, -30, -1, 0, 1, 20, I64_MAX))
        constraints = []
        for kind in (0, 1):
            for left in value["factors"]:
                for right in value["factors"]:
                    if left is right or (kind == 0 and left["candidate"] > right["candidate"]):
                        continue
                    if rng.randrange(12) == 0:
                        constraints.append(constraint(kind, left["candidate"], right["candidate"]))
        value["constraints"] = constraints
        add(value)
    assert len({row["label"] for row in values}) == len(values)
    return values


def original_input(value):
    """Lossless fixture transport; unlike the bounded ABI it includes oversize vectors."""
    out = bytearray(struct.pack("<Q", 1))
    def number(number):
        out.extend(struct.pack("<Q", number & U64_MAX))
    def identifier(text):
        raw = text.encode("ascii")
        out.extend(struct.pack("<I", len(raw)))
        out.extend(raw)
    identifier(value["decision"])
    for field in ("objective", "state", "registry"):
        out.extend(value[field])
    number(value["budget"])
    number(value["maximum"])
    identifier(value["baseline"])
    out.extend(value["baseline_registry"])
    out.extend(value["baseline_support"])
    out.extend(struct.pack("<I", len(value["factors"])))
    for row in value["factors"]:
        for field in ("candidate", "factor", "realization"):
            identifier(row[field])
        out.extend((int(row["admitted"]), int(row["legal"])))
        number(row["gain"])
        number(row["cost"])
        out.extend(row["registry"])
        out.extend(row["support"])
    out.extend(struct.pack("<I", len(value["edges"])))
    for row in value["edges"]:
        identifier(row["left"])
        identifier(row["right"])
        number(row["gain"])
        out.extend(row["support"])
    out.extend(struct.pack("<I", len(value["constraints"])))
    for row in value["constraints"]:
        out.append(row["kind"])
        identifier(row["left"])
        identifier(row["right"])
        out.extend(row["support"])
    return bytes(out)
