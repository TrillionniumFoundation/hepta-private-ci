"""Blind replay of the revocation extension against the frozen parent."""
from hashlib import sha256
from pathlib import Path
from collections import Counter
import sys, json, re
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import woz_predict as p
import woz_revoke as r
import hia_q38 as h

def run(split,location):
    m=json.loads((ROOT/'results/woz_seal.json').read_bytes())[split]
    e=h.CarryNative()
    flags=Counter()
    n_controls=0
    ref=p.cell.NEG
    keys=sha256()
    rows=[]
    for uid,first,line,prev in p.messages(split,location):
        if first:
            model=r.Revocable(e)
        keys.update(uid.encode())
        rows.append(model.turn(line,prev))
        flags[model.status]+=1
        if re.search(ref,p.cell.compact(line)):
            n_controls+=1
    digest=sha256(p.chars(rows)).hexdigest()
    p.need(keys.hexdigest()==m['uids_sha256'],"order")
    return dict(split=split,user_rows=len(rows),calls=e.calls,statuses=flags,
                weak_negative_or_cancel_pattern=n_controls,output=digest,
                parent=m["arms"]["system"]["hash"],equal=(digest==m["arms"]["system"]["hash"]))

if __name__=="__main__":
    print(json.dumps([run(k,Path(sys.argv[1])) for k in ("dev","test")],sort_keys=True,indent=2))
