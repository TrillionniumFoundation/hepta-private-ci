"""Rebuild the public HCSN tree ledger and recompute the six-graph counts."""
import argparse
import base64
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
META = json.loads((HERE / "evidence.json").read_bytes())
HEADS = list(csv.DictReader((HERE / "branches.tsv").open(), delimiter="\t"))
RESEARCH = json.loads((HERE / "research.json").read_bytes())
FREQ = Counter(r["tools_hcsn"] for r in HEADS if r["tools_hcsn"] != "-")
CODE = {".py", ".rs", ".hepta", ".hiaasm", ".java", ".c", ".cpp", ".hpp", ".cu"}
RECORDS = {".json", ".jsonl", ".csv", ".tsv", ".npz"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def gh(path):
    return json.loads(subprocess.check_output(["gh", "api", "--method", "GET", "repos/" + META["repo"] + "/" + path]))


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def tree(repo, key):
    if repo is None:
        doc = gh("git/trees/" + key + "?recursive=1")
        require(doc["sha"] == key and not doc["truncated"], key)
        return [(x["path"], x["sha"], x["size"]) for x in doc["tree"] if x["type"] == "blob"]
    rows = []
    for entry in git(repo, "ls-tree", "-rlz", key).split(b"\0"):
        if entry:
            header, path = entry.split(b"\t", 1)
            _, kind, sha, size = header.decode().split()
            if kind == "blob":
                rows.append((path.decode(), sha, int(size)))
    return rows


def check_git_roots(repo):
    # A complete local clone can verify the archived root identities too.
    for row in HEADS:
        require(git(repo, "rev-parse", row["commit"] + "^{tree}").decode().strip() == row["root"], "root")
        data = git(repo, "ls-tree", row["root"], "tools", "research", "qualification").decode().splitlines()
        root = {x.split("\t")[1]: x.split()[2] for x in data}
        for d in ("research", "qualification", "tools"):
            require(root.get(d, "-") == row[d], d)
    for key in {r["tools"] for r in HEADS}:
        result = git(repo, "ls-tree", key, "hcsn").decode().split()
        expected = result[2] if len(result) > 2 and result[1] == "tree" else "-"
        require({r["tools_hcsn"] for r in HEADS if r["tools"] == key} == {expected}, "hcsn")
    for key, entries in RESEARCH.items():
        result = git(repo, "ls-tree", key).decode().splitlines()
        actual = {x.split("\t")[1]: x.split()[2] for x in result
                  if x.split()[1] == "tree" and "hcsn" in x.split("\t")[1].lower()}
        require(actual == entries, "research")
    require(git(repo, "rev-parse", META["main"] + ":tools/hcsn").decode().strip() == META["tools_hcsn"], "main")


def counts(rows):
    pairs = {(p, h) for p, h, n in rows}
    sizes = {h: n for p, h, n in rows}
    require(all(sizes[h] == n for p, h, n in rows), "blob size")
    return dict(paths=len({p for p, h in pairs}), path_versions=len(pairs),
                blobs=len(sizes), unique_bytes=sum(sizes.values()))


def digest(rows):
    s = "".join(f"{p}\t{h}\t{size}\n" for p, h, size in sorted(rows))
    return hashlib.sha256(s.encode()).hexdigest()


def score(raw):
    rec = META["articles"][-1]
    require(hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == rec["blob"], "score source")
    data = json.loads(raw)
    result = {}
    for method, values in data.items():
        graphs = values["by_graph"]
        require(len(graphs) == 6, "graphs")
        for g in graphs.values():
            require(g["correct"] + g["wrong"] + g["missing"] == g["n"], method)
        total = {k: sum(g[k] for g in graphs.values()) for k in ("correct", "wrong", "missing", "n", "cross")}
        require(total == values["total"], method)
        result[method] = total
    for method in ("loop", "snap", "all_facts_table"):
        require(data[method]["by_graph"] == data["1B"]["by_graph"], method)
    return result


def summarize(trees, current, raw):
    require(len(HEADS) == len({r["commit"] for r in HEADS}) == 253, "heads")
    require(set(trees) == set(FREQ), "tree coverage")
    for r in HEADS:
        require(len(trees.get(r["tools_hcsn"], [])) == int(r["topic_files"]), "topic count")
        require(0 <= int(r["topic_not_in_compare"]) <= int(r["topic_files"]), "compare count")
    tree_index = {}
    by_path, by_hash, by_folder = defaultdict(set), defaultdict(set), defaultdict(set)
    versions = set()
    main_pairs = {(p, h) for p, h, _ in current}
    main_names, main_hashes = {p for p, _ in main_pairs}, {h for _, h in main_pairs}
    for tree_id, rows in sorted(trees.items()):
        require(len({p for p, _, _ in rows}) == len(rows), "duplicate path")
        tree_index[tree_id] = dict(branches=FREQ[tree_id], sha256=digest(rows), **counts(rows))
        for p, h, size in rows:
            by_path[p].add(h)
            by_hash[p, h].add(tree_id)
            by_folder[p.split("/")[0] if "/" in p else "."].add((p, h, size))
            versions.add((p, h, size))
    research = {(n, t) for entry in RESEARCH.values() for n, t in entry.items()}
    dirs = {p.split("/")[0] for p in main_names if "/" in p}
    stats = dict(branches=len(HEADS), distinct_roots=len({r["root"] for r in HEADS}),
                 old_compares_at_300=sum(r["compare_file_rows"] == "300" for r in HEADS),
                 tools_trees=len({r["tools"] for r in HEADS}), present=sum(FREQ.values()),
                 absent=len(HEADS)-sum(FREQ.values()), topic_trees=len(trees),
                 by_branch=sum(int(r["topic_files"]) for r in HEADS),
                 not_in_compare=sum(int(r["topic_not_in_compare"]) for r in HEADS),
                 by_tree=sum(map(len, trees.values())), all_versions=counts(versions),
                 multi_version_paths=sum(len(h) > 1 for h in by_path.values()),
                 code_extensions=sorted(CODE), record_extensions=sorted(RECORDS),
                 code=counts([x for x in versions if Path(x[0]).suffix.lower() in CODE]),
                 records=counts([x for x in versions if Path(x[0]).suffix.lower() in RECORDS]),
                 top_directories=len(by_folder) - int("." in by_folder),
                 new_top_directories=len(set(by_folder) - dirs - {"."}),
                 not_in_main=dict(paths=len(set(by_path) - main_names),
                    path_versions=len(set(by_hash) - main_pairs),
                    blobs=len({h for p, h in by_hash} - main_hashes)),
                 current=counts(current), current_sha256=digest(current), trees=tree_index,
                 research=dict(trees=len(RESEARCH), names=len({n for n,t in research}),
                               versions=len(research), subtree_ids=len({t for n,t in research})),
                 qualification_tree_ids=len({r["qualification"] for r in HEADS} - {"-"}),
                 six_graph_scores=score(raw))
    topic_lines = ["directory\tpaths\tpath_versions\tunique_blobs\tmain_has_directory"]
    for name, rows in sorted(by_folder.items()):
        a = counts(rows)
        topic_lines.append("\t".join(map(str,[name,a["paths"],a["path_versions"],a["blobs"],int(name in dirs or name == ".")])))
    lines = ["relative_path\tblob\tbytes\ttrees\tbranches\tin_main_same_path"]
    multi = [lines[0]]
    for p,h,size in sorted(versions):
        keys = by_hash[p,h]
        row = "\t".join(map(str,[p,h,size,len(keys),sum(FREQ[t] for t in keys),int((p,h) in main_pairs)]))
        lines.append(row)
        if len(by_path[p]) > 1:
            multi.append(row)
    return stats, topic_lines, multi, lines


def main():
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--git", type=Path, help="local repository with all referenced objects")
    src.add_argument("--github", action="store_true", help="read the 29 pinned trees and six-graph totals via gh")
    src.add_argument("--cache", type=Path, help="local directory with connector capture and score input")
    p.add_argument("--write-version-list", type=Path, help="write all unique path versions as TSV")
    p.add_argument("--record", action="store_true", help="create missing ledgers without overwriting")
    args = p.parse_args()
    if args.cache:
        q = json.loads((args.cache / ".catalog_input.json").read_bytes())
        trees = {k: [q["rows"][i] for i in indexes] for k, indexes in q["trees"].items()}
        current = [q["rows"][i] for i in q["current"]]
        raw = (args.cache / ".scores.json").read_bytes()
    else:
        if args.git:
            check_git_roots(args.git)
        trees = {k: tree(args.git, k) for k in FREQ}
        current = tree(args.git, META["tools_hcsn"])
        blob = META["articles"][-1]["blob"]
        raw = git(args.git, "cat-file", "blob", blob) if args.git else base64.b64decode(gh("git/blobs/" + blob)["content"])
    summary, directories, variants, versions = summarize(trees, current, raw)
    products = {"coverage.json": json.dumps(summary, indent=2, sort_keys=True),
                "directories.tsv":"\n".join(directories), "variants.tsv":"\n".join(variants)}
    for name, body in products.items():
        path = HERE / name
        if args.record:
            with path.open("x") as f:
                f.write(body + "\n")
        else:
            require(path.read_text() == body + "\n", name)
    if args.write_version_list:
        with args.write_version_list.open("x") as f:
            f.write("\n".join(versions) + "\n")
    print(json.dumps({k:v for k,v in summary.items() if k not in ("trees", "six_graph_scores")}))


if __name__ == "__main__":
    main()
