"""Replay the pinned continuation with alternative upstream intent heads."""
import json
from pathlib import Path
import sys

from student.retail import check
from ..intent import HERE, read
from ..chain import classify_all, execute
from .model import train


def run(csv,repo,work,binary):
    dev,ev,stats = read(csv)
    texts,truth,frozen = classify_all(csv,binary)
    check(texts==[s for s,_ in ev],"misaligned texts")
    arms,stress,details,measurement = train(dev,texts)
    controls = ("balanced","fine","oracle")
    arms.update({k:frozen[k] for k in controls})
    result = execute(texts,truth,arms,repo,work,binary)
    previous = json.loads((HERE/"chain.json").read_bytes())["arms"]
    check(all(previous[k]==result["arms"][k] for k in controls),"control drift")
    return dict(result,stress=stress,head=details,timing=measurement,split=stats)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),allow_nan=False,indent=2,sort_keys=True))
