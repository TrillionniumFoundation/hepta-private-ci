"""Custodian of chronological feedback. Independent subprocess at the midpoint."""
import json
import os
from pathlib import Path
import subprocess
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from energy_data import raw,outcome
from site_native import keep

PINNED = (
    "READOUT_PROTOCOL.md","energy_data.py","energy_fit.py","energy_forecast.py",
    "room_data.py","site_data.py","readout_model.py","site_native.py","linear_native.py",
    "linear_build.json","trace_build.json","energy_views.json","energy_fit.json",
    "energy_select.json","energy_forecast.json","energy_streams.json",
    "energy_online.py","energy_agent.py","energy_verify.py",
)


def manifest():
    forecast = read(HERE/"energy_forecast.json")
    pins = {n:digest((HERE/n).read_bytes()) for n in PINNED}
    check((forecast["fit"],forecast["selection"],forecast["streams"])==
          tuple(pins["energy_"+n+".json"] for n in ("fit","select","streams")),"chain")
    check(forecast["winner"]==read(HERE/"energy_select.json")["winner"],"selection")
    return dict(pins=pins,eta=[1,2],discount=[15,16],halves=[196,196],
                library=read(HERE/"trace_build.json")["modules"]["trace_add"]["shared_sha256"])


def consume(lib,folder,streams,pin,origin,reveal):
    folder.mkdir(exist_ok=False)
    state = dict(next=0,parent=origin,loss=[0]*9,discount=[0]*9)
    checkpoints = [digest(encode(state))]
    mixed,outcomes = [],[]
    sizes = dict(actions=0,feedback=0,states=len(encode(state)),pipe_in=0,pipe_out=0)
    largest = 0
    check(len(streams)==392,"forecast length")
    for start,stop in ((0,196),(196,392)):
        command = [sys.executable,"-I","-B",str(HERE/"energy_agent.py"),str(folder.resolve()),
                   str(lib.resolve()),pin,origin,str(start),str(stop),checkpoints[-1]]
        with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              cwd=folder) as child:
            def receive():
                msg = child.stdout.readline(4096)
                sizes["pipe_out"] += len(msg)
                return json.loads(msg)

            def send(value):
                msg = encode(value)
                sizes["pipe_in"] += len(msg)
                child.stdin.write(msg)
                child.stdin.flush()

            try:
                for i in range(start,stop):
                    prior = digest(encode(state))
                    check(receive()==dict(ready=i,prior=prior) and
                          (folder/f"s{i:03d}").read_bytes()==encode(state),"cold state chain")
                    p = streams[i]
                    send(dict(i=i,p=p))
                    issue = receive()
                    data = (folder/f"p{i:03d}").read_bytes()
                    action = json.loads(data)
                    pred = action["mixed"]
                    check(issue==dict(issued=i,proof=digest(data)) and
                          data==encode(dict(i=i,prior=prior,p=p,mixed=pred)) and
                          len(pred)==3 and all(type(t)==int and 0<=t<=1<<22 for t in pred),
                          "prior prediction")
                    mixed.append(pred)
                    sizes["actions"] += len(data)
                    y = reveal(i)
                    outcomes.append(y)
                    receipt = dict(i=i,y=y,proof=digest(data))
                    keep(folder/f"r{i:03d}",encode(receipt))
                    sizes["feedback"] += len(encode(receipt))
                    send(receipt)
                    delta = [(a-y*(1<<22))**2 for a in p]
                    loss = [a+b for a,b in zip(state["loss"],delta,strict=True)]
                    discount = [a*15+b*16**(i+1) for a,b in zip(state["discount"],delta,strict=True)]
                    state = dict(next=i+1,parent=digest(encode(receipt)),loss=loss,discount=discount)
                    size = len(encode(state))
                    sizes["states"] += size
                    largest = max(largest,size)
                checkpoints.append(digest(encode(state)))
                check(receive()==dict(stopped=stop,prior=checkpoints[-1]) and
                      (folder/f"s{stop:03d}").read_bytes()==encode(state),"end")
                child.stdin.close()
                check(child.wait(timeout=20)==0 and child.stdout.read()==b"","predictor exit")
            except BaseException:
                child.kill()
                raise
    names = sorted(folder.iterdir())
    check(len(names)==392*3+1,"retained records")
    pins = [[p.name,digest(p.read_bytes())] for p in names]
    return dict(origin=origin,checkpoints=checkpoints,mixed=mixed,events=outcomes,
                retained_digest=digest(encode(pins)),sizes=sizes,largest_state=largest,
                records=len(names),native_updates=392*9,process_lengths=[196,196])


def run(archive,lib,folder):
    settings = manifest()
    check(settings==read(HERE/"energy_frozen.json"),"unfrozen source")
    predictions = read(HERE/"energy_streams.json")["p"]
    rows = raw(archive)
    return consume(Path(lib),Path(folder),predictions,settings["library"],digest(encode(settings)),
                   lambda i:outcome(rows,768+i))


if __name__=="__main__":
    result = manifest() if sys.argv[1:]==["freeze"] else run(*sys.argv[1:])
    sys.stdout.buffer.write(encode(result))
