"""Bind a new local score run to the immutable comparator without copying old times."""
from pathlib import Path
import json
import sys

from suffix_inputs import body,sha,check
from tree_native_trial import PRIOR,trial,store


def comparable(reference,raw):
    check(sha(reference)==PRIOR,"published score manifest")
    def identity(contents):
        result = json.loads(contents)
        check(body(result)==contents,"canonical manifest")
        for sample in result["records"]:
            for k in ("fit_ns","verify_ns","score_ns","pool_graph_ns","common_cells_graph_ns"):
                value = sample.pop(k)
                check(type(value) is int and value>=0,"duration")
        return result
    check(identity(reference)==identity(raw),"recomputed scores differ")


def bind(measured,stored,directory):
    measured = Path(measured)
    reference = Path(stored).read_bytes()
    current = (measured/"run.json").read_bytes()
    comparable(reference,current)
    target = Path(directory)
    target.mkdir()
    for r in json.loads(reference)["records"]:
        name = str(r["size"])+"-"+r["arm"]+".bin"
        data = (measured/name).read_bytes()
        check(sha(data)==r["score_digest"],"local score file "+name)
        if r["arm"]=="joint8":
            with (target/name).open("xb") as f:
                f.write(data)
    store(target/"comparator.json",dict(reference=PRIOR,recomputed=sha(current)))
    with (target/"run.json").open("xb") as f:
        f.write(reference)
    return target


if __name__=="__main__":
    image,folder,refs,panel,scored,reference,clone,dest = sys.argv[1:]
    result = trial(image,folder,refs,panel,bind(scored,reference,clone),dest)
    store(Path(dest)/"tree_native_trial.json",result)
