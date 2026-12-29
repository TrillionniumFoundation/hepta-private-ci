"""Read the public metadata-only delta. Optional score replay makes five GitHub GET calls."""
from collections import Counter
from pathlib import Path
import argparse
import base64
import csv
import hashlib
import json
import lzma
import math
import subprocess

BASE = Path(__file__).resolve().parent
INFO = json.loads((BASE / "evidence.json").read_bytes())


def require(ok, name):
    if not ok:
        raise ValueError(name)


def tsv(name):
    with (BASE / name).open() as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def delta():
    trees, roots = tsv("topics.tsv"), tsv("roots.tsv")
    require(len(trees) == INFO["subject_trees"] and len(roots) == INFO["qualification_roots"], "tables")
    root_counts, pairs = Counter(), {}
    for r in roots:
        require(len(r["versions"]) == INFO["subject_names"], "version vector")
        for topic, word in enumerate(r["versions"]):
            if word != "0":
                root_counts[topic, int(word, 36)] += 1
    for i, tree in enumerate(trees):
        key = int(tree["subject"]), int(tree["version"])
        require(i == int(tree["id"]) and key not in pairs and int(tree["roots"]) == root_counts[key], "topic IDs")
        pairs[key] = i
    require(set(pairs) == set(root_counts) and sum(root_counts.values()) == INFO["subject_occurrences"], "roots")
    packed = b"".join((BASE / name).read_bytes().strip() for name in INFO["parts"])
    content = lzma.decompress(base64.b64decode(packed, validate=True))
    require(hashlib.sha256(content).hexdigest() == INFO["encoded_index_sha256"], "delta hash")
    counts, rows = Counter(), []
    for line in content.decode().splitlines():
        seq, path = line.split("\t")
        ids = [int(x) for x in seq.split(",")]
        require(ids == sorted(set(ids)) and min(ids) >= 0 and max(ids) < len(trees), "version IDs")
        name = trees[ids[0]]["directory"]
        require(all(trees[i]["directory"] == name and trees[i]["source"] == "new" for i in ids), "delta source")
        rows.append((ids, name, path))
        counts.update(ids)
    require(len(rows) == INFO["novel_path_blob_pairs"] and sum(counts.values()) == INFO["novel_file_occurrences"],
            "delta size")
    require(len({(n,p) for ids,n,p in rows}) == INFO["novel_paths"], "path count")
    require(all(counts[i] == int(t["added_file_occurrences"]) for i,t in enumerate(trees)), "tree size")
    return rows, trees


def check_local_git(repo, rows, trees):
    contents = {}
    for i, entry in enumerate(trees):
        if entry["source"] != "new":
            continue
        data = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-rlz", entry["tree"]])
        for item in data.split(b"\0"):
            if item:
                meta, name = item.split(b"\t", 1)
                _, kind, oid, size = meta.decode().split()
                if kind == "blob":
                    contents[i, name.decode()] = (oid, int(size))
    digest = hashlib.sha256()
    sizes = {}
    for ids, _, path in rows:
        oid, n = contents[ids[0], path]
        require(all(contents[i, path] == (oid,n) for i in ids), "path alias")
        digest.update((",".join(map(str,ids)) + f"\t{path}\t{oid}\t{n}\n").encode())
        sizes[oid] = n
    require(len(sizes) == INFO["novel_blobs"] and sum(sizes.values()) == INFO["novel_blob_bytes"], "object totals")
    require(digest.hexdigest() == INFO["index_with_blob_and_bytes_sha256"], "full index")


def replay(cache=None):
    def get(index):
        rec = next(r for r in INFO["articles"] if r["index"] == index)
        if cache:
            b = (cache / f".score{index}.json").read_bytes()
        else:
            url = f"repos/{INFO['repository']}/git/blobs/{rec['blob']}"
            result = json.loads(subprocess.check_output(["gh", "api", "--method", "GET", url]))
            b = base64.b64decode(result["content"])
        require(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest() == rec["blob"], "score source")
        return json.loads(b)

    speech, sensitivity, trained, prior, read = [get(i) for i in (11,21,22,23,24)]
    ratios = {}
    for item in speech:
        if item.get("seconds") is None:
            require(item.get("cold_ratio") is None, "absent threshold")
            continue
        a, b = item["seconds"]
        require(math.isclose(a/b, item["cold_ratio"], rel_tol=1e-12), "time ratio")
        ratios[item["arch"], item["method"],item["comparator"]] = a/b
    arms = {}
    for k,v in trained["held_actors"].items():
        data = v["by_mode"]["aligned"]
        count = data["joint_top1"] * 1311
        require(math.isclose(count, round(count), abs_tol=1e-10), "integer count")
        arms[k] = dict(nll=data["nll"], hits=round(count))
    for k in ("64","256"):
        row = prior[k]
        require(math.isclose(row["held_joint_accuracy"] * 1311, row["held_correct"]), "prior count")
        arms["prior" + k] = dict(nll=row["held_nll"], hits=row["held_correct"])
    targets = [t for t in read["targets"] if not t["in_rowspan"]]
    errors = [abs(t["plus_expectation"] - t["minus_expectation"] - t["task_gap"]) for t in targets]
    require(max(errors) < 1e-15, "endpoint gaps")
    return dict(speech=dict(rows=len(speech), computable=len(ratios),
                literal_joint_to_adam=ratios["literal","lm_joint","bp"],
                literal_joint_to_lbfgs=ratios["literal","lm_joint","lbfgs"],
                reported_local_ranks=[r["rank_actual32"] for r in sensitivity]),
                billion=arms, fit53=dict(reported_rank=read["rank_B_exact"], total=len(read["targets"]),
                outside=len(targets), largest_gap=max(t["task_gap"] for t in targets)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--list", metavar="SUBSTRING", help="print all matching paths and tree IDs")
    p.add_argument("--git", type=Path, help="local clone with all previously indexed tree objects")
    p.add_argument("--scores", action="store_true", help="fetch five public JSON blobs with gh api GET")
    p.add_argument("--cache", type=Path, help="replay from local score cache instead of gh")
    args = p.parse_args()
    rows, trees = delta()
    if args.git:
        check_local_git(args.git, rows, trees)
    if args.list is not None:
        for ids, name, path in rows:
            full = "qualification/" + name + "/" + path
            if args.list in full:
                print(full, ",".join(map(str, ids)), sep="\t")
    else:
        print(json.dumps(dict(trees=len(trees), entries=len(rows))))
    if args.scores or args.cache:
        actual = replay(args.cache)
        require(actual == json.loads((BASE / "scores.json").read_bytes()), "score summary")
        print(json.dumps(actual))
