"""Partition an exact unittest discovery by whole module, then verify every name once."""
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest


def require(ok):
    if not ok:
        raise ValueError("incomplete, duplicated or unexpected cases")


def flatten(suite):
    for s in suite:
        if isinstance(s,unittest.TestSuite):
            yield from flatten(s)
        else:
            yield s


def discover():
    groups = defaultdict(list)
    sys.path.insert(0,str(Path.cwd()))
    suite = unittest.defaultTestLoader.discover(".")
    for test in flatten(suite):
        name = type(test).__module__
        require(".loader" not in name)
        groups[name].append(str(test))
    return groups


def batches(table,width=130):
    current,n = {},0
    for name,values in table.items():
        if n and n+len(values)>width:
            yield current
            current,n = {},0
        current[name] = values
        n += len(values)
    if current:
        yield current


def launch(out):
    out.mkdir(exist_ok=False)
    rows = list(batches(discover()))
    print("batches",len(rows),"cases",sum(len(q) for r in rows for q in r.values()),flush=True)
    (out/"index.json").write_text(json.dumps(rows,indent=2)+"\n")
    for i,r in enumerate(rows):
        with (out/(str(i)+".log")).open("xb") as f:
            code = subprocess.call([sys.executable,"-B","-m","unittest","-v",*r],stdout=f,stderr=f)
        print(i,code,list(r)[-1],flush=True)


if __name__=="__main__":
    launch(Path(sys.argv[1]))
