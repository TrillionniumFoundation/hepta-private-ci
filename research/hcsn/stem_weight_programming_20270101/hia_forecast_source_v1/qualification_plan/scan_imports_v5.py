"""Conservative eager-import inventory by AST; no candidate import or execution."""
import ast
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
document = json.loads((ROOT / "IMPORT_TEXT_v5.json").read_bytes())
pool = document["pool"]
paths = set(document["repo_paths"]) | set(pool)
todo = list(document["roots"])
seen, missing, external, standard, edges = set(), set(), set(), set(), []


def locations(name, path):
    if name.startswith("."):
        level = len(name) - len(name.lstrip("."))
        parent = Path(path).parent
        for _ in range(level - 1):
            parent = parent.parent
        stem = name[level:].replace(".", "/")
        return [(parent / (stem + ".py")).as_posix(),
                (parent / stem / "__init__.py").as_posix()]
    return [prefix + name.replace(".", "/") + suffix
            for prefix in ("hia/", "hia/tests/")
            for suffix in (".py", "/__init__.py")]


class Imports(ast.NodeVisitor):
    def __init__(self):
        self.names = set()

    def visit_Import(self, node):
        self.names.update(alias.name for alias in node.names)

    def visit_ImportFrom(self, node):
        module = "." * node.level + (node.module or "")
        self.names.add(module)
        prefix = "." * node.level + ((node.module + ".") if node.module else "")
        self.names.update(prefix + item.name for item in node.names)

    def visit_FunctionDef(self, node):
        pass

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef


while todo:
    path = todo.pop()
    if path in seen:
        continue
    seen.add(path)
    if path not in pool:
        missing.add(path)
        continue
    visitor = Imports()
    visitor.visit(ast.parse(pool[path], filename=path))
    for name in sorted(visitor.names):
        top = name.split(".")[0]
        if top in sys.stdlib_module_names:
            standard.add(top)
            continue
        candidates = locations(name, path)
        matched = [p for p in candidates if p in paths]
        if not matched:
            parent = name.rsplit(".", 1)[0]
            owner = locations(parent, path)
            if not any(p in paths for p in owner):
                external.add(name)
        for target in matched:
            edges.append({"from": path, "import": name, "to": target})
            todo.append(target)
result = {
    "scope": "Conservative module/class-level imports; method and function bodies are excluded.",
    "candidate_imports_executed": 0,
    "roots": document["roots"], "visited": sorted(seen),
    "missing_repo_sources": sorted(missing), "external_names": sorted(external),
    "standard_library_names": sorted(standard), "edges": edges,
}
print(json.dumps(result))
