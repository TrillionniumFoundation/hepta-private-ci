from fractions import Fraction as F
import json
from .run import HERE,SPLITS,ROLES,KEYS,CONDITIONS
from .tree import RULES,COL


def report():
    results = json.loads((HERE/"results.json").read_bytes())
    print(results["fields"],results["controls"])
    for role in ROLES:
        for key in KEYS:
            for view in ("clock","sizes"):
                for law,truth in CONDITIONS:
                    branch = results[role][key][view][law+"/"+truth]
                    for split in SPLITS:
                        print(role,key,view,law,truth,split,branch[split]["controls"])
                        for rule in RULES:
                            fields = branch[split][rule]
                            n = F(fields[COL["slots"]])
                            scores = [F(fields[COL[k]])/n for k in ("brier","constant","counter")] if n else []
                            print(rule,fields,"per-window errors",list(map(float,scores)))


if __name__=="__main__":
    report()
