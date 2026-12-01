"""DRAFT: authenticate complete author source and expose only fixed definitions.
This module performs no download, training, model import, or top-level author run.
The caller must authenticate runtime/inputs and supply the reviewed observer.
"""
import ast
import hashlib

SOURCES = {
    "quant.py": (3409, "0d17e88faf172f091dae5e89e8ea6f22adcf65f22f94edd3e1dfc8fe2d0704fc",
        ("_bshape", "dequantize", "conv3x3", "relu", "maxpool2", "forward_folded"),
        ("LAYERS",)),
    "data.py": (1493, "649b45402dd2354ac27256d85e4e527689989a2d9c99d504dccfb336cdc60cc8",
        ("_load_batches", "normalize"), ("MEAN", "STD", "CLASSES")),
    "evaluate.py": (1174, "773bad4596bf716a0a6846cc78f3483d21fad36a8afb40dd97de850bbc473cee",
        ("predict",), ()),
    "ptq_calibrated.py": (5264, "4f0d12a1bfbbac5c109cc08b59402c23ae3d550eeda572cb6a82c5d38451f182",
        ("T", "layer_op", "post", "float_targets", "adaround_layer"), ()),
}


def extract(originals, namespace):
    if set(originals) != set(SOURCES):
        raise ValueError("exact four authenticated source files")
    compiled, record = [], {}
    # Every complete file identity precedes definition/decorator/constant execution.
    for name, (size, sha, functions, assignments) in SOURCES.items():
        raw = originals[name]
        if type(raw) is not bytes or len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("whole author source: " + name)
        tree = ast.parse(raw.decode("utf-8"), filename=name)
        body, seen_f, seen_a = [], [], []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in functions:
                if node.name == "float_targets":
                    if (len(node.decorator_list) != 1 or
                        ast.dump(node.decorator_list[0], include_attributes=False) !=
                        ast.dump(ast.parse("torch.no_grad()").body[0].value, include_attributes=False)):
                        raise ValueError("original no_grad decorator")
                elif node.decorator_list:
                    raise ValueError("unexpected decorator")
                body.append(node); seen_f.append(node.name)
            elif (isinstance(node, ast.Assign) and len(node.targets) == 1 and
                  isinstance(node.targets[0], ast.Name) and node.targets[0].id in assignments):
                body.append(node); seen_a.append(node.targets[0].id)
        if tuple(seen_f) != functions or tuple(seen_a) != assignments:
            raise ValueError("fixed AST subset/order")
        compiled.append((name, ast.Module(body=body, type_ignores=[])))
        record[name] = {"bytes": size, "sha256": sha, "functions": list(functions),
                        "assignments": list(assignments), "whole_original_body_unchanged": True}
    for name, module in compiled:
        exec(compile(module, "pinned-author/" + name, "exec"), namespace)
    return namespace, record
