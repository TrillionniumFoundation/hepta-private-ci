"""Pair by service fold and rotation. A negative delta means that the client was faster."""
import json
from pathlib import Path
from statistics import median

from stream_owner import require


def initialization(group,key):
    kind = "full" if key=="full" else "compact" if key in ("compact","split","guarded_hand") else None
    return group["gate"][kind]["start"]["ns"] if kind else 0


def profile(client,label,n,keys):
    types = {}
    raw = {}
    for name,runs in client[label].items():
        selected = [trial[n] for trial in runs]
        require(len(selected) == len(keys) and
                len({(row["requests"],row["early"]) for row in selected})==1,"trial coverage")
        times = raw[name] = [row["ns"] for row in selected]
        types[name] = dict(wall=median(times),cpu=median(row["cpu_ns"] for row in selected),
                           requests=selected[0]["requests"],early=selected[0]["early"],
                           load=initialization(client,name))
    diff = {}
    for ref,values in raw.items():
        paired = [a-b for a,b in zip(raw["compact"],values,strict=True)]
        delta = median(paired)
        loaded = delta + types["compact"]["load"]-types[ref]["load"]
        k = types[ref]["requests"]-types["compact"]["requests"]
        require(k==types["compact"]["early"]-types[ref]["early"], "paired early exits")
        diff[ref] = dict(warm_ns=delta,loaded_ns=loaded,minimum=min(paired),maximum=max(paired),
                         faster=sum(x<0 for x in paired),saved=k,
                         equal_delay_ns=(loaded/k if k>0 else None))
    return dict(metrics=types,paired=diff)


def summary(data):
    out = []
    for entry in data["folds"]:
        client = entry["client"]
        require(all(client["controls"].values()),"permission controls")
        for name,gate in client["gate"].items():
            require(gate["usage"]["fallback"]==1,"fresh authority")
            require(bool(gate["start"]["saved"])==(name=="compact"),"extra state")
        result = {}
        for label in ("normal","waited"):
            group = client[label]
            result[label] = {n:profile(client,label,n,group) for n in group["compact"][0]}
        out.append(result)
    combined = {}
    for label in ("normal","waited"):
        combined[label] = {}
        for n in out[0][label]:
            joint = {}
            for key in out[0][label][n]["paired"]:
                runs = []
                for entry in data["folds"]:
                    client = entry["client"]
                    row = client[label]
                    runs.append([a[n]["ns"]-b[n]["ns"] for a,b in zip(row["compact"],row[key],strict=True)])
                times = [sum(z) for z in zip(*runs,strict=True)]
                delta = sum(initialization(e["client"],"compact")-initialization(e["client"],key)
                            for e in data["folds"])
                saved = sum(fold[label][n]["paired"][key]["saved"] for fold in out)
                warm = median(times)
                joint[key] = dict(warm=warm,minimum=min(times),maximum=max(times),
                                  loaded=warm+delta,faster=sum(t<0 for t in times),saved=saved,
                                  required_ns=max(0,(warm+delta)/saved) if saved>0 else None)
            combined[label][n] = joint
    return dict(folds=out,combined=combined)


if __name__=="__main__":
    print(json.dumps(summary(json.loads((Path(__file__).parent/"results.json").read_text())),
                     indent=2,sort_keys=True))
