"""Check stored writes in both the independent Python and incremental C evaluators."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np
from projection_select import HERE, Network, Tokens, PROTECT, p, studies, inputs, train_rows, tr
from projection_passages import TRANSFER
from projection_score import summary
from projection_native import compile_worker, stream, compare
from tiny_verify import ref, build
from shared_probes import PREFIX
from shared_select import recover, decode, sc


def colon(m,t):
    keys,states = [],[]
    for s in PREFIX:
        ids = t.encode(s)
        tr.require(ids[-1]==t.id[b":"],"terminator split")
        k,h = m.forward(ids)
        keys.append(k[-1])
        states.append(h[-1])
    return p.Batch.raw(np.stack(keys),np.stack(states),[0]*len(states))


def c_language(tmp, texts, last, batch, u, d):
    pieces = [ref(tmp,s,d)["logit"] for s in texts]
    z = np.vstack([v[-1:] if last else v[1:-1] for v in pieces])
    estimate = batch.logits(d,u)
    tr.require(z.shape==estimate.shape,"text coverage")
    return dict(rows=len(z),first_changed=int(sum(z.argmax(1)!=estimate.argmax(1))),
                maximum=float(np.max(np.abs(z-estimate))))


def old(tmp, lang, texts, enc, d):
    u = enc.net.unembed
    return dict(**p.movement(lang,u,d),c=c_language(tmp,texts,False,lang,u,d))


def punctuation(tmp, batch, enc, d):
    u = enc.net.unembed
    base = batch.logits(np.zeros_like(d),u).argmax(1)
    first = batch.logits(d,u).argmax(1)
    is_action = np.isin(first,enc.labels)
    before = np.isin(base,enc.labels)
    return dict(rows=len(base),changed=int((base!=first).sum()),
                original_letters=int(before.sum()),letters=int(is_action.sum()),
                new_letters=int((is_action&~before).sum()),
                c=c_language(tmp,PREFIX,True,batch,u,d))


def audit(tmp, test, seen, held, study, packet, enc, a, anchor, lang, punct, d):
    pred = decode(test,enc,d)
    training = decode(a,enc,d)
    native = compare(tmp,packet,d,enc,test)
    masked = test.logits(d,enc.u).argmax(1)
    scores = summary(study,held,pred,seen)
    tr.require(abs(native["raw_correct"]-scores["correct"])<=native["raw_changed"],"C count")
    return dict(**scores,valid=int((pred>=0).sum()),masked_correct=int((masked==test.y).sum()),
                trained_valid=int((training>=0).sum()),trained_correct=int((training==a.y).sum()),
                transfer=old(tmp,lang,TRANSFER,enc,d),anchor=old(tmp,anchor,PROTECT,enc,d),
                colon=punctuation(tmp,punct,enc,d),c=native,rank=int(np.linalg.matrix_rank(d)))


def main(root,raw,method):
    m,t = Network(root), Tokens(root)
    lock = json.loads((HERE/("shared_"+method+"_lock.json")).read_bytes())
    z = p.language(m,t,PROTECT)
    lang = p.language(m,t,TRANSFER)
    punct = colon(m,t)
    out = {}
    with TemporaryDirectory() as td:
        tmp = Path(td)
        build(root,tmp)
        compile_worker(root,tmp)
        for key,study,name,enc in studies(raw,m,t):
            a,_,spec,_ = inputs(study,name,enc)
            d = recover(lock[key],spec,enc,a,z,method)
            held = study.collect(name,2)
            test = enc.batch(held)
            seen = {r.x for r in train_rows(study,name)}
            out[key] = audit(tmp,test,seen,held,study,stream(enc,held),enc,a,z,lang,punct,d)
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
