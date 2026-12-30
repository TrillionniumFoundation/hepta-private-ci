"""Subject/sample paired differences. Training seeds are averaged first."""
from pathlib import Path
import json
import numpy as np
ROOT=Path(__file__).resolve().parent
def read(name):
    return json.loads((ROOT/(name+".json")).read_text())

def matrix(results,task):
    if task=="audio":
        assert all(sorted(r["speaker"])==sorted(results[0]["speaker"]) for r in results)
        return np.array([[r["speaker"][s] for s in sorted(r["speaker"])] for r in results])
    return np.array([np.unpackbits(np.frombuffer(bytes.fromhex(r["correct"]),np.uint8))[:r["n"]]
                     for r in results],float)

def summarize(results,task,tag):
    assert tag in results
    a=matrix(results[tag],task)
    rg=np.random.default_rng(142)
    counts=rg.multinomial(a.shape[1],np.full(a.shape[1],1/a.shape[1]),size=10000)
    out={}
    for name,rr in results.items():
        b=matrix(rr,task)
        assert a.shape==b.shape
        assert np.allclose(b.mean(1),[r['acc'] for r in rr])
        diff=(a-b).mean(0)
        q=np.percentile(counts@diff/len(diff),[2.5,97.5])
        out[name]=dict(acc=float(b.mean()),ce=float(np.mean([r["ce"] for r in rr])),
                       delta_from_reference=float(diff.mean()),ci=q.tolist())
    return out

def main():
    out={}
    for task in ("audio","digits"):
        for panel in ("A","B"):
            raw=read(panel+"_"+task)
            assert len(raw)==30
            m={}
            for row in raw:
                assert row["data"]==task and row.get("reference_disagreements",0)==0
                name=row["mode"] if row["kind"]=="hx" else row["kind"]
                m.setdefault(name,[]).append(row["test"])
            assert all(len(v)==5 for v in m.values())
            out[panel+"_"+task]=summarize(m,task,"put")
        m={}
        for kind in ("arc","frozen","tangent","leak"):
            raw=read("stack_"+kind)
            assert len(raw)==3
            m[kind]=[r[task] for r in raw]
        out["stack_"+task]=summarize(m,task,"arc")
        for kind,rr in m.items():
            out["stack_"+task][kind].update(
                muted=float(np.mean([r["muted"] for r in rr])),
                down=np.mean([r["rates"] for r in rr],0).tolist(),
                max_error=max(r["max_error"] for r in rr))
    return out
if __name__=="__main__":
    print(json.dumps(main(),indent=2))
