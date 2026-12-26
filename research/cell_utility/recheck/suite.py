"""Match every separately selected SDK, Torch or HIA test by its full unittest case name."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from .verify import require


def parse(f):
    raw = f.read_text()
    total, = re.findall(r"^Ran (\d+) tests in [0-9.]+s$",raw,re.M)
    ids = re.findall(r"^(test\w+ \([^)]*\)) \.\.\. ",raw,re.M)
    require(len(set(ids))==len(ids)==int(total),"case count or duplicate")
    missing = set(re.findall(r"^(test\w+ \([^)]*\)) \.\.\. skipped ",raw,re.M))
    ending = "OK (skipped="+str(len(missing))+")" if missing else "OK"
    require(raw.rstrip().endswith("\n"+ending),"incomplete run")
    return set(ids),missing


def report(main,sdk,torch,hia=None,pinned=None):
    coverage = {}
    others = set()
    paths = [("discovery",main),("sdk",sdk),("torch",torch)]
    if hia is not None:
        paths.append(("hia",hia))
    if pinned is not None:
        paths.append(("pinned",pinned))
    for key,path in paths:
        ids,missing = parse(path)
        if key=="discovery":
            must = missing
        else:
            require(not missing,"supplement cannot skip tests")
            others.update(ids)
        identity = sha256("\n".join(sorted(ids)).encode()).hexdigest()
        coverage[key] = dict(count=len(ids),skips=len(missing),names=identity,
                             supplemental_names=sorted(ids&must) if key!="discovery" else [])
    require(not must-others,"unresolved skips")
    return dict(runs=coverage,original_count=coverage["discovery"]["count"],
                separately_covered=len(must),missing=0,
                scope="case names observed in this discovery run only, later additions excluded")


if __name__=="__main__":
    print(json.dumps(report(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
