"""Run original rejected heads, preserving all original decisions and records."""
from pathlib import Path
import sys
import time

from room_data import check,digest,encode
from site_data import HERE,read,write
from site_native import keep
from bikes_native import checked_batch,frame,load,pin
from bikes_assess import predictions
from readout_model import reference


def run(units,exe,abi,folder,locked,freeze,destination):
    dst = Path(destination)
    dst.mkdir()
    meta,rows,_ = predictions(Path(locked),freeze)
    data = load(folder,"future")
    check(pin(data)==meta["inputs"] and digest(Path(exe).read_bytes())==
          read(HERE/"bikes_frozen.json")["exe"],"identity")
    oracle = reference(abi)
    records = []
    start = time.monotonic_ns()
    for r in rows[8:]:
        unit = r["unit"]
        root = Path(units)/f"unit{unit:02d}"
        check(pin(read(root/"terminal.json"))==r["terminal"],"unit")
        pair = []
        for g,e in enumerate(r["events"],1):
            slot = root/f"g{g}"
            entrants = read(slot/"entrants.json")
            receipt = read(slot/"selection/receipt.json")
            proposal = entrants["candidate"]
            check(e["decision"]==receipt["decision"]=="NoUpdate" and pin(receipt)==e["receipt"] and
                  pin(entrants)==receipt["entry"] and proposal is not None and
                  pin(proposal)==e["candidate"] and entrants["parent"]==r["models"][g-1] and
                  receipt["selected"]==r["models"][g] and receipt["chosen"]==0 and
                  entrants["q"]==r["q"] and entrants["k"]==r["k"],"rejected entrant")
            pair.append((proposal,receipt["heads"][1]))
        models,heads=map(list,zip(*pair,strict=True))
        scores = []
        calls=[]
        for n in (0,175):
            part = data[n:n+175]
            raw,reply,batch,obs = checked_batch(exe,part,models,r["q"],r["k"])
            check(batch["heads"]==heads,"reader head")
            keep(dst/f"unit{unit:02d}-{n}-request",raw)
            keep(dst/f"unit{unit:02d}-{n}-return",reply)
            calls.append([digest(raw),digest(reply)])
            for row,example in zip(part,obs,strict=True):
                values = [oracle.forward_and_eligibility(frame(row,m,r["q"],r["k"]))["score"]
                          for m in models]
                check(example["scores"]==values,"rejected prediction")
                scores.append(values)
        write(dst/f"unit{unit:02d}-scores.json",scores)
        records.append(dict(unit=unit,models=models,heads=heads,calls=calls,scores=pin(scores)))
    files={}
    for i in range(2):
        name=f"bikes_proposals{i}.json"
        block=records[24*i:24*i+24]
        write(dst/name,block)
        files[name]=pin(block)
        print(name,len(encode(block)),flush=True)
    check(len(records)==48 and digest(Path(exe).read_bytes())==read(HERE/"bikes_frozen.json")["exe"],
          "coverage")
    report=dict(parent=freeze,source=digest((HERE/"bikes_shadow.py").read_bytes()),files=files,
                elapsed_ns=time.monotonic_ns()-start,forwards=48*350,scores=96*350)
    write(dst/"bikes_shadow.json",report)
    print("ready",pin(report),flush=True)


if __name__=="__main__":
    run(*sys.argv[1:])
