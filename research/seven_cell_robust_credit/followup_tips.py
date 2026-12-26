"""Re-run the exact public text and tree readers against pinned follow-up receipts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import pairs_tips

SNAPSHOT = "7d7a1bd490ffd262d77b01ac56209c6753463025864e47e01d383fad2ddafb02"


def run(number,*args):
    original = pairs_tips.SNAPSHOT,pairs_tips.STAGES
    try:
        pairs_tips.SNAPSHOT = SNAPSHOT
        pairs_tips.STAGES = tuple((name,new.replace("pairs","followup")) for name,new in original[1])
        out = pairs_tips.stage(number,*args)
    finally:
        pairs_tips.SNAPSHOT,pairs_tips.STAGES = original
    out["followup"] = sha256(Path(__file__).read_bytes()).hexdigest()
    return out


if __name__=="__main__":
    print(json.dumps(run(int(sys.argv[1]),*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
