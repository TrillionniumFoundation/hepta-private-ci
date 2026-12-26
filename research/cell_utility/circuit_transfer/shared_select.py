"""Choose using raw tokens on calibration. No scoring rows are fetched here."""
from fractions import Fraction
import json
import sys
import numpy as np
from projection_select import Network, Tokens, PROTECT, p, studies, inputs, tr
import shared_cone as sc


def decode(batch, enc, d):
    raw = batch.logits(d,enc.net.unembed).argmax(1)
    table = np.full(len(enc.net.unembed),-1,dtype=int)
    table[enc.labels] = np.arange(len(enc.labels))
    return table[raw]


def prefer(r):
    q = r["protect"]
    return (0 if q["changed"]*20 <= q["tokens"] else q["changed"],
            -Fraction(r["calibration"]), q["kl"], r["i"])


def grid(study, rows, enc, a, b, z, method):
    results = []
    for i,params in enumerate(sc.MENU[method]):
        d, report = sc.fit(a,enc,z,method,i)
        pred = decode(b,enc,d)
        results.append(dict(i=i,params=list(params),sha256=p.digest(d),report=report,
                            valid=int(sum(pred>=0)),norm=float(np.linalg.norm(d)),
                            protect=p.movement(z,enc.net.unembed,d),
                            calibration=str(tr.mean(tr.metric(study,rows,pred)))))
    pick = min(results,key=prefer)
    return dict(selected=pick["i"],eligible=prefer(pick)[0]==0,grid=results)


def recover(entry, spec, enc, a, z, method):
    part = entry[method]
    pick = min(part["grid"],key=prefer)
    i = pick["i"]
    tr.require(entry["data"]==spec and i==part["selected"] and len(part["grid"])==8 and
               part["eligible"]==(prefer(pick)[0]==0) and list(sc.MENU[method][i])==pick["params"],
               "changed input, budget or selection")
    d, detail = sc.fit(a,enc,z,method,i)
    tr.require(p.digest(d)==pick["sha256"] and detail==pick["report"],"matrix replay")
    return d


def main(root,raw,method):
    m,t = Network(root), Tokens(root)
    z = p.language(m,t,PROTECT)
    out = {}
    for key,study,name,enc in studies(raw,m,t):
        a,b,info,rows = inputs(study,name,enc)
        out[key] = {"data":info,method:grid(study,rows,enc,a,b,z,method)}
    print(json.dumps(out,sort_keys=True,allow_nan=False,separators=(",",":")))


if __name__ == "__main__":
    main(*sys.argv[1:])
