"""Re-use the previously pinned Chain-based builder and two clean HIA compilations."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import interval_build


if __name__=="__main__":
    interval_build.PROGRAMS = {"desk_fosd":"082db99e97250cd418f323b7b914a656783e475c3f88beb2feb660b6f9d6b6b4"}
    v = interval_build.build(*(Path(s).resolve() for s in sys.argv[1:]))
    print(json.dumps(v,sort_keys=True))
