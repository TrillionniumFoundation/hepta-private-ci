from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

"""After-the-fact finite panel sensitivity. Does not resample model inputs."""
from contract import np,need,tasks,sha
def run(out):
    obj=json.loads((out/"MORE.json").read_bytes())
    stats={}
    for s in tasks.HELDOUT_SCENARIOS:
        p=out/"more"/(s.name+".npz")
        need(sha(p.read_bytes())==obj["rows"][s.name])
        with np.load(p,allow_pickle=False) as data:
            y=data["label"]
            prior=(np.where(data["hcsn_fast"]>0,1,-1)==y)
            now=(np.where(data["hcsn_adaptive_selected"]>0,1,-1)==y)
            changes=(now.astype(int)-prior).reshape(-1,2).sum(axis=1)
        counts=np.bincount(changes+2,minlength=5)
        probs=counts/len(changes)
        poly=np.array([1.])
        for _ in range(128):poly=np.convolve(poly,probs)
        need(abs(poly.sum()-1)<1e-11)
        delta=(np.arange(len(poly))-256)/256
        fail=poly[delta<(.05 if s.kind=="static" else -.02)].sum()
        stats[s.name]=dict(counts=counts.tolist(),empirical_fail=float(fail))
    return dict(records=stats,any_failure_if_independent=1.-float(np.prod([1-v["empirical_fail"] for v in stats.values()])))
if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":"),allow_nan=False))
