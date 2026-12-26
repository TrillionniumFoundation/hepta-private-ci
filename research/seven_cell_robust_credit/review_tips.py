"""Use the same verified survey functions with a later snapshot, preserving the earlier receipts."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import tip_sources
import tip_read
import tip_supplement
import tip_links

HERE = Path(__file__).resolve().parent
SNAPSHOT = "1e80516df26d50aaccd8bf530109d414b89a2fed23985fbefc8e5e0ca5f569e9"
STAGES = (("tree_nlu","tree_station"),("tip_sources","station_sources"),("tip_read","station_read"),
          ("tip_supplement","station_supplement"))
MODULES = (tip_sources,tip_read,tip_supplement,tip_links)
ROUTINES = (tip_sources.index,tip_read.read,tip_supplement.run,tip_links.run)


def stage(number,*args):
    if number not in range(4):
        raise ValueError("stage")
    with tempfile.TemporaryDirectory() as temp:
        before = MODULES[number].HERE
        path = Path(temp)
        for old,new in STAGES[:number+1]:
            source = (HERE/(new+".json")).read_bytes()
            (path/(old+".json")).write_bytes(source)
        receipt = json.loads((path/"tree_nlu.json").read_bytes())
        if receipt["snapshot"]!=SNAPSHOT:
            raise ValueError("branch map")
        try:
            MODULES[number].HERE = path
            out = ROUTINES[number](*args)
        finally:
            MODULES[number].HERE = before
    out["driver"] = sha256(Path(__file__).read_bytes()).hexdigest()
    return out


if __name__=="__main__":
    print(json.dumps(stage(int(sys.argv[1]),*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
