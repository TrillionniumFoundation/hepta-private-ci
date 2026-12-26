"""Price the sparse integer-scoring changes without overwriting any original decisions."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from division_wide import N
from gram_forecast import PHASES
from integer_audit import PRED
from omission_fit import ARMS,NAMES,MODELS
from omission_score import values,summarize
from return_predict import read
from sense_prepare import HERE,check,digest
from set_value_math import MASS
from set_value_score import actual
from set_value_surface import load_rows


def run(folder,amended,analysis):
    note = json.loads((HERE/"integer_audit.json").read_bytes())
    check(note["source"]==digest(HERE/"integer_audit.py") and
          note["native"]==digest(HERE/"integer_native.py") and note["input"]==PRED,"frozen outputs")
    orig = read(HERE/"omission_predict.json",PRED)
    old = {k:read(folder/k,orig["results"][k]["output"]) for k in NAMES}
    new = {k:read(amended/k,note["details"][k]["trace"]) for k in NAMES}
    evidence = []
    outcomes = {}
    for group in PHASES:
        sheet = load_rows(analysis,group)
        panel = {}
        for name in NAMES:
            proposals = old[name][group]
            seen = set()
            for i,j,z,best,gap in new[name][group]:
                check((i,j) not in seen and proposals[i][j]==z!=best,"patch")
                seen.add((i,j))
                proposals[i][j] = best
                scale = MASS if j==0 else N*N
                check(0<=gap<scale,"rounding alone")
                observed = actual(best,sheet[i][1])-actual(z,sheet[i][1])
                evidence.append(dict(group=group,model=name,arm=ARMS[j],expected=str(Fraction(gap,scale)),
                                     actual=observed,before=z.bit_count(),after=best.bit_count()))
            panel[name] = values(proposals,sheet)
        metrics = {k:summarize(panel,k,group,sheet) for k in MODELS}
        outcomes[group] = {m:dict(pool_ok=row["pool_ok"],controls_ok=row["controls_ok"],
                                points={k:r["points"] for k,r in row["comparisons"].items()})
                           for m,row in metrics.items()}
    check(len(evidence)==note["counts"]["changed"],"all changes")
    passed = {k:all(s[k]["pool_ok"] and s[k]["controls_ok"] for s in outcomes.values()) for k in MODELS}
    return dict(source=digest(Path(__file__)),audit=digest(HERE/"integer_audit.json"),
                changes=evidence,observed=Counter(str(r["actual"]) for r in evidence),corrected=outcomes,
                passed_if_rescored=passed,post_hoc=True)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
