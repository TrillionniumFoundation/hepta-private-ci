"""Exact source reconstruction and AST only. Never imports candidate modules."""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import sqlite3
import time
import uuid

def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)

def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    output = Path(args.output).resolve()
    if output.exists():
        raise ValueError("output must not exist")
    result = {
        "schema": "hepta.hcsn.r14.recovery-source-only-review.v1",
        "execution_id": str(uuid.uuid4()), "accepted": False, "checks": [],
        "counts": {"source_file_reads": 0, "source_hash_checks": 0,
                   "literal_transforms": 0, "source_reconstructions": 0,
                   "candidate_ast_parses": 0, "sqlite_fixed_controls": 0},
        "candidate_imports": 0, "provider_calls": 0, "scientific_calls": 0,
        "live_configuration_writes": 0, "candidate_deployed": False,
        "error": None}
    def checkpoint():
        result["elapsed_seconds"] = time.monotonic() - start
        output.write_text(json.dumps(result, indent=2, sort_keys=True,
                                     allow_nan=False) + "\n", encoding="utf-8")
    def check(name, ok, **details):
        result["checks"].append({"name": name, "passed": bool(ok), **details})
        checkpoint()
        if not ok:
            raise ValueError(name)
    try:
        manifest_raw = (here / "MANIFEST.json").read_bytes()
        manifest = unique(manifest_raw)
        result["manifest_sha256"] = hashlib.sha256(manifest_raw).hexdigest()
        result["checker_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        loaded, parsed = {}, {}
        for category, directory in (("inputs", "original"), ("outputs", "proposed")):
            loaded[category] = {}
            for name, pin in manifest[category].items():
                if Path(name).name != name or not name.endswith(".py"):
                    raise ValueError("source basename")
                result["counts"]["source_file_reads"] += 1
                raw = (here / directory / name).read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
                result["counts"]["source_hash_checks"] += 1
                check("identity:" + directory + "/" + name,
                      len(raw) == pin["bytes"] and digest == pin["sha256"],
                      bytes=len(raw), sha256=digest)
                loaded[category][name] = raw.decode("utf-8")
        for name, original in manifest["original_for_output"].items():
            source = loaded["inputs"][original]
            for transform in manifest["transforms"]:
                if transform["output"] != name:
                    continue
                actual = source.count(transform["from"])
                check("literal-count:" + name + ":" +
                      str(result["counts"]["literal_transforms"]),
                      actual == transform["count"], count=actual)
                source = source.replace(transform["from"], transform["to"])
                result["counts"]["literal_transforms"] += 1
            result["counts"]["source_reconstructions"] += 1
            check("reconstruction:" + name, source == loaded["outputs"][name])
            result["counts"]["candidate_ast_parses"] += 1
            parsed[name] = ast.parse(source, filename="proposed/" + name)
            check("AST:" + name, True)
        tree = parsed["cpu600_stage_current_contract_v2.py"]
        literals = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name) and target.id in {
                        "PINS", "PHASE", "FIELD", "TERMINAL", "SCHEMA"}:
                    literals[target.id] = ast.literal_eval(node.value)
        check("current-pair-exact",
              literals["PINS"]["hepta_colab.py"] ==
              "491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756"
              and literals["PINS"]["remote_runner.py"] ==
              "2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3")
        check("independent-phase",
              literals["PHASE"] == literals["FIELD"] == "cpu600_stage_close_current_v2"
              and literals["TERMINAL"] == "CLOSED_CPU600_PRE_SCIENCE_CURRENT_V2"
              and literals["SCHEMA"] == "hepta-colab-cpu600-stage-close-current-v2")
        db = sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE evidence (id INTEGER PRIMARY KEY, error_code TEXT)")
            for i, before in enumerate((None, "", "ConnectionError")):
                db.execute("INSERT INTO evidence VALUES (?,?)", (i, before))
                db.execute("UPDATE evidence SET error_code=COALESCE(error_code,?) WHERE id=?",
                           ("RefreshError", i))
                after = db.execute("SELECT error_code FROM evidence WHERE id=?", (i,)).fetchone()[0]
                result["counts"]["sqlite_fixed_controls"] += 1
                check("COALESCE:" + str(i),
                      after == ("RefreshError" if before is None else before),
                      before=before, after=after)
        finally:
            db.close()
        expected = {"source_file_reads": 16, "source_hash_checks": 16,
                    "literal_transforms": 40, "source_reconstructions": 8,
                    "candidate_ast_parses": 8, "sqlite_fixed_controls": 3}
        check("fixed-counts", result["counts"] == expected)
        result["accepted"] = all(row["passed"] for row in result["checks"])
    except BaseException as exc:
        result["error"] = {"class": type(exc).__name__, "message": str(exc)}
        result["accepted"] = False
    finally:
        checkpoint()
    print(json.dumps({"accepted": result["accepted"], "execution_id": result["execution_id"],
                      "elapsed_seconds": result["elapsed_seconds"], "counts": result["counts"]},
                     sort_keys=True))
    return 0 if result["accepted"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
