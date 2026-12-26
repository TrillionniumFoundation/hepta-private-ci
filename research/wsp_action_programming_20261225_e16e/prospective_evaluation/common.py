import ast
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path


def require(condition, code):
    if not condition:
        raise ValueError(code)


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def pin(body):
    return dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())


def read(path, expected=None):
    path = Path(path)
    before = path.stat()
    require(path.is_file() and not path.is_symlink() and before.st_size <= 64 << 20, "INPUT_FILE")
    body = path.read_bytes()
    after = path.stat()
    require((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), "INPUT_CHANGED")
    if expected is not None:
        require(pin(body) == {name: expected[name] for name in ("bytes", "sha256")}, "INPUT_IDENTITY")
    return body


def document(path, expected=None):
    body = read(path, expected)
    return json.loads(gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body)


def member(root, entry):
    relative = Path(entry["file"])
    require(not relative.is_absolute() and ".." not in relative.parts, "MEMBER_SCOPE")
    return read(Path(root) / relative, entry)


def save(path, value):
    with Path(path).open("xb") as stream:
        stream.write(wire(value))


def module(path, label):
    specification = importlib.util.spec_from_file_location(label, path)
    loaded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(loaded)
    return loaded


def feature_definition(body, risk):
    nodes = [node for node in ast.parse(body).body if isinstance(node, ast.FunctionDef) and node.name == "feature_rows"]
    require(len(nodes) == 1, "FEATURE_AST")
    namespace = {"F": Fraction, "r": risk}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "original_feature_rows", "exec"), namespace)
    return namespace["feature_rows"], pin(ast.dump(nodes[0], include_attributes=False).encode())
