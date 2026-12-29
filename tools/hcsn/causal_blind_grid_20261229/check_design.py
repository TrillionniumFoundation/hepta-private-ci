"""Validate this offline preregistration. Never queries a candidate or reads run data."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
FILES = ("PLAN_ZH.md", "ROSTER.json", "PRIOR.json", "check_design.py")


def require(test):
    if not test:
        raise ValueError("invalid holdout design")


def manifest(root=ROOT):
    return "".join(f"{sha256((root/name).read_bytes()).hexdigest()}  {name}\n" for name in FILES)


def check(root=ROOT):
    past = json.loads((root/"PRIOR.json").read_bytes())
    plan = json.loads((root/"ROSTER.json").read_bytes())
    rows, old = plan["repositories"], past["metadata"]
    names = {x["name"]:x["repositories"] for x in past["sources"]}
    require({k:len(v) for k,v in names.items()}=={
        "development":28,"transfer":22,"risk":13,"prospective_design":32,
        "prospective_26":26,"early_source":36,"issue_experiment":8,"issue_pool":42})
    require(set(names["prospective_26"])<=set(names["prospective_design"]))
    require(set().union(*map(set,names.values()))=={x["alias"] for x in old})
    require(len(rows)==plan["size"]==48 and len(old)==94)
    require([x["order"] for x in rows]==list(range(1,49)))
    require(sorted(Counter(x["stratum"] for x in rows).values())==[8]*6)
    for row in rows:
        require(row["candidate"].casefold()==row["repo"].casefold() and row["branch"])
        require(row["visibility"]=="public" and all(row[k] is False
            for k in ("fork","mirror","disabled","archived","is_template")))
    for key,n in (("repository_id",93),("owner_id",89)):
        seen={x[key] for x in old}
        new={x[key] for x in rows}
        require(len(new)==48 and len(seen)==n and new.isdisjoint(seen))
        require(all(x.isdigit() and int(x)>0 for x in seen | new))
    for key in ("alias","canonical"):
        for view in (lambda n:n.casefold(),lambda n:n.split("/")[0].casefold()):
            a={view(x[key]) for x in old}
            b={view(x["repo"]) for x in rows}
            require(len(b)==48 and a.isdisjoint(b))
    require((root/"DESIGN.sha256").read_text()==manifest(root))
    print("48 projects, 48 owners, 94 prior names, 93 prior projects, 89 prior owners, 0 intersections")
    print(sha256(manifest(root).encode()).hexdigest())


if __name__=="__main__":
    check()
