"""Reuse exact audited storage definitions without importing optimizer modules."""
import ast
import hashlib
import json
from pathlib import Path
import struct
import numpy as np

raw = (Path(__file__).parent / 'tensor_io_source.py').read_bytes()
tree = ast.parse(raw.decode())
names = {'canonical', 'no_duplicates', 'decode_f32', 'encode_f32'}
nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names
         or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'TENSORS' for t in n.targets)]
assert len(nodes) == len(names) + 1
exec(compile(ast.Module(body=nodes, type_ignores=[]), 'pinned/tensor_io_source.py', 'exec'), globals())
