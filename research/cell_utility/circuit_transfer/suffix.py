"""Finite paired interventions on the token preceding a structural decision."""
from itertools import product
import json
import sys
import numpy as np
from projection_select import HERE, Network, Tokens, PROTECT, p, studies, train_rows, tr
from projection_passages import TRANSFER
from shared_select import decode, sc
from shared_probes import PREFIX

FORMATS = {"colon": b":", "bar": b"|"}
FIT = {"joint": 1, "all_bp": 4}


class Typed(p.ActionEncoder):
    def __init__(self,m,t,domain,count,fmt):
        super().__init__(m,t,domain,count)
        self.last = t.id[FORMATS[fmt]]

    def prompt(self,x):
        return super().prompt(x)[:-1]+[self.last]


def written(m,seqs):
    parts = [(k[-1],h[-1]) for k,h in (m.forward(xs) for xs in seqs)]
    return p.Batch.raw(*(np.stack(x) for x in zip(*parts)),np.zeros(len(parts),dtype=int))


def add(a,b):
    return p.Batch(*(np.concatenate([getattr(t,k) for t in (a,b)]) for k in ("x","h","eps","y")))


def design(m,t):
    ordinary = p.language(m,t,PROTECT)
    roots = []
    for text in PROTECT:
        ids = t.encode(text)
        roots.extend(ids[:1+(len(ids)-1)*j//4] for j in (1,2,3,4))
    texts = [t.encode(s)[:-1] for s in PREFIX]
    tr.require(len(roots)==len(texts)==32 and all(t.encode(s)[-1]==t.id[b":"] for s in PREFIX)
               and not set(map(tuple,roots)).intersection(map(tuple,texts)),"disjoint formats")
    guard, probes = {},{}
    for fmt,c in FORMATS.items():
        guard[fmt] = written(m,[r+[t.id[c]] for r in roots])
        probes[fmt] = written(m,[r+[t.id[c]] for r in texts])
    return ordinary,guard,probes


def events(enc, d, probes):
    u = enc.net.unembed
    z = probes.logits(d,u)
    old = probes.logits(np.zeros_like(d),u).argmax(1)
    new = z.argmax(1)
    born = np.isin(new,enc.labels)&~np.isin(old,enc.labels)
    changed = old!=new
    # Keep paired bits for the repeated public 32-item counterfactual.
    code = lambda v: "".join(str(int(z)) for z in v)
    return dict(changed=code(changed),new=code(born),before=int(np.isin(old,enc.labels).sum()))


def score(d,enc,rows,b,study):
    pred = decode(b,enc,d)
    return dict(correct=int((pred==b.y).sum()),valid=int((pred>=0).sum()),rows=len(pred),
                macro=float(tr.mean(tr.metric(study,rows,pred))),
                tools=float(tr.mean(tr.metric(study,rows,pred,tools=True))))


def main(root,raw,method):
    m,t = Network(root), Tokens(root)
    z,guard,probe = design(m,t)
    lang = p.language(m,t,TRANSFER)
    lock = json.loads((HERE/("shared_"+method+"_lock.json")).read_bytes())
    i = FIT[method]
    out = {}
    encs = {}
    for key,study,name,_ in studies(raw,m,t):
        if study.domain not in encs:
            encs[study.domain] = {fmt:Typed(m,t,study.domain,study.actions,fmt) for fmt in FORMATS}
        enc = encs[study.domain]
        train,held = train_rows(study,name),study.collect(name,2)
        a = {k:v.batch(train) for k,v in enc.items()}
        b = {k:v.batch(held) for k,v in enc.items()}
        out[key] = {}
        for fmt,protect in product(FORMATS,(False,True)):
            anchors = add(z,guard[fmt]) if protect else z
            d,diag = sc.fit(a[fmt],enc[fmt],anchors,method,i)
            if fmt=="colon" and not protect:
                tr.require(p.digest(d)==lock[key][method]["grid"][i]["sha256"],"fixed comparator")
            out[key][fmt+("_guard" if protect else "")] = dict(
                sha256=p.digest(d),norm=float(np.linalg.norm(d)),
                max_deficit=diag.get("max_deficit"),anchor=p.movement(z,m.unembed,d)["changed"],
                suffix_guard=events(enc[fmt],d,guard[fmt])["changed"].count("1"),
                language=p.movement(lang,m.unembed,d),
                probe={g:events(enc[g],d,probe[g]) for g in FORMATS},
                test={g:score(d,enc[g],held,b[g],study) for g in FORMATS})
    print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
