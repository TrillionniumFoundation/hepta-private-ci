"""Check the separate no-horizon implementation against the frozen integer head."""
import hashlib
import json
import os
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import clock_live as live
import clock_study as study


def deny(fn,*a):
    try:
        fn(*a)
    except ValueError:
        return
    raise AssertionError('invalid accepted')


def test():
    # Same numeric-only draws as the study. No extra data, no score selection.
    rng=np.random.Generator(np.random.PCG64(study.SEEDS[0]))
    orient=np.random.Generator(np.random.PCG64(study.SEEDS[1]))
    seen={32:0,96:0}
    maximum=bits=total=restored=0
    boundaries=(0,1,15,16,17,23,24,25,31,32,33,47,48,49,71,72,73,95,96)
    for batch in range(32):
        _,data,d,_=study.draw.draw(rng,1024)
        z=2*orient.integers(2,size=1024,dtype='i1')-1
        for row in range(len(d)):
            n=int(d[row])
            seq=(data[row,:n]*z[row]).tolist()
            organ=live.Live()
            check_resume=seen[n]<128
            for j,s in enumerate(seq):
                if check_resume and j in boundaries:
                    packet=organ.pack()
                    study.check(len(packet)==live.SIZE)
                    organ=live.Live.restore_trusted(packet)
                    study.check(organ.pack()==packet)
                    restored+=1
                organ.feed(s)
            if check_resume:
                organ=live.Live.restore_trusted(organ.pack())
                restored+=1
            rp,rm=study.cb._integer(seq)
            study.check(rp==organ.p and rm==organ.m)
            numerator,denominator=organ.terminal()
            study.check(numerator==sum(rp) and denominator==sum(rp)+sum(rm))
            maximum=max(maximum,max(rp+rm).bit_length())
            bits=max(bits,denominator.bit_length())
            seen[n]+=1
            total+=n
    end=live.Live()
    deny(end.terminal)
    deny(end.feed,0)
    deny(end.feed,True)
    deny(live.Live.restore_trusted,b'')
    for _ in range(32):
        end.feed(1)
    end.terminal()
    deny(end.terminal)
    deny(end.feed,-1)
    deny(end.pack)
    return dict(sequences={str(k):v for k,v in seen.items()},input_events=total,bytes=live.SIZE,
                largest_observed_component_bits=maximum,largest_observed_denominator_bits=bits,
                component_comparisons=24*sum(seen.values()),snapshots=restored,rejections=7,
                input_length_announced=False,frozen_match=True)


if __name__=='__main__':
    os.umask(0o077)
    study.load(Path(sys.argv[1]).resolve())
    out=(json.dumps(test(),indent=2,sort_keys=True)+'\n').encode()
    p=ROOT/'live_result.json'
    if '--check' in sys.argv[2:]:
        study.check(out==p.read_bytes())
    else:
        with p.open('xb')as f:
            f.write(out)
    print(out.decode(),hashlib.sha256(out).hexdigest())
