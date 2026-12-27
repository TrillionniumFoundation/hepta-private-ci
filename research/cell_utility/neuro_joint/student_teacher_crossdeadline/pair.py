"""Attach first observed successors to their sealed decision positions, after the lock."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import unpack
from time import process_time_ns, perf_counter_ns
import sys
import json
import numpy as np

from .actions import digest, require, HERE, save, FIELDS, GAPS
from ..student_teacher_crossfew import split
from ..student_teacher_crosstelecom import amended

RECEIPT = HERE/"actions.json"
SPLIT = split.HERE/"split.json"
ANCHOR = split.HERE/"results.json"
ORIGINAL = HERE.parent/"student_teacher_crosscoalition"/"actions.json"


def seals(ledger):
    receipt = json.loads(RECEIPT.read_bytes())
    require(digest(ledger)==receipt["ledger"] and ledger.stat().st_size==receipt["bytes"])
    require(tuple(receipt["fields"]) == FIELDS and tuple(receipt["gaps"]) == GAPS)
    for key, value in receipt["files"].items():
        require(digest(HERE/key) == value)
    return receipt


def stream(source, keys, mode, intent, expected):
    cache = {}
    def observe(h, raw):
        state, number = cache.setdefault(raw, (h,len(cache)))
        require(state==h)
        return number
    visits = []
    for teacher, name in enumerate(amended.src.TEACHERS):
        counter = Counter()
        for key in sorted(keys):
            for trial, messages in sorted(source[name][key].items()):
                replay = amended.adapt(messages, mode=="service_lookup", counter)
                events = amended.src.stream(replay, "lookup", observe, counter)
                for ordinal, (x,y) in enumerate(events):
                    require(y in range(4))
                    visits.append((key, trial, teacher, ordinal, x, y))
        require(counter["predicted"] == expected[name][mode][intent]["count"])
        require(not counter["terminal"] and not counter["interrupted"])
    return sorted(visits),len(cache)


def combine(ledger, repo, output):
    # Authenticate the decision tape and all declarations before reading archive labels.
    receipt = seals(ledger)
    declared, _, folds = split.run(repo)
    require(declared==json.loads(SPLIT.read_bytes()))
    anchor = json.loads(ANCHOR.read_bytes())["results"]
    identities = json.loads(ORIGINAL.read_bytes())["modes"]
    source = {name:amended.src.read(repo,name)[0] for name in amended.src.TEACHERS}
    blocks = []
    paired = sha256()
    with ledger.open("rb") as tape, output.open("xb") as target:
        require(tape.read(4) == b"DLC1")
        target.write(b"FEE1")
        for panel in receipt["panels"]:
            mode, intent = panel["mode"],panel["intent"]
            n, size, trials = unpack("<IIH", tape.read(10))
            require((n,size,trials) == (panel["events"],panel["states"],468))
            items = tape.read(2*n)
            payload = tape.read(size*9*7)
            require(sha256(items).hexdigest()==panel["queue"] and sha256(payload).hexdigest()==panel["table"])
            numbers = np.frombuffer(items, dtype="<u2")
            table = np.frombuffer(payload, dtype=np.uint8).reshape(size,9,7)
            keys = folds[intent][1]
            records, states = stream(source, keys, mode, intent, identities)
            require(states == size and len(records) == n)
            require(np.array_equal(numbers, [row[4] for row in records]))
            paired.update(items)
            paired.update(bytes(row[5] for row in records))
            users = {key:i for i,key in enumerate(sorted(keys))}
            total = np.zeros((3,len(keys),9,4,7), dtype=np.int64)
            for key,trial,teacher,ordinal,idx,y in records:
                total[teacher,users[key],:,y,:] += table[idx]
            require(np.all((total>=0) & (total < 2**32)))
            for j,name in enumerate(amended.src.TEACHERS):
                controls = anchor[mode]["studies"][name][intent]
                subtotal = total[j]
                quota = subtotal[:,:3,:,0].sum(axis=1)
                require(np.all(quota.sum(axis=1)>0))
                require(np.array_equal(quota, subtotal[:,3:,:,0].sum(axis=1)))
                outcomes = quota.sum(axis=0)
                require(outcomes.tolist()==[x*468 for x in controls["labels"]])
                blocks.append(dict(mode=mode,intent=intent,teacher=name,tasks=len(keys),
                                   opportunities=controls["steps"],labels=controls["labels"]))
                target.write(subtotal.astype("<u4").tobytes())
        require(not tape.read(1))
    require(len(blocks)==18 and sum(row["opportunities"] for row in blocks)==20332)
    return dict(files={k:digest(HERE/k) for k in ("actions.json","pair.py")},
                split=digest(SPLIT), anchor=digest(ANCHOR), declared=digest(ORIGINAL),
                paired=paired.hexdigest(), summary=digest(output), bytes=output.stat().st_size,
                blocks=blocks)


if __name__ == "__main__":
    require(len(sys.argv)==4)
    t = process_time_ns(), perf_counter_ns()
    save(combine(*map(Path, sys.argv[2:])),t)
