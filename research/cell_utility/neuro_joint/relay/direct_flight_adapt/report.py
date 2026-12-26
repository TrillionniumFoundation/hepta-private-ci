"""Roll up separately by task role and by original or reordered placement."""
import json
from .run import HERE
from .experiment import COLUMNS
from .topology import MODES,FEATURES


def totals(rows):
    return [sum(x) for x in zip(*rows, strict=True)]


def aggregate(panels,mode):
    rows = [p[mode] for p in panels]
    deployment = [totals([row["rollup"][n] for row in rows]) for n in range(9)]
    return dict(all=dict(zip(COLUMNS,totals(deployment),strict=True)),
                full=dict(zip(COLUMNS,deployment[-1],strict=True)),
                levels=deployment,
                details=dict(zip(FEATURES,totals([row["details"] for row in rows]),strict=True)),
                dates=totals([d for row in rows for d in row["date"]]),
                peak=max(row["peak"] for row in rows),
                pairs=sum(row["synergy"] for row in rows))


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    for role in ("original","exchanged"):
        for start,end in ((0,1),(1,17)):
            panels = data[role]["observed"]["panels"][start:end]
            for mode in MODES:
                print(role,start,mode,aggregate(panels,mode))
                for file in ("time.json","time_repeat.json"):
                    clock = json.loads((HERE/file).read_bytes())[role]["rank"][mode][start:end]
                    print(file,{k:totals([c[k] for c in clock]) for k in ("setup","plan","observe")})


if __name__=="__main__":
    report()
