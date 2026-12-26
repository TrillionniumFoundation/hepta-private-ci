"""The simulated host alone generates the event population. Peer processes never import this module."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from . import peer

check=peer.check
HERE=Path(__file__).parent
SOURCE=HERE.parent/"student_teacher_crossmix"
SCHEDULES=("shuffled","aligned","offset")
N=128


def key(dry):
    if dry:
        return bytes(32)
    raw=(HERE/"seed.txt").read_text()
    seed=bytes.fromhex(raw)
    check(len(seed)==32 and any(seed) and raw==seed.hex()+"\n")
    return seed


def model():
    data=(SOURCE/"models.json").read_bytes()
    reference=json.loads((SOURCE/"verified.json").read_bytes())
    check(sha256(data).hexdigest()==reference["models"])
    selection=json.loads(data)["models"]["012"]
    return peer.MODEL.pack(*selection["route"],*(v for row in selection["full"] for v in row))


def distributions():
    from ..student_teacher_crossmix import independent as alt
    result=[]
    records=json.loads((SOURCE/"audit.json").read_bytes())
    for n,service in ((4,"equipment"),(5,"library")):
        compact,stats=alt.events(n)
        for j,group in enumerate(compact):
            digest,rows=alt.decode(n,group)
            check(digest==records["counts"][service]["variants"][j]["digest"])
            bounds=[]
            outcomes=[]
            total=0
            for matrix,(votes,_) in sorted(rows.items()):
                for target,mass in enumerate(votes):
                    if mass:
                        total+=int(mass)
                        bounds.append(total)
                        outcomes.append((matrix,target))
            check(total==stats["mass"])
            result.append((bounds,outcomes))
    return result


def stream(seed,salt,trial,device):
    return Random(seed+b"/three-peer/v1/"+salt+bytes([trial,device]))


def schedules(seed,law,trial):
    output=[]
    for device in range(3):
        events=[]
        for group,(cuts,table) in enumerate(law):
            rng=stream(seed,b"case"+bytes([group]),trial,device)
            for _ in range(128):
                pos=rng.randrange(cuts[-1])
                events.append(table[bisect_right(cuts,pos)])
        shuffled=events.copy()
        stream(seed,b"shuffle",trial,device).shuffle(shuffled)
        shifted=events[device*128:]+events[:device*128]
        # Coins depend on the public clock and device, not the request or feedback.
        coins=stream(seed,b"coin",trial,device)
        u=[coins.getrandbits(64) for _ in range(512)]
        output.append([[(x,target,coin) for (x,target),coin in zip(order,u,strict=True)]
                       for order in (shuffled,events,shifted)])
    return tuple(zip(*output,strict=True))
