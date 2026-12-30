"""Verify the offline, commit-pinned HCSN document index, or print a filtered TSV."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(condition, message):
    if not condition:
        raise ValueError(message)


def oid(s):
    check(re.fullmatch("[0-9a-f]{40}", s), f"bad object id {s!r}")
    return s


def ids(s):
    items = [int(x) for x in s.split(",")] if s else []
    check(items == sorted(set(items)), "duplicate or unsorted index")
    return items


def table(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def add(target, key, val):
    check(key not in target, f"duplicate {key!r}")
    target[key] = val


def safe(s):
    check(not set(s.split("/")) & {".", "..", ""}, f"bad path {s!r}")
    check("\t" not in s and "\n" not in s, f"invalid TSV component {s!r}")
    return s


def load(meta):
    for filename, digest in meta["tables_sha256"].items():
        check(Path(filename).name == filename, "table name")
        got = hashlib.sha256((HERE / filename).read_bytes()).hexdigest()
        check(got == digest, f"file digest mismatch {filename}")
    scope = meta["scope"]
    topic = re.compile(scope["topic"], re.I)
    doc = re.compile(scope["documents"], re.I)
    exclude = re.compile(scope["exclude"], re.I)
    files, children, roots, heads = {}, {}, {}, {}
    for filename in meta["tables_sha256"]:
        if filename.startswith("FILES_"):
            for r in table(filename):
                p = safe(r["relative_path"])
                check(doc.search(p) and not exclude.search(p), f"file filter {p!r}")
                add(files, int(r["file_id"]), (p, oid(r["blob"])))
    used = set()
    for r in table("CHILDREN.tsv"):
        p, s = safe(r["name"]), oid(r["object"])
        check("/" not in p and topic.search(p), f"topic filter {p!r}")
        count, omitted = r["recursive_entries"], r["excluded_docs"]
        kind = r["type"]
        check(kind in ("tree", "blob"), "child type")
        file_ids = ids(r["file_ids"])
        used.update(file_ids)
        if kind == "blob" or count == "-":
            check((count, omitted, file_ids) == ("-", "-", []), "missing tree")
            if kind == "blob":
                check(doc.search(p) and not exclude.search(p), f"direct file {p!r}")
            rows = None
        else:
            rows = [files[i] for i in file_ids]
            check(len(dict(rows)) == len(rows), "duplicate subtree path")
            check(int(omitted) >= 0 and int(count) >= len(rows) + int(omitted), "tree size")
        add(children, int(r["child_id"]), (kind, p, s, rows))
    check(used == set(files), "unreferenced file")
    used = set()
    for r in table("ROOTS.tsv"):
        child_ids = ids(r["child_ids"])
        used.update(child_ids)
        child_rows = [children[i] for i in child_ids]
        check(len({x[1] for x in child_rows}) == len(child_rows), "duplicate child path")
        add(roots, int(r["root_id"]), (oid(r["tree"]), child_rows))
    check(used == set(children), "unreferenced child")
    used = set()
    for r in table("HEADS.tsv"):
        name, s = safe(r["branch"]), oid(r["commit"])
        check("hcsn" in name.lower(), f"branch mismatch {name!r}")
        indices = {p: int(r[p]) for p in scope["roots"] if r[p] != "-"}
        used.update(indices.values())
        status = r["root_status_blob"]
        add(heads, name, (s, indices, oid(status) if status != "-" else None))
    check(used == set(roots), "unreferenced root")
    check(len({r[0] for r in heads.values()}) == len(heads), "duplicate commit")
    return heads, roots, children, files


def expand(name, heads, roots, extra):
    head, indices, status = heads[name]
    docs = {extra: status} if status else {}
    pending = {}
    for base, index in indices.items():
        for kind, p, s, rows in roots[index][1]:
            prefix = base + "/" + p
            if kind == "blob":
                add(docs, prefix, s)
            elif rows is None:
                add(pending, prefix, s)
            else:
                for rel, blob in rows:
                    add(docs, prefix + "/" + rel, blob)
    return head, docs, pending


def coverage(meta, heads, roots, children, files):
    reads = {}
    for r in table("SOURCES.tsv"):
        add(reads, r["ref"], (oid(r["head"]), safe(r["path"]), oid(r["blob"])))
    unique, partial, entries, pending, count = set(), 0, 0, set(), Counter()
    remaining = set(reads.values())
    for name in heads:
        s, records, unvisited = expand(name, heads, roots, meta["scope"]["rootExtra"])
        unique.update(records.items())
        pending.update(unvisited.values())
        partial += int(bool(unvisited))
        entries += len(records)
        count.update(p.split("/")[0] if "/" in p else "." for p in records)
        remaining.difference_update((s, p, b) for p, b in records.items())
    check(not remaining, "source outside the observed index")
    subtrees = {r[2] for r in children.values() if r[0] == "tree"}
    return {
        "heads": len(heads), "root_trees_distinct": len(roots),
        "topic_trees_distinct": len(subtrees), "topic_trees_fetched": len(subtrees - pending),
        "topic_trees_pending": len(pending), "heads_complete_in_scope": len(heads) - partial,
        "heads_partial_in_scope": partial, "doc_head_occurrences": entries,
        "doc_paths": len({r[0] for r in unique}), "doc_path_blob_pairs": len(unique),
        "doc_blobs": len({r[1] for r in unique}), "verified_sources": len(reads),
        "doc_head_occurrences_by_root": dict(sorted(count.items())),
    }


def local_git(path, heads, roots, children, scope):
    """Re-check tree paths against an existing complete repository. No fetch commands."""
    def tree(s, recursive=False):
        cmd = ["git", "-C", path, "--no-lazy-fetch", "ls-tree", "-z"]
        if recursive:
            cmd.append("-r")
        rows = subprocess.check_output(cmd + [oid(s)]).split(b"\0")
        for row in rows:
            if row:
                info, filename = row.split(b"\t", 1)
                _, kind, object_id = info.decode("ascii").split()
                yield filename.decode("utf-8"), object_id, kind

    for head, indices, status in heads.values():
        expected = {p: (roots[i][0], "tree") for p, i in indices.items()}
        if status:
            expected[scope["rootExtra"]] = (status, "blob")
        got = {p: (s, t) for p, s, t in tree(head)
               if p in scope["roots"] or p == scope["rootExtra"]}
        check(got == expected, f"root {head}")
    for s, items in roots.values():
        got = {(p, k, t) for p, k, t in tree(s) if re.search(scope["topic"], p, re.I)}
        check(got == {(p, k, t) for t, p, k, _ in items}, f"topics {s}")
    for kind, _, s, rows in children.values():
        if kind == "tree" and rows is not None:
            got = {(p, k) for p, k, t in tree(s, True)
                   if t == "blob" and re.search(scope["documents"], p, re.I)
                   and not re.search(scope["exclude"], p, re.I)}
            check(got == set(rows), f"documents {s}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", help="branch name or unique commit prefix")
    parser.add_argument("--find", help="case-insensitive regex on the full document path")
    parser.add_argument("--pending", action="store_true", help="unique missing trees with one location")
    parser.add_argument("--git-dir", help="optional full local clone with all pinned objects")
    args = parser.parse_args()
    meta = json.loads((HERE / "COVERAGE.json").read_text(encoding="utf-8"))
    heads, roots, children, files = load(meta)
    stats = coverage(meta, heads, roots, children, files)
    check(stats == meta["coverage"], "coverage mismatch")
    if args.git_dir:
        local_git(args.git_dir, heads, roots, children, meta["scope"])
    if not (args.head or args.find or args.pending):
        print(json.dumps(stats, indent=2))
        return
    names = [n for n, r in heads.items() if not args.head or args.head == n or r[0].startswith(args.head)]
    if args.head and len(names) != 1:
        parser.error("select a single known branch or unique commit prefix")
    rx = re.compile(args.find or "", re.I)
    seen = set()
    print("branch", "head", "path", "tree" if args.pending else "blob", sep="\t")
    for name in names:
        s, docs, pending = expand(name, heads, roots, meta["scope"]["rootExtra"])
        for p, obj in sorted((pending if args.pending else docs).items()):
            if rx.search(p) and (not args.pending or obj not in seen):
                print(name, s, p, obj, sep="\t")
                seen.add(obj)


if __name__ == "__main__":
    main()
