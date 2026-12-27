"""Exact two-byte HIA checkpoint. Writer and cold reader intentionally share no process state."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess
import sys

from atomfit_test import BAD, PIN
from catalog_prior import check
from minimax_catalog import SIZES, nearest, GRID
from quarter_bare import mapped


CENTERS = (203,229,247,265,283,309)
RAW = "dca349a12947f21e68e67ad775a6d9bf88ba9bc6b07785af24446462abe32b49"
GUARD = "9183a05914dfa80bdb4601e7fe160bdab3232b3edd174a665f0d297080a72dc6"
SIZE = 14401


def catalogue():
    yield 0,0,0
    for c in CENTERS:
        for n in range(1,49):
            for t in range(2*n+1):
                yield c,n,t


def reference(code):
    total = sum((code>>(2*i))&3 for i in range(7))
    return code + ((-total)%4<<14)


def save(f,path):
    words = bytearray()
    for i,(c,n,t) in enumerate(catalogue()):
        code = f["archive_encode"](c,128*n+t)
        check(code==i)
        word = f["archive_guard"](code)
        check(word==reference(i))
        words.extend(word.to_bytes(2,"little"))
    check(len(words)==2*SIZE)
    with path.open("xb") as out:
        out.write(words)
        out.flush()
        os.fsync(out.fileno())
    return sha256(words).hexdigest()


def reopen(f,path):
    pack,unpack = f["archive_encode"],f["archive_restore"]
    guard,read = f["archive_guard"],f["archive_open"]
    memory,fit = f["atom_memory"],f["atom_fit"]
    record = path.read_bytes()
    check(len(record)==2*SIZE)
    words = [int.from_bytes(record[i:i+2],"little") for i in range(0,len(record),2)]
    table = {reference(i):i for i in range(SIZE)}
    check(len(table)==SIZE)
    for word in range(65536):
        check(read(word)==table.get(word,BAD))
        if word>=SIZE:
            check(guard(word)==unpack(word)==BAD)
    for x in (65536,1<<32,1<<63,BAD):
        check(read(x)==guard(x)==unpack(x)==BAD)
        check(pack(x,0)==pack(265,x)==BAD)
    valid = {(c,n*128+t):i for i,(c,n,t) in enumerate(catalogue())}
    for center in (0,1,202,204,255,256,310,*CENTERS):
        for state in range(8192):
            check(pack(center,state)==valid.get((center,state),BAD))
    accepted,overflow,decisions,crossed = 0,0,0,0
    outputs = set()
    for i,(c,n,t) in enumerate(catalogue()):
        word = words[i]
        check(read(word)==i)
        center,state = divmod(unpack(read(word)),8192)
        check((center,state)==(c,128*n+t))
        result = fit(center,state)
        if n in SIZES:
            distance = nearest(abs(t-n)*GRID,n)
            check(result==c*(1<<25)+(distance if t>=n else -distance))
            decisions += 1
            outputs.add((c,n,result))
        else:
            check(result==BAD)
        for other in CENTERS:
            for digit in range(3):
                next_state = memory(center or other,state,8*other+digit-1)
                if center and other!=center:
                    check(next_state==BAD)
                    crossed += 1
                elif n==48:
                    check(next_state==BAD)
                    overflow += 1
                else:
                    check(next_state==128*(n+1)+t+digit)
                    idx = pack(other,next_state)
                    check(idx==valid[(other,next_state)] and guard(idx)==words[idx])
                    accepted += 1
    check(len(outputs)==decisions)
    bad_one = bad_two = other_two = undetected = 0
    for word in words:
        for a in range(16):
            check(read(word^(1<<a))==BAD)
            bad_one += 1
        for a,b in combinations(range(16),2):
            reply = read(word^(1<<a)^(1<<b))
            if (a-b)%2:
                check(reply==BAD)
                bad_two += 1
            else:
                other_two += 1
                undetected += reply!=BAD
    check(undetected>0)
    return dict(saved=len(words),tested_words=65536,bytes=len(record),decisions=decisions,
                transitions=accepted,cross_center_rejected=crossed,overflow_rejected=overflow,
                single_rejected=bad_one,mixed_pair_rejected=bad_two,other_pairs=other_two,
                other_undetected=undetected,digest=sha256(record).hexdigest())


def worker(mode,path,images):
    owned = []
    try:
        f = {}
        for folder,pin,name in zip(images,(PIN,RAW,GUARD),("atomfit","atomarchive","atomguard"),strict=True):
            f.update(mapped(Path(folder),pin,name,owned))
        return {"save":save,"reopen":reopen}[mode](f,Path(path))
    finally:
        for fd in owned:
            os.close(fd)


def cold(images):
    with TemporaryDirectory() as temp:
        def run(mode):
            return json.loads(subprocess.check_output([sys.executable,"-B",__file__,mode,
                              str(Path(temp)/"archive"),*images]))
        before = run("save")
        answer = run("reopen")
        check(before==answer["digest"])
        return answer


if __name__=="__main__":
    if len(sys.argv)==4:
        print(json.dumps(cold(sys.argv[1:]),sort_keys=True))
    else:
        print(json.dumps(worker(sys.argv[1],sys.argv[2],sys.argv[3:])))
