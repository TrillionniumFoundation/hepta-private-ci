"""Standard-library-only check of the controlled cohort extraction."""

import ast
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGIN_SHA256 = "7d0083e0c006f39e07b3de5ffa3cb8ab1389030de51850ccca02d52a999e5c1d"
ORIGIN_COMMIT = "203ecfe8ef6db7d846639f943c28e548127fd867"


class _CanonicalNames(ast.NodeTransformer):
    def visit_Name(self, node):
        if node.id in ("self", "state"):
            node.id = "PHYSICAL_STATE"
        return node


def _tail(function):
    first = next(
        i
        for i, node in enumerate(function.body)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "density"
            for target in node.targets
        )
    )
    body = ast.Module(body=function.body[first:], type_ignores=[])
    return ast.dump(_CanonicalNames().visit(body), include_attributes=False)


def verify():
    origin = (HERE.parent / "renewal_vjp/manual.py").read_bytes()
    extracted = (HERE / "cohort.py").read_bytes()
    origin_tree, new_tree = ast.parse(origin), ast.parse(extracted)
    cls = next(
        node
        for node in origin_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "RenewalTape"
    )
    old_function = next(
        node
        for node in cls.body
        if isinstance(node, ast.FunctionDef) and node.name == "vjp"
    )
    new_function = next(
        node
        for node in new_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "cohort_vjp"
    )
    old_tail, new_tail = _tail(old_function), _tail(new_function)
    result = {
        "origin_commit": ORIGIN_COMMIT,
        "origin_sha256": hashlib.sha256(origin).hexdigest(),
        "expected_origin_sha256": ORIGIN_SHA256,
        "extracted_sha256": hashlib.sha256(extracted).hexdigest(),
        "normalized_body_ast_sha256": hashlib.sha256(old_tail.encode()).hexdigest(),
        "old_source_unchanged": hashlib.sha256(origin).hexdigest() == ORIGIN_SHA256,
        "normalized_ast_equal": old_tail == new_tail,
        "normalization": "Only self/state identifiers; ignore line/column locations.",
        "qualification_transferred": False,
    }
    result["passed"] = result["old_source_unchanged"] and result["normalized_ast_equal"]
    return result


if __name__ == "__main__":
    import json

    result = verify()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
