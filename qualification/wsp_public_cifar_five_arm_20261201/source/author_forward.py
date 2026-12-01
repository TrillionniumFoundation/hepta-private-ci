"""Authenticate whole author files, then compile only unchanged fixed definitions.
The data open is bound to the already-authenticated original bytes, avoiding an
untrusted second path read. No original main, quantizer, evaluator cache or
training-data loader is imported/executed.
"""
import ast
import hashlib
import io
import pickle
from pathlib import Path
from support import read_regular

SOURCES = {
    "quant.py": (3409,"0d17e88faf172f091dae5e89e8ea6f22adcf65f22f94edd3e1dfc8fe2d0704fc",
                 ("conv3x3","relu","maxpool2","forward_folded"),()),
    "data.py": (1493,"649b45402dd2354ac27256d85e4e527689989a2d9c99d504dccfb336cdc60cc8",
                ("_load_batches","normalize"),("MEAN","STD","CLASSES")),
    "evaluate.py": (1174,"773bad4596bf716a0a6846cc78f3483d21fad36a8afb40dd97de850bbc473cee",
                    ("predict",),()),
}

def load(np, source_root, test_raw, data_root, progress, save):
    originals, compiled = {}, []
    for name,(size,sha,functions,assignments) in SOURCES.items():
        raw = read_regular(Path(source_root)/name, {"bytes":size,"sha256":sha})
        tree = ast.parse(raw.decode(), filename=name)
        chosen = []
        found_functions, found_assignments = [], []
        for node in tree.body:
            if isinstance(node,ast.FunctionDef) and node.name in functions:
                if node.decorator_list: raise ValueError("unexpected author decorator")
                chosen.append(node); found_functions.append(node.name)
            elif isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in assignments:
                chosen.append(node); found_assignments.append(node.targets[0].id)
        if tuple(found_functions)!=functions or tuple(found_assignments)!=assignments:
            raise ValueError("exact author AST subset")
        originals[name]={"bytes":size,"sha256":sha,"functions":list(functions),"assignments":list(assignments)}
        compiled.append((name, ast.Module(body=chosen,type_ignores=[])))
    opened = 0
    expected = Path(data_root)/"test_batch"
    def frozen_open(path, mode):
        nonlocal opened
        if Path(path)!=expected or mode!="rb" or opened!=0:
            raise ValueError("one exact authenticated test batch only")
        opened += 1
        progress["original_test_pickle_open_calls"] = opened
        return io.BytesIO(test_raw)
    namespace={"np":np,"Path":Path,"pickle":pickle,"open":frozen_open}
    # All whole author sources were checked before any definition or constant ran.
    for name,module in compiled:
        exec(compile(module,"pinned-author/"+name,"exec"),namespace)
    save("AUTHOR_SUBSET_AUTHENTICATION", originals)
    return namespace
