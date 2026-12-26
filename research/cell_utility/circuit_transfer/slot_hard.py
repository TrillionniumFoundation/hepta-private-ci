"""Check the full set of hard inequalities at the actual edited matrix."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

import slot_score as score
import slot_cert as cert
from slot_cert import active,s,check


def padded(b,n):
    c = b.copy()
    c[:n] += 2.**(-12)
    c[n:] += np.minimum(2.**(-12),-.5*c[n:])
    return c


def hard(proof,y):
    if proof["deficient"]:
        return None
    Y,sy = cert.dyadic(y[y>0])
    minus_yr = F(proof["complementarity"])-F(cert.norm(Y),2*cert.N*sy*sy)
    check(minus_yr>=0,"sign")
    gap = F(proof["station"])+minus_yr
    upper = F(proof["primal"])
    check(upper>0 and gap>=0,"bound")
    return dict(upper=str(upper),lower=str(upper-gap),gap=str(gap),
                relative=str(gap/upper),distance=str(cert.upper_sqrt(2*gap/F(proof["penalty"]))))


def material(e,patch):
    d = e.materialize(patch)
    target = (e.w.astype("<f4")+patch.astype("<f4")).astype(np.float64)
    # Assert exact real subtraction of the stored binary32 words.
    data,count = cert.dyadic(np.stack([e.w,d,target]))
    check((data[0]+data[1]==data[2]).all(),"exact difference")
    return d


def verify(e,a,z,idx,pad,panel,unpadded_hash):
    reg,margin = s.MENU["cone"][idx]
    x,g,w,b = active.problem(e,a,z,reg,margin)
    bag = []
    n = len(a.y)
    patch,info = active.solve(x,g,e.u,w,padded(b,n) if pad else b,witness=bag.append)
    d = material(e,patch)
    proof = cert.certificate(x,np.vstack([a.h,z.h]),e.u,w,d,bag[0],n,reg,margin)
    bounds = hard(proof,bag[0])
    digest = s.p.digest(e.w+d)
    if not pad:
        check(digest==unpadded_hash,"candidate")
    r = dict(matrix=digest,witness=s.p.digest(bag[0]),edit=s.p.digest(patch.astype("<f4")),
             checks=len(x)*(len(e.u)-1),bad=proof["deficient"],max_deficit=proof["violation"],
             status=info["condition"],fallback=info["fallback"],bound=bounds,
             training=int((a.logits(d,e.u).argmax(1)==a.y).sum()),old=s.p.movement(z,e.u,d))
    prediction = None
    if panel is not None:
        tmp,inputs,cut,lang = panel
        r["fresh"] = score.panel(e,inputs,d,cut,tmp,patch)
        r["fresh_old"] = s.p.movement(lang,e.u,d)
        logits = inputs.batch.logits(d,e.u)
        prediction = (logits.argmax(1),inputs.map(e,logits,cut)[1])
    return r,prediction


def run(root):
    e = s.h.Engine(root)
    fixed = json.loads((score.HERE/"slot_lock.json").read_bytes())
    stored = json.loads((score.HERE/"slot_fast.json").read_bytes())
    lang,_ = score.old_text(e)
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        score.cs.compile_worker(root,target)
        for tag in ("0","1"):
            a,z = s.train(e,tag=="1")
            val = s.Inputs(e,score.fresh("air"),tag=="1")
            block = fixed["table"][tag]["methods"]["cone"]
            chosen = block["chosen"]
            check(chosen==4,"fixed index")
            panel = (target,val,block["rows"][chosen]["selected"]["cut"],lang)
            rows = []
            for i in range(8):
                row = {"idx":i}
                compare = []
                for flag in (False,True):
                    arg = panel if i==chosen else None
                    rec,pred = verify(e,a,z,i,flag,arg,stored[tag][i]["matrix"])
                    row["padded" if flag else "plain"] = rec
                    compare.append(pred)
                    print(tag,i,int(flag),rec["bad"],end=" ",file=sys.stderr)
                    print(float(F(rec["bound"]["relative"])) if rec["bound"] else float(F(rec["max_deficit"])),
                          file=sys.stderr,flush=True)
                if i==chosen:
                    row["changes"] = [int((x!=y).sum()) for x,y in zip(*compare)]
                rows.append(row)
            results[tag] = rows
    return results


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
