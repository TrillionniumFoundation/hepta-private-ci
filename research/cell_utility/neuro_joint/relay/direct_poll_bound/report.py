import json
from .run import HERE,DOMAINS


def read(name):
    return json.loads((HERE/name).read_bytes())


def show():
    panels = read("results.json")["panels"]
    for key in sorted(panels[DOMAINS[0]]):
        items = [panels[d][key] for d in DOMAINS]
        if any("cheap" not in x for x in items):
            print(key,"unresolved",items)
            continue
        totals = {tag:tuple(sum((r[tag] if tag in r else r["live"][tag])[k] for r in items)
                            for k in ("polls","total"))
                  for tag in ("eager","guard","one","few","cheap")}
        print(key,totals,max(r["states"]["peak"] for r in items),sum(r["states"]["transitions"] for r in items))


if __name__=="__main__":
    show()
