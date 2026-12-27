"""Rebuild all packet digests and transcript byte counts using the admitted corpus."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json
import sys
from .wide_peer import need,dispatch,decode
from .wide_archive import body

HERE = Path(__file__).resolve().parent


def task(data,i,t,prev):
    payload = dict(rank=i,phase=t,basis=data["basis"])
    if t==0:
        payload["own"] = data["parts"][i]
    else:
        payload["left"] = prev[i]["send"]
        payload["right"] = prev[i^(1 if t==1 else 2)]["send"]
        if t==2:
            payload["queries"] = data["queries"]
    return payload


def script(payload):
    source = (HERE/"wide_peer.py").read_bytes()
    request = json.dumps(payload,separators=(",",":")).encode()
    return (source+b"\nrequest = json.loads('"+request+
            b"')\nprint(json.dumps(dispatch(request),sort_keys=True,separators=(',',':')))\n")


def verify(data,trace,archive):
    sent = []
    prev = []
    incoming = outgoing = work = 0
    target = archive["masks"]
    for t in range(3):
        current = []
        for i in range(4):
            actual = trace[t][i]
            payload = task(data,i,t,prev)
            expected = dispatch(payload)
            expected.pop("ns",None)
            observed = actual["output"].copy()
            clocks = observed.pop("ns",None)
            if t==2:
                need(expected["bytes"]==72+91*archive["unique"],"all")
                need(set(clocks)==set(target) and all(len(v)==3 and
                     all(type(n) is int and n>=0 for n in v) for v in clocks.values()),"clocks")
                for m,u in observed["results"].items():
                    a = target[m]
                    need((u["digest"],u["ones"],u["n"])==(a["digest"],a["selected"],a["count"]),
                         "central reference")
                    work += archive["queries"]
            else:
                wire = decode(expected["send"])
                need(sha256(wire).hexdigest()==expected["packet"],"directed packet")
                sent.append(len(wire))
            need(observed==json.loads(body({k:v for k,v in expected.items() if k!="send"})),"trace")
            incoming += len(script(payload))
            need(len(script(payload))==actual["stdin"],"script bytes")
            if t==2:
                encoded = dict(observed,ns=clocks)
            else:
                encoded = dict(observed,send=expected["send"])
            count = len(body(encoded))+1
            outgoing += count
            need(count==actual["stdout"],"reply bytes")
            current.append(expected)
        prev = current
    need(work==4*9*512 and len(set(v["packet"] for v in prev))==1,"full replication")
    need(sum(sent)==8*72+3*archive["unique"]*91,"each accepted row travels three times")
    views = {}
    for n in (1,3,6):
        cost = 8*(72+n*656*4)
        views[str(n)] = dict(bytes=cost,last_strictly_smaller_count=(cost-8*72-1)//(3*91))
    return dict(application_bytes=sum(sent),directed=sent,reference_32=views,
                bootstrap_dictionary_once=archive["dictionary_bytes"],
                held_coordinates_raw_per_recipient=512*89,
                stdin=incoming,stdout=outgoing,total_io=incoming+outgoing,
                action_sets=work,all_match=True,private_transfer_permitted=False,
                settlement=False)


if __name__=="__main__":
    data = json.loads(Path(sys.argv[1]).read_bytes())
    trace = json.loads((HERE/"wide_transfer.json").read_bytes())
    archive = json.loads((HERE/"wide_archive.json").read_bytes())
    print(json.dumps(verify(data,trace,archive),indent=2,sort_keys=True))
