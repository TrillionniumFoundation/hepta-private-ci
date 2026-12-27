"""Re-use the previously pinned Chain-based builder and two clean HIA compilations."""
from pathlib import Path
import json
import sys
import interval_build


if __name__=="__main__":
    interval_build.PROGRAMS = {"ridge_margin":"e22cdb1ec8823fe2cc66ba6171bde22fba3f1a4e9203674a1d184f6909e9cdb3"}
    v = interval_build.build(*(Path(s).resolve() for s in sys.argv[1:]))
    print(json.dumps(v,sort_keys=True))
