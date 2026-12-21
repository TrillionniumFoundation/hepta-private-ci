"""Create the pre-execution source identity; AST/hash only, never ledger/scorer."""
import ast
import json
from pathlib import Path
from inputs import HERE, WORKSPACE, SCHEMA, runtime_identity, safe_file, sha, write_json

NAMES = (
    "bindings.py", "ledger_contract.py", "ledger_store.py", "ledger.py", "ledger_scoring.py",
    "qualification_support.py", "qualification_phases.py", "inputs.py", "freeze_source.py",
    "RUN.py", "check_evidence.py", "CONTRACT_ZH.md", "README_ZH.md", "DEPENDENCY_INPUTS.json",
)

if __name__ == "__main__":
    dep_path = safe_file(HERE, "DEPENDENCY_INPUTS.json")
    dependency = dep_path.read_bytes()
    expected = "3ceb7af3ab6b6da31349570cd0e238a1759fa3c96bf817428aef34db18ccb480"
    if sha(dependency) != expected:
        raise ValueError("original dependency transport manifest changed")
    entries = json.loads(dependency)["files"]
    for item in entries:
        raw = safe_file(WORKSPACE, item["path"]).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("original repository dependency changed")
    for name in NAMES:
        path = safe_file(HERE, name)
        raw = path.read_bytes()
        if path.suffix == ".py":
            ast.parse(raw, filename=name)
            if len(raw.splitlines()) >= 500:
                raise ValueError("new module exceeds review bound")
        entries.append(dict(path=path.relative_to(WORKSPACE).as_posix(), bytes=len(raw), sha256=sha(raw)))
    assert len({x["path"] for x in entries}) == len(entries)
    frozen = dict(schema=SCHEMA, files=sorted(entries, key=lambda x: x["path"]),
                  runtime=runtime_identity(), dependency_manifest_sha256=expected,
                  execution_state="AST_AND_BYTES_ONLY_NO_LEDGER_OR_SCORER_EXECUTED",
                  scientific_benefit_claim=False, native_calls=0, model_training_calls=0)
    target = HERE / "SOURCE_FREEZE.json"
    write_json(target, frozen)
    print(json.dumps(dict(path=str(target), sha256=sha(target.read_bytes()), files=len(entries),
                          source_bytes=sum(x["bytes"] for x in entries), ledger_operations=0,
                          scorer_calls=0, native_calls=0)))
