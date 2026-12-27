"""Reproduce the two additional native modules without changing the historical build."""
import json
from pathlib import Path
import sys
import build_hia

if __name__ == "__main__":
    build_hia.MODULES = {k:"roles/"+k+".hepta" for k in ("evidence_tick","evidence_verdict")}
    print(json.dumps(build_hia.build(*[Path(p).resolve() for p in sys.argv[1:]]),
                     indent=2,sort_keys=True))
