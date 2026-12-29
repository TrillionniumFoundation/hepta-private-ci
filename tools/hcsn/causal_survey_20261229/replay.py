"""Replay the public survey's aggregates from reviewed Git blobs. No training."""
import argparse
import hashlib
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.special import erfcx


def require(ok, what):
    if not ok:
        raise ValueError(what)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def tree_rows(repo, tree):
    for entry in git(repo, "ls-tree", "-rtlz", tree).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            _, kind, oid, size = meta.decode().split()
            yield path.decode(), kind, oid, int(size) if size != "-" else 0


def check_trees(repo, survey):
    def rev(spec):
        return git(repo, "rev-parse", "--verify", spec).decode().strip()

    head = survey["main"]
    require(rev(head + "^{tree}") == survey["main_root_tree"], "root tree")
    rows = list(tree_rows(repo, head))
    files = {p: h for p, kind, h, _ in rows if kind == "blob"}
    hits = [(h, size) for p, kind, h, size in rows if kind == "blob" and "hcsn" in p.lower()]
    require(survey["main_full"] == dict(entries=len(rows), files=len(files), hcsn_paths=len(hits),
            hcsn_blobs=len({h for h, _ in hits}), hcsn_bytes_by_path=sum(n for _, n in hits)), "main counts")
    for item in survey["main_children"]:
        base = item["path"]
        require(rev(head + ":" + base) == item["tree"], base)
        sub = [row for row in rows if row[0].startswith(base + "/")]
        require(len(sub) == item["entries"] and sum(r[1] == "blob" for r in sub) == item["files"], base)
    unique, nfiles, absent = set(), 0, 0
    for item in survey["selected_branch_subtrees"]:
        base = item["directory"]
        require(rev(item["commit"] + ":" + base) == item["tree"], base)
        sub = [(base + "/" + p, h) for p, k, h, _ in tree_rows(repo, item["tree"]) if k == "blob"]
        hashes = {h for p, h in sub}
        require(len(hashes) == item["distinct_blobs"] and len(sub) == item["files"], base)
        nfiles += len(sub)
        absent += sum(p not in files for p, _ in sub)
        unique |= hashes
    totals = survey["selected_branch_totals"]
    require((nfiles, absent, len(unique), len(unique - set(files.values()))) ==
            (totals["files"], totals["paths_absent_from_main"], totals["distinct_blobs"],
             totals["distinct_blobs_absent_from_main"]), "branch counts")
    current = head
    for previous in survey["main_delta"]["single_parent_commits"]:
        require(current == previous, "commit sequence")
        current = git(repo, "show", "-s", "--format=%P", current).decode().strip()
    require(current == survey["previous_main"], "previous main")
    require(git(repo, "diff", "-M", "--name-only", "-z", current, head).count(b"\0")
            == survey["main_delta"]["changed_paths"], "changed paths")


def read_evidence(args, survey):
    inputs = {}
    for record in survey["evidence"]:
        blob = record["blob"]
        if args.repo:
            b = git(args.repo, "cat-file", "blob", record["commit"] + ":" + record["path"])
        else:
            b = (args.blob_dir / blob).read_bytes()
        oid = hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()
        require(oid == blob and len(b) == record["bytes"], record["path"])
        inputs[record["index"]] = b
    return inputs


def architecture(report):
    # Decimal seed scores as printed, not silently treating them as full-precision logits.
    groups = defaultdict(dict)
    for line in report.decode().splitlines():
        if line.startswith("| architecture |") and " | final_" in line:
            _, task, split, arm, values, summary, n = [x.strip() for x in line.strip("|").split("|")]
            seeds = [float(x) for x in values.split(";")]
            require(n == "3" and len(seeds) == 3, arm)
            mean = math.fsum(seeds) / 3
            require(math.isclose(mean, float(summary.split()[0]), rel_tol=2e-6), "reported mean")
            groups[(task, split)][arm] = mean
    require(len(groups) == 8 and all(len(v) == 6 for v in groups.values()), "architecture grid")
    result = {}
    for (task, split), scores in sorted(groups.items()):
        order = sorted(scores, key=scores.get)
        result[task + "/" + split] = dict(hcsn_rank=1 + order.index("hcsn_finite"), best=order[0],
                                          mse_from_printed_seeds=scores)
    return result


def billion(design, terminal):
    full, eligible = design["full_parameters"], design["eligible_parameters"]
    require((full, eligible) == (terminal["full_parameters"], terminal["eligible_parameters"]), "parameters")
    result = dict(full=full, eligible=eligible, eligible_fraction=eligible / full)
    for mode in ("raw", "secondary"):
        result[mode] = {}
        for arm in design["arms"]:
            keys = [terminal["selection"][f"{arm}-{seed}"][mode] for seed in design["seeds"]]
            rows = [terminal["cold_by_candidate"][k][mode] for k in keys]
            avg = math.fsum(r["cold"]["nll"] for r in rows) / len(rows)
            passed = sum(r["dev"]["nll"] <= 4.1 and r["cold"]["nll"] <= 4.1 for r in rows)
            claimed = terminal["averages"][mode][arm]
            require(math.isclose(avg, claimed["cold_nll"], abs_tol=1e-12)
                    and passed == claimed["seeds_both_at_4_1"], arm)
            result[mode][arm] = dict(cold_nll=avg, pass_4_1=passed)
    return result


def theta(lock_bytes, result_bytes, source_bytes):
    lock, results = json.loads(lock_bytes), json.loads(result_bytes)
    require(hashlib.sha256(lock_bytes).hexdigest() == results["selection_sha256"], "theta lock")
    require(hashlib.sha256(source_bytes).hexdigest() == results["source_sha256"] == lock["source_sha256"],
            "theta source")
    hold = results["fresh_holdout"]
    dates = 10.0 ** np.random.Generator(np.random.PCG64(2026122902)).uniform(-3, 3, 1024)
    require(np.allclose(dates, hold["dates"], rtol=1e-14, atol=0), "dates")
    targets = erfcx(np.sqrt(dates)) + 0.05 * dates * (dates - 0.2) / (1 + dates)**3
    require(np.allclose(targets, hold["targets"], rtol=0, atol=1e-14), "targets")
    rates, w = lock["fixture"]["rates"], lock["selected_candidate"]
    require(len(w) == len(rates) == 151 and min(rates) > 0, "bank")
    legacy = next(item["candidate"] for item in lock["candidates"] if item["id"] == "original_unregularized")

    def pred(coef, t):
        return math.fsum(v * math.exp(-r * t) for v, r in zip(coef, rates, strict=True))

    def replay(name, coef):
        y = [pred(coef, float(t)) for t in dates]
        diff = max(abs(x - z) for x, z in zip(y, hold["predictions"][name], strict=True))
        sse = math.fsum((x - float(t)) ** 2 for x, t in zip(y, targets, strict=True))
        require(diff < 1e-11 and math.isclose(sse, hold["metrics"][name]["sse"], rel_tol=1e-7), name)
        return dict(sse=sse, max_abs_prediction_diff=diff)

    # A post-hoc diagnostic. Move enough mass from the fastest positive modes to
    # cancel the negative fastest tail. No new fit, no search using labels.
    amount = -math.fsum(v for v in w if v < 0)
    positive, left = [max(v, 0.0) for v in w], amount
    for i in sorted(range(len(w)), key=rates.__getitem__, reverse=True):
        take = min(positive[i], left)
        positive[i] -= take
        left -= take
    require(left == 0 and min(positive) >= 0 and math.isclose(math.fsum(positive), math.fsum(w), abs_tol=1e-15),
            "nonnegative mass")
    changed = [i for i, v in enumerate(w) if v != positive[i]]
    require(all(rates[i] > 1e12 for i in changed), "fast modes")
    require(all(pred(w, float(t)) == pred(positive, float(t)) for t in dates), "holdout replay")
    drift = max(abs(pred(positive, t) - pred(lock["prior"], t)) for t in lock["fixture"]["retained_dates"])
    require(drift <= 1e-10, "anchor drift")
    return dict(holdout_rows=len(dates), baseline=replay("original_baseline", lock["prior"]),
                unregularized=replay("original_unregularized", legacy), selected=replay("locked_selected", w),
                posthoc_nonnegative=dict(transferred_mass=amount, min_changed_rate=min(rates[i] for i in changed),
                    changed=[dict(index=i, old=w[i], new=positive[i]) for i in changed],
                    max_abs_drift_against_prior_at_anchors=drift, same_fp64_holdout_predictions=True))


def main():
    parser = argparse.ArgumentParser()
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--repo", type=Path, help="local Git repository with all pinned commits")
    src.add_argument("--blob-dir", type=Path, help="directory containing raw public evidence named by Git blob IDs")
    args = parser.parse_args()
    survey = json.loads(Path(__file__).with_name("survey.json").read_bytes())
    if args.repo:
        check_trees(args.repo, survey)
    data = read_evidence(args, survey)
    report = dict(blobs_verified=len(data), local_git_tree_check=bool(args.repo),
                  architecture=architecture(data[0]), billion=billion(json.loads(data[16]), json.loads(data[17])),
                  theta=theta(data[26], data[27], data[28]))
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
