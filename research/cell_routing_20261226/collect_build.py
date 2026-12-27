"""Re-use the previously pinned Chain-based builder and two clean HIA compilations."""
from pathlib import Path
import json
import sys
import interval_build


if __name__=="__main__":
    interval_build.PROGRAMS = {"collect_sum":"785ad80c2cd2c6da0b863a9da8a323184d4cae95e6f2de72e2a7dd6f364cf214"}
    v = interval_build.build(*(Path(s).resolve() for s in sys.argv[1:]))
    print(json.dumps(v,sort_keys=True))
