"""Create transient, ordered V2 profiles and check the strict child contract locally."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

from archive_receipts import choose, native_receipt, parse
from dispatch_eval import PIN, prepare
from dispatch_fit import ROUTES
from head_profile import Q, evaluate_checked, shared
from prefix import ACTIONS, DOMAINS, HERE, require


def helper(root):
    path = root/"qualification/cell_circuit_route_20261208/native_inference_port.py"
    require(sha256(path.read_bytes()).hexdigest() ==
            "acb4fd616e2d89b7f43ad9920f3e6c990ec2dcc15ff9915b1fd440e2ea314b2f", "port source")
    spec = importlib.util.spec_from_file_location("pinned_port", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def row(h):
    return dict(cell_id=h.cell, input_width=h.inputs, action_width=h.actions,
                weights_q24=list(h.weights), bias_q24=list(h.bias),
                abstain_threshold_q24=h.threshold, expected_head_digest=h.key.hex())


def profile(d, heads, rule, port):
    h = heads[rule]
    return dict(profile="hepta.native.cell-circuit.v2", generation=h.epoch,
                encoder_digest=h.encoder.hex(), input_schema="public-binary-q24-"+h.encoder.hex(),
                output_schema=port.action_contract_schema(ACTIONS[d], "first_maximum", 0),
                router=row(h), branches=[dict(edge_id="branch-"+k, head=row(heads[k]))
                                         for k in ROUTES[rule]],
                abstain_edge="abstain", minimum_margin_q24=0,
                selection_rule="first_maximum", cases=[])


def audit(d, heads, rule, port, scores, p, x):
    doc = profile(d, heads, rule, port)
    root = sha256(port.canonical(doc).encode()).hexdigest()
    digest = sha256()
    unique = 0
    correct = 0
    old = 0
    total = 0
    profile_count = 0
    keys = set()
    for start in range(0, len(x), 256):
        doc["cases"] = [dict(request_id=f"public:{d}:{rule}:{i}",
                             features_q24=[Q*int(v) for v in x[i, :-1]])
                        for i in range(start, min(start+256, len(x)))]
        encoded = port.canonical(doc).encode()
        cases, policy = parse(encoded)
        keys.add(policy.key.hex())
        profile_count += 1
        digest.update(sha256(encoded).digest())
        for i, case in enumerate(cases, start):
            features = tuple(case["features_q24"])
            batch = shared(1, policy.router.encoder, policy.cells, features, features)
            decision, inner, router = native_receipt(policy, case["request_id"], batch)
            require(router == tuple(scores[rule][i, :-2]), "router")
            j = router.index(max(router))
            edge, child = policy.edges[j]
            require(inner["selected_edge_id"] == edge, "edge")
            values, (halt, receipt) = evaluate_checked(child, batch)
            require(values == tuple(scores[ROUTES[rule][j]][i]), "child")
            z = values[:-2]
            idx = choose(z, halt)
            label = None if idx is None else ACTIONS[d][idx]
            require(port.strict_action(z, halt, ACTIONS[d]) == label, "action semantics")
            old += int(z.index(max(z)) == p.y[i])
            correct += int(idx is not None and idx == p.y[i])
            unique += int(idx is not None)
            total += 1
            digest.update(bytes.fromhex(decision)+receipt)
    require(len(keys) == 1 and total == len(x), "profile coverage")
    return dict(rows=total, first_correct=old, strict_correct=correct, abstentions=total-unique,
                policy=keys.pop(), profile=root, profiles=profile_count, replay=digest.hexdigest())


def main(root, folder, hepta):
    port = helper(hepta)
    result = dict(lock=PIN, rust_executed_here=False)
    reference = json.loads((HERE/"dispatch_results.json").read_text())
    for d in DOMAINS:
        _, p, x, heads, scores = prepare(root, folder, d)
        result[d] = {}
        for rule in ROUTES:
            r = audit(d, heads, rule, port, scores, p, x)
            require(r["first_correct"] == reference[d]["all"][rule]["correct"], "matrix")
            result[d][rule] = r
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
