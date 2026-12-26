"""Bind the exact binary64 rank certificates to the verified Stories260K forward pass."""
from pathlib import Path
import sys
import numpy as np
from rank import proof

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from trial import fingerprint,pretrained,sha,write


def certify(folder):
    net,_,keys,h = pretrained(folder)
    return dict(inputs={name:sha(HERE/name) for name in ("rank.py","certify.py","../trial.py")},
                keys=fingerprint(keys),states=fingerprint(h),embedding=fingerprint(net.unembed),
                key_rank=proof(keys),log_odds_rank=proof(net.unembed,True),
                norms=dict(low=float(np.linalg.norm(h,axis=1).min()),
                           high=float(np.linalg.norm(h,axis=1).max())))


if __name__=="__main__":
    write(Path(sys.argv[2]),certify(Path(sys.argv[1]).resolve()))
