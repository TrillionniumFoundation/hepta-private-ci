"""Read only an already-recorded SMT query; no solver or subject import.

This inventories syntax and exact shared subexpressions. It does not apply
semantic rewrites, decide satisfiability, or establish a new refinement.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "ndu_box_machine_proof_resource_v2" / "qualification"
QUERY = SOURCE / "queries/04-core_to_final_image_return_abort_and_caller_bytes.smt2"
QUERY_SHA = "c94e24bbe4dfe5f17bebb93be6a4a4b930a88451caf14210b7d022a2cb02243a"


def parse(text):
    if any(c in text for c in ('"', '|', ';')):
        raise ValueError("This inventory accepts only the actual simple syntax")
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    result, stack, depth = [], [], 0
    for token in tokens:
        if token == "(":
            stack.append([])
            depth = max(depth, len(stack))
        elif token == ")":
            if not stack:
                raise ValueError("unbalanced close")
            value = tuple(stack.pop())
            (stack[-1] if stack else result).append(value)
        else:
            if not stack:
                raise ValueError("top-level atom")
            stack[-1].append(token)
    if stack:
        raise ValueError("unbalanced open")
    return tuple(result), len(tokens), depth


def node_count(value):
    if isinstance(value, str):
        return 0, 1
    counts = [node_count(x) for x in value]
    return 1 + sum(x[0] for x in counts), sum(x[1] for x in counts)


def resolve(value, env, bindings):
    if isinstance(value, str):
        return env.get(value, value)
    if value[0] == "let":
        if len(value) != 3:
            raise ValueError("let arity")
        updates = {}
        for name, expr in value[1]:
            if name in updates or name in bindings:
                raise ValueError("unexpected repeated binding")
            updates[name] = resolve(expr, env, bindings)
        bindings.update(updates)
        return resolve(value[2], {**env, **updates}, bindings)
    return tuple(resolve(x, env, bindings) for x in value)


def operator(value):
    return " ".join(value[0]) if isinstance(value[0], tuple) else value[0]


def expression_nodes(value):
    seen = set()
    def visit(v):
        if isinstance(v, str) or v in seen:
            return
        seen.add(v)
        # An indexed operator is metadata, not a separate value expression.
        for child in v[1:]:
            visit(child)
    visit(value)
    return seen


def main():
    data = QUERY.read_bytes()
    if len(data) != 27766 or hashlib.sha256(data).hexdigest() != QUERY_SHA:
        raise ValueError("original query identity differs")
    forms, tokens, depth = parse(data.decode("ascii"))
    assertions = [x[1] for x in forms if x[0] == "assert"]
    if len(assertions) != 4:
        raise ValueError("unexpected assertion inventory")
    bindings = {}
    violation = resolve(assertions[-1], {}, bindings)
    expressions = expression_nodes(violation)
    operators = Counter(operator(x) for x in expressions)
    declarations = [list(x[:2]) for x in forms if x[0] == "declare-fun"]
    pairs = []
    for core, machine in zip(range(7, 34, 2), range(54, 40, -1)):
        a, b = bindings[f"a!{core}"], bindings[f"a!{machine}"]
        if a[0] != "and" or b[0] != "and":
            raise ValueError("expected recorded abort conjunction")
        pairs.append({"core_let": f"a!{core}", "machine_let": f"a!{machine}",
                      "conjuncts_each": [len(a) - 1, len(b) - 1],
                      "all_conjuncts_except_first_exactly_identical": a[2:] == b[2:],
                      "first_conjunct_exactly_identical": a[1] == b[1]})
    # Only count the actual ITE chain; do not evaluate conditions or simplify it.
    def ite_chain(value):
        chain = []
        while isinstance(value, tuple) and value[0] == "ite":
            chain.append(value)
            value = value[3]
        return chain, value
    return_sides = bindings["a!69"][1:]
    memory_sides = bindings["a!78"][1:]
    returns, memories = [], []
    for side in return_sides:
        chain, last = ite_chain(side)
        returns.append({"ITE_count": len(chain), "default": last,
                        "value_leaf_counts": dict(Counter(x[2] for x in chain))})
    for side in memory_sides:
        chain, last = ite_chain(side)
        memories.append({"ITE_count": len(chain), "default": last,
                         "every_then_leaf_is_initial_caller_bytes":
                         all(x[2] == "initial_caller_bytes" for x in chain)})
    raw_lists, raw_atoms = node_count(forms)
    result = {
        "schema": "hepta.ndu-recorded-smt.static-structure.v1",
        "query": {"path": str(QUERY), "bytes": len(data), "sha256": QUERY_SHA},
        "method": "stdlib token parsing, simultaneous let resolution, exact tuple identity only",
        "solver_imports": 0, "solver_queries": 0, "subject_calls": 0,
        "semantic_rewrites_applied": 0, "satisfiability_decided": False,
        "query_commands": dict(Counter(x[0] for x in forms)),
        "declarations": declarations, "token_count": tokens,
        "raw_list_nodes_excluding_artificial_top_list": raw_lists - 1,
        "raw_atom_occurrences": raw_atoms, "maximum_parenthesis_depth": depth,
        "let_binding_count": len(bindings),
        "distinct_resolved_value_expressions": len(expressions),
        "distinct_resolved_value_operator_counts": dict(sorted(operators.items())),
        "abort_pair_syntactic_tail_comparison": pairs,
        "return_ITE_chains": returns, "caller_memory_ITE_chains": memories,
        "limitations": [
            "A matching suffix does not yet prove the different domain conjuncts equivalent.",
            "No claim that different priority merge orders are equivalent was computed.",
            "The original fifth UNKNOWN result is unchanged.",
        ],
    }
    out = ROOT / "STRUCTURE_READBACK.public.json"
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with out.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"output": str(out), "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "summary": {k: result[k] for k in (
                          "token_count", "raw_list_nodes_excluding_artificial_top_list",
                          "raw_atom_occurrences", "maximum_parenthesis_depth",
                          "let_binding_count", "distinct_resolved_value_expressions",
                          "distinct_resolved_value_operator_counts")}}, sort_keys=True))


if __name__ == "__main__":
    main()
