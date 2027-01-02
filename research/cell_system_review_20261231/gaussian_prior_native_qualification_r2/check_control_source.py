"""AST/text/inventory checks only; never import a candidate or spawn a process."""
import ast
import hashlib
import json
from pathlib import Path
import sys


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def function_segments(raw):
    text = raw.decode()
    lines = text.splitlines(keepends=True)
    return {node.name: "".join(lines[node.lineno - 1:node.end_lineno]).rstrip("\n") + "\n"
            for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}


def main():
    root = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2])
    manifest_raw = (root / "CONTROL_MANIFEST_R1.json").read_bytes()
    need(digest(manifest_raw) == sys.argv[3], "exact original control manifest")
    manifest = json.loads(manifest_raw)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    need(actual == set(manifest["files"]) | {"CONTROL_MANIFEST_R1.json"},
         "complete source namespace")
    for name, wanted in manifest["files"].items():
        raw = (root / name).read_bytes()
        need({"bytes": len(raw), "sha256": digest(raw)} == wanted, "source identity: " + name)
        if name.endswith(".py"):
            tree = ast.parse(raw, filename=name)
            need(len(raw.splitlines()) < 500 and
                 not any(isinstance(n, ast.ImportFrom) and n.module == "__future__"
                         for n in ast.walk(tree)), "Python source convention: " + name)
    provenance = json.loads((root / "SUPERVISOR_REUSE_R1.json").read_bytes())
    for path, key in (("ci/held_service.py", "functions"),
                      ("ci/ci_common.py", "control_functions")):
        segments = function_segments((root / path).read_bytes())
        for name, wanted in provenance[key].items():
            raw = segments[name].encode()
            need({"bytes": len(raw), "sha256": digest(raw)} == wanted,
                 "exact original supervisor function: " + name)
    cases = json.loads((root / "inputs/CALL_INVENTORY_R1.json").read_bytes())
    need(len(cases["standard_ids"]) == 51 and len(cases["positive_ids"]) == 13 and
         len(cases["calls"]) == len({r["id"] for r in cases["calls"]}) == 78 and
         [r["ordinal"] for r in cases["calls"]] == list(range(78)),
         "complete unique 78 IDs")
    groups = {}
    for row in cases["calls"]:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    need(groups == {"standard": 51, "repeat": 13, "abi": 12, "adjacency": 2},
         "disjoint corrected partitions")
    need(cases["success"] + cases["core_refusal"] + cases["abi_refusal"] == 78,
         "independent outcome partition total")
    acceptance = json.loads((root / "REFERENCE_ACCEPTANCE_TEMPLATE_R1.json").read_bytes())
    need(acceptance["accepted"] is False and acceptance["archive"] is None,
         "source draft must not invent reference results")
    report = {"schema": "hepta.prior-migration.control-source-checks.r1",
              "status": "AST_text_and_case_identity_only",
              "source_manifest_sha256": digest(manifest_raw),
              "source_files": len(manifest["files"]), "unique_call_ids": 78,
              "exact_held_functions": len(provenance["functions"]),
              "exact_other_control_functions": len(provenance["control_functions"]),
              "candidate_imports": 0, "reference_evaluations": 0, "official_calls": 0,
              "native_calls": 0, "service_dispatches": 0}
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
