"""Recover the import closure of four pinned upstream regression modules.

The source objects are read-only. Every copied byte is verified against the
fixed Git tree. This never edits scripts/ or a production Rust crate.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "credit"))
from branch_review import NUMERICS, Objects

ROOTS = ("hepta_pred1.test_models", "hepta_cells.test_dependency_integration",
         "hepta_cells.test_semantic_numerics", "hepta_cells.test_temporal_numerics")


def module_name(path):
    text = path.removeprefix("scripts/").removesuffix(".py").replace("/", ".")
    return text.removesuffix(".__init__")


def dependencies(module, path, source, available):
    package = module if path.endswith("/__init__.py") else module.rpartition(".")[0]
    result = set()
    for i in range(1, len(module.split("."))):
        ancestor = ".".join(module.split(".")[:i])
        if ancestor in available:
            result.add(ancestor)
    for node in ast.walk(ast.parse(source, filename=path)):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                root = package.split(".")[:len(package.split("."))-node.level+1]
                base = ".".join(root+([node.module] if node.module else []))
            else:
                base = node.module or ""
            names = [base]+[base+"."+alias.name for alias in node.names]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            # Include explicit module names used by subprocess -m invocations.
            names = [node.value]
        result.update(name for name in names if name in available)
    return result-{module}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    if args.destination.exists():
        raise ValueError("destination must be new; never overwrite an audited patch")
    paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", NUMERICS,
        "--", "scripts/hepta_cells", "scripts/hepta_pred1"], cwd=args.repository,
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1")).decode().splitlines()
    available = {module_name(path): path for path in paths if path.endswith(".py")}
    objects = Objects(args.repository)
    found, graph, pending = {}, {}, set(ROOTS)
    while pending:
        current = sorted(pending-found.keys())
        if not current:
            break
        with ThreadPoolExecutor(max_workers=6) as pool:
            sources = list(pool.map(lambda name: objects.read(NUMERICS, available[name]), current))
        pending = set()
        for name, raw in zip(current, sources):
            found[name] = raw
            graph[name] = sorted(dependencies(name, available[name], raw, available))
            pending.update(graph[name])
    args.destination.mkdir(parents=True)
    records = []
    for name, raw in sorted(found.items()):
        original = available[name]
        path = args.destination / original.removeprefix("scripts/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        records.append(dict(module=name, original_path=original,
            destination=path.relative_to(args.destination).as_posix(),
            **objects.sources[NUMERICS+":"+original]))
    manifest = dict(source_commit=NUMERICS, roots=ROOTS, source_file_count=len(found),
        available_python_file_count=len(available), import_and_subprocess_module_graph=graph,
        files=records, extraction_is_not_production_adoption=True)
    (args.destination.parent / "UPSTREAM.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    print(json.dumps(dict(copied=len(found), available=len(available), destination=str(args.destination)),
                     sort_keys=True))


if __name__ == "__main__":
    main()
