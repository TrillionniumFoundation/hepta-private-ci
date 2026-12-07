"""Declared candidate compositions, source groups, and structural challenges.

Composition labels describe construction, not outcome labels. In particular,
an intended mutation can be semantically valid at a degenerate parameter.
"""

import ast
import random

from .model_protocol import digest
from .software_tasks import BUILDERS, CONTEXTS


COMPOSITIONS = {"reference_and_mutant": (0, 1), "two_mutants": (1, 2),
                "two_equivalent_references": (0, 3)}


class RenameLocals(ast.NodeTransformer):
    def __init__(self, names):
        self.names = names

    def visit_Name(self, node):
        if node.id in self.names:
            node.id = self.names[node.id]
        return node

    def visit_arg(self, node):
        if node.arg in self.names:
            node.arg = self.names[node.arg]
        return node


def alpha_rename(source, slot):
    tree = ast.parse(source)
    locals_ = {node.arg for node in ast.walk(tree) if isinstance(node, ast.arg)}
    locals_.update(node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store))
    names = {name: f"value_{slot}_{index}" for index, name in enumerate(sorted(locals_))}
    return ast.unparse(ast.fix_missing_locations(RenameLocals(names).visit(tree)))+"\n"


def task_pairs(task, family, group, seed, renamed=False):
    group_id, slot = group
    sources = task["sources"][:3]+[task["sources"][0]+"# equivalent source spelling\n"]
    cases = []
    for index, source in enumerate(sources):
        if renamed:
            source = alpha_rename(source, slot)+("# equivalent source spelling\n" if index == 3 else "")
        public = dict(schema="hepta.software-view.v1", context=CONTEXTS[family], specification=task["spec"], source=source)
        cases.append(dict(task_id=digest(public), source_group=group_id, split=group_id.rsplit("/", 2)[0],
            family=family, public=public, parameters=task["parameters"], inputs=task["inputs"]))
    if len({case["task_id"] for case in cases}) != 4:
        raise ValueError("four distinct public candidate observations required")
    result = []
    for composition, indices in COMPOSITIONS.items():
        pair = [cases[index] for index in indices]
        pair_id = group_id+"/"+composition
        random.Random(int(digest([seed, pair_id])[:16], 16)).shuffle(pair)
        result.append(dict(pair_id=pair_id, source_group=group_id, composition=composition, cases=pair))
    return result


def mixed_cases(seed, groups, slot_base, split, renamed=False):
    if type(groups) is not int or not 1 <= groups <= 16:
        raise ValueError("bounded registered group count required")
    rng, result = random.Random(seed), []
    for family, builder in BUILDERS.items():
        for index in range(groups):
            slot = slot_base+index
            task = builder(rng, slot)
            result.extend(task_pairs(task, family, (f"{split}/{family}/{index}", slot), seed, renamed))
    return result


def mixed_edges():
    result = []
    for a in (1, 3):
        for b in (0, 2):
            lo, hi = -9, 11
            expressions = [f"min({hi}, max({lo}, {a} * x + {b}))",
                           f"min({hi}, max({lo}, {a} * (x + {b})))",
                           f"max({hi}, min({lo}, {a} * x + {b}))"]
            task = dict(spec=f"Compute {a} times x plus {b}, then clamp the result to [{lo}, {hi}], including both bounds.",
                sources=[f"def solve(x):\n    return {expression}\n" for expression in expressions],
                parameters=dict(a=a, b=b, lo=lo, hi=hi), inputs=[[x/4] for x in range(-32, 33)])
            result.extend(task_pairs(task, "affine_clip", (f"mixed-edge/affine_clip/a{a}b{b}", 0), 977101))
    return result
