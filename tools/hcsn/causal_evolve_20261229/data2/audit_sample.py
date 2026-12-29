"""Verify publication-safe source metadata, with optional local input checks.

Run this from the frozen data directory. Normalized tokens in issues.json may
be retained locally. They are not needed for checking metadata consistency.
This program does not evaluate a classifier.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import selection as policy

HERE = Path(__file__).resolve().parent


def require(p, msg):
    if not p:
        raise ValueError(msg)


def digest(filename):
    return hashlib.sha256((HERE / filename).read_bytes()).hexdigest()


def check(local=False):
    for line in (HERE / "FREEZE.sha256").read_text().splitlines():
        expected, path = line.split()
        require(digest(path) == expected, "frozen source changed")
    candidates = json.loads((HERE / "CANDIDATES.json").read_bytes())
    catalogs = json.loads((HERE / "LABEL_PREFILTER.json").read_bytes())
    repos = []
    for ecosystem, ordered in candidates.items():
        entries = catalogs[ecosystem]
        require([e["repo"] for e in entries] == ordered, "candidate order")
        valid = [e for e in entries if not e.get("error") and e.get("visibility") == "public"]
        key = lambda e: (-len(e["groups"]), -int("test" in e["groups"]))
        repos.extend(e["repo"] for e in sorted(valid, key=key)[:2])
    require(tuple(repos) == policy.REPOS and len(set(repos)) == 14, "prefilter selection")
    previous = {"pandas-dev/pandas", "scikit-learn/scikit-learn", "matplotlib/matplotlib",
                "scipy/scipy", "pytest-dev/pytest", "jupyterlab/jupyterlab",
                "networkx/networkx", "psf/requests"}
    require(not previous.intersection(repos), "repository overlap")
    ref = json.loads((HERE / "sources.json").read_bytes())
    require(set(ref["repositories"]) == set(repos), "selected repositories")
    ids = set()
    total = 0
    for repo in policy.REPOS:
        audit = ref["repositories"][repo]
        require(audit["visibility"] == "public", "non-public source")
        requests = audit["queries"]
        require(set(requests) == {x for names in policy.LABELS.values() for x in names},
                "label queries differ")
        require(all(q["ok"] and 0 <= q["rows"] <= policy.SEARCH for q in requests.values()),
                "query errors or limit")
        counts = audit["sampling"]
        require(sum(q["rows"] for q in requests.values()) == counts.get("search_rows", 0),
                "search count")
        require(counts["unique_issue_numbers"] == counts.get("search_rows", 0)
                - counts.get("not_issue_or_wrong_repo", 0) - counts.get("unexpected_date", 0)
                - counts.get("duplicate_id", 0), "unique count")
        require(counts["eligible_before_cap"] == counts["unique_issue_numbers"]
                - counts.get("unstable", 0) - counts.get("mixed_or_unknown", 0)
                - counts.get("privacy_or_format", 0), "eligibility count")
        chosen = audit["retained_issue_numbers"]
        require(len(chosen) == counts["retained"] == counts["eligible_before_cap"]
                - counts["over_cap"] - counts["manual_privacy_removed"], "selection count")
        require(counts["retained"] == audit["individual_recheck"]["verified"], "recheck count")
        for issue in chosen:
            require(type(issue) is int and issue > 0 and (repo,issue) not in ids,
                    "invalid or duplicate source")
            ids.add((repo, issue))
        total += len(chosen)
    require(total == ref["total"], "total count")
    if local:
        require(digest("issues.json") == ref["local_input_sha256"], "local hash")
        rows = json.loads((HERE / "issues.json").read_bytes())
        require(len(rows) == len(ids) and {(r["repo"],r["id"]) for r in rows} == ids,
                "local source mismatch")
        sort_key = lambda r: hashlib.sha256((r["repo"] + "#" + str(r["id"])).encode()).hexdigest()
        require(rows == sorted(rows, key=sort_key), "input order")
        caps = Counter()
        for r in rows:
            require(set(r) == {"repo","id","tokens","label"} and
                    r["label"] in policy.LABELS, "row schema")
            # The frozen policy acts on original titles once. Stripping a path
            # or splitting camel case can expose another leading template token.
            # Re-normalizing a token list as a title would change the cohort.
            terms = r["tokens"]
            require(isinstance(terms, list) and 2 <= len(terms) <= 24 and
                    all(policy.W.fullmatch(t) and t == t.lower() for t in terms)
                    and not policy.PRIVATE.search(" ".join(terms)), "token syntax or privacy")
            require(terms[0] not in {"bug", "fix", "fixes", "feat", "feature", "features", "enh",
                                     "enhancement", "documentation", "docs", "doc", "test",
                                     "testing", "tests", "tst", "report", "request", "rfe"},
                    "direct header")
            caps[r["repo"],r["label"]] += 1
        require(max(caps.values()) <= policy.CAP, "over cap")
    return {"sources": total, "local_tokens_verified": local, "model_scores_computed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    print(json.dumps(check(parser.parse_args().local)))
