"""Freeze exact source bytes and verify the payload without executing any model."""

import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess


OUT = Path(__file__).resolve().parent
REPOSITORY = OUT.parent / "hepta-private-ci"
SOURCE_REF = "60f4d38498221be8083edd5e7ab19b8c7fcc8de8"
SOURCE_PATHS = (
    "scripts/hepta_pred1/__init__.py", "scripts/hepta_pred1/models.py",
    "scripts/hepta_ci_exec.py",
    "scripts/pyproject.toml", "scripts/hepta_cells/requirements.txt",
)

registration = json.loads((OUT / "REGISTRATION.json").read_text())
for registered_name, expected in registration["files"].items():
    registered_bytes = (OUT / registered_name).read_bytes()
    if len(registered_bytes) != expected["bytes"] or hashlib.sha256(registered_bytes).hexdigest() != expected["sha256"]:
        raise ValueError("frozen registration changed: " + registered_name)


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPOSITORY), *args])


def git_oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


objects = {}


def proof_object(oid, kind):
    if oid not in objects:
        data = git("cat-file", kind, oid)
        if git_oid(kind, data) != oid:
            raise ValueError("original object hash differs")
        objects[oid] = dict(type=kind, data_base64=base64.b64encode(data).decode())
    return base64.b64decode(objects[oid]["data_base64"])


commit = proof_object(SOURCE_REF, "commit")
root_tree = commit.split(b"\n", 1)[0][5:].decode()


def lookup(path):
    tree_oid = root_tree
    parts = path.split("/")
    for index, name in enumerate(parts):
        tree = proof_object(tree_oid, "tree")
        offset, match = 0, None
        while offset < len(tree):
            space = tree.index(b" ", offset)
            zero = tree.index(b"\0", space)
            if tree[space + 1:zero].decode() == name:
                match = (tree[offset:space].decode(), tree[zero + 1:zero + 21].hex())
            offset = zero + 21
        if match is None:
            raise ValueError("source not found: " + path)
        if index == len(parts) - 1:
            return match
        if match[0] != "40000":
            raise ValueError("source ancestor is not a directory")
        tree_oid = match[1]
    raise ValueError("empty source path")


files, sources, edges = [], {}, []
for name in SOURCE_PATHS:
    mode, blob = lookup(name)
    data = git("cat-file", "blob", blob)
    if git_oid("blob", data) != blob or git("show", SOURCE_REF + ":" + name) != data:
        raise ValueError("source identity differs")
    sources["vendor/" + name] = data
    files.append(dict(path=name, mode=mode, git_blob=blob, bytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest(), origin_commit=SOURCE_REF,
                      role="runtime_source" if name.endswith(".py") else "environment_reference"))
    if name.endswith(".py"):
        syntax = ast.parse(data, filename=name)
        package = name.removeprefix("scripts/").removesuffix(".py").split("/")[:-1]
        for node in ast.walk(syntax):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [".".join(package[:len(package) - node.level + 1] + [node.module])
                           if node.level and node.module else node.module or ""]
            for module in modules:
                if module.split(".", 1)[0] not in {"hepta_pred1", "hepta_cells"}:
                    continue
                resolved = "scripts/" + module.replace(".", "/") + ".py"
                if resolved not in SOURCE_PATHS:
                    raise ValueError("unresolved local import: " + module)
                edges.append(dict(importer=name, line=node.lineno, module=module, resolved=resolved))

manifest = dict(
    schema="hepta.head-symmetry-release-source-projection.v1",
    source_control_commit=None, source_ref=SOURCE_REF, repository_tree=root_tree,
    source_ref_role="Exact original vendored paths; not a full checkout or a tested CI identity.",
    files=files, git_objects=objects, project_import_edges=edges,
    source_file_count=len(files), source_total_bytes=sum(item["bytes"] for item in files),
    original_numerical_sources_modified=False, original_ci_executor_modified=False,
    numpy_pin="2.3.5", python_support_range=">=3.10",
    source_proof_limits="Git hashes establish content and path membership under the named source commit, not repository trust, formal CI admission, merge or adoption authority.",
    ci_approval_authority=False, merge_authority=False, adoption_authority=False,
)
dump(OUT / "source_manifest.json", manifest)
for path, data in sources.items():
    destination = OUT / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)

for name in ("protocol.json", "source_manifest.json", "DERIVATION.zh-CN.md", "README.md", "verify_artifacts.py", "REGISTRATION.json", "EXECUTION_PLAN.json"):
    sources[name] = (OUT / name).read_bytes()
sources["run_job.py"] = (OUT / "runner_body.py").read_bytes()
payload = dict(files={name: dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                                base64=base64.b64encode(data).decode())
                      for name, data in sorted(sources.items())})
compressed = gzip.compress(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(),
                           compresslevel=9, mtime=0)
encoded = base64.b85encode(compressed).decode()
literal = "\n".join("    " + repr(encoded[index:index + 100]) for index in range(0, len(encoded), 100))
template = (OUT / "launcher_template.py").read_text()
source = (template.replace("__PAYLOAD_SHA256__", hashlib.sha256(compressed).hexdigest())
          .replace("__PAYLOAD_LITERAL__", literal))
ast.parse(source, filename="source.py")
(OUT / "source.py").write_text(source)

# Only these two pure provenance functions and stdlib imports are evaluated.
# Never import original models, run launcher main, create kernels or call Adam.
syntax = ast.parse(source)
safe = [node for node in syntax.body if isinstance(node, (ast.Import, ast.ImportFrom))
        or isinstance(node, ast.FunctionDef) and node.name in {"git_oid", "verified_sources"}
        or isinstance(node, ast.Assign) and any(isinstance(target, ast.Name)
              and target.id in {"SOURCE_REF", "PAYLOAD_SHA256", "PAYLOAD_B85"} for target in node.targets)]
namespace = {}
exec(compile(ast.Module(body=safe, type_ignores=[]), "static-source-proof", "exec"), namespace)
observed_compressed = base64.b85decode(namespace["PAYLOAD_B85"].encode())
if hashlib.sha256(observed_compressed).hexdigest() != namespace["PAYLOAD_SHA256"]:
    raise ValueError("embedded compressed payload differs")
observed = json.loads(gzip.decompress(observed_compressed))
members = {}
for name, item in observed["files"].items():
    data = base64.b64decode(item["base64"], validate=True)
    if data != sources[name] or len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError("embedded source member differs")
    members[name] = data
namespace["verified_sources"](json.loads(members["source_manifest.json"]), members)
parsed = []
for path, data in members.items():
    if path.endswith(".py"):
        ast.parse(data, filename=path)
        parsed.append(path)
for path in ("build_job.py", "launcher_template.py", "source.py"):
    ast.parse((OUT / path).read_bytes(), filename=path)
    parsed.append(path)

dump(OUT / "BUILD_RECORD.json", dict(
    schema="hepta.head-symmetry-release-static-build.v1", status="static_verified_not_executed",
    source_ref=SOURCE_REF, original_source_files=len(files), git_proof_objects=len(objects),
    packaged_files=len(members), ast_parsed_files=parsed,
    files={name: dict(bytes=(OUT / name).stat().st_size,
                     sha256=hashlib.sha256((OUT / name).read_bytes()).hexdigest())
           for name in ("source.py", "protocol.json", "source_manifest.json", "runner_body.py",
                        "launcher_template.py", "verify_artifacts.py", "DERIVATION.zh-CN.md", "README.md",
                        "REGISTRATION.json", "EXECUTION_PLAN.json")},
    embedded_payload_sha256=hashlib.sha256(compressed).hexdigest(),
    original_source_git_proofs_verified=True, exact_embedded_bytes_verified=True,
    local_model_imports=0, local_model_calls=0, local_optimizer_steps=0,
    local_test_runs=0, worker_runs=0, package_installation_attempted=False,
    ci_approval_authority=False, merge_authority=False, adoption_authority=False,
))
print(json.dumps({"source_py_bytes": (OUT / "source.py").stat().st_size,
                  "source_py_sha256": hashlib.sha256((OUT / "source.py").read_bytes()).hexdigest(),
                  "source_files": len(files), "git_objects": len(objects),
                  "packaged_files": len(members), "status": "static_verified_not_executed"}, sort_keys=True))
