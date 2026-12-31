"""Check the explicit Python manifest consumer without inventing a Cargo owner."""

import ast
import hashlib
import json
import tomllib

MODULE = "external_system_manifest_encoding"
TOOL = "tools/hepta-engineering-control"
CONTRACT = "hia/" + MODULE + ".buffer_contract.json"
LINK_SITE = TOOL + "/assimilation/contracts/_manifest_native.py"
CONSUMER = {
    "package": "hepta-control-engineering",
    "path": TOOL,
    "entry_point": "assimilation.contracts.build_assimilation_proposal_native",
}
REQUIRED_SOURCES = {
    TOOL + "/pyproject.toml",
    TOOL + "/assimilation/contracts/__init__.py",
    TOOL + "/assimilation/contracts/proposal.py",
    TOOL + "/assimilation/contracts/_manifest_encoding_checks.py",
    TOOL + "/assimilation/contracts/_manifest_wire.py",
    LINK_SITE,
    TOOL + "/assimilation/discovery/cli.py",
    TOOL + "/test_assimilation_contracts.py",
    TOOL + "/test_assimilation_manifest_native.py",
    "hia/" + MODULE + ".hepta",
    "hia/" + MODULE + ".selection.json",
    "hia/tests/test_" + MODULE + "_abi.py",
    "hia/python_consumer_manifest.py",
}


def _require(value, message):
    if not value:
        raise ValueError(message)


def _call_names(function):
    return {node.func.id for node in ast.walk(function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}


def python_consumer(repo, row):
    """Bind the one declared Python route and its complete current source set."""
    _require(row["module"] == MODULE and row.get("consumer_runtime") == "python3",
             "unknown Python HIA consumer")
    _require(row["role"] == "current_opt_in_production"
             and row["production_link_sites"] == [LINK_SITE]
             and row.get("consumer_packages") == [CONSUMER]
             and not row.get("oracle_link_sites")
             and row.get("abi_contract") == CONTRACT,
             "Python HIA consumer route differs")
    document_path = repo / CONTRACT
    document = json.loads(document_path.read_bytes())
    _require(document.get("schema") == "codex.hia.external-system-manifest-encoding.buffer-contract.v1",
             "unknown Python manifest ABI contract")
    sources = {CONTRACT: hashlib.sha256(document_path.read_bytes()).hexdigest()}
    descriptors = document["current_sources"]
    _require(isinstance(descriptors, list), "Python manifest source set is absent")
    seen = set()
    for binding in descriptors:
        path = binding["path"]
        _require(isinstance(path, str) and path not in seen,
                 "duplicate Python manifest source")
        seen.add(path)
        absolute = (repo / path).resolve(strict=True)
        _require(absolute.is_relative_to(repo.resolve()) and absolute.is_file(),
                 "Python manifest source escapes checkout")
        raw = absolute.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        git_blob = hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest()
        _require((len(raw), digest, git_blob)
                 == (binding["bytes"], binding["sha256"], binding["git_blob"]),
                 "Python manifest source identity differs: " + path)
        sources[path] = digest
    _require(REQUIRED_SOURCES <= seen, "Python manifest source closure is incomplete")
    package = tomllib.loads((repo / TOOL / "pyproject.toml").read_text())["project"]
    _require(package["name"] == CONSUMER["package"],
             "Python manifest package name differs")
    proposal = ast.parse((repo / TOOL / "assimilation/contracts/proposal.py").read_text())
    functions = {node.name: node for node in proposal.body if isinstance(node, ast.FunctionDef)}
    _require({"build_assimilation_proposal", "build_assimilation_proposal_native",
              "_build_assimilation_proposal", "_encode"} <= functions.keys(),
             "Python proposal entry points are absent")
    _require("_build_assimilation_proposal" in _call_names(functions["build_assimilation_proposal"])
             and {"_build_assimilation_proposal", "manifest_encoder"}
             <= _call_names(functions["build_assimilation_proposal_native"]),
             "Python native proposal is not connected to the real owner")
    calls = [node for node in ast.walk(functions["_build_assimilation_proposal"])
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == "_encode_manifest"]
    _require(len(calls) == 2
             and {ast.dump(node.args[0]) for node in calls}
             == {ast.dump(ast.Name(id="manifest_identity", ctx=ast.Load())),
                 ast.dump(ast.Name(id="manifest", ctx=ast.Load()))},
             "Python native manifest projection/full calls differ")
    bridge = ast.parse((repo / LINK_SITE).read_text())
    assignments = {node.targets[0].id: node.value.value for node in bridge.body
                   if isinstance(node, ast.Assign) and len(node.targets) == 1
                   and isinstance(node.targets[0], ast.Name)
                   and isinstance(node.value, ast.Constant)}
    _require(assignments.get("MODULE") == MODULE,
             "Python library selector names another native module")
    return {
        **CONSUMER,
        "modules": [MODULE],
        "runtime": "python3",
        "qualification_gate": "test_" + MODULE + "_abi.py",
        "production_artifact_selection": "separate exact-artifact admission",
        "whole_manifest_validation_complete": False,
    }, sources
