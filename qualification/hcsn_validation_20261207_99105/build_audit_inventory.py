"""Inventory pinned repository bytes and explicitly delimit semantic coverage."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib


MAIN = "494689d10dde0883f9140b9ed6c42f1c97833fac"
REFS = {
    "continuation": "bd31fb9d98cefd22d77af819d6af3b0e22f7334a",
    "closedloop": "fd29c60b50bd730042a8ebcd3f3a63615504ad11",
    "error_contract": "df92003d9adf487552b83de5584ffbc740394641",
    "message_budget": "acea280fe62b516c4f0a97c7c498d1fbf2bab174",
    "weight_trajectory": "e9bac946448c9f25d96f4a480d5174fd3d21ad23",
}
PATTERNS = {
    "hcsn": r"hcsn",
    "he_xiong_rollover": r"he[-_ ]?xiong|rollover",
    "weight_programming": r"weight[-_ ]space|weight[-_ ]edit|\bwsp\b",
    "continuous_boundary": r"continuous.{0,4}spik|free.{0,3}boundar",
}


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def tree(root, ref):
    rows = []
    for item in git(root, "ls-tree", "-rz", "--full-tree", ref).split(b"\0"):
        if not item:
            continue
        metadata, name = item.split(b"\t", 1)
        mode, kind, sha = metadata.decode().split()
        rows.append((name.decode(), mode, kind, sha))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--main-root", type=Path, required=True)
    parser.add_argument("--branch-refs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if git(args.main_root, "rev-parse", "HEAD").decode().strip() != MAIN:
        raise RuntimeError("Main checkout is not the declared audit commit")
    args.output.mkdir(exist_ok=False)
    totals, extensions, line_totals = Counter(), Counter(), Counter()
    topics, crates, rows, failures = [], [], [], []
    compiled = {k: re.compile(v, re.IGNORECASE) for k, v in PATTERNS.items()}
    for name, mode, kind, oid in tree(args.main_root, MAIN):
        if kind != "blob":
            failures.append({"path": name, "reason": "not a blob", "type": kind})
            continue
        path = args.main_root / name
        data = os.readlink(path).encode() if mode == "120000" else path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if actual != oid:
            failures.append({"path": name, "reason": "checkout differs from Git blob"})
        top = name.split("/")[0] if "/" in name else "(root files)"
        suffix = path.suffix or "(no extension)"
        text = None
        if b"\0" not in data:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                pass
        lines = len(text.splitlines()) if text is not None else 0
        totals[top] += 1
        extensions[suffix] += 1
        line_totals[top] += lines
        rows.append((name, mode, oid, hashlib.sha256(data).hexdigest(), len(data), lines))
        if text is not None:
            hits = {k: [i for i, line in enumerate(text.splitlines(), 1) if pat.search(line)]
                    for k, pat in compiled.items()}
            hits = {k: v for k, v in hits.items() if v}
            if hits:
                topics.append({"path": name, "matching_lines": hits,
                               "coverage": "machine keyword index; not proof of semantic review"})
        if path.name == "Cargo.toml" and text:
            parsed = tomllib.loads(text)
            if "package" in parsed:
                crates.append({"manifest": name, "package": parsed["package"].get("name")})
    if failures:
        raise RuntimeError(json.dumps(failures))
    with (args.output / "main_blob_manifest.tsv").open("w") as out:
        out.write("path\tmode\tgit_blob_sha1\tsha256\tbytes\tutf8_lines\n")
        out.writelines("\t".join(map(str, row)) + "\n" for row in rows)
    branch_refs = json.loads(args.branch_refs.read_text())
    with (args.output / "remote_branch_catalog.tsv").open("w") as out:
        out.write("ref\tcommit\n")
        out.writelines(f"{r['ref']}\t{r['object']['sha']}\n" for r in branch_refs)
    selected = []
    for label, ref in REFS.items():
        entries = tree(args.main_root, ref)
        diff = git(args.main_root, "diff", "--name-status", MAIN, ref).decode()
        (args.output / f"{label}_changes.tsv").write_text(diff)
        selected.append({"label": label, "commit": ref, "blob_count": len(entries),
                         "changed_paths_vs_main": len(diff.splitlines()),
                         "coverage": "complete tree/diff paths; targeted semantic review"})
    result = {
        "generated_utc": datetime.now(timezone.utc).isoformat(), "main_commit": MAIN,
        "main_tree": git(args.main_root, "rev-parse", f"{MAIN}^{{tree}}").decode().strip(),
        "tracked_blobs_read_and_verified": len(rows), "total_bytes": sum(r[4] for r in rows),
        "top_level_file_counts": dict(totals.most_common()),
        "extension_counts": dict(extensions.most_common()),
        "utf8_line_counts_by_top_level": dict(line_totals.most_common()),
        "remote_branch_refs_enumerated": len(branch_refs),
        "selected_research_heads": selected,
        "keyword_index_files": len(topics), "cargo_packages": crates,
        "scope": {
            "complete": ["main tracked blob enumeration", "main checked-out byte integrity",
                         "remote branch name/SHA catalog at retrieval", "five research head tree/diff inventories"],
            "targeted_semantic": ["HCSN mathematics and experiment lineage", "neuron implementation and publication gates",
                                  "weight editing", "native population and error/message contracts", "compute routing"],
            "not_complete": ["manual semantic review of every line", "all 7364 branch contents",
                             "entire application security audit", "all Rust/CI test suites", "production deployment acceptance"],
        },
    }
    for name, value in (("AUDIT_SCOPE.json", result), ("topic_index.json", topics)):
        (args.output / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: result[k] for k in ("tracked_blobs_read_and_verified", "total_bytes",
                                           "remote_branch_refs_enumerated", "keyword_index_files")}, indent=2))


if __name__ == "__main__":
    main()
