"""Limited score service for a sequential partial-feedback experiment, on the fixed B and C files."""
import json
from pathlib import Path
import sys

from hashlib import sha256


def check(ok):
    if not ok:
        raise ValueError("out of order or invalid request")


def read(path,seal):
    data = path.read_bytes()
    check(sha256(data).hexdigest()==seal)
    return json.loads(data)


def serve(visible,targets,pairs):
    active = -1
    seen = []
    paid = set()
    for line in sys.stdin:
        path,slot,role,pos = json.loads(line)
        check(all(type(v) is int for v in (path,slot,role,pos)))
        check(0<=path<48 and 0<=slot<7 and role in (0,1))
        if path!=active:
            check(path==active+1 and (active<0 or len(seen)==7))
            active,seen,paid = path,[],set()
        w,j = divmod(path,6)
        bucket = visible[w][slot]
        if pos==-1:
            check(slot==len(seen))
            if slot in (0,3):
                check(role==1)
            if slot==6:
                check(role==seen[5])
            seen.append(role)
            positions = range(len(bucket))
        else:
            check(slot<len(seen) and slot<5 and 0<=pos<len(bucket))
            check(seen[slot]!=role and (slot,pos) not in paid)
            check((len(seen)-1,slot) in ((0,0),(1,1),(3,0),(3,1),(3,2),(3,3),(4,4)))
            paid.add((slot,pos))
            positions = [pos]
        answer = []
        for i in positions:
            choice = bucket[i][pairs[j][role]]
            truth = targets[w][slot][i]
            den = choice.bit_count()+truth.bit_count()
            answer.append(10000 if not den else 20000*(choice&truth).bit_count()//den)
        print(json.dumps(answer),flush=True)
    check(active==47 and len(seen)==7)


def main(folder):
    feed = read(Path(__file__).with_name("sharp_feed.json"),
                "bf045d2b9bb217b5ec5d64e003773335ee95d9f1be66818afc9d2f3545201a30")
    visible = read(folder/"arms",feed["proposals"])
    targets = read(folder/"gold",feed["evaluation"])
    print("ready",flush=True)
    serve(visible,targets,feed["pairs"])


if __name__=="__main__":
    main(Path(sys.argv[1]))
