"""Prefix and port tests using synthetic traces, before opening either designated input."""
import argparse
from hashlib import sha256
import json
from math import sin
from pathlib import Path

from engine import CHECKPOINT,LEADS,PROFILE,check,controller,dispatch,read_immutable,sha


def reject(f):
    try:
        f()
    except ValueError:
        return
    raise ValueError("accepted invalid input")


def emit(cp,descriptor,signal,steps):
    run = controller(descriptor,cp["models"],cp["rules"])
    event = next(run)
    logs = []
    for j in range(steps):
        t = 4032+25*j
        check(event==("history",j),"time")
        what,step,record,weights = run.send(tuple(signal[t-4032:t]))
        check(what=="issued" and step==j,"order")
        logs.append((record,weights))
        event = run.send(tuple(signal[t+h-1] for h in (1,6,24)))
    run.close()
    return logs


def test(cp):
    a = PROFILE["weather"]
    b = PROFILE["tetuan"]
    bad = [("station",60,a[2],LEADS),("station",600,b[2],LEADS),
           ("station",600,a[2],(10,60)),(*a,"future-file-hash"),
           ("unknown",600,a[2],LEADS),("appliances",600,a[2],LEADS)]
    for v in bad:
        reject(lambda:dispatch(v))
    archive = ("recover",0,("event","version"),LEADS)
    old = ("appliances",600,("hidden1024",),LEADS)
    reject(lambda:read_immutable(archive,10,b"0"*7536,(0.,)*1024))
    reject(lambda:read_immutable(old,10,b"0"*12300,42))
    reject(lambda:read_immutable(old,20,b"0"*12300,(0.,)*1024))
    reject(lambda:next(controller(archive,cp["models"],cp["rules"])))
    reject(lambda:next(controller(old,cp["models"],cp["rules"])))
    def wrong():
        c = controller(a,cp["models"],cp["rules"])
        next(c)
        c.send((0.,)*4033)
    reject(wrong)
    initial = [20.+sin(i/13)+.2*sin(i/31) for i in range(5000)]
    cut = 4032+25*31
    changed = initial[:cut]+[v*3-5 for v in initial[cut:]]
    x = emit(cp,a,initial,33)
    y = emit(cp,a,changed,33)
    z = emit(cp,b,initial,33)
    check(x[:32]==y[:32] and x[32]!=y[32],"suffix noninterference")
    check(x==z,"matching port policy")
    root = sha256()
    for record,weights in x[:32]:
        root.update(record)
        root.update(weights)
    check(sha((json.dumps(cp,sort_keys=True,separators=(",",":"))+"\n").encode())==CHECKPOINT,
          "immutable checkpoint")
    print(json.dumps(dict(rejected=len(bad)+6,equal_issues=32,equal_rows=32*54,changed_after_release=True,
                          cross_port_issues=33,sha256=root.hexdigest()),sort_keys=True))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint",type=Path,required=True)
    path = parser.parse_args().checkpoint
    blob = path.read_bytes()
    check(not path.is_symlink() and sha(blob)==CHECKPOINT,"checkpoint")
    test(json.loads(blob))
