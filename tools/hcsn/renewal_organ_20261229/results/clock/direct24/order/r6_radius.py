"""Emission and transition radii for the two edited cores relative to original signs."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r5_robust import solve
def run():
    a=json.loads((HERE/'r6_checked.json').read_bytes())
    laws=dict(static=(64,13,0,1),markov=(64,16,1,0),forced=(64,16,0,0),
        long=(128,12,0,1),rapid=(64,16,2,0),double=(96,16,0,0))
    z={}
    for k,b in a.items():
        z[k]={}
        for n,u in laws.items():
            s=b['original_parent_stats'][n]
            z[k][n]=dict(emission=solve(s,*u),ordinary=solve(s,*u,True),full=solve(s,*u,True,True))
    return z
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
