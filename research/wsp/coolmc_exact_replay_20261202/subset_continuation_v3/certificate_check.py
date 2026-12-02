"""Check exact value certificates without rerunning a neural network or solving values.

Bellman substitution plus reverse reachability proves the least solution on a
finite Markov chain, independently of the original functional-graph solver.
"""
from collections import defaultdict, deque
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from transporter_model import ACTIONS, INITIAL, SourceModel


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_graph(source, limit, budget):
    parsed = SourceModel(source, limit)
    pending, seen, graph = deque([INITIAL]), {INITIAL}, {}
    while pending:
        budget()
        state = pending.popleft()
        choices = {} if state[2] == limit else parsed.edges(state)
        graph[state] = choices
        for targets in choices.values():
            if sum(targets.values()) != 1 or any(p <= 0 for p in targets.values()):
                raise ValueError("invalid exact source transition")
            for target in targets:
                if target not in seen:
                    seen.add(target)
                    pending.append(target)
        if len(seen) > 20000:
            raise ValueError("fixed source graph cap")
    return graph


def choose(graph, state_index, logits, decoder):
    selected = {}
    for state, choices in graph.items():
        if not choices:
            continue
        row = logits[state_index[state]]
        if len(row) != 6 or not np.isfinite(row).all():
            raise ValueError("finite fixed logits")
        if decoder == "official_first_available":
            winner = 0
            for index in range(1, 6):
                if row[index] > row[winner]:
                    winner = index
            action = ACTIONS[winner]
            selected[state] = action if action in choices else sorted(choices)[0]
        elif decoder == "masked_argmax_control":
            allowed = [i for i, a in enumerate(ACTIONS) if a in choices]
            winner = allowed[0]
            for index in allowed[1:]:
                if row[index] > row[winner]:
                    winner = index
            selected[state] = ACTIONS[winner]
        else:
            raise ValueError("fixed decoder")
    return selected


def certify(graph, selected, values, limit, reserve, budget):
    if set(values) != set(graph):
        raise ValueError("complete certificate domain")
    reverse, reached, queue = defaultdict(list), set(), deque()
    edges_checked = 0
    for state, choices in graph.items():
        budget()
        value = values[state]
        if not 0 <= value <= 1:
            raise ValueError("probability interval")
        if state[2] == limit:
            if value != 1:
                raise ValueError("goal right operand must win")
            reached.add(state)
            queue.append(state)
        elif (reserve and state[3] and state[1] < reserve) or not choices:
            if value != 0:
                raise ValueError("failed/closed boundary")
        else:
            targets = choices[selected[state]]
            expected = sum((mass*values[target] for target, mass in targets.items()), Fraction(0))
            if value != expected:
                raise ValueError("exact Bellman residual")
            for target, mass in targets.items():
                if mass > 0:
                    reverse[target].append(state)
                    edges_checked += 1
    while queue:
        target = queue.popleft()
        for prior in reverse[target]:
            if prior not in reached:
                reached.add(prior)
                queue.append(prior)
    for state in set(graph)-reached:
        if values[state] != 0:
            raise ValueError("nonzero value outside goal-reachable states")
    # Every non-goal state in reached has a positive-probability path to a goal.
    # A finite closed recurrent class without a goal therefore cannot remain
    # inside reached. Its non-goal restriction is transient; Bellman has one
    # solution there. Boundary zero outside reached selects the least solution.
    return {"states": len(graph), "positive_probability_goal_reachable_states": len(reached),
            "zero_required_outside_goal_reachable": len(graph)-len(reached),
            "positive_edges_checked": edges_checked, "exact_Bellman_residual": 0,
            "least_fixed_point_certified": True}


def rational(pair):
    if len(pair) != 2 or any(type(v) is not int for v in pair) or pair[1] <= 0:
        raise ValueError("exact rational certificate syntax")
    value = Fraction(*pair)
    if [value.numerator, value.denominator] != pair:
        raise ValueError("canonical rational certificate")
    return value


def parameter_bytes(layers):
    return b"".join(struct.pack("<f", float(v)) for layer in layers
                    for matrix in (layer["W"], [layer["b"]]) for row in matrix for v in row)


def audit_original(root, budget):
    pins = {"execution_v1/RESULT.json": "2204ba31d192ea68c587d4943ac938cf18628de39142aec4c4f043ac518663bc",
            "execution_v1/VALUE_CERTIFICATES.json": "bbca7c2f0fafddf7f895e5b4bf1927737260bfc63a9bcd4072fd2fcd3a56fc91",
            "execution_v1/NATIVE_LOGITS.npz": "573001908ede9897d20f915eef291238262eec5610ad658aa576d96efb1f9ba0",
            "execution_v1/PATCH.json": "cb2bdcd1e590ef94bb94f6c22802277161699f5d5c0b5afc53709551217f87b8",
            "upstream/best.json": "dc2f9f2797c292043adb21925737ef805d2f90c7da836e4a30e1f17f5c73d4d7",
            "upstream/transporter.prism": "ae8b52ba2929b5d0f5498f65d01e86c9d8740b49f7205f44f2e81a7de00827c6"}
    for name, expected in pins.items():
        if sha((root/name).read_bytes()) != expected:
            raise ValueError("original evidence pin")
    certificate = json.loads((root/"execution_v1/VALUE_CERTIFICATES.json").read_bytes())
    with np.load(root/"execution_v1/NATIVE_LOGITS.npz", allow_pickle=False) as z:
        states, logits = z["states"].copy(), z["logits"].copy()
    if states.dtype != np.int64 or states.shape != (16496, 10) or logits.dtype != np.float32 or logits.shape != (4,16496,6):
        raise ValueError("original native cache shape/dtype")
    state_index = {tuple(row): index for index, row in enumerate(states)}
    if len(state_index) != len(states):
        raise ValueError("duplicate native cache state")
    records, graphs, original_values = [], {}, {}
    source = (root/"upstream/transporter.prism").read_text()
    for limit in (2,3):
        graph = source_graph(source, limit, budget)
        graphs[limit] = graph
        order = [tuple(row) for row in certificate[str(limit)]["states"]]
        if len(order) != len(set(order)) or set(order) != set(graph):
            raise ValueError("source-reenumerated certificate state domain")
        rows = certificate[str(limit)]["values"]
        expected_keys = {"/".join(map(str,(label,decoder,limit,reserve)))
                         for label in ("step1","step2","best","candidate")
                         for decoder in ("official_first_available","masked_argmax_control")
                         for reserve in (0,4)}
        if set(rows) != expected_keys:
            raise ValueError("complete original 32-case family")
        for key in sorted(rows):
            label, decoder, _, reserve_text = key.split("/")
            if len(rows[key]) != len(order):
                raise ValueError("complete value vector")
            values = dict(zip(order, map(rational, rows[key])))
            selected = choose(graph,state_index,logits[("step1","step2","best","candidate").index(label)],decoder)
            records.append({"key":key, **certify(graph,selected,values,limit,int(reserve_text),budget)})
            original_values[key] = values
    best = json.loads((root/"upstream/best.json").read_bytes())
    baseline = parameter_bytes(best["layers"])
    if baseline != (root/"execution_v1/baseline.f32").read_bytes():
        raise ValueError("all original parameter words")
    patch = json.loads((root/"execution_v1/PATCH.json").read_bytes())
    expected_sites = {(1,row,col) for row in (2,6,7,8,9,17) for col in (14,15)}
    if len(patch) != 12 or {(p["layer"],p["row"],p["column"]) for p in patch} != expected_sites:
        raise ValueError("exact patch domain")
    for item in patch:
        layer, row, col = item["layer"],item["row"],item["column"]
        before = best["layers"][layer]["W"][row][col]
        if struct.pack("<f",before).hex() != item["before_f32_hex"]:
            raise ValueError("before-word patch check")
        best["layers"][layer]["W"][row][col] = struct.unpack("<f",bytes.fromhex(item["after_f32_hex"]))[0]
    candidate = parameter_bytes(best["layers"])
    if candidate != (root/"execution_v1/candidate.f32").read_bytes():
        raise ValueError("actual candidate all-word join")
    if baseline != (root/"execution_v1/inverse.f32").read_bytes():
        raise ValueError("full inverse restoration")
    return ({"status":"COMPLETE","algorithm":"Exact Bellman substitution plus reverse goal reachability",
             "cases":records,"model_forwards":0,"new_value_solves":0,
             "old_parameter_words":len(baseline)//4,"changed_parameter_words":12,
             "complete_candidate_and_inverse_byte_check":True},
            graphs, original_values, states, logits)
