"""Rebuild all packet digests and transcript byte counts using the admitted corpus."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from .wide_peer import need,dispatch,decode
from .wide_z import forward,restore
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
    source = (HERE/"wide_peer.py").read_bytes()+b"\n"+(HERE/"wide_z.py").read_bytes()
    request = json.dumps(payload,separators=(",",":")).encode()
    return (source+b"\nrequest = json.loads('"+request+
            b"')\nprint(json.dumps(forward(request),sort_keys=True,separators=(',',':')))\n")


def verify(data,trace,archive):
    sent = []
    prev,plain = [],[]
    need(len(trace)==3 and all(len(s)==4 for s in trace),'counts')
    prior = json.loads((HERE/'wide_transfer.json').read_bytes())
    incoming = outgoing = work = 0
    target = archive["masks"]
    for t in range(3):
        current,raws = [],[]
        for i in range(4):
            actual = trace[t][i]
            payload = task(data,i,t,prev)
            expected = forward(payload)
            raw = dispatch(task(data,i,t,plain))
            need(expected["packet"]==raw["packet"]==prior[t][i]["output"]["packet"],"original")
            raws.append(raw)
            expected.pop("ns",None)
            observed = actual["output"].copy()
            clocks = observed.pop("ns",None)
            timing = observed["io"]
            need(len(timing)==2 and all(type(n) is int and n>=0 for n in timing+[actual["outer_ms"]]),"io")
            need(isinstance(observed["version"],str),"runtime")
            expected.update(io=timing,version=observed["version"])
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
                need(restore(wire)==decode(raw["send"]),"lossless")
                need(sha256(wire).hexdigest()==expected["stream"] and
                     len(wire)==expected["length"],"directed packet")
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
        prev,plain = current,raws
    need(work==4*9*512 and len(set(v["packet"] for v in prev))==1,"full replication")
    return dict(stdin=incoming,stdout=outgoing,total_io=incoming+outgoing,
                saved_io=195081-incoming-outgoing,directed=sent,bytes=sum(sent),
                saved_packets=23235-sum(sent),below_single=sum(sent)<21568,
                below_total=incoming+outgoing<195081,actions=work)


if __name__=="__main__":
    data = json.loads(Path(sys.argv[1]).read_bytes())
    trace = json.loads((HERE/"z_transfer.json").read_bytes())
    archive = json.loads((HERE/"wide_archive.json").read_bytes())
    print(json.dumps(verify(data,trace,archive),indent=2,sort_keys=True))
