"""Re-run the exact public text and tree readers against pinned follow-up receipts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import pairs_tips

SNAPSHOT = "27b8702cc0e81ea3941ada524d41046a7643f59f238b36348222f0ac9cdab935"


def run(number,*args):
    original = pairs_tips.SNAPSHOT,pairs_tips.STAGES
    try:
        pairs_tips.SNAPSHOT = SNAPSHOT
        pairs_tips.STAGES = tuple((name,new.replace("pairs","late26")) for name,new in original[1])
        out = pairs_tips.stage(number,*args)
    finally:
        pairs_tips.SNAPSHOT,pairs_tips.STAGES = original
    out["late26"] = sha256(Path(__file__).read_bytes()).hexdigest()
    return out


if __name__=="__main__":
    print(json.dumps(run(int(sys.argv[1]),*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
