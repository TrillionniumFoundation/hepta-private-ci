"""New explicit adapter of pinned original numerical AST nodes.
No Torch/NumPy, model or data import at module import. Not the missing historical panel.
"""
from __future__ import annotations
import ast
import dataclasses
import hashlib
import math
from pathlib import Path
import stat
import sys
import types

SOURCE_PINS = {
    "train_small_models.py": (13207, "2d8c4e54fe67e77002cf320ede173a50178c9cfdd609b2cdd40b2801bfc500bb"),
    "confirmatory/baselines.py": (5055, "62863d8e9f52fc617e459703175465504fd69b119bff2da5a622b5dad0da7866"),
    "review_followup/methods.py": (7732, "4eb64ef631042ec4c9ab6a6c2401a1dbba57d2774272fc1aadd55f1d555450d2"),
    "harness.py": (14388, "52b3a3c18cc5c4ea980a0dbde81acd4315d569f620a424efd290b8a4ea063dba"),
    "confirmatory/prepare.py": (6646, "ff241d7109c732cb07fac024987b81c0cf180846c89b7891496d38f444b34caf"),
}

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_original(root, relative):
    need(relative in SOURCE_PINS, "source outside fixed node scope")
    root = Path(root)
    need(root.is_absolute(), "source root must be absolute")
    path = root / relative
    need(path.resolve(strict=True).is_relative_to(root.resolve(strict=True)), "source escaped root")
    need(stat.S_ISREG(path.lstat().st_mode), "source must be a regular non-symlink")
    raw = path.read_bytes()
    wanted_bytes, wanted_sha = SOURCE_PINS[relative]
    need(len(raw) == wanted_bytes and digest(raw) == wanted_sha, "source identity mismatch: " + relative)
    return raw.decode("utf-8")

def one_top_node(tree, name):
    found = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            found.append(node)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            if isinstance(node.targets[0], ast.Name) and node.targets[0].id == name:
                found.append(node)
    need(len(found) == 1, "original node not unique: " + name)
    return found[0]

def one_method(tree, class_name, method_name):
    owner = one_top_node(tree, class_name)
    need(isinstance(owner, ast.ClassDef), "expected original class")
    found = [n for n in owner.body if isinstance(n, ast.FunctionDef) and n.name == method_name]
    need(len(found) == 1, "original method not unique")
    return found[0]

def install_nodes(module_name, relative, source, nodes, dependencies, report):
    need(module_name not in sys.modules, "node module may be assembled only once")
    namespace = types.ModuleType(module_name)
    namespace.__dict__.update(dependencies)
    namespace.__file__ = relative
    before = [ast.dump(n, include_attributes=False) for n in nodes]
    descriptors = []
    for n, dumped in zip(nodes, before):
        segment = ast.get_source_segment(source, n)
        need(segment is not None, "selected source segment missing")
        descriptors.append({
            "name": getattr(n, "name", None) or n.targets[0].id,
            "node_type": type(n).__name__, "lineno": n.lineno, "end_lineno": n.end_lineno,
            "source_segment_sha256": digest(segment.encode("utf-8")),
            "AST_sha256_current_python": digest(dumped.encode("utf-8")),
        })
    body = ast.Module(body=nodes, type_ignores=[])
    code = compile(body, relative, "exec", dont_inherit=True, optimize=0)
    need(before == [ast.dump(n, include_attributes=False) for n in nodes], "compile altered AST")
    # Dataclass needs this explicit adapter module. No original import name is replaced.
    sys.modules[module_name] = namespace
    try:
        exec(code, namespace.__dict__)
    except BaseException:
        namespace.__dict__["__assembly_failed__"] = True
        raise
    report.append({"path": relative, "sha256": digest(source.encode("utf-8")), "selected_nodes": descriptors})
    return namespace

def assemble(source_root, torch):
    """Caller must own the separately frozen numerical admission and limits."""
    need(torch.__version__ == "2.14.1+cpu", "requires frozen Torch 2.14.1+cpu")
    report = []
    texts = {p: read_original(source_root, p) for p in SOURCE_PINS}
    trees = {p: ast.parse(t, filename=p) for p, t in texts.items()}
    base = "hepta_dec9_cloud_current_nodes_v1"
    p = "train_small_models.py"
    model = install_nodes(base + ".model", p, texts[p],
                          [one_top_node(trees[p], "MLP32")],
                          {"nn": torch.nn}, report)
    p = "confirmatory/baselines.py"
    names = ["CONFIG", "clone", "candidates", "bias_outlier"]
    baseline = install_nodes(base + ".baseline", p, texts[p],
                             [one_top_node(trees[p], x) for x in names],
                             {"torch": torch, "MLP32": model.MLP32}, report)
    need(baseline.CONFIG["analytical"]["margin"] == 3.0, "margin changed")
    need(baseline.CONFIG["analytical"]["ridge_factor"] == 1.0, "ridge changed")
    need(baseline.CONFIG["analytical"]["pinv_rtol"] == 1e-5, "rtol changed")
    p = "review_followup/methods.py"
    names = ["WEIGHT", "BIAS", "activation", "metric", "diagnose", "byte_equal",
             "valid_weight", "Proposal", "directions", "analytical_grid", "adam"]
    methods = install_nodes(base + ".methods", p, texts[p],
                            [one_top_node(trees[p], x) for x in names],
                            {"torch": torch, "F": torch.nn.functional, "MLP32": model.MLP32,
                             "baselines": baseline, "math": math, "dataclass": dataclasses.dataclass}, report)
    p = "harness.py"
    metrics = install_nodes(base + ".metrics", p, texts[p],
                            [one_method(trees[p], "Evaluator", "metrics")],
                            {"torch": torch, "MODEL_FACTORY": model.MLP32}, report)
    p = "confirmatory/prepare.py"
    data = install_nodes(base + ".data", p, texts[p], [one_top_node(trees[p], "data_for")],
                         {"torch": torch}, report)
    return types.SimpleNamespace(
        model_factory=model.MLP32, baselines=baseline, methods=methods,
        original_metrics=metrics.metrics, original_data_for=data.data_for,
        assembly_report=report, source_files_parsed=5,
        Python_selected_node_compilations=5, original_full_modules_imported=0,
    )
