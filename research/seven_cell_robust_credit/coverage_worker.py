"""Serve a frozen six-arm menu and its precommitted deployment choices."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

from coverage_choices import dispatch
from coverage_train import chain,source_lock
from meter_source import HERE,check,packed
from quarter_bare import mapped
from retention_train import digest
from retention_worker import decide,restore
from weekly_swap import LOCK

POLICIES = ("G","S","A0","P","H","D","strict","inherited")


def book(wave,freeze):
    raw = (HERE/f"coverage_fit{wave}.json").read_bytes()
    check(digest(raw)==freeze,"fit")
    obj = json.loads(raw)
    check(obj["phase"]=="A+B" and obj["wave"]==wave and obj["frozen"]==source_lock(),"source")
    check((obj["sequence"],obj["previous"],obj["k"])==chain(wave),"sequence")
    tables = obj["training"]
    for entry in tables:
        s = entry["search"]
        entry["deployed"] = dispatch(s,obj["k"])
        check(set(entry["deployed"])==set(POLICIES),"policy")
    return tables


def serve(root,native,wave,freeze):
    handles = []
    timings = {k:Counter() for k in ("load","rank","feature","tree")}
    try:
        tables = book(wave,freeze)
        check(len(tables)==10,"group count")
        models = restore(root,tables,timings)
        key = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        previous = {}
        for w in range(5):
            for g in range(10):
                packet = json.loads(sys.stdin.buffer.readline(65536))
                check(set(packet)=={"sequence","cache"} and
                      packet["sequence"]==10*w+g,"missing, duplicate or reordered batch")
                reply = decide(g,tables[g],packet["cache"],previous,models,key,timings)
                for policy,arm in tables[g]["deployed"].items():
                    reply["bits"][policy] = reply["bits"][arm]
                reply["sequence"] = 10*w+g
                sys.stdout.buffer.write(packed(reply))
                sys.stdout.buffer.flush()
        check(not sys.stdin.buffer.read(1),"unconsumed batch")
        print(json.dumps(timings,sort_keys=True),file=sys.stderr)
    finally:
        while handles:
            os.close(handles.pop())


if __name__=="__main__":
    serve(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
