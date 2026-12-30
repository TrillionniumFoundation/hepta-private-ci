"""Recheck the complete 97-commit path delta and unique source objects."""
import argparse,csv,hashlib,re,subprocess
from pathlib import Path
import verify_related as related
HERE=Path(__file__).resolve().parent
OLD="db55ef2e792dd03a86b890ce6ad3e177fbaa083f"
NEW="9665106b544c28e3c32345b34993aaf3250e19b0"


def check(ok,label):
    if not ok:
        raise ValueError(label)


def verify(repo=None,objects=None):
    rows=[]
    for i in range(5):
        with (HERE/f"delta97_{i}.tsv").open(encoding="utf8") as f:
            rows.extend(csv.DictReader(f,delimiter="\t"))
    check(len(rows)==len({r["path"] for r in rows})==780,"path count")
    bypath={r["path"]:r["git_blob"] for r in rows}
    check(len(set(bypath.values()))==708,"blob count")
    if repo:
        before,after=(related.repo_trees(repo,rev) for rev in (OLD,NEW))
        check(before.items()<=after.items() and
              {k:v for k,v in after.items() if k not in before}==bypath,"history")
    sources={}
    files=0
    for r in rows:
        h=r["git_blob"]
        check(re.fullmatch(r"[0-9a-f]{40}",h) and r["path"].startswith("research/ndu_portfolio_continuation_20261229/"),"path")
        content=Path(r["path"]).suffix in {".py",".md",".hepta",".hia",".rs"}
        facts=[r[k] for k in ("bytes","sha256","hcsn","theta","pft")]
        check(all(bool(x)==content for x in facts),"extension")
        if content:
            files+=1
            check(re.fullmatch(r"[0-9a-f]{64}",facts[1]),"source")
            check(sources.setdefault(h,facts)==facts,"inconsistent duplicate")
    check(files==281 and len(sources)==255 and sum(int(v[0]) for v in sources.values())==1680383,"source size")
    if objects or repo:
        for h,v in sources.items():
            raw=(objects/h).read_bytes() if objects else subprocess.check_output(["git","-C",repo,"cat-file","blob",h])
            check(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==h,"source identity")
            t=raw.decode().lower()
            facts=[len(raw),hashlib.sha256(raw).hexdigest(),t.count("hcsn"),
                   t.count("theta")+t.count("θ"),len(re.findall(r"\bpft\b|parameter field",t))]
            check(list(map(str,facts))==v,"source contents")
    prior=related.prior()|{r["git_blob"] for i in range(18) for r in related.rows(f"audit/related_{i:02d}")}
    prior|={r["git_blob"] for r in related.rows("audit/ndu_heads") if r["git_blob"]}
    check(len(prior)==16483,"prior")
    return dict(all=len(prior|sources.keys()),novel=len(sources.keys()-prior),
                hcsn=sum(int(v[2])>0 for v in sources.values()),
                theta=sum(int(v[3])>0 for v in sources.values()),pft=sum(int(v[4])>0 for v in sources.values()))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path)
    parser.add_argument("--objects",type=Path)
    p=parser.parse_args()
    print(verify(p.repo,p.objects))
