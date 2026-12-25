#!/usr/bin/env python3
"""Scoped fix/fmt after actual gates; preserve unrelated automatic edits before exact restoration."""
from confirmed_continued_ordinary_v10 import confirmed_ordinary

import difflib
import hashlib
import os
from pathlib import Path
from validation_common_v3 import (check, command, dump, execute, git, guard, pin,
    read_json, rel, require, save, snapshot)


def source_copy(folder, label, repo, source):
    values = {}
    for name in source["source_files"]:
        save(folder / label / name, (repo / name).read_bytes())
        values[name] = pin(folder / label / name)
    dump(folder / (label + ".json"), values)
    return values


def dirty_paths(repo):
    raw = git(repo, "status", "--porcelain=v1", "--untracked-files=all", "--no-renames", "-z")
    return [os.fsdecode(row[3:]) for row in raw.split(b"\0") if row]


def restore_baseline(folder, label, repo, allowed, source):
    unexpected = sorted(set(dirty_paths(repo)) - allowed)
    records = {}
    for name in unexpected:
        rel(name)
        path = repo / name
        require(path.is_file() and not path.is_symlink(), "outside-scope file kind")
        old = git(repo, "show", "HEAD:" + name)
        if name in source["source_files"]:
            require(hashlib.sha256(old).hexdigest() == source["source_files"][name]["sha256"],
                    "outside-scope overlay is not original HEAD")
        after = path.read_bytes()
        save(folder / label / "automatic" / name, after)
        save(folder / label / "baseline" / name, old)
        records[name] = {"automatic": pin(folder / label / "automatic" / name),
                         "baseline": pin(folder / label / "baseline" / name)}
        with path.open("wb") as stream:
            stream.write(old)
            stream.flush()
            os.fsync(stream.fileno())
        require(path.read_bytes() == old, "baseline restoration differs")
    dump(folder / (label + ".json"), records)
    return records


def finalize(folder, request, source, env):
    confirmed_ordinary(folder, request)
    for stage in ("native",):
        result = read_json(Path(request["evidence"]) / stage / "RESULT.json")
        require(result["status"] == "PASS" and result["composition_manifest"] == request["composition_manifest"],
                "declared original gates must pass")
    guard(folder, "BEFORE", request, source, env)
    repo = Path(request["checkout"])
    allowed = ((set(source["source_files"]) - set(source["final_r1_files"])) |
               set(source["four_three_way_merges"]))
    require(len(allowed) == 23, "frozen CJ04 scope")
    tested = source_copy(folder, "TESTED_SOURCE", repo, source)
    dump(folder / "INITIAL_DIRTY.json", sorted(dirty_paths(repo)))
    save(folder / "TESTED_VS_HEAD.diff", git(repo, "diff", "--binary", "--no-ext-diff", "HEAD", "--"))
    command(folder, "fix", ["just", "fix", "-p", "codex-hepta-neuron", "-p",
            "codex-hepta-infer-worker-host", "-p", "codex-hepta-agentd", "--locked"], repo / "codex-rs", env)
    source_copy(folder, "AFTER_FIX_SOURCE", repo, source)
    save(folder / "AFTER_FIX_VS_HEAD.diff", git(repo, "diff", "--binary", "--no-ext-diff", "HEAD", "--"))
    fix_extra = restore_baseline(folder, "FIX_OUTSIDE_SCOPE", repo, allowed, source)
    command(folder, "fmt", ["just", "fmt"], repo / "codex-rs", env)
    source_copy(folder, "AFTER_FMT_SOURCE", repo, source)
    save(folder / "AFTER_FMT_VS_HEAD.diff", git(repo, "diff", "--binary", "--no-ext-diff", "HEAD", "--"))
    fmt_extra = restore_baseline(folder, "FMT_OUTSIDE_SCOPE", repo, allowed, source)
    command(folder, "diff-check", ["git", "diff", "--check"], repo, env)
    final = source_copy(folder, "FINAL_SOURCE", repo, source)
    for name, expected in source["guard_files"].items():
        if name not in allowed:
            check(repo / name, expected)
    for name in set(source["source_files"]) - allowed:
        require(final[name] == tested[name], "R1 outside this slice changed")
    current = snapshot(repo, final)
    dump(folder / "FINAL_INVENTORY.json", current)
    diff = []
    for name in source["source_files"]:
        before = (folder / "TESTED_SOURCE" / name).read_text().splitlines(keepends=True)
        after = (folder / "FINAL_SOURCE" / name).read_text().splitlines(keepends=True)
        diff.extend(difflib.unified_diff(before, after, fromfile="tested/" + name, tofile="final/" + name))
    save(folder / "FINAL_VS_TESTED.diff", "".join(diff).encode())
    dump(folder / "FINAL_SOURCE_MANIFEST.json", {
        "composition_manifest": request["composition_manifest"], "tested": tested, "final": final,
        "allowed_changes": sorted(allowed), "head": current["parent"], "tree": current["tree"],
        "final_inventory": pin(folder / "FINAL_INVENTORY.json"),
        "final_vs_tested_diff": pin(folder / "FINAL_VS_TESTED.diff"),
        "no_tests_after_fix_fmt": True,
        "status": "FORMATTED_PENDING_INDEPENDENT_FINAL_SOURCE_REVIEW"})
    return {"composition_manifest": request["composition_manifest"], "tests_after_fix_fmt": 0,
            "final_source": pin(folder / "FINAL_SOURCE_MANIFEST.json"),
            "fix_outside_scope_restored": fix_extra, "fmt_outside_scope_restored": fmt_extra,
            "final_review_required": True}


if __name__ == "__main__":
    execute("finalize", finalize)
