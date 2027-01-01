"""Read exact shallow Git trees; compare content identity, never ancestry."""
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

DIRECTORY = Path(__file__).resolve().parent
BASE = "95db28a351a65fe6b274d38c3eac8ad2213c71f8"
PATH_RULE = re.compile(r"hcsn|rrsnn|rollover|continuous[-_]?spik|hepta-neuron|hepta-ndu|wsp", re.I)


def tree(sha):
    raw = subprocess.check_output(["git", "ls-tree", "-rz", "--full-tree", sha])
    result = {}
    nonblobs = []
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, path = item.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        name = path.decode()
        if kind == "blob":
            result[name] = (blob, mode)
        else:
            nonblobs.append({"path": name, "kind": kind, "object": blob})
    return result, nonblobs


def identity(sha):
    raw = subprocess.check_output(["git", "show", "-s", "--format=%T%n%cI%n%s", sha], text=True)
    lines = raw.splitlines()
    return {"tree": lines[0], "committer_date": lines[1], "subject": lines[2]}


def main():
    started = time.perf_counter()
    raw_heads = (DIRECTORY / "remote_heads.tsv").read_bytes()
    refs = json.loads((DIRECTORY / "hcsn_tree_scope_branches.json").read_text())
    by_sha = defaultdict(list)
    for row in refs:
        by_sha[row["sha"]].append(row["ref"])
    main_tree, main_nonblobs = tree(BASE)
    main_blob_paths = defaultdict(list)
    for path, (blob, mode) in main_tree.items():
        main_blob_paths[blob].append(path)
    index = {}
    branches = []
    for number, (sha, names) in enumerate(by_sha.items()):
        files, nonblobs = tree(sha)
        relevant = {p: value for p, value in files.items() if PATH_RULE.search(p)}
        counts = Counter()
        groups = Counter()
        for path, (blob, mode) in relevant.items():
            old = main_tree.get(path)
            if old and old[0] == blob:
                status = "same_path_same_blob"
            elif blob in main_blob_paths:
                status = "same_blob_elsewhere_in_main"
            elif old:
                status = "different_blob_at_same_path"
            else:
                status = "absent_path_and_blob_in_main"
            counts[status] += 1
            if status in ("different_blob_at_same_path", "absent_path_and_blob_in_main"):
                groups["/".join(path.split("/")[:2])] += 1
            key = (path, blob, mode)
            if key not in index:
                index[key] = {"path": path, "blob": blob, "mode": mode,
                              "main_status": status, "main_blob": old[0] if old else None,
                              "equal_blob_paths_in_main": main_blob_paths.get(blob, []),
                              "tip_indices": []}
            index[key]["tip_indices"].append(number)
        modules = {p: b for p, (b, _) in relevant.items()
                   if p.startswith("codex-rs/hepta-neuron/src/") and
                   re.search(r"hcsn|qvi|weight_edit|tangent|adjoint|sensitiv", p)}
        record = {"tip": sha, "refs": names, **identity(sha),
                  "all_tracked_blobs": len(files), "nonblobs": nonblobs,
                  "path_rule_blobs": len(relevant), "content_counts": dict(counts),
                  "top_absent_or_different_groups": groups.most_common(15),
                  "native_candidate_modules": modules,
                  "tree_review_completed": True, "semantic_review_completed": False}
        branches.append(record)
        if (number + 1) % 25 == 0:
            print("tree_tips_completed", number + 1, "of", len(by_sha), flush=True)
    content_path = DIRECTORY / "HCSN_Branch_Content_Index_20261221.jsonl.gz"
    with gzip.GzipFile(filename=str(content_path), mode="wb", mtime=0) as stream:
        for row in index.values():
            stream.write((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    manifest = {"schema": "hepta.hcsn.branch-content-audit.v1", "base_commit": BASE,
                "base_identity": identity(BASE), "heads_file_sha256": hashlib.sha256(raw_heads).hexdigest(),
                "heads_count": len(raw_heads.splitlines()), "scope_ref_count": len(refs),
                "scope_unique_tip_count": len(by_sha), "path_rule": PATH_RULE.pattern,
                "base_tracked_blobs": len(main_tree), "base_nonblobs": main_nonblobs,
                "unique_path_blob_mode_records": len(index),
                "content_index": content_path.name,
                "content_index_sha256": hashlib.sha256(content_path.read_bytes()).hexdigest(),
                "wall_seconds": time.perf_counter() - started, "branches": branches}
    output = DIRECTORY / "HCSN_Branch_Tree_Audit_20261221.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "branches"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
