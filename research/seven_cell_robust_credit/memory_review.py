"""Compare historical transformations with transfer of an already fitted model."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(ok,name):
    if not ok:
        raise ValueError(name)


def read(name):
    return json.loads((HERE/name).read_bytes())


def evaluate():
    waves = [read(f"memory_dev{i}.json") for i in range(4)]
    cycles = [read(f"memory_swap{i}.json") for i in range(4)]
    methods = list(waves[0]["totals"])
    shifted = list(cycles[0]["table"])
    totals = {k:Counter() for k in methods}
    effect = {k:Counter() for k in shifted}
    digests = sha256()
    for i,(w,c) in enumerate(zip(waves,cycles,strict=True)):
        require(i==w["wave"]==c["wave"] and len(w["groups"])==10,"wave")
        require(c["shifts"]==[[a,b] for a in range(5) for b in range(2)],"shifts")
        digests.update(bytes.fromhex(c["commitment"]))
        source = read(f"london_results{i}.json")
        parent = w["totals"]["old"]
        for method in methods:
            scores = w["totals"][method]
            require(all(row[method]["reads"]==row["old"]["reads"] for row in w["groups"]),"quota")
            for field in ("reads","loss","hits"):
                require(parent[field]==source["total"]["D"][field],"D total")
                require(scores[field]==sum(row[method][field] for row in w["groups"]),"totals")
            totals[method].update(loss=scores["loss"]-parent["loss"],
                                  hits=scores["hits"]-parent["hits"],
                                  groups=scores["wins"],waves=int(scores["loss"]<parent["loss"]))
            if method not in shifted:
                continue
            detail = c["table"][method]
            diff = {}
            for key in ("loss","hits","swaps"):
                matrix = detail[key]
                require(len(matrix)==10 and all(len(row)==5 for row in matrix),"matrix")
                require(all(row[0]==matrix[0][0] for row in matrix),"reset")
                actual = 0 if key=="swaps" else scores[key]
                require(actual==sum(matrix[0]),"replay")
                diff[key] = sum(sum(row)-actual for row in matrix[1:])
            effect[method].update(diff)
            effect[method].update(alignment_better=int(diff["loss"]>0))
    require(all(v==0 for v in effect["phase"].values()),"quantile invariance")
    return dict(totals=totals,permutation_minus_aligned_nine_sum=effect,
                prediction_sets=4*10*len(methods),native_calls=sum(w["calls"] for w in waves),
                shifted_sets=4*10*len(shifted),group_tape=digests.hexdigest())


if __name__=="__main__":
    print(json.dumps(evaluate(),sort_keys=True,indent=2))
