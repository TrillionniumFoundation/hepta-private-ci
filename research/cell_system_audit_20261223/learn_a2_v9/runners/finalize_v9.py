#!/usr/bin/env python3
"""Fix, then fmt/diff only after the whole original qualification passes."""
from pathlib import Path
import runpy
import argparse
import difflib
import traceback
C = runpy.run_path(str(Path(__file__).with_name("common_v9.py")))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})

def snapshot(label):
    directory = EVIDENCE / label
    directory.mkdir()
    rows = {}
    for name in sorted(dirty()):
        raw = read(ROOT / name)
        write(directory / name, raw)
        rows[name] = identity(raw)
    save(directory / "FILES.json", rows)
    return rows

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fix", "fmt"])
    stage = parser.parse_args().stage
    runner_guard()
    require_tools()
    qualified = load(EVIDENCE / "QUALIFICATION_WRAPPER_RESULT_V9.json")
    require(qualified["status"] == "PASS" and qualified["source_manifest_sha256"] == SOURCE_SHA,
            "all original finite qualification passed")
    names = candidates(frozen())
    if stage == "fix":
        before = guards()
        original = snapshot("PRE_FIX_SOURCE_V9")
        command = run("FIX_V9", FIX)
        post = snapshot("POST_FIX_DIRTY_SOURCE_V9")
        error = None
        try:
            require(command["returncode"] == 0, "scoped fix returned failure")
            guards(exact_candidates=False)
        except BaseException:
            error = traceback.format_exc()
        result = {"status": "PASS" if error is None else "FAILED_SCOPE_OR_COMMAND",
                  "original_command": command, "error": error, "source_before": before,
                  "original_candidates": original, "actual_post_fix_dirty": post,
                  "outside_candidate_paths": sorted(set(post) - set(names)),
                  "tests_or_qualification_after_fix_started": 0}
        save(EVIDENCE / "FIX_RESULT_V9.json", result)
        require(error is None, "stop after retained fix drift/failure; no rerun")
        return
    fixed = load(EVIDENCE / "FIX_RESULT_V9.json")
    if fixed["status"] != "PASS":
        restored = load(EVIDENCE / "ROOT_SCOPE_RESTORATION_V9.json")
        require(restored["status"] == "RESTORED_EXACT_PUBLISHED_BASELINE"
                and restored["product_head"] == HEAD and restored["source_manifest_sha256"] == SOURCE_SHA
                and restored["original_fix_result_sha256"] == sha(read(EVIDENCE / "FIX_RESULT_V9.json"))
                and fixed["original_command"]["returncode"] == 0,
                "root-approved exact out-of-scope restoration; no fix retry")
    guards(exact_candidates=False)
    pre_fmt = snapshot("PRE_FMT_SOURCE_V9")
    command = run("FMT_V9", FMT)
    post = snapshot("POST_FMT_DIRTY_SOURCE_V9")
    require(command["returncode"] == 0, "original fmt failed; no post-fmt tests")
    guards(exact_candidates=False)
    diff_check = run("DIFF_CHECK_V9", ["/usr/bin/git", "diff", "--check"], cwd=ROOT)
    require(diff_check["returncode"] == 0, "tracked diff whitespace check")
    final_root = EVIDENCE / "FINAL_SOURCE_V9"
    final_root.mkdir()
    difference = []
    rows = {}
    for name in sorted(names):
        final = read(ROOT / name)
        tested = read(SOURCE / "source" / name)
        write(final_root / name, final)
        rows[name] = {"tested": names[name], "final": identity(final),
                      "new_path_on_parent": True}
        difference.extend(difflib.unified_diff(tested.decode().splitlines(True),
                                              final.decode().splitlines(True),
                                              fromfile="TESTED/" + name, tofile="FINAL/" + name))
    write(EVIDENCE / "FINAL_VS_TESTED_V9.diff", "".join(difference).encode())
    result = {"schema": "hepta.research.har.a2-final-sources.v9", "status": "FORMAT_COMPLETE_STATIC_REVIEW_REQUIRED",
              "product_head": HEAD, "product_tree": TREE, "source_manifest_sha256": SOURCE_SHA,
              "runner_manifest_sha256": runner_guard(), "files": rows, "source_files": len(rows),
              "format_command": command, "diff_check": diff_check, "pre_fmt": pre_fmt,
              "all_existing_product_files_unchanged": True, "tests_or_reader_runs_after_fix_fmt": 0,
              "actual_qualified_binary_is_bound_to_tested_bytes_not_rebuilt_final_bytes": True}
    save(EVIDENCE / "FINAL_SOURCE_MANIFEST_V9.json", result)
    print(json.dumps({"path": str(EVIDENCE / "FINAL_SOURCE_MANIFEST_V9.json"),
                      **identity(read(EVIDENCE / "FINAL_SOURCE_MANIFEST_V9.json"))}), flush=True)

if __name__ == "__main__":
    main()
