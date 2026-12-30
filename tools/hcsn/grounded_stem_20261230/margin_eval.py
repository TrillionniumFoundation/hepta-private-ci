"""Frozen two-stage evaluation of selective gates. No learning procedure."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
import re
import numpy as np
import margin_source as source
import margin_cell as cell
import duet_eval as d
import duet_bound

HERE = Path(__file__).resolve().parent


def lock():
    d.lock()
    path = HERE/"margin_frozen.sha256"
    for line in path.read_text().splitlines():
        h,name = line.split()
        if d.digest((HERE/name).read_bytes()) != h:
            raise ValueError("freeze "+name)
    return d.digest(path.read_bytes())


def inputs(name, images):
    if name == "dev":
        return d.vision.inputs("usps",images)
    raw = (images/"optdigits.tra").read_bytes()
    rows = raw.splitlines()
    x = np.asarray([row.rsplit(b",",1)[0].split(b",") for row in rows], dtype=int)
    if x.shape != (sum(source.DIST),64) or x.min() < 0 or x.max() > 16:
        raise ValueError("wrong UCI source")
    return d.digest(raw), cell.mc.ink8(x.reshape(-1,8,8))


def readers(name,folder):
    return (d.src.catalog(folder) if name == "dev" else source.catalog(folder))


def truth(name, images, folder, source_hash):
    if name == "dev":
        yi = d.vision.targets("usps", images,source_hash)
        pat = d.src.RULE
    else:
        raw = (images/"optdigits.tra").read_bytes()
        if d.digest(raw) != source_hash:
            raise ValueError("UCI changed")
        yi = np.array([int(row.rsplit(b",",1)[1]) for row in raw.splitlines()])
        if np.bincount(yi).tolist() != source.DIST:
            raise ValueError("UCI histogram")
        pat = source.RULE
    ya = np.array([int(re.fullmatch(pat,path).group(2)) for _,path,_ in readers(name,folder)])
    if np.bincount(ya).tolist() != [60]*10:
        raise ValueError("unbalanced audio")
    return yi,ya


def summary(v,a):
    cols = cell.columns(v,a)
    cell.verify_columns(v,a,cols)
    return {k:[d.digest(np.array(z,dtype="i1").tobytes()) for z in (x,y)]
            for k,(x,y,_) in cols.items()}


def predict(name,images,folder,private,workers):
    pin = lock()
    source_id, x = inputs(name,images)
    rows = readers(name,folder)
    def waves():
        for oid,_,n in rows:
            yield d.decode(d.src.verify((folder/(oid+".wav")).read_bytes(),oid,n))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        ir = list(pool.map(cell.image_batch,[x[i:i+48] for i in range(0,len(x),48)]))
        ar = list(pool.map(cell.audio_one,waves(),chunksize=8))
    v = np.concatenate([p[0] for p in ir])
    a = np.array([p[0] for p in ar],dtype=int)
    meta = dict(name=name,pin=pin,image_sha256=source_id, n_images=len(v),n_sounds=len(a),
                audio_set_sha256=d.src.SET if name=="dev" else source.SET,
                visual_receipts=d.seal([p[1] for p in ir]),audio_receipts=d.seal([p[1] for p in ar]),
                columns_sha256=summary(v,a))
    blob = dict(meta=meta,v=v.tolist(),a=a.tolist())
    with private.open("x") as f:
        json.dump(blob,f,sort_keys=True,separators=(",",":"))
    print(d.seal(blob))


def thin(route, target):
    # Expected counts under an independent random thinning to equal positive coverage.
    r = route["same"]
    if r["released"] < target:
        return None
    p = target/r["released"] if r["released"] else 0.
    return dict(probability=p, expected_same_correct=r["correct"]*p,
                expected_same_wrong=r["wrong"]*p,expected_conflict=route["conflict"]["false_release"]*p)


def evaluate(yi,ya,v,a):
    columns = cell.columns(v,a)
    tables, checks = d.tables()
    motion = d.motion_table()
    reader = np.array(motion["readings"][d.chain.pen_eval.PRIMARY]+[-1])
    results = {}
    for key,(x,y,g) in columns.items():
        r = d.cross(yi,ya,x,y,tables[d.gate.GATES.index(g)],reader,d.cancelled(g))
        r.update(visual=d.single(yi,x),audio=d.single(ya,y))
        results[key] = r
    for name,r in results.items():
        q = r["same"]["released"]
        r["equal_positive_coverage"] = {k:thin(results[k],q) for k in ("base","extra","image_only","audio_only")}
        if columns[name][2] == "both":
            r["zero_conflict_goal"] = (r["conflict"]["false_release"] == 0 and
                                       r["same"]["correct"] > 0 and
                                       not sum(r["missing_false_release"].values()) and
                                       r["released_after_precommit_cancel"] == 0)
    bounds = {}
    for key in ("base","extra","main"):
        r = results[key]
        bounds[key] = duet_bound.bound(r["visual"]["true_by_pred_then_reject"],
                                      r["audio"]["true_by_pred_then_reject"])
    return dict(routes=results,oracle=bounds,motion=motion,protocol=checks)


def score(name,images,folder,private,token):
    blob = json.loads(private.read_bytes())
    meta = blob["meta"]
    if d.seal(blob) != token or meta["pin"] != lock() or meta["name"] != name:
        raise ValueError("broken seal")
    v,a = (np.asarray(blob[k],dtype=int) for k in ("v","a"))
    if (v.shape != (meta["n_images"],4) or a.shape != (600,5) or
            meta["columns_sha256"] != summary(v,a)):
        raise ValueError("bad columns")
    yi,ya = truth(name,images,folder,meta["image_sha256"])
    out = evaluate(yi,ya,v,a)
    if name == "dev":
        previous = json.loads((HERE/"duet_results.json").read_bytes())
        for key in ("base","cautious","extra"):
            r = previous["routes"]["both" if key == "base" else key]
            if any(out["routes"][key][k] != val for k,val in r.items()):
                raise ValueError("old result lost")
    return dict(meta=meta,seal=token,**out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage",choices=("predict","score"))
    p.add_argument("name",choices=("dev","transfer"))
    p.add_argument("images",type=Path)
    p.add_argument("audio",type=Path)
    p.add_argument("private",type=Path)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--seal")
    a=p.parse_args()
    if a.stage=="predict":
        predict(a.name,a.images,a.audio,a.private,a.workers)
    else:
        print(json.dumps(score(a.name,a.images,a.audio,a.private,a.seal),sort_keys=True,indent=1,allow_nan=False))
