"""Re-use the previously pinned Chain-based builder and two clean HIA compilations."""
from pathlib import Path
import json
import sys
import interval_build


if __name__=="__main__":
    interval_build.PROGRAMS = {"four_sum":"c50c17ad38edfff94e9369a988e9258e973ca0e019fff0db5d039ef0ceb2932b"}
    v = interval_build.build(*(Path(s).resolve() for s in sys.argv[1:]))
    print(json.dumps(v,sort_keys=True))
