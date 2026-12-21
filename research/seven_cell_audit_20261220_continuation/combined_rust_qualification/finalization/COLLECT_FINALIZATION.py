"""Read completed finalization records and compare retained source bytes; run no build tools."""
import difflib
import hashlib
import json
import stat
import zipfile
from pathlib import Path

TESTED_ZIP_SHA = "f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097"
TESTED_MANIFEST_SHA = "e04cad1107cb1f46c68875cd95e44af73014779fb90f8444868b5d5117cca2d2"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pin(data):
    return {"bytes": len(data), "sha256": sha(data)}

def collect(base, fmt_result_name, fmt_result_sha256, script_paths):
    base = Path(base)
    fresh = base / "fresh_run1"
    finalization = base / "finalization"
    fmt_bytes = (finalization / fmt_result_name).read_bytes()
    assert sha(fmt_bytes) == fmt_result_sha256, "FMT_RESULT pin changed"
    fmt = json.loads(fmt_bytes)
    assert fmt["exit_code"] == 0, "No successful completed fmt receipt"
    source_zip = (base / "combined_sources.zip").read_bytes()
    manifest_bytes = (base / "REPLAY_MANIFEST.json").read_bytes()
    assert sha(source_zip) == TESTED_ZIP_SHA
    assert sha(manifest_bytes) == TESTED_MANIFEST_SHA
    manifest = json.loads(manifest_bytes)
    assert len(manifest["files"]) == 473
    scope_bytes = (finalization / "FORMAT_SCOPE.json").read_bytes()
    scope = set(json.loads(scope_bytes)["paths"])
    assert len(scope) == 42
    fix = json.loads((finalization / "FIX_RESULT.json").read_bytes())
    fix2 = json.loads((finalization / "FIX2_RESULT.json").read_bytes())
    assert fix["exit_code"] == 101 and fix["changed"] == []
    assert fix2["exit_code"] == 0 and fix2["changed"] == []
    context_bytes = (finalization / "FORMAT_CONTEXT_INPUTS.json").read_bytes()
    context = json.loads(context_bytes)
    assert context["files_verified"] == 14
    assert context["active_rust_unchanged"] is True
    assert context["git_index_and_refs_unchanged"] is True
    assert context["format_scope_sha256"] == sha(scope_bytes)
    records = {}
    for p in sorted(finalization.rglob("*")):
        if p.is_file():
            rel = p.relative_to(base).as_posix()
            assert not p.is_symlink() and stat.S_ISREG(p.stat().st_mode), rel
            assert not ({"target", ".git", "__pycache__", "tools"} & set(p.parts)), rel
            records[rel] = p.read_bytes()
    for rel in script_paths:
        p = base / rel
        assert p.is_file() and not p.is_symlink(), rel
        records[rel] = p.read_bytes()
    format_context = {}
    for item in context["files"]:
        rel = item["path"]
        p = fresh / rel
        assert p.is_file() and not p.is_symlink(), rel
        data = p.read_bytes()
        assert pin(data) == {"bytes": item["bytes"], "sha256": item["sha256"]}, rel
        format_context[rel] = data
    assert len(format_context) == 14
    final_payloads = {}
    changes = []
    patch_lines = []
    with zipfile.ZipFile(base / "combined_sources.zip") as archive:
        assert archive.read("REPLAY_MANIFEST.json") == manifest_bytes
        for rel, expected in manifest["files"].items():
            before = archive.read(rel)
            assert pin(before) == {"bytes": expected["bytes"], "sha256": expected["sha256"]}, rel
            p = fresh / rel
            assert p.is_file() and not p.is_symlink(), rel
            after = p.read_bytes()
            final_payloads[rel] = after
            if before != after:
                changes.append({"path": rel, "before": pin(before), "after": pin(after),
                                "in_format_scope": rel in scope})
                try:
                    patch_lines.extend(difflib.unified_diff(
                        before.decode().splitlines(keepends=True),
                        after.decode().splitlines(keepends=True),
                        fromfile="tested/" + rel, tofile="final/" + rel))
                except UnicodeError:
                    patch_lines.append("Binary change: " + rel + "\n")
    assert len(changes) == 29
    assert not [x for x in changes if not x["in_format_scope"]]
    assert {x["path"] for x in changes} == {x["path"] for x in fmt["changed"]}
    root_final = json.loads((finalization / "FINAL_SOURCE_MANIFEST.json").read_bytes())
    assert len(root_final["files"]) == 473
    assert root_final["tests_rerun_after_fmt"] is False
    for item in fmt["changed"]:
        rel = item["path"]
        assert pin(final_payloads[rel]) == {"bytes": item["bytes"], "sha256": item["sha256"]}
        assert records["finalization/final_sources/" + rel] == final_payloads[rel]
    for rel, expected in root_final["files"].items():
        assert pin(final_payloads[rel]) == {"bytes": expected["bytes"], "sha256": expected["sha256"]}
        assert (fresh / rel).stat().st_mode & 0o777 == expected["mode"]
    assert fmt["historical_context_changes"] == fmt["unexpected_source_changes"] == []
    assert fmt["tests_rerun_after_fix_or_fmt"] is False
    assert records["finalization/FMT_DIFF.patch"] == "".join(patch_lines).encode()
    added_context = []
    for rel, data in format_context.items():
        if rel in final_payloads:
            assert final_payloads[rel] == data, rel
        else:
            final_payloads[rel] = data
            added_context.append(rel)
    summary = {
        "schema": "hepta.finalization-retained-inputs.v1",
        "tested_zip_sha256": TESTED_ZIP_SHA,
        "tested_manifest_sha256": TESTED_MANIFEST_SHA,
        "fmt_result_sha256": fmt_result_sha256,
        "fix_first_exit_code": fix["exit_code"], "fix_retry_exit_code": fix2["exit_code"],
        "fmt_exit_code": fmt["exit_code"], "tested_input_count": 473,
        "format_scope_count": len(scope), "format_context_count": len(format_context),
        "added_formatter_context_paths": sorted(added_context),
        "changes_from_tested": changes,
        "out_of_scope_changes": [x["path"] for x in changes if not x["in_format_scope"]],
        "tests_rerun_after_finalization": False,
        "test_claim_applies_to": "Original tested ZIP only; finalization overlay separately identified",
        "fresh_git_and_targets_archived": False,
    }
    return {
        "summary": summary, "records": records, "format_context": format_context,
        "tested_zip": source_zip, "tested_manifest": manifest_bytes,
        "final_payloads": final_payloads, "patch": "".join(patch_lines).encode(),
        "source_modes": {rel: item.get("mode", 0o644) for rel, item in manifest["files"].items()},
    }
