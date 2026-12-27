"""Fixed ordering experiment. Empty rehearsal never opens the seed."""
from hashlib import sha256
import random

from .routes import HERE,valid

FRESH=64


def seed_for(mode):
    valid(mode in ("zero","old","fresh"))
    if mode!="fresh":
        return None
    raw=(HERE/"seed.txt").read_bytes()
    valid(len(raw)==65 and raw[-1:]==b"\n")
    seed=bytes.fromhex(raw[:-1].decode())
    valid(seed.hex().encode()==raw[:-1] and len(seed)==32)
    return seed


def draws(n,topic,mode,seed):
    old=tuple(range(n))
    if mode=="zero":
        return
    if mode=="old":
        yield old,0
        yield old[::-1],0
        return
    valid(seed is not None and n>=10)
    used={old,old[::-1]}
    for j in range(FRESH):
        retry=0
        while True:
            name=f"hepta-coldroute-v1/{topic}/{j}/{retry}/".encode()
            state=int.from_bytes(sha256(name+seed).digest(),"big")
            selected=list(old)
            random.Random(state).shuffle(selected)
            key=tuple(selected)
            if key not in used:
                break
            retry+=1
        used.update((key,key[::-1]))
        yield key,retry
