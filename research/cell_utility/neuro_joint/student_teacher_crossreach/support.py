"""Build candidate counts by structural prefix without consulting any successor."""
from hashlib import sha256
from pathlib import Path
from struct import unpack
import json
import sys
from itertools import permutations
from time import process_time_ns, perf_counter_ns
import numpy as np

from ..student_teacher_crossdeadline.actions import require, digest, save, GAPS
from ..student_teacher_crossdeadline.pair import RECEIPT, seals

HERE = Path(__file__).parent
BANK = ("confirmed","cold","some_pure","some_positive")
REFERENCE = HERE.parent/"student_teacher_crossedits"/"input.json"


def seen(rows, request):
    allow = np.zeros(145, dtype=bool)
    veto = np.zeros(145, dtype=bool)
    allow[rows[rows[:,6]==0,:6]] = True
    veto[rows[rows[:,6]==1,:6]] = True
    require(not allow[0] and not veto[0])
    positive = allow[request]
    pure = (allow & ~veto)[request]
    levels = (allow | veto)[request]
    top = 5-np.argmax(levels[:,::-1],axis=1)
    current = pure[np.arange(len(top)), top]
    return current,pure.any(axis=1),positive.any(axis=1)


def create(packet, ledger, target):
    lock = seals(ledger)
    require(digest(packet)==json.loads(REFERENCE.read_bytes())["packet"])
    orders = list(permutations(range(3)))
    cells = []
    rank = 0
    with ledger.open("rb") as records, packet.open("rb") as src, target.open("xb") as out:
        require(src.read(4)==b"HED1" and records.read(4)==b"DLC1")
        out.write(b"RCH1")
        for panel in lock["panels"]:
            header = records.read(10)
            require(header == src.read(10))
            n,u,jobs = unpack("<IIH",header)
            require(records.read(2*n)==src.read(2*n))
            src.seek(2*n,1)
            old = np.frombuffer(records.read(63*u),np.uint8).reshape(u,9,7)
            new = np.zeros((u,9,3),dtype=np.uint16)
            for _ in range(jobs):
                src.seek(1,1)
                data = np.frombuffer(src.read(168),np.uint8).reshape(6,4,7)
                demand = np.frombuffer(src.read(6*u),np.uint8).reshape(u,6)
                src.seek(u,1)
                a,b,_ = orders[rank%6]
                h = rank//6%2
                rank += 1
                for j in (b,3+2*a+h):
                    cols = ([2*s+1-h for s in range(3) if s!=b] if j<3
                            else [s for s in range(6) if s!=j-3])
                    known = data[cols].reshape(-1,7)
                    new[:,j,:] += np.column_stack(seen(known,demand))
            require(np.array_equal(new[:,:,0],old[:,:,1]))
            require(np.all(old[:,:,6]<=old[:,:,1]) and np.all(old[:,:,6]<=old[:,:,2]))
            require(np.all(new[:,:,0]<=new[:,:,1]) and np.all(new[:,:,1]<=new[:,:,2]))
            store = np.concatenate((old[:,:,6:7],old[:,:,1:3],new[:,:,1:]),axis=2)
            require(np.max(store)<=156)
            packed = store.astype(np.uint8).tobytes()
            out.write(packed)
            cells.append(dict(intent=panel["intent"], mode=panel["mode"], states=u,
                              stamp=sha256(packed).hexdigest()))
        require(not src.read(1) and not records.read(1) and rank==2808)
    return dict(packet=digest(packet),prior=digest(RECEIPT),cases=cells,archive=digest(target),
                bytes=target.stat().st_size,fields=("hard",*BANK),groups=GAPS,
                files={k:digest(HERE/k) for k in ("PLAN.md","support.py","test_support.py")})


if __name__=="__main__":
    require(len(sys.argv)==5)
    t=process_time_ns(),perf_counter_ns()
    save(create(*map(Path,sys.argv[2:])),t)
