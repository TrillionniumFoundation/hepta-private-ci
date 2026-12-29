"""Offline index, optional verification against Git and nine aggregate score files."""
import argparse
import base64
from collections import Counter
import csv
import hashlib
import json
import lzma
import math
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
META = json.loads((HERE / "evidence.json").read_bytes())


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


def index(repo=None):
    trees = table(HERE / "trees.tsv")
    require(len(trees) == len({r["tree"] for r in trees}) == 102, "tree count")
    require(len({r["directory"] for r in trees}) == 100, "directory names")
    require(sum(r["source"] == "increment" for r in trees) == META["new_trees"], "increment")
    prior = HERE.parent / "causal_branches_20261229"
    if (prior / "branches.tsv").exists() and (prior / "research.json").exists():
        branches = table(prior / "branches.tsv")
        roots = json.loads((prior / "research.json").read_bytes())
        require(sum(map(len, roots.values())) == META["root_references"], "root tree references")
        for r in trees:
            valid = [b["commit"] for b in branches if roots.get(b["research"], {}).get(r["directory"]) == r["tree"]]
            require(len(valid) == int(r["branches"]) and r["representative_commit"] in valid, "root mapping")
    payload = b"".join((HERE / name).read_bytes().strip() for name in META["files"])
    encoded = lzma.decompress(base64.b64decode(payload,validate=True))
    require(hashlib.sha256(encoded).hexdigest() == META["encoded_index_sha256"], "index hash")
    git_rows = {}
    if repo:
        for i, r in enumerate(trees):
            if r["source"] != "increment":
                continue
            data = subprocess.check_output(["git","-C",str(repo),"ls-tree","-rlz",r["tree"]])
            for line in data.split(b"\0"):
                if line:
                    meta, name = line.split(b"\t",1)
                    _, kind, oid, length = meta.decode().split()
                    if kind == "blob":
                        git_rows[i,name.decode()] = (oid,int(length))
    rows, counts, h, seen = [], Counter(), hashlib.sha256(), {}
    for line in encoded.decode().splitlines():
        raw, path = line.split("\t")
        ids = [int(x) for x in raw.split(",")]
        require(min(ids) >= 0 and max(ids) < len(trees) and ids == sorted(set(ids)), "bad reference")
        directory = trees[ids[0]]["directory"]
        require(all(trees[i]["directory"] == directory and trees[i]["source"] == "increment" for i in ids),
                "mixed or repeated tree")
        counts.update(ids)
        rows.append(("research/" + directory + "/" + path, raw))
        if repo:
            oid,n = git_rows[ids[0],path]
            require(all(git_rows[i,path] == (oid,n) for i in ids), "object aliases")
            h.update((line + f"\t{oid}\t{n}\n").encode())
            seen[oid] = n
    if repo:
        require(h.hexdigest() == META["object_index_sha256"] and len(seen)==META["novel_objects"]
                and sum(seen.values()) == META["unique_bytes"], "full delta")
    require(all(counts[i] == int(t["delta"]) for i,t in enumerate(trees)), "per tree counts")
    require(sum(counts.values()) == META["delta_entries"] and len(rows) == META["novel_versions"]
            and len({name for name,_ in rows}) == META["novel_paths"], "file counts")
    return rows


def score(index, cache):
    src = next(r for r in META["source_reports"] if r["index"] == index)
    if cache:
        b=(cache / f".input{index}").read_bytes()
    else:
        path = f"repos/{META['repo']}/git/blobs/{src['blob']}"
        raw = json.loads(subprocess.check_output(["gh","api","--method","GET",path]))
        b=base64.b64decode(raw["content"])
    require(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest() == src["blob"], "source ID")
    return [json.loads(line) for line in b.splitlines()] if src["path"].endswith(".jsonl") else json.loads(b)


def replay(cache):
    stress, exact, guard, physical, pft, task, online, har, pred = [score(i,cache) for i in META["score_blobs"]]
    control = {mode:sum(x["cases"][mode]["changed_vs_archive"] for x in stress)
               for mode in ("direct","folded","exact","intermixed")}
    control["n"] = sum(x["n"] for x in stress)
    receipts = {row["receipt"]["size"]:row for row in exact}
    writable = {}
    for x in physical["profiles"]:
        record=receipts[x["size"]]
        ref=record["receipt"]
        # The archive uses batches of ten. Its head digest can differ from
        # two-at-a-time execution even when the proposals stay unchanged.
        require(all(record["batch_change"]["matches_archive"].values()) and ref["parameters"] == x["elements"]
                and ref["tensors"] == x["tensors"] and ref["drive"] == x["drive_manifest"]
                and ref["parent"] == x["model_manifest"], "physical source")
        require(x["protected_bytes"]%4 == 0, "bytes")
        writable[x["size"]] = x["elements"] - x["protected_bytes"]//4
    control["batch_two_vs_ten_head_peak"] = {name:rec["batch_change"]["heads"] for name,rec in receipts.items()}
    control["batches_changed_actions"] = sum(rec["batch_change"]["changed"] for rec in receipts.values())
    safety = {}
    for tag in ("recorded", "boundary"):
        rows = [v for g in guard.values() for k,v in g.items() if (k == "cancellation") == (tag == "boundary")]
        require(all(r["rows"] == r["certified"] + r["exact_fallback"] for r in rows), "decision totals")
        safety[tag] = {k:sum(r[k] for r in rows) for k in
                       ("rows","certified","exact_fallback","corrected","disagreement_after_check")}
    rust = pft["rust"]
    rejects = sum(rust[k] for k in ("stream","boundary","cross"))
    a,b = task["reports"]["ordered_13"],task["reports"]["always_13"]
    follow = online["decisions"]["dynamic"]
    def totals(r):
        stages = r["steps"] if isinstance(r["steps"],list) else list(r["steps"].values())
        require(sum(v["success"] for v in stages) == r["completed"] and
                sum(v["entered"] for v in stages) == r["calls"], "task completion")
        return [r[k] for k in ("tasks","completed","ticks","calls")]
    require(totals(a)==totals(follow)==totals(online["fixed"]["AB"]), "retry comparison")
    effects = online["diagnostics"]["effects"]
    require(effects["actual_feedback_writes"]+effects["missing_writes"]==effects["queries"],"feedback mass")
    motion = {}
    for k, v in har["cohorts"]["train"].items():
        matrix=v["confusion"]
        n,hits=sum(map(sum,matrix)),sum(row[i] for i,row in enumerate(matrix))
        require(n==v["n"] and hits==v["correct"] and math.isclose(hits/n,v["accuracy"]), "confusion matrix")
        motion[k]=hits
    changes = [v[0] for v in pred["adopted_brier_and_risk_change"].values()]
    contrast = math.fsum(changes)/pred["repositories"]
    require(math.isclose(contrast,pred["methods"]["admit"]["brier"]-pred["methods"]["never"]["brier"]),
            "Brier aggregation")
    return dict(control=control, projection=safety, writable=writable, rejections=rejects,
                ordered=totals(a), all_attempts=totals(b), fewer_ticks=b["ticks"]-a["ticks"],
                fewer_completions=b["completed"]-a["completed"], feedback=effects,
                motion_correct=motion, owner_brier_delta=contrast)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git",type=Path,help="complete local Git repository")
    parser.add_argument("--list",metavar="SUBSTRING",help="list matching relative paths and tree IDs")
    parser.add_argument("--scores",action="store_true",help="read nine public aggregate blobs via gh api")
    parser.add_argument("--cache",type=Path,help="cached score inputs")
    args=parser.parse_args()
    rows=index(args.git)
    if args.list is not None:
        for path,ids in rows:
            if args.list in path:
                print(path,ids,sep="\t")
    else:
        print(json.dumps(dict(versions=len(rows),trees=META["new_trees"])))
    if args.scores or args.cache:
        result=replay(args.cache)
        require(result==json.loads((HERE/"scores.json").read_bytes()),"replayed statistics")
        print(json.dumps(result))
