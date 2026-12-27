"""Verify the finite lower and upper witnesses without importing the solver."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import sys
import json
from time import process_time_ns, perf_counter_ns

ROOT = Path(__file__).parent
FIELDS = frozenset(range(6))


def check(ok):
    if not ok:
        raise ArithmeticError("invalid code witness")


def content(mask):
    return frozenset(i for i in FIELDS if mask & (1 << i))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def consultations(name):
    yield from ((FIELDS-{i}, {i}) for i in FIELDS)
    if name == "isolated":
        yield from ((set(), {i}) for i in FIELDS)
        return
    for a, b in combinations(FIELDS, 2):
        if a//2 != b//2:
            continue
        unknown = {a, b}
        if name == "none":
            yield set(), unknown
        for i, j in combinations(sorted(FIELDS-unknown), 2):
            if i//2 == j//2:
                continue
            if name != "common" or i%2 == j%2:
                yield {i, j}, unknown


def verify(name, report):
    colors = {}
    for j, group in enumerate(report["code"]):
        check(group)
        for v in group:
            check(v not in colors)
            colors[v] = j
    check(set(colors) == set(range(1, 64)))
    seen = list(consultations(name))
    vertices = set(report["clique"])
    expected = set(combinations(sorted(vertices), 2))
    edges = set()
    observations = 0
    narrow = 0
    for offered, unknown in seen:
        table = {}
        for vertex in colors:
            view = content(vertex) & offered
            answer = bool(content(vertex) & unknown)
            key = (view, colors[vertex])
            if key not in table:
                table[key] = answer, []
            check(table[key][0] == answer)
            table[key][1].append(vertex)
            observations += 1
        narrow += sum(len(v[1]) == 1 for v in table.values())
        for a, b in combinations(sorted(colors), 2):
            if offered & (content(a) ^ content(b)):
                continue
            if bool(content(a)&unknown) != bool(content(b)&unknown):
                edges.add((a, b))
    check(expected <= edges and len(vertices) == len(report["code"]))
    check(len(edges) == report["edges"] and len(seen) == report["conditions"])
    width = 0
    while 2**width < len(vertices):
        width += 1
    check(width == report["width"])
    return dict(letters=len(vertices), bits=width, disjoint_pairs=len(expected), edges=len(edges),
                contexts=len(seen), states=observations, fully_inferred=narrow)


def main():
    record = json.loads((ROOT/"palette.json").read_bytes())
    for k, v in record["files"].items():
        check(digest(ROOT/k) == v)
    check(record["results"]["common"]["code"] == record["results"]["independent"]["code"])
    answer = {k: verify(k, record["results"][k]) for k in ("common", "independent", "none", "isolated")}
    return dict(results=answer, files={k: digest(ROOT/k) for k in ("palette.json", "verify.py")})


if __name__ == "__main__":
    check(len(sys.argv) == 2)
    start = process_time_ns(), perf_counter_ns()
    result = main()
    cost = process_time_ns()-start[0], perf_counter_ns()-start[1]
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(total=cost)), file=stream)
    print(json.dumps(result, sort_keys=True, indent=2))
