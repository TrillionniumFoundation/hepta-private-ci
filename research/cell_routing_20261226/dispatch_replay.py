"""Compare individual durable routes with the frozen counterfactual matrix."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from dispatch_eval import PIN, prepare
from dispatch_fit import REF, ROUTES
from dispatch_journal import Journal
from dispatch_policy import Policy, diagram, wire
from head_profile import Q, sha, shared, verify_sources
from prefix import ACTIONS, DOMAINS, HERE, require


def frozen(d, heads, rule):
    router = heads[rule]
    children = tuple(("branch-" + k, heads[k]) for k in ROUTES[rule])
    inputs = sha(b"shadow.dispatch.batch.v1\0" + router.encoder)
    outputs = sha(b"shadow.dispatch.labels.v1\0" + wire(ACTIONS[d]))
    return Policy(router, children, "abstain", inputs, outputs)


def exercise(path, d, rule, heads, x, scores, p):
    policy = frozen(d, heads, rule)
    graph = diagram(policy)
    winners = {k: v[:, :-2].argmax(axis=1) for k, v in scores.items()}
    picked = winners[rule]
    trace = sha256()
    correct = 0
    blocks = 0
    edges = np.zeros(len(ROUTES[rule]), dtype=int)
    for start in range(0, len(x), 32):
        items = []
        for i in range(start, min(start+32, len(x))):
            features = tuple(int(n)*Q for n in x[i, :-1])
            batch = shared(1, policy.router.encoder, policy.cells, features, features)
            items.append((f"public:{d}:{rule}:{i}", batch))
        with Journal(path, policy, graph) as book:
            book.stage(items)
        with Journal(path, policy, graph) as book:
            results = book.complete(items)
            blocks += 1
            if start == 0:
                book.stage(items)
                require(book.complete(items) == results, "restart idempotence")
            for j, (key, record, result, action, edge) in enumerate(results):
                row = start+j
                k = picked[row]
                name = ROUTES[rule][k]
                require(edge == policy.edges[k][0] and action == winners[name][row], "dispatch")
                require(book.read(key) == (book.graph_key, record, result), "readback")
                edges[k] += 1
                correct += int(action == p.y[row])
                trace.update(key+sha(record)+result)
    with Journal(path, policy, graph) as book:
        done = book.reader.execute("SELECT count(*), count(result) FROM route").fetchone()
        require(done == (len(x), len(x)), "exact cardinality")
    return dict(tasks=len(set(p.group)), decisions=len(x), correct=correct,
                trace=trace.hexdigest(), reopen_blocks=blocks, branches=edges.tolist(),
                policy=policy.key.hex(), graph=graph["definition_digest"],
                nodes=len(graph["nodes"]), edges=len(graph["edges"]), effects=0)


def main(root, folder, rust):
    verify_sources(rust)
    for name, h in REF.items():
        require(sha256((rust / name).read_bytes()).hexdigest() == h, "Rust contract")
    reference = json.loads((HERE/"dispatch_results.json").read_text())
    require(reference["lock"] == PIN, "source")
    files = ["dispatch_policy.py", "dispatch_journal.py", "dispatch_replay.py",
             "dispatch_eval.py", "dispatch_results.json"]
    result = {"lock": PIN, "code": {f: sha256((HERE/f).read_bytes()).hexdigest() for f in files}}
    with TemporaryDirectory() as temp:
        for d in DOMAINS:
            _, p, x, heads, scores = prepare(root, folder, d)
            result[d] = {}
            for rule in ROUTES:
                db = Path(temp) / (d+"-"+rule+".db")
                summary = exercise(db, d, rule, heads, x, scores, p)
                r = reference[d]["all"][rule]
                require(summary["branches"] == r["branch_sizes"] and
                        summary["correct"] == r["correct"], "counterfactual")
                result[d][rule] = summary
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))
