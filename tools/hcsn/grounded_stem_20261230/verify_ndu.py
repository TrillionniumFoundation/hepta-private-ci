"""Inspect source and Markdown even when a new main path does not name HCSN."""
from hashlib import sha256
from pathlib import Path
import argparse,re,subprocess
if __package__:
    from . import verify_related as r
else:
    import verify_related as r

CURRENT="db55ef2e792dd03a86b890ce6ad3e177fbaa083f"
need=r.require


def verify(repo=None):
    entries=r.rows("audit/ndu_heads")
    need(len({a["path"] for a in entries})==len(entries)==159,"changed paths")
    source={}
    for row in entries:
        name=row["path"]
        need(row["status"]=="added" and not r.relevant(name),"delta")
        relevant=re.search(r"\.(md|py|rs|hia|hepta)$",name,re.I)
        require_fields=["git_blob","bytes","sha256","hcsn"]
        need(all(bool(row[v])==bool(relevant) for v in require_fields),"extension")
        if relevant:
            h=row["git_blob"]
            need(re.fullmatch("[0-9a-f]{40}",h) and re.fullmatch("[0-9a-f]{64}",row["sha256"]),"digest")
            signature=(int(row["bytes"]),row["sha256"],int(row["hcsn"]))
            need(source.setdefault(h,signature)==signature,"collision")
    need(sum(bool(row["git_blob"]) for row in entries)==60 and len(source)==45,"objects")
    need(sum(v[0] for v in source.values())==530857 and sum(v[2]>0 for v in source.values())==6,"counts")
    before=r.prior()|{row["git_blob"] for i in range(18) for row in r.rows(f"audit/related_{i:02d}")}
    need(len(before)==16438 and len(before|source.keys())==16483,"coverage")
    if repo:
        left,right=(r.repo_trees(repo,h) for h in (r.AT,CURRENT))
        need(left.items()<=right.items() and right.keys()-left.keys()=={v["path"] for v in entries},"history")
        for a in entries:
            if a["git_blob"]:
                need(right[a["path"]]==a["git_blob"],"new object")
        for h,spec in source.items():
            raw=subprocess.check_output(["git","-C",repo,"cat-file","blob",h])
            need((len(raw),sha256(raw).hexdigest(),raw.decode().lower().count("hcsn"))==spec,"content")
    return len(before)+len(source)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path)
    print(verify(p.parse_args().repo))
