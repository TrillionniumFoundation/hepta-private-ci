"""Cross-check the incremental Git tree indexes from fixed snapshots."""
from pathlib import Path
import argparse
import re

if __package__:
    from .VERIFY_TREES import repo_trees, rows, MAIN
else:
    from VERIFY_TREES import repo_trees, rows, MAIN

AT = '4a7ab4e339eb57cb34ab05e382aa68b0bb58290f'
PREFIX = "research/ndu_portfolio_continuation_20261229/"


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def selected(path):
    return re.search(r"hcsn|/theta|parameter.field",path,re.I) and re.search(
        r"\.(md|py|rs|hepta|hia)$",path,re.I)


def compare(repo,base,head,declared):
    a,b=[repo_trees(repo,revision) for revision in (base,head)]
    require({k:(b.get(k),a.get(k)) for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
            ==declared, "incomplete delta "+head)


def verify(repo=None):
    heads={r["branch"]:r["commit"] for r in rows("hcsn_heads")}
    checked=rows("audit/checked_0")+rows("audit/checked_1")
    ids={r["git_blob"] for r in checked}
    require(len(ids)==len(checked)==466 and sum(int(r["bytes"]) for r in checked)==2839228,"content")
    require(sum(r["path"].endswith(".md") for r in checked)==141,"document count")
    relevant={}
    shift=rows("audit/shift")
    require(len(shift)==3,"branches")
    for t in shift:
        require(heads[t["branch"]]==t["base"],"wrong starting revision")
        changes=rows("audit/changed_"+t["id"])
        require(int(t["changed"])==len(changes)==len({r["path"] for r in changes}),"tree")
        files=[r for r in changes if r["new_blob"] and selected(r["path"])]
        require(int(t["selected"])==len(files),"filter")
        for r in files:
            relevant[(t["id"],r["path"])]=(r["new_blob"],r["bytes"])
        if repo:
            compare(repo,t["base"],t["head"],{r["path"]:(r["new_blob"] or None,
                r["old_blob"] or None) for r in changes})
    require(len(relevant)==475 and ids=={v[0] for v in relevant.values()},"text union")
    for r in checked:
        require(relevant[r["id"],r["path"]]==(r["git_blob"],r["bytes"]),"descriptor")
    old=rows("documents")+rows("code")
    old.extend(r for i in range(1,9) for r in rows(f"audit/index_{i}"))
    old.extend(r for i in range(1,21) for r in rows(f"audit/code_{i:02d}"))
    earlier={r["git_blob"] for r in old}
    require(len(ids & earlier)==9 and len(ids|earlier)==12134,"overlap")
    adjacent=rows("audit/other")
    require(len({r["branch"] for r in adjacent})==140,"secondary heads")
    require(sum(int(r["paths_visible"])==300 for r in adjacent)==103,"capped pairs")
    require(sum(int(r["hcsn_paths_visible"])>0 for r in adjacent)==61,"secondary hits")
    main=rows("audit/main_refresh")
    require(len(main)==325 and sum("hcsn" in r["path"].lower() for r in main)==2,"main")
    if repo:
        compare(repo,MAIN,AT,{PREFIX+r["path"]:(r["git_blob"],None) for r in main})
    return len(ids|earlier)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path)
    print(verify(parser.parse_args().repo))
