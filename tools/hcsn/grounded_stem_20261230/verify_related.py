"""Audit 140 adjacent branch snapshots, not merely the first 300 changed paths."""
from pathlib import Path
import argparse
import subprocess
import re
if __package__:
    from .VERIFY_TREES import rows,repo_trees
    from .verify_refresh import AT
else:
    from VERIFY_TREES import rows,repo_trees
    from verify_refresh import AT


def require(ok,tag):
    if not ok:
        raise ValueError(tag)


def relevant(p):
    return re.search(r"\.(md|py|rs|hia|hepta)$",p,re.I|re.ASCII) and re.search(
        r"hcsn|theta|parameter.field|(?:^|[\W_])pft(?:$|[\W_])|weight.edit|self.edit",p,re.I|re.ASCII)


def prior():
    labels=["documents","code","audit/checked_0","audit/checked_1"]
    labels.extend(f"audit/index_{i}" for i in range(1,9))
    labels.extend(f"audit/code_{i:02d}" for i in range(1,21))
    return {r["git_blob"] for file in labels for r in rows(file)}


def verify(repo=None):
    heads=rows("audit/related_heads")
    historic=rows("audit/other")
    require([r["commit"] for r in heads]==[AT]+[r["head"] for r in historic],"commits")
    require([r["branch"] for r in heads]==["main"]+[r["branch"] for r in historic],"labels")
    require([int(r["id"]) for r in heads]==list(range(141)),"ordinal")
    require(sum(int(r["blobs"]) for r in heads[1:])==2377873,"paths")
    require(sum(int(r["selected_paths"]) for r in heads[1:])==62869,"topics")
    require(sum(int(r["hcsn_paths"])>0 for r in heads[1:])==76,"HCSN occurrences")
    require(sum(int(r["added_vs_main"])+int(r["replaced_vs_main"])>0 for r in heads[1:])==94,"deltas")
    require(sum(int(r["hcsn_paths"])>0 and x["paths_visible"]=="300"
                for r,x in zip(heads[1:],historic,strict=True))==67,"capped")
    index=[r for i in range(18) for r in rows(f"audit/related_{i:02d}")]
    earlier=prior()
    fresh={r["git_blob"] for r in index}
    require(len(fresh)==len(index)==4304 and len(earlier|fresh)==16438,"objects")
    require(sum(r["hcsn_path"]=="1" for r in index)==2169,"paths")
    require(sum(int(r["bytes"]) for r in index)==39556273,"byte count")
    require(sum(r["path"].endswith(".md") for r in index)==1427,"markdown")
    require(all(relevant(r["path"]) and 0<=int(r["id"])<=140 and re.fullmatch("[01]{7}",r["markers"])
                and re.fullmatch("[0-9a-f]{40}",r["git_blob"]) for r in index),"row")
    require([sum(int(r["markers"][i]) for r in index) for i in range(7)]==[1587,289,1038,312,43,252,21],"markers")
    if repo:
        by_hash=set()
        hcsn=set()
        base={}
        for head in heads:
            tree=repo_trees(repo,head["commit"])
            found={k:v for k,v in tree.items() if relevant(k)}
            named=[v for k,v in found.items() if "hcsn" in k.lower()]
            hcsn.update(named)
            if head["id"]=="0":
                base=found
            counts=[len(tree),len(found),len(set(found.values())),len(named),len(found.keys()-base.keys()),
                    sum(found[p]!=base[p] for p in found.keys()&base.keys())]
            require(list(map(int,list(head.values())[3:]))==counts,head["branch"])
            for r in index:
                if r["id"]==head["id"]:
                    require(found[r["path"]]==r["git_blob"],r["path"])
            by_hash.update(found.values())
        require(len(by_hash)==5872 and by_hash-earlier==fresh,"content coverage")
        require(hcsn&fresh=={r["git_blob"] for r in index if r["hcsn_path"]=="1"},"HCSN set")
        metadata=subprocess.check_output(["git","-C",repo,"cat-file","--batch-check=%(objectsize)"],
                    input="".join(r["git_blob"]+"\n" for r in index).encode())
        require(list(map(int,metadata.splitlines()))==[int(r["bytes"]) for r in index],"Git sizes")
    return len(earlier|fresh)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path)
    print(verify(parser.parse_args().repo))
