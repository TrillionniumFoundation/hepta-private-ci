"""Compare reconstructed fault traces against the pinned Q38 native execution."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import av_retry_oracle
from temporal_decode import Head
from hia_q38 import CarryNative,ELF

def main():
    if not __debug__:
        raise RuntimeError('requires assertions')
    t=Head()
    t.engine=CarryNative()
    evidence=av_retry_oracle.recheck(t.decide)
    assert evidence['supplied_oracle'] and evidence['totals']['oracle_checks']==13734
    assert t.engine.calls==13734
    return dict(elf=ELF,native_calls=t.engine.calls,counters=evidence['totals'],
        trajectories=[t['verified_digest'] for t in evidence['trials']])

if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
