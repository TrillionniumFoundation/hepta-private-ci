"""Post-model assembly, old-panel exclusion and deterministic hidden projection."""
from pathlib import Path
import ast
from collections import Counter
import json
import os
import runpy
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from connect import P,ORIGINS,canon,sha,encode,inputs,need
E=D.parent
PHASE="bd704c716a3053741150648bc7dea3d64e5edd450212687125cfadb7cdda0bbb"
MODEL="62643070171dce9c57af58167d757909fd443d5c08d986939750c38a4b328beb"
FIXED="a1bda768eb3418fe5412b756958aa71306d1c7f6"


def verify(path,expected):
    raw=path.read_bytes()
    need(sha(raw)==expected,"prior digest mismatch")
    return raw


def verify_list(path,ident):
    for line in verify(path,ident).decode().splitlines():
        digest,name=line.split()
        verify(path.parent/name,digest)


def approvals():
    verify_list(D/"PREREG.sha256",PHASE)
    verify_list(E/"quantity_fusion/MODEL.sha256",MODEL)
    verify_list(E/"quantity_fresh/SHA256SUMS","5c22a0551696029e950e6c38034aae2ae75c192538c957aecfa1331e42069269")


def old(work):
    prior=runpy.run_path(str(E/"quantity_fresh"/"prepare.py"))
    registry=json.loads((E/"quantity_fresh"/"LOCK.json").read_bytes())
    base,items=prior["old"](work.parent)
    need(base==registry["old"] and len(items)==6349)
    corpus=items[:]
    batches={"prior_eight_sources":dict(n=len(items),projection=sha(encode(items)))}

    def add(name,items,count):
        need(len(items)==count and all(type(x) is str for x in items),"historic count")
        batches[name]=dict(n=len(items),projection=sha(encode(items)))
        corpus.extend(items)

    for name,spec in sorted(registry["traces"].items()):
        raw=verify(work/"quantity_fresh"/"private"/name,spec["sha256"])
        key="question" if name.startswith("aqua") else "input"
        add(name,[json.loads(x)[key] for x in raw.splitlines()],spec["rows"])
    frozen=[("quantity_algebra/synthetic.py","cases",1,276,
             "759bd8926e40cc32bc14a1d28c564335624af44febf23aaf5b30a26488d6569d"),
            ("quantity_entity/entity_cases.py","probes",3,300,
             "603d888925dd7d4fd92e81d667549840c95bdc0a61cad5a0369a922ff25be236"),
            ("quantity_roles/cases.py","cases",2,216,
             "528c61217f7fbb389fc7af55dad449d3166baf5e19f598ba3996640a7d1b73df")]
    verify(E/"quantity_algebra/program.py","5cf74eec9a919b5fa390221b6e371f3336b138d933c69ccf7a9d3bd990759496")
    for name,fn,j,n,digest in frozen:
        src=E/name
        verify(src,digest)
        sys.path.insert(0,str(src.parent))
        try:
            rows=runpy.run_path(str(src))[fn]()
            add(name,[r[j] for r in rows],n)
        finally:
            sys.path.pop(0)
    import re
    for path in ("quantity_roles/ambiguity.py","quantity_entity/check.py"):
        raw=(E/path).read_bytes()
        vals=sorted({x.value for x in ast.walk(ast.parse(raw)) if isinstance(x,ast.Constant) and
             type(x.value) is str and len(x.value)>8 and re.search(r"\d",x.value) and re.search(r"[?？]",x.value)
             and not any(t in x.value for t in ("\\","(?:","(?","[0","{","^"))})
        add(path,vals,1)
    return corpus,batches,prior


def generate(work,folder):
    approvals()
    old_q,history,prior=old(work)
    stock,records,partitions=inputs(folder)
    old_index=prior["Index"]()
    fresh=prior["Index"]()
    sig=prior["signature"]
    for q in old_q:old_index.add(sig(q))
    selected=[]
    audit={}
    counts={}
    for lang in ["en","zh"]:
        seq=sorted(stock[lang],key=lambda x:canon.tie(x["text"]))
        trace=Counter()
        for row in seq:
            s=sig(row["text"])
            seen=old_index.match(s)
            if seen:
                trace["old_"+seen]+=1
                continue
            seen=fresh.match(s)
            if seen:
                trace["within_"+seen]+=1
                continue
            if trace["kept"]>=P["eligibility"]["maximum_rows_per_language"]:
                trace["cap"]+=1
                continue
            selected.append(row)
            trace["kept"]+=1
            fresh.add(s)
        need(sum(trace.values())==len(seq))
        audit[lang]=dict(trace)
        counts[lang]=trace["kept"]
    selected.sort(key=lambda x:canon.tie(x["text"],True))
    texts=[x["text"] for x in selected]
    labels=[{k:v for k,v in r.items() if k!="text"} for r in selected]
    docs={"questions.json":encode(texts),"labels.json":encode(labels)}
    metadata=dict(protocol=P["version"],primary=P["primary"],arms=P["arms"],model=MODEL,
                  prereg=PHASE,external_record=FIXED,history=history,old_rows=len(old_q),
                  source_data=records,partitions=partitions,exclusions=audit,counts=counts,rows=len(texts),
                  projection={k:sha(v) for k,v in docs.items()},
                  sources=dict(Counter(r["kind"] for r in selected)),
                  contextual=dict(Counter(r["lang"] for r in selected if r["everyday"])),
                  minimum_attempts={k:(3*n+19)//20 for k,n in counts.items()},
                  enough=all(n>=30 for n in counts.values()))
    return docs,metadata


def put(path,data):
    with path.open("xb") as f:
        os.fchmod(f.fileno(),0o400)
        need(f.write(data)==len(data))
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes()==data)


if __name__=="__main__":
    work=Path(sys.argv[1]).resolve()
    folder=work/"quantity_next"/"private"
    docs,metadata=generate(work,folder)
    if "--seal" in sys.argv:
        for k,v in docs.items():put(folder/k,v)
    else:
        for k,v in docs.items():need((folder/k).read_bytes()==v)
    print(json.dumps(metadata,sort_keys=True,indent=2))
