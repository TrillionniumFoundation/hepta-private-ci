"""Verify four matched owner comparisons and summarize wall time without filtering outliers."""
import json
from pathlib import Path
from statistics import median


def summarize(report):
    pairs = report["paired"]
    if report["threads"]!=1 or len(report["runs"])!=40 or len(pairs)!=4:
        raise ValueError("schedule")
    out = {}
    keys = set()
    for name,meta in pairs.items():
        if meta["shared"]["correct"]!=8:
            raise ValueError("quality")
        groups = {}
        for method in ("adam","direct"):
            keys.add(meta["methods"][method])
            runs = [r for r in report["runs"] if r[:2]==[name,method]]
            if [r[2] for r in runs]!=list(range(5)):
                raise ValueError("repeat")
            if len(set(r[5] for r in runs))!=1:
                raise ValueError("size")
            warm = [r[3] for r in runs[1:]]
            groups[method] = dict(first_ns=runs[0][3],warm_ns=median(warm),
                                  range_ns=[min(warm),max(warm)],bytes=runs[0][5])
        out[name] = dict(groups=groups,ratio=groups["adam"]["warm_ns"]/groups["direct"]["warm_ns"])
    if len(keys)!=8:
        raise ValueError("parameter identity collision")
    for kind in ("semantic","skill"):
        b,c = (pairs[kind+str(j)]["shared"] for j in (0,1))
        if b["cell_training_cut_digest"]==c["cell_training_cut_digest"]:
            raise ValueError("unchanged cut")
        if b["encoder_sha256"]!=c["encoder_sha256"]:
            raise ValueError("encoder")
    return out


if __name__=="__main__":
    print(json.dumps(summarize(json.loads(Path(__file__).with_name("owner_compare.json").read_text())),
                     indent=2,sort_keys=True))
