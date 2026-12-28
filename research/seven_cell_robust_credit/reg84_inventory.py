"""List the archived report objects without reading outcomes."""
from pathlib import Path
import json
import re
import sys
from urllib.request import Request,urlopen
from lineage_source import check,wire

TREE="e7ee418b72b6bbf7e9da69c4b66cdd08fa03925b"


def inventory():
    url=f"https://api.github.com/repos/SWE-bench/experiments/git/trees/{TREE}?recursive=1"
    with urlopen(Request(url,headers={"User-Agent":"HeptaResearchData"}),timeout=60) as r:
        obj=json.loads(r.read(2000000))
    check(obj["sha"]==TREE and obj["truncated"] is False)
    rows=sorted(["evaluation/test/"+t["path"],t["sha"],t["size"]] for t in obj["tree"]
                if t["type"]=="blob" and t["path"].endswith("/results/results.json"))
    check(len(rows)==24 and len({z[0] for z in rows})==24)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(wire(inventory()))
