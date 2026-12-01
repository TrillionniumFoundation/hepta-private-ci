"""Load only audited author function definitions after complete source identity checks.
No original author module imports, main, evaluator, dataset loader or writer call.
DRAFT: the adapter must authenticate the runtime and three data inputs separately.
"""
import ast
import copy
import hashlib
from pathlib import Path
import re

AUTHOR_SOURCES = {
    "quant.py": (3409, "0d17e88faf172f091dae5e89e8ea6f22adcf65f22f94edd3e1dfc8fe2d0704fc",
        ("qmax_for", "_bshape", "rtn_quantize", "dequantize")),
    "eval_llm.py": (5096, "02f47052f8e8b832761566ed04246ae12d7e673770644126e3ef0ae320d3c8c1",
        ("apply_edits",)),
    "eval_layerwise.py": (2469, "a6f6d4e8d271d6eade7284ecfad0e7a63fa75b337fa49d7d1e0a1091064c450a",
        ("chunk_blocks",)),
    "reference_methods.py": (6892, "915c92748655e486048aebbe1c123617aebbd1b2e970dde5b98d6955f2aaeb4b",
        ("u_of", "balance_groups", "kernel_balance", "fc_row_balance")),
}
LAYERS = ("conv1", "conv2", "conv3", "conv4", "fc")


def load(np, root):
    namespace = {"np": np, "copy": copy, "re": re, "LAYERS": LAYERS}
    originals, modules = {}, []
    for filename, (size, digest, names) in AUTHOR_SOURCES.items():
        raw = (Path(root) / filename).read_bytes()
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("complete author source pin: " + filename)
        originals[filename] = {"bytes": size, "sha256": digest}
        tree = ast.parse(raw.decode("utf-8"), filename=filename)
        definitions = [node for node in tree.body
                       if isinstance(node, ast.FunctionDef) and node.name in names]
        if len(definitions) != len(names) or {node.name for node in definitions} != set(names):
            raise ValueError("exact author function set")
        if any(node.decorator_list for node in definitions):
            raise ValueError("unexpected author decorator")
        modules.append((filename, ast.Module(body=definitions, type_ignores=[])))
    # No definition executes until every whole source has been authenticated.
    for filename, module in modules:
        exec(compile(module, "pinned-author-functions/" + filename, "exec"), namespace)
    selected = {name: namespace[name] for _, _, names in AUTHOR_SOURCES.values() for name in names}
    return selected, originals
