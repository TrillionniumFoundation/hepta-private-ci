from pathlib import Path
import json
import sys

from modes import need, report

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0,str(ROOT))
from train import assignment, load_data, sha, sources, verified, write


def study(root):
    verified(root)
    from compact import batch
    from prefix import DOMAINS
    lock = json.loads((ROOT/"folds.json").read_bytes())
    previous = json.loads((HERE.parent/"ceilings.json").read_bytes())
    need(lock["files"]==sources() and previous["reference"]==sha(ROOT/"folds_eval.json"))
    result = {"sources":{p:sha(HERE/p) for p in ("PLAN.md","study.py","modes.py","test_modes.py",
                                                "../ceilings.json","../../folds.json")}}
    for dom in DOMAINS:
        raw,n,_ = load_data(root,dom)
        result[dom] = []
        for k,selection in enumerate(lock[dom]):
            cases = raw.subset((assignment(n,k)[raw.group]==2)&raw.success)
            panel = batch(cases,selection["columns"])
            rows,tags,tasks = [],[],[]
            for sl in panel.blocks():
                rows.append([(x.tobytes(),int(y)) for x,y in zip(panel.x[sl],panel.y[sl],strict=True)])
                tags.append(int(panel.teacher[sl.start]))
                tasks.append(int(panel.group[sl.start]))
            panel = report(rows,tags,tasks)
            base = previous[dom][k]["history"]
            need(base["trie"]==panel["coverage"][1] and base["trials"]==panel["coverage"][-1])
            result[dom].append(panel)
            print(dom,k,panel["coverage"][:5],panel["teacher"],panel["channels"],flush=True)
    return result


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    write(root/"modes.json",study(root))
