import ast
import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import zlib

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write(root, name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    path = root / name
    with path.open("xb") as stream:
        stream.write(raw)
    return {"path": str(path), **pin(raw)}

def imports(statements):
    for node in statements:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        for name in ("body", "orelse", "finalbody"):
            child = getattr(node, name, None)
            if isinstance(child, list):
                yield from imports(child)
        for handler in getattr(node, "handlers", []):
            yield from imports(handler.body)

def main(config):
    root = Path(config["output"])
    root.mkdir(exist_ok=False)
    (root / "PREPARE_SOURCE_IDENTITIES_V1.py").write_text(config["source"])
    origin = Path(config["source_root"])
    raw = (origin / "SOURCE_FREEZE_V1.json").read_bytes()
    assert pin(raw) == config["source_freeze"]
    frozen = json.loads(raw)
    mappings = {}
    packet = []
    before = []
    def add(path, relative, expected):
        value = path.read_bytes()
        actual = pin(value)
        assert actual == {key: expected[key] for key in ("bytes", "sha256")}, path
        before.append({"path": str(path), **actual})
        packet.append({"relative_path": relative, **actual,
                       "data_b64": base64.b64encode(value).decode()})
    for row in frozen["files"]:
        add(origin / row["relative_path"], "source_root/" + row["relative_path"], row)
    relocated = copy.deepcopy(frozen)
    revisions = []
    basis_repo = config["basis_repo"].rstrip("/") + "/"
    for index, (original, changed) in enumerate(zip(frozen["basis"], relocated["basis"])):
        path = Path(original["path"])
        relative = ("basis_repo/" + original["path"][len(basis_repo):] if original["path"].startswith(basis_repo)
                    else "basis_originals/%03d/" % index + path.name)
        assert relative not in mappings.values()
        mappings[original["path"]] = relative
        changed["path"] = relative
        assert {k:v for k,v in changed.items() if k!="path"} == {k:v for k,v in original.items() if k!="path"}
        add(path, relative, original)
        revisions.append({"original_path": original["path"], "execution_relative_path": relative,
                          "bytes": original["bytes"], "sha256": original["sha256"]})
    execution_raw = (json.dumps(relocated, sort_keys=True, indent=2) + "\n").encode()
    path_revision = {"schema": "hepta.compute-prefix-source-path-revision.v1",
        "original_freeze": config["source_freeze"], "execution_freeze": pin(execution_raw),
        "original_science_files": len(frozen["files"]), "basis_count": len(revisions),
        "changes": "only basis[i].path; every other field and all source bytes unchanged",
        "child_working_directory": "the newly created compute_choice_prefix_work root",
        "original_absolute_paths_written_on_provider": False, "files": revisions}
    for name, value in (("SOURCE_FREEZE_ORIGINAL_V1.json", raw),
                        ("SOURCE_FREEZE_EXECUTION_V1.json", execution_raw)):
        with (root / name).open("xb") as stream:
            stream.write(value)
    revision_pin = write(root, "PATH_RELOCATION_V1.json", path_revision)
    modules = config["modules"]
    visited, pending, imported_stdlib, graph = set(), ["shared_capture_compute_choice_v1.qualify_prefix_bounds"], set(), []
    forbidden = {"torch","numpy","PIL","requests","urllib","http","socket","ssl","ctypes"}
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        module = modules[name]
        value = Path(module["path"]).read_bytes()
        assert pin(value) == {k:module[k] for k in ("bytes","sha256")}
        tree = ast.parse(value, filename=module["path"])
        package = name if module["package"] else name.rsplit(".",1)[0]
        dependencies, standard = set(), set()
        if not module["package"]:
            dependencies.add(package)
        for node in imports(tree.body):
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            else:
                prefix = package.split(".")[:len(package.split("."))-node.level+1] if node.level else []
                resolved = ".".join(prefix + ([node.module] if node.module else []))
                names = [resolved]
                if node.module is None:
                    names += [resolved + "." + item.name for item in node.names if resolved + "." + item.name in modules]
            for target in names:
                first = target.split(".")[0]
                assert first not in forbidden, (name, target)
                if first in sys.stdlib_module_names or first in sys.builtin_module_names:
                    standard.add(target)
                else:
                    assert target in modules, (name, target)
                    dependencies.add(target)
        imported_stdlib.update(standard)
        pending.extend(sorted(dependencies-visited))
        visited.add(name)
        graph.append({"module": name, **module, "imports": sorted(dependencies), "stdlib_imports": sorted(standard)})
    assert set(modules) == visited, sorted(set(modules)-visited)
    audit = {"schema": "hepta.compute-prefix-static-import-review.v1", "passed": True,
        "modules": sorted(graph,key=lambda x:x["module"]), "module_count": len(graph),
        "stdlib_imports": sorted(imported_stdlib), "candidate_imports": 0, "model_calls": 0,
        "scope": "module-level transitive imports plus full-read fixed qualify run call path",
        "dormant_native_definition": "copy_native imports subprocess and defines CopyStochasticRunner; fixed qualification only reads BINARY_PIN and never constructs or calls the runner",
        "source_only_basis_plaintext_reads": len(frozen["basis"]),
        "original_freeze": config["source_freeze"]}
    audit_pin = write(root, "IMPORT_AND_IDENTITY_READBACK_V1.json", audit)
    packet_raw = json.dumps({"files":packet},sort_keys=True,separators=(",",":")).encode()
    with (root / "SCIENCE_PACKET_PREVIEW_V1.json").open("xb") as stream:
        stream.write(packet_raw)
    for row in before:
        assert pin(Path(row["path"]).read_bytes()) == {k:row[k] for k in ("bytes","sha256")}
    receipt = {"schema": "hepta.compute-prefix-source-preparation.v1", "passed": True,
        "all_originals_unchanged": True, "source_files": len(frozen["files"]),
        "basis_files":len(revisions), "source_and_basis_bytes":sum(row["bytes"] for row in before),
        "execution_freeze":pin(execution_raw), "path_revision":revision_pin, "import_audit":audit_pin,
        "payload_preview":pin(packet_raw),
        "payload_preview_zlib_b64_bytes":len(base64.b64encode(zlib.compress(packet_raw,9))),
        "final_rendered_source_not_yet_built":True, "scientific_executions":0, "provider_calls":0}
    receipt_pin = write(root, "SOURCE_PREPARATION_RECEIPT_V1.json", receipt)
    print(json.dumps({"receipt":receipt_pin, **receipt}))

if __name__ == "__main__":
    main(json.load(sys.stdin))
