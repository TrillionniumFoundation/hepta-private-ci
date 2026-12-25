"""Bind the registered data split, local sources, weights and scoring rules before unmasking."""
import ast
from pathlib import Path
import json

from lombard_source import check, digest, save

ROOTS = ("lombard_trial.py","lombard_value.py","lombard_source.py","lombard_blind.py",
         "lombard_extract.py","lombard_extract_pcm.py","lombard_extract_float.py","lombard_lock.py",
         "test_lombard.py","late_eval.py","late_plans.py","late.py","motion_bits.py","demand.py")
RECORDS = ("LOMBARD.md","lombard-design.json","LATE.md","DEMAND.md","MOTION_BITS.md",
           "late-plans.json","demand-plans.json","optional-plans.json",
           "late-source.json","demand-source.json","motion-source.json",
           "late-training.json","demand-training.json","motion-training.json")


def dependencies():
    frontier = list(ROOTS)
    found = set()
    while frontier:
        f = frontier.pop()
        if f in found:
            continue
        found.add(f)
        for item in ast.walk(ast.parse(Path(f).read_bytes())):
            if isinstance(item,ast.Import):
                names = [r.name for r in item.names]
            elif isinstance(item,ast.ImportFrom) and item.module:
                names = [item.module]
            else:
                continue
            for name in names:
                p = name.split(".")[0]+".py"
                if Path(p).is_file() and p not in found:
                    frontier.append(p)
    return sorted(found)


def make():
    a = json.loads(Path("lombard-design.json").read_bytes())
    check(all(digest(Path(k))==v for k,v in a["sources"].items()), "study changed")
    files = dependencies()+list(RECORDS)
    info = {k:digest(Path(k)) for k in files}
    models = {k:json.loads(Path(k+"-training.json").read_bytes())["checkpoint"]
              for k in ("late","demand","motion")}
    return dict(sources=info, check_points=models, families=1, hypotheses=10, clusters=26,
                calibration_on_test=False, first_access="masked forecasts")


def verify():
    record = json.loads(Path("lombard-lock.json").read_bytes())
    check(record == make(),"trial lock")


if __name__=="__main__":
    data = make()
    save(Path("lombard-lock.json"),data)
    verify()
    print(len(data["sources"]),"frozen inputs")
