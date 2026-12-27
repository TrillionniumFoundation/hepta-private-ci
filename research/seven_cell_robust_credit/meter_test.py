"""Exercise the actual metered UDS worker with all-read, no-read and sparse B panels."""
from contextlib import closing
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now

from meter_reader import active,client,validate
from scale_audit import check
from settle_group import Group
from settle_group_test import commands,fixture,state
from settle_journal import prepare


def probe(root,bits):
    folder,pin = fixture(root)
    prepare(folder,pin)
    address = str(root.parent/"sock")
    waits,service = [],[]
    with active(folder,pin,address):
        reader = client(address,pin,waits)
        with closing(Group(folder,pin,reader)) as score:
            for slot,flag in enumerate(bits):
                actions = commands(folder,slot,flag)
                t = now()
                reply,status = score.settle(slot,actions)
                service.extend((now()-t,1))
                check(not reader.queue and status=="new")
                check(reply==[int((k%2==0 and bool(flag))==(10*(k//2)+slot>20)) for k in range(10)])
                check(score.settle(slot,actions)==(reply,"cached"))
    ledger,paid,log = state(folder,pin)
    check(len(ledger)==80 and len(paid)==len(log)==sum(bits)*5)
    check(all(t[-1]==1 for t in paid))
    check(json.loads((folder/"invocations").read_bytes())==len(paid))
    events = validate(folder,waits,service)
    if paid:
        try:
            validate(folder,[[0,0]]*8,service)
        except ValueError:
            pass
        else:
            raise ValueError("accepted missing IPC")
    return [len(ledger),len(log),len(events),sum(len(x["measures"]["commit"]) for x in events)]


if __name__=="__main__":
    os.umask(0o077)
    with TemporaryDirectory(dir="/tmp") as tmp:
        result = [probe(Path(tmp)/str(j),b) for j,b in enumerate(([0]*8,[1]*8,[0,1]*4,[1,0]*4))]
    print(json.dumps(result))
