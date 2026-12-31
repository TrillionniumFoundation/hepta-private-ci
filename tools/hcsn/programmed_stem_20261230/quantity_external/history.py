"""Replay old fingerprints before bringing in any new candidate file."""
import sys, tempfile, shutil, runpy, json, ast, re
from pathlib import Path
from xml.etree import ElementTree as ET
from collections import Counter
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/"quantity_next"),str(D.parent)]
from seal import old,approvals,verify,encode,sha,need
from connect import ORIGINS,entries,tag
from quantity_symbolic.verify import generated


def restore(work):
    sys.path.insert(0,str(work/"np"))
    approvals()
    qs=D.parent/"quantity_symbolic"
    for line in verify(qs/"MODEL.sha256","566d4111d188386d0804da7d1600f2e3123e7a01781e1d8b268d2d137fa0130c").decode().splitlines():
        pin,f=line.split()
        verify(qs/f,pin)
    latest=json.loads(verify(D.parent/"quantity_next/PANEL.json","35d472331b78ee87f135cc48c4d7f04870b0c913eedfa19a8cff879053267fab"))
    previous=json.loads((D.parent/"quantity_fresh/LOCK.json").read_bytes())
    history=work/"quantity_external/private/history"
    active=work/"quantity_next/private"
    with tempfile.TemporaryDirectory(dir=history) as temp:
        for name,meta in previous["old"].items():
            dest=Path(temp)/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            base=active/"old" if Path(name).name in ("ASDiv.xml","aggregate.json") else history
            source=(D.parent/name.removeprefix("engine/")) if name.startswith("engine/") else base/dest.name
            dest.write_bytes(verify(source,meta["source"]))
        prior=Path(temp)/"work/quantity_fresh/private"
        prior.mkdir(parents=True)
        for name,entry in previous["traces"].items():
            (prior/name).write_bytes(verify(history/name,entry["sha256"]))
        corpus,record,_=old(Path(temp)/"work")
        need(record==latest["history"] and len(corpus)==8251,"old drift")
    groups={"chain":dict(n=len(corpus),digest=sha(encode(corpus)))}
    def add(key,items):
        groups[key]=dict(n=len(items),digest=sha(encode(items)))
        corpus.extend(items)
    for lang,info in ORIGINS.items():
        raw_text=[]
        for f in info["blobs"]:
            k=f["sha"]
            body=verify(active/(k+".src"),latest["source_data"][k]["sha256"])
            for row in entries(body,lang):
                if lang=="en":
                    problem,anc=row
                    raw_text.append(" ".join(" ".join(t.itertext()) for t in problem if tag(t)=="problem"))
                else:
                    q=row["question"]
                    stem=re.split(r"(?:\r?\n|^)\s*A\s*[.．:：、]",q,maxsplit=1)[0]
                    raw_text.append(re.sub(r"^\s*\d+\s*[.．、]\s*","",stem))
        add("full_"+lang,raw_text)
    add("retained",json.loads(verify(active/"questions.json",latest["projection"]["questions.json"])))
    add("solver_checks",[q for _,q,_ in generated() if type(q) is str and q])
    # Independent synthetic prompts present only in project code, including any new checks.
    literals=[]
    for path,digest in json.loads((D/"INCIDENTAL.json").read_bytes()).items():
        tree=ast.parse(verify(D.parent/path,digest))
        for v in ast.walk(tree):
            if not isinstance(v,ast.Constant) or type(v.value) is not str:continue
            q=v.value
            if 8<=len(q)<=1400 and re.search(r"[0-9]",q) and re.search("[一-龥]",q) and re.search("[?？=。]",q):
                literals.append(q)
    add("incidental",sorted(set(literals)))
    pin=json.loads((D/'HISTORY.json').read_bytes())
    need(pin==dict(n=len(corpus),inputs=groups,ordered=sha(encode(corpus))),'history')
    return corpus,groups


if __name__=="__main__":
    corpus,groups=restore(Path(sys.argv[1]).resolve())
    print(json.dumps({"inputs":groups,"n":len(corpus),"ordered":sha(encode(corpus))},indent=2,sort_keys=True))
