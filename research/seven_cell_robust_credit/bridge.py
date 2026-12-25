"""Native selection -> Rust versioned population -> native read. No reference mask on C."""
import json
from pathlib import Path
import sys

import numpy as np

from circuit import Circuit, HERE, digest, encode, fit
from evaluate import require
from paid import neighbors, vote, write


def project(folder, libraries, visible, out):
    out.mkdir(mode=0o700)
    selected, evidence = out/"selection", out/"evidence"
    fit(folder, libraries, selected, evidence)
    obj = json.loads(selected.read_bytes())
    tables = json.loads(evidence.read_bytes())
    api = Circuit(libraries)
    require(obj["libraries"] == api.libs, "version")
    projection, queries = [], []
    with np.load(visible, allow_pickle=False) as data:
        for idx, policies, (aa, bb) in zip(np.ndindex(4, 32, 2), obj["actions"], tables, strict=True):
            i, seed, metric = idx
            key = f"{i}_{seed}"
            bank, y = data[key], data[key+"_y"]
            a, c = data[key+"_a"], data[key+"_c"]
            cut = c.shape[1]
            width = bank.shape[1]-cut
            _, ra = neighbors(a, bank[:, :cut], metric)
            median = int(np.partition(ra, (len(a)-1)//2)[(len(a)-1)//2])
            near, r = neighbors(c, bank[:, :cut], metric)
            pred, count = vote(y, near)
            groups = [api.call("perceive", int(count[j]), int(y[near[j, 0]] == pred[j]),
                               int(r[j]), median) for j in range(len(c))]
            histogram = np.bincount(groups, minlength=32).tolist()
            projection.append([aa, bb, histogram, *policies])
            queries.append([key, metric, int(data[key+"_offset"]), width, pred.tolist(), groups])
    write(out/"projection.json", encode(projection))
    write(out/"queries", encode(queries))
    record = dict(queries=digest(out/"queries"), selection=digest(selected),
                  projection=digest(out/"projection.json"), evidence=digest(evidence),
                  libraries=api.libs, calls=obj["calls"], extra_perception=api.calls["perceive"])
    print(json.dumps(record, indent=2, sort_keys=True))


def select_orders(api, requests, results):
    require(len(results) == len(requests) == 256, "coverage")
    orders = []
    for j, (request, row) in enumerate(zip(requests, results, strict=True)):
        key, m, offset, width, pred, groups = request
        require(row["task"] == j and row["rows"] == len(pred) == len(groups), "misaligned")
        pairs = row["groups"]
        require(all(type(g) is int and 4 <= g < 32 and type(bit) is int and bit in (0, 1)
                    for g, bit in pairs), "decision")
        decision = dict(pairs)
        require(len(decision) == len(pairs) and set(groups) <= set(decision), "missing groups")
        policy = sum(value << g for g, value in pairs)
        left, picks = len(groups)*width, []
        for i, g in enumerate(groups):
            n = api.call("read_gate", policy, g, width, left)
            require(n in (0, width) and n <= left, "charge")
            if n:
                picks.append(i)
                left -= n
        require(len(picks) == row["reads"], "reads")
        orders.append([key, m, offset, width, pred, picks])
    return orders


def serve(libraries, queries, outputs, out):
    # Public qualification replay. A host would have to authenticate the current
    # selection and source frontier on every new request.
    lock = json.loads((HERE/"bridge_lock.json").read_bytes())
    expected = json.loads((HERE/"handoff.json").read_bytes())["population"]
    require(lock["projection"] == expected["input_sha256"], "projection")
    require(digest(queries) == lock["queries"] and digest(outputs) == expected["results_sha256"],
            "read set")
    api = Circuit(libraries)
    require(api.libs == lock["libraries"], "wrong kernel")
    proposed = select_orders(api, json.loads(queries.read_bytes()), json.loads(outputs.read_bytes()))
    write(out, encode(proposed))
    print(json.dumps(dict(calls=dict(api.calls), order=digest(out))))


if __name__ == "__main__":
    {"project": project, "serve": serve}[sys.argv[1]](*map(Path, sys.argv[2:]))
