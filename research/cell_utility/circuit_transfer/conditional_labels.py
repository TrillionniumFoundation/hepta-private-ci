"""Read external public labels for the independent score-and-certificate check only."""
from pathlib import Path
import json
import sys
import sparse_replay as s

if __name__=="__main__":
    print(json.dumps(s.dataset(*map(Path,sys.argv[1:]))[6].tolist(),separators=(",",":")))
