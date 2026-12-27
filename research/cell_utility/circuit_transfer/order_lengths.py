"""Only export length histograms. The hidden suffix is read by the offline scorer."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import order_censor as c

PIN = "abe24555d265aecd8f5c13218dc3d84e4d708dc5ea8eefe89b7f8547ea9dde14"


def report(archive,tele):
    raw = (c.HERE/"order_censor.json").read_bytes()
    c.check(sha256(raw).hexdigest()==PIN)
    ref = json.loads(raw)["orders"]
    buckets = {k:{m:Counter() for m in c.RULES} for k in ref}
    for domain,rows,split in c.u.recordset(archive,tele):
        held,pair = c.factory(rows,split)
        for key in buckets:
            for rule in c.RULES:
                audit = []
                counts,lines = c.play(held,pair,tuple(map(int,key)),rule,"stop",audit)
                prior = ref[key]["stop"][rule]
                c.check(counts["all"][6]==prior["domains"][domain])
                if rule=="past":
                    c.check(lines==prior["decisions"][domain])
                for _,choices,_,_,_ in audit:
                    for i,pick in choices:
                        if pick is not None:
                            depth,y = pick
                            buckets[key][rule][len(y),int(held[i].target[depth:]==y)] += 1
    for key,policies in buckets.items():
        for name,table in policies.items():
            lens = sorted({n for n,hit in table})
            values = [[n,table[n,0],table[n,1]] for n in lens]
            b,ok = sum(z[1] for z in values),sum(z[2] for z in values)
            paid = sum(n*w for n,l,w in values)
            c.check([b+ok,ok,b,paid,paid-2*b]==ref[key]["stop"][name]["all"][2:7])
            policies[name] = values
    return buckets


if __name__=="__main__":
    print(c.u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
