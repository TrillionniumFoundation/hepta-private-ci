"""Isolated interpreter. Return scores only for requested fixed masks in this window."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def check(ok):
    if not ok:
        raise ValueError("request outside fixed set")


def read(file,pin):
    data = file.read_bytes()
    check(sha256(data).hexdigest()==pin)
    return json.loads(data)


def main(folder,note,window,orientation):
    lock = json.loads(Path(__file__).with_name("sharp_feed.json").read_bytes())
    check(sha256(Path(__file__).with_name("sharp_feed.json").read_bytes()).hexdigest()==note)
    check(0<=window<lock["windows"] and 0<=orientation<len(lock["pairs"]))
    pair = lock["pairs"][orientation]
    truth = read(folder/"gold",lock["evaluation"])[window]
    program = read(folder/"arms",lock["proposals"])[window]
    prior = -1
    first = None
    asked = False
    print("ready",flush=True)
    for line in sys.stdin:
        slot,role,ids = json.loads(line)
        check(type(slot) is int and 0<=slot<=6 and type(role) is int and role in (0,1))
        check(ids and all(type(x) is int and 0<=x<len(truth[slot]) for x in ids))
        if slot==prior+1:
            check(ids==list(range(len(truth[slot]))))
            first,prior,asked = role,slot,False
        else:
            check(slot==prior and slot!=6 and not asked and role!=first and ids==sorted(set(ids)))
            asked = True
        values = []
        for pos in ids:
            a = program[slot][pos][pair[role]]
            y = truth[slot][pos]
            denom = y.bit_count()+a.bit_count()
            values.append(10000*(denom-(y^a).bit_count())//denom if denom else 10000)
        print(json.dumps(values,separators=(",",":")),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
