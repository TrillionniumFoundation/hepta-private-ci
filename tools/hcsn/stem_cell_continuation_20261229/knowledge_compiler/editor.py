"""Finite error-guided syntax proposal; never imports evaluator or reference."""

from pathlib import Path
import json
from .schema import Rule, lit

GRAMMAR = {
    "max_added_rules": 1,
    "max_candidates": 4,
    "head_relation": "edge",
    "body_input_relations": ["road", "bridge"],
    "orientation": ["forward", "reverse"],
    "body_literals": 1,
    "variables": ["?x", "?y"],
    "types": ["Node", "Node"],
    "constants": False,
    "future_data_access": False,
}


def propose_from_saved_errors(error_path, grammar):
    if grammar != GRAMMAR:
        raise ValueError("editor grammar differs from the fixed protocol")
    observations = json.loads(Path(error_path).read_text())
    implicated = set()
    support = {}
    for observation in observations:
        missing = {tuple(f) for f in observation["missing"] if f[0] == grammar["head_relation"]}
        for fact in observation["facts"]:
            if fact[0] not in grammar["body_input_relations"]:
                continue
            for orientation, pair in (("forward", tuple(fact[1:])), ("reverse", tuple(reversed(fact[1:])))):
                if (grammar["head_relation"], *pair) in missing:
                    implicated.add(fact[0])
                    support[fact[0] + ":" + orientation] = support.get(fact[0] + ":" + orientation, 0) + 1
    candidates = []
    for source in sorted(implicated):
        for orientation in grammar["orientation"]:
            body_terms = ("?x", "?y") if orientation == "forward" else ("?y", "?x")
            name = "repair_" + source + "_" + orientation
            candidates.append(Rule(name, lit(grammar["head_relation"], "?x", "?y"),
                                   (lit(source, *body_terms),)))
    if len(candidates) > grammar["max_candidates"]:
        raise ValueError("candidate edit budget exceeded")
    return tuple(candidates), support
