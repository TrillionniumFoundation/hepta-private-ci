"""Build review patches from frozen source bytes; does not execute Rust."""

from pathlib import Path
import difflib
import hashlib
import json


ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "review"
PREFIX = "research/cell_system_review_20261229/cell_head_coordinate_learning_v1"
LIB = "codex-rs/hepta-intelligence/src/lib.rs"
TEST = "codex-rs/hepta-intelligence/src/cell_head_coordinate_tests.rs"


def identity(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def patch(old, new):
    return "".join("".join(difflib.unified_diff(
        old.get(path, b"").decode().splitlines(True), data.decode().splitlines(True),
        fromfile="a/" + path if path in old else "/dev/null", tofile="b/" + path,
    )) for path, data in sorted(new.items())).encode()


def counts(data):
    lines = data.decode().splitlines()
    return {"added": sum(x.startswith("+") and not x.startswith("+++") for x in lines),
            "deleted": sum(x.startswith("-") and not x.startswith("---") for x in lines)}


def main():
    base = {LIB: (ROOT / "base" / LIB).read_bytes()}
    final = {p.relative_to(ROOT / "source").as_posix(): p.read_bytes()
             for p in sorted((ROOT / "source").rglob("*.rs"))}
    assert identity(base[LIB])["git_blob"] == "9ec0287ebf9474a23b2049ccd171d1692bdde427"
    implementation = patch(base, final)
    (REVIEW / "IMPLEMENTATION.patch").write_bytes(implementation)
    first = final.copy()
    first[TEST] = final[TEST].split(
        b"#[test]\nfn exact_optimizer_matches_direct_numerator_enumeration_with_signed_bounds()", 1
    )[0].replace(b"use CellHeadCoordinateDispositionV1 as D;\n", b"")
    assert first[TEST].count(b"#[test]") == 1
    stages = REVIEW / "review_stages"
    stages.mkdir(exist_ok=True)
    (stages / "STAGE_1_cell_head_coordinate_tests.rs").write_bytes(first[TEST])
    stages_data = [
        ("STAGE_1_CORE.patch", base, first, "Complete numerical APIs plus the identical-moments actual-loss integration regression"),
        ("STAGE_2_REGRESSIONS.patch", first, final, "Remaining six regression tests; production source is unchanged"),
    ]
    stages_manifest = []
    for name, old, new, description in stages_data:
        data = patch(old, new)
        (stages / name).write_bytes(data)
        stages_manifest.append({"patch": name, "description": description,
                                **identity(data), "diff": counts(data),
                                "source_entries": [{"path": path, "mode": "100644", "type": "blob", "sha": identity(blob)["git_blob"]}
                                                   for path, blob in sorted(new.items()) if old.get(path) != blob]})
    assert counts(implementation) == {"added": 985, "deleted": 0}
    assert stages_manifest[0]["diff"] == {"added": 679, "deleted": 0}
    assert stages_manifest[1]["diff"] == {"added": 306, "deleted": 0}
    stage_plan = {
        "reason": "AGENTS.md asks for changes below 800 lines and consideration of coherent stages.",
        "combined_diff": counts(implementation), "stages": stages_manifest,
        "execution_scope": "Only the complete combined pre-format source was executed in the 524-test run. These review stages were not separately compiled or tested.",
        "production_identity": "Both stages use the identical final production bytes. The stage-one test file only retains the first final test and its helpers, and omits the then-unused D alias.",
        "intermediate_test_artifact": {"path": "review_stages/STAGE_1_cell_head_coordinate_tests.rs", **identity(first[TEST])},
    }
    (REVIEW / "STAGE_PLAN.json").write_text(json.dumps(stage_plan, indent=2) + "\n")
    manifest = {
        "schema": "hepta.cell-head-coordinate.change-manifest.v1",
        "base_commit": "511b648473c7c4adf1e1a2b227de03ae0963ac9c",
        "evidence_prefix": PREFIX,
        "base_blobs": {LIB: identity(base[LIB])["git_blob"]},
        "new_source_paths": sorted(set(final) - set(base)),
        "source_changes": [{"path": path, "base_blob": identity(base[path])["git_blob"] if path in base else None,
                            **identity(data), "line_count": len(data.splitlines())}
                           for path, data in sorted(final.items())],
        "implementation_patch": {**identity(implementation), "diff": counts(implementation)},
        "review_stage_plan": "STAGE_PLAN.json",
        "theory": {"commit": "22e2aa9fac5d6c4aa230210d52a49c5645db86cc",
                   "path": "research/cell_system_review_20261229/head_coordinate_learning_v1/THEORY_ZH.md",
                   "sha256": "eb0c7aa1df06287dbb38ed029e7a7a0e500fffb32398c030d37b7f2b58ec2003",
                   "git_blob": "b5bf152c17dcc6ac2f36da1a461de3855b3d5d12"},
        "test_run": "full_tests_v1/RESULT.json", "tests_passed": 524, "tests_skipped": 0,
        "new_tests": 7, "new_runtime_dependencies": [], "owner_or_adoption_authority_added": False,
        "existing_constructor_evaluator_or_historical_evidence_modified": False,
        "only_existing_source_modified": LIB,
        "limits": ["Provided numerical action targets, not authenticated teacher truth",
                   "Plain unregularized single-coordinate squared error only",
                   "Proposed is not an actual-loss acceptance or an owner admission",
                   "No test rerun after fix/fmt; exact formatting patch and tested source retained",
                   "No separate execution of the suggested review stages"],
    }
    (REVIEW / "CHANGE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"files": len(final), "diff": counts(implementation),
                      "stage_diffs": [x["diff"] for x in stages_manifest]}))


if __name__ == "__main__":
    main()
