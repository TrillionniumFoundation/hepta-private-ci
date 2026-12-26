"""Read the same public inputs and locked feature projections as the ten scored models."""
from pathlib import Path
import json
import sys

from bound import certify, layouts, need, trie

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from train import assignment, load_data, sha, sources, verified, write


def replay(root):
    verified(root)
    from compact import batch
    from prefix import DOMAINS
    lock = json.loads((HERE.parent/"folds.json").read_bytes())
    ref = json.loads((HERE.parent/"folds_eval.json").read_bytes())
    need(lock["files"]==sources() and ref["selection"]==sha(HERE.parent/"folds.json"))
    result = dict(code={s:sha(HERE/s) for s in ("PLAN.md","bound.py","test_bound.py","replay_bound.py")},
                  reference=sha(HERE.parent/"folds_eval.json"))
    for dom in DOMAINS:
        result[dom] = []
        raw,n,_ = load_data(root,dom)
        for k,selection in enumerate(lock[dom]):
            cases = raw.subset((assignment(n,k)[raw.group]==2)&raw.success)
            panel = batch(cases,selection["columns"])
            trials = [[(x.tobytes(),int(y)) for x,y in zip(panel.x[sl],panel.y[sl],strict=True)]
                      for sl in panel.blocks()]
            baseline = ref[dom]["parts"][k]["success"]
            need([len(row) for row in trials]==[r[3] for r in baseline])
            row = {}
            for kind,states in layouts(trials):
                proof = certify(states)
                if kind=="history":
                    proof["trie"] = trie(trials)
                    need(proof["lower"]<=proof["trie"]<=proof["upper"])
                row[kind] = proof
                print(dom,k,kind,proof["lower"],proof["upper"],sum(proof["decisions"].values()),flush=True)
            result[dom].append(row)
    return result


if __name__=="__main__":
    folder = Path(sys.argv[1]).resolve()
    write(folder/"ceilings.json",replay(folder))
