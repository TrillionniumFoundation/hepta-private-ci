"""Read bytes and parse the authoring file's AST; execute no mathematical cases."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/scratch/ca8ebade3ce1")
OUT = Path(__file__).resolve().parent
FREEZE = ROOT / "root_persistent/belief_ndu_control_source_v1/SOURCE_FREEZE_V1.json"
EXPECTED = "23be5a5cfaf5c4042b90a48ca1c7fb79cccb508b7f2ab7cd53dcccaaa25b79b1"


def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "lines": len(data.splitlines())}


def main():
    raw = FREEZE.read_bytes()
    # The authoritative expected identity is explicit, not taken from the file itself.
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("belief source freeze identity mismatch")
    value = json.loads(raw)
    rows = value["files"]
    if len(rows) != 7:
        raise ValueError("the peer scope must contain exactly seven originals")
    before, ast_rows = [], []
    for row in rows:
        path = Path(row["path"])
        if not path.is_relative_to(ROOT) or path.is_symlink():
            raise ValueError("source path outside declared workspace or a symlink")
        actual = identity(path)
        if actual != row:
            raise ValueError("pinned original mismatch: " + str(path))
        before.append(actual)
        if path.suffix == ".py":
            tree = ast.parse(path.read_text(), filename=str(path))
            ast_rows.append({"path": str(path), "AST": "PARSED_ONLY", "top_level_nodes": len(tree.body)})
    after = [identity(Path(row["path"])) for row in rows]
    if before != after or FREEZE.read_bytes() != raw:
        raise ValueError("source changed during static readback")
    report = {
        "schema": "hepta.belief-ndu-independent-source-identity.v1",
        "status": "ALL_SEVEN_ORIGINALS_EXACT",
        "freeze": identity(FREEZE), "before": before, "after": after,
        "author_AST": ast_rows, "all_exact": True,
        "candidate_or_author_imports": 0, "author_freezer_executions": 0,
        "filter_executions": 0, "numerical_case_evaluations": 0,
        "model_calls": 0, "native_calls": 0, "media_reads": 0,
        "source_edits": 0,
    }
    path = OUT / "SOURCE_IDENTITY_READBACK_V1.json"
    with path.open("x") as stream:
        json.dump(report, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(identity(path), ensure_ascii=False))


if __name__ == "__main__":
    main()
