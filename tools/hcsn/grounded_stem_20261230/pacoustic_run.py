"""Fit and materialize the bounded Q12 veto, then seal all old-panel comparisons."""
from pathlib import Path
from hashlib import sha256
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pacoustic_data as d
import pacoustic_field as f
import numpy as np


def run(vm,pf,path,cache,pin,out):
    panels = d.load(cache,pin)
    modules = f.bind(pf)
    old = panels["valid"]
    buckets,truth = d.split(path,old,stage="fit")
    coord = d.sha(d.encode([d.file_sha(pin),buckets,d.file_sha(d.HERE/"pacoustic_field.py"),
                            d.file_sha(d.HERE/"pacoustic_run.py"),f.PINS]))
    model = f.fit(modules,old,buckets,truth,coord)
    source = d.SourceSet(vm)
    source.bind()
    from hia_action import choose_receipt
    selected = {"valid":[r for i,r in enumerate(old) if buckets[i]==0],
                "audio":panels["audio"],"flite":panels["flite"]}
    w,minimum = model["arms"]["guarded"]
    stream = sha256()
    vm_log = dict(calls=0,steps=0,program=None)
    evidence = {}
    for name,rows in selected.items():
        x = f.design(rows)[1]
        scores = {k:(x@np.array(q,dtype=np.int64)).tolist() for k,(q,m) in model["arms"].items()}
        result = []
        for i,row in enumerate(rows):
            features = [x[i].tolist(),(-x[i]).tolist()]
            r = choose_receipt(features,w,minimum,1)
            a = scores["guarded"][i]
            expected = 0 if a>=minimum else 1 if a<=-minimum else -1
            d.need(r["status"]=="returned" and r["word_bits"]==64 and
                   r["values"]==[expected,a,-a] and vm_log["program"] in (None,r["program_sha256"]),
                   "veto receipt")
            vm_log["program"] = r["program_sha256"]
            vm_log["calls"] += 1
            vm_log["steps"] += r["steps"]
            stream.update(bytes.fromhex(r["input_sha256"]))
            p,agreement,votes,gap,g = row["old"]
            decisions = dict(raw=p,legacy=p if votes and g>=150 else -1,
                             openmic=p if row["q"][0]<=d.CUT[0] else -1)
            for k,(q,m) in model["arms"].items():
                decision = r["values"][0]==0 if k=="guarded" else scores[k][i]>=m
                decisions[k] = p if decision else -1
            result.append([row["id"],row["pcm"],decisions])
        evidence[name] = result
    vm_log.update(inputs=stream.hexdigest(),loaded=len(source.check()))
    out.mkdir(mode=0o700,exist_ok=False)
    return dict(version=1,cache=d.file_sha(pin),model=d.save(out/"model.json",model),
                predictions=d.save(out/"predictions.json",evidence),vm=vm_log,
                counts={k:len(v) for k,v in evidence.items()})


if __name__=="__main__":
    print(d.encode(run(*map(Path,sys.argv[1:]))).decode(),end="")
