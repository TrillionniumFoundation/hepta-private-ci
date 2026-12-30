"""Pinned input, source and tail helpers for the fixed CPU validation."""
import ast
import copy
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import sys
import tarfile
import types


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def parsed(raw):
    def unique(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def number(value):
        result = float(value)
        need(math.isfinite(result), "NONFINITE_JSON_FLOAT")
        return result
    return json.loads(raw, object_pairs_hook=unique, parse_float=number,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cgroup():
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            root = Path("/sys/fs/cgroup") / line[3:].lstrip("/")
            return {key: (root/key).read_text().strip()
                    for key in ("memory.max", "memory.peak", "memory.events", "cpu.max")}
    raise ValueError("MISSING_SELF_CGROUP")


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": sha(raw)}


def load_payload(path, protocol):
    raw = path.read_bytes()
    need(len(raw) == protocol["private_payload"]["archive_bytes"], "PRIVATE_ARCHIVE_BYTES")
    need(sha(raw) == protocol["private_payload"]["archive_sha256"], "PRIVATE_ARCHIVE_SHA")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        total = 0
        for member in archive.getmembers():
            name = member.name
            p = PurePosixPath(name)
            need(member.isfile() and not p.is_absolute() and ".." not in p.parts
                 and "\\" not in name and name not in files, "PRIVATE_ARCHIVE_REGULAR_UNIQUE_PATH")
            need(0 <= member.size <= 4*2**20, "PRIVATE_ARCHIVE_MEMBER_LIMIT")
            total += member.size
            need(total <= 8*2**20 and len(files) < 200, "PRIVATE_ARCHIVE_TOTAL_LIMIT")
            files[name] = archive.extractfile(member).read()
            need(len(files[name]) == member.size, "PRIVATE_ARCHIVE_MEMBER_LENGTH")
    mraw = files["PRIVATE_MANIFEST.json"]
    need(sha(mraw) == protocol["private_payload"]["manifest_sha256"], "PRIVATE_MANIFEST_SHA")
    manifest = parsed(mraw)
    need(manifest["measurement_indices"] == protocol["measurement_indices"], "PRIVATE_FIXED_ROWS")
    need(set(files) == set(manifest["files"]) | {"PRIVATE_MANIFEST.json"}, "NO_UNDECLARED_PRIVATE_FILES")
    for name, spec in manifest["files"].items():
        need(len(files[name]) == spec["bytes"] and sha(files[name]) == spec["sha256"],
             "PRIVATE_MEMBER_DIGEST")
    return files, manifest


def source_module(name, raw):
    module = types.ModuleType(name)
    module.__file__ = "<pinned-private-source:"+name+">"
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def source_class(raw, name, namespace):
    nodes = [node for node in ast.parse(raw.decode()).body
             if isinstance(node, ast.ClassDef) and node.name == name]
    need(len(nodes) == 1, "ONE_PINNED_ADAPTER_CLASS")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned-"+name+">", "exec"), namespace)
    return namespace[name], sha(ast.dump(nodes[0], include_attributes=False).encode())


def derived_tails(common_raw, common):
    classes = [n for n in ast.parse(common_raw.decode()).body
               if isinstance(n, ast.ClassDef) and n.name == "DecisionModel"]
    need(len(classes) == 1, "ONE_ORIGINAL_DECISION_MODEL")
    forwards = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == "forward"]
    need(len(forwards) == 1, "ONE_ORIGINAL_FORWARD")
    nodes = forwards[0].body
    def assignment(node, name):
        return (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name)
    start_logits = next(i for i, n in enumerate(nodes) if assignment(n, "logits"))
    start_p = next(i for i, n in enumerate(nodes) if assignment(n, "p"))
    start_act = next(i for i, n in enumerate(nodes) if assignment(n, "act_logits"))
    need(ast.unparse(nodes[start_logits]) == "logits = self.scorer(m).squeeze(-1).float()",
         "ORIGINAL_DOWNSTREAM_SPLIT")
    need(ast.unparse(nodes[start_act]) == "act_logits = self.act_head(act_input)",
         "ORIGINAL_ACT_SPLIT")
    downstream = ast.parse("def cached_downstream(self, m, h, marker_mask):\n pass\n").body[0]
    downstream.body = copy.deepcopy(nodes[start_logits:])
    features = ast.parse("def original_act_input(self, logits, h, marker_mask):\n pass\n").body[0]
    features.body = copy.deepcopy(nodes[start_p:start_act])
    features.body.append(ast.Return(value=ast.Name(id="act_input", ctx=ast.Load())))
    module = ast.fix_missing_locations(ast.Module(body=[downstream, features], type_ignores=[]))
    ns = dict(common.__dict__)
    exec(compile(module, "<exact-original-forward-tail>", "exec"), ns)
    return ns["cached_downstream"], ns["original_act_input"], sha(ast.dump(module, include_attributes=False).encode())

