"""Rebuild all per-prefix prices only after the opportunity support has been sealed."""
from hashlib import sha256
from pathlib import Path
from struct import unpack
import json
import numpy as np

from .support import HERE, BANK, require, digest, GAPS, seals
from ..student_teacher_crossdeadline import pair

SEALED = HERE/"support.json"
OLD = pair.HERE/"results.json"
TEACHERS = ("gpt","claude","o4")


def subgroups(k, phase):
    active = list(range(3)) if phase == 3 else list(range(3,9))
    gaps = [GAPS[i] for i in active]
    caps = {}
    for p in range(64):
        closed = sum(1<<i for i,g in enumerate(gaps) if p&g)
        name = "hard"+str(closed)
        if name not in caps:
            allowed = [j for i,j in enumerate(active) if not closed >> i & 1]
            caps[name] = k[:, :, 0][:,allowed].sum(axis=1).astype(np.int64)
    for j,name in enumerate(BANK,1):
        caps[name] = k[:, :, j][:,active].sum(axis=1).astype(np.int64)
    caps["unrestricted"] = np.full(len(k),468,dtype=np.int64)
    require(np.all(caps["hard0"]<=caps["confirmed"]))
    require(np.all(caps["confirmed"]<=caps["some_pure"]))
    require(np.all(caps["some_pure"]<=caps["some_positive"]))
    require(np.all(caps["some_positive"]<=468))
    require(sum(caps["hard"+str(2**len(active)-1)])==0)
    return caps


def source(repo, ledger, file):
    lock = json.loads(SEALED.read_bytes())
    require(digest(file)==lock["archive"])
    for filename, expected in lock["files"].items():
        require(digest(HERE/filename)==expected)
    declared = seals(ledger)
    audit = json.loads((pair.HERE/"pair.json").read_bytes())
    require(lock["prior"]==digest(pair.RECEIPT) and audit["declared"]==digest(pair.ORIGINAL))
    split, _, folds = pair.split.run(repo)
    require(split==json.loads(pair.SPLIT.read_bytes()))
    bank = {name:pair.amended.src.read(repo,name)[0] for name in TEACHERS}
    order = json.loads(pair.ORIGINAL.read_bytes())["modes"]
    check = sha256()
    bundle = []
    with file.open("rb") as store, ledger.open("rb") as tape:
        require(store.read(4)==b"RCH1" and tape.read(4)==b"DLC1")
        for item,d in zip(lock["cases"],declared["panels"],strict=True):
            mode,intent = item["mode"],item["intent"]
            n,u,jobs = unpack("<IIH", tape.read(10))
            require((n,u,jobs)==(d["events"],d["states"],468))
            queue = tape.read(n*2)
            tape.seek(63*u,1)
            info = store.read(u*45)
            require(sha256(info).hexdigest()==item["stamp"])
            counts = np.frombuffer(info,dtype=np.uint8).reshape(u,9,5)
            keys = sorted(folds[intent][1])
            rows,size = pair.stream(bank,keys,mode,intent,order)
            require(len(rows)==n and size==u)
            require(np.array_equal(np.frombuffer(queue,dtype="<u2"), [row[4] for row in rows]))
            check.update(queue)
            check.update(bytes(v[5] for v in rows))
            scores = np.zeros((3,len(keys),u),dtype=np.int64)
            labels = np.zeros((3,4,u),dtype=np.int64)
            sizes = np.zeros((3,len(keys)),dtype=np.int64)
            for key,trial,t,ordinal,state,label in rows:
                idx = keys.index(key)
                sizes[t,idx]+=1
                labels[t,label,state]+=1
                scores[t,idx,state]+=4 if label>=2 else -1
            require(np.all(sizes>0))
            for stage in (3,5):
                caps = subgroups(counts,stage)
                for a,name in enumerate((*TEACHERS,"shared")):
                    if a<3:
                        group = scores[a],sizes[a],labels[a]
                    else:
                        group = scores.reshape(-1,u),sizes.ravel(),labels.sum(axis=0)
                    bundle.append((mode,f"{name}/{intent}/{stage}",group,caps))
        require(not tape.read(1) and not store.read(1) and check.hexdigest()==audit["paired"])
    return bundle
