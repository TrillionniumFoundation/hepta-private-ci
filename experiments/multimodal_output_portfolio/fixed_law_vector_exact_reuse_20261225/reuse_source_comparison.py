"""Read-only AST comparison, not a numerical qualification or model import."""
import ast
import copy
from pathlib import Path
from reuse_dependencies import REFERENCE, REFERENCE_MANIFEST, identity, verify_source


class Normalize(ast.NodeTransformer):
    def visit_Constant(self, node):
        substitutions = {"logical_backup_requests": "implicit_attempted",
                         "logical_backup_completed": "implicit_completed",
                         "before_logical_backup": "before_implicit",
                         "logical_backup_returned": "implicit_returned"}
        if type(node.value) is str and node.value in substitutions:
            node.value = substitutions[node.value]
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        if (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "cache" and node.func.attr == "backup"):
            if (node.keywords or [getattr(v, "id", None) for v in node.args]
                    != ["node_id", "action", "nominal", "children", "ordinal"]):
                raise ValueError("The cache call no longer binds the original action/children and ordinal")
            node.func = ast.Name(id="backup", ctx=ast.Load())
            node.args = [ast.Name(id=v, ctx=ast.Load()) for v in ("driver", "action", "nominal", "children")]
        return node


def compare():
    verify_source(REFERENCE, REFERENCE_MANIFEST)
    here = Path(__file__).resolve().parent
    old, new = REFERENCE / "vector_solver.py", here / "reuse_solver.py"
    trees = [ast.parse(p.read_text(), filename=str(p)) for p in (old, new)]
    results = {}
    for name in ("reserve", "solve"):
        nodes = [next(n for n in ast.walk(t) if isinstance(n, ast.FunctionDef) and n.name == name) for t in trees]
        a, b = ast.dump(nodes[0], include_attributes=False), ast.dump(
            Normalize().visit(copy.deepcopy(nodes[1])), include_attributes=False)
        if a != b:
            raise ValueError("The complete logical " + name + " body changed beyond the declared cache substitution")
        results[name] = True
    outer = [next(n for n in t.body if isinstance(n, ast.FunctionDef)) for t in trees]
    # The old file starts with record_payload; select its actual compile function explicitly.
    outer[0] = next(n for n in trees[0].body if isinstance(n, ast.FunctionDef) and n.name == "compile_model")
    failures = [next(n for n in fn.body if isinstance(n, ast.Try)).handlers for fn in outer]
    if ast.dump(ast.Module(body=failures[0], type_ignores=[])) != ast.dump(ast.Module(body=failures[1], type_ignores=[])):
        raise ValueError("The original compile failure-prefix handler changed")
    return {"schema": "hepta.exact-reuse.static-source-comparison.v1", "reference": identity(old),
            "candidate": identity(new), "normalized_nested_bodies_equal": results,
            "failure_handler_equal": True,
            "normalization": "Four ledger/phase names and one exact cache.backup call only",
            "scope": "No numerical output or whole-program equivalence claim; new admission/cache/index/owner need separate review"}


if __name__ == "__main__":
    import json
    print(json.dumps(compare(), sort_keys=True, indent=2))
