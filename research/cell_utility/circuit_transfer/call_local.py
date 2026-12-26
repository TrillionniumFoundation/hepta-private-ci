"""Reproduce numeric requests and results without fabricating hardware job states."""
import json
from subprocess import run
import sys
import call_frames as cf
import call_worker as w
from call_wire import report
import struct


def replay(root):
    items,epoch = cf.start(root)
    last,policies,bills,counters = [],{},{},{}
    for step,phase in enumerate(w.PHASES):
        current = []
        counters[phase] = dict(external=0,internal=0,records=0)
        for job in cf.jobs(items,epoch,step,last):
            raw = run([sys.executable,"-B","-"],input=cf.body(job).encode(),check=True,
                      capture_output=True,timeout=30)
            reply = json.loads(raw.stdout)
            cf.validate_reply(reply,job)
            current.append(reply)
            for d,a,i,table,selected in reply["policies"]:
                policies[d,a,i] = table,selected
            for text in reply["mail"].values():
                frame = w.dec(text)
                _,kind,s,t,n,_,_ = w.HEADER.unpack_from(frame)
                counters[phase]["external" if s!=t else "internal"] += len(frame)
                counters[phase]["records"] += n
                if kind==3:
                    for d,a,i,j,attempts,wins,calls in struct.iter_unpack("<BbBBHHI",frame[w.HEADER.size:]):
                        bills[d,a,i,j] = attempts,wins,calls
        last = current
    expected = json.loads((cf.HERE/"call_wire.json").read_bytes())
    cf.require(expected["costs"]==counters and expected["verified"]==report(root,policies,bills),"numeric replay")
    return w.digest([counters,expected["verified"]])


if __name__=="__main__":
    print(replay(sys.argv[1]))
