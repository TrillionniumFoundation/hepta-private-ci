"""Fresh Reader subprocess for validation selection, next use or frozen comparisons."""
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import read
from site_native import Q,keep
from bikes_native import checked_batch,frame,load,pin
from readout_model import reference


def reader(mode,g,folder,entry,exe,abi,out):
    package = read(entry)
    destination = Path(out)
    destination.mkdir(exist_ok=False)
    g = int(g)
    check(g in (1,2) and mode in ("select","use","retain"),"stage")
    check(digest(Path(exe).read_bytes())==package["exe"],"Reader identity")
    ref = reference(abi)
    q,k = package["q"],package["k"]
    if mode=="select":
        parent,candidate = package["parent"],package["candidate"]
        choices = [parent] if candidate is None or parent==candidate else [parent,candidate]
        name = f"select{g}"
    else:
        choices = [package["selected"]]
        name = "select1" if mode=="retain" else f"use{g}"
    rows = load(folder,name)
    raw,reply,batch,records = checked_batch(exe,rows,choices,q,k)
    keep(destination/"request",raw)
    keep(destination/"return",reply)
    for row,record in zip(rows,records,strict=True):
        for model,score in zip(choices,record["scores"],strict=True):
            check(ref.forward_and_eligibility(frame(row,model,q,k))["score"]==score,"Reader parity")
    predictions = [item["scores"] for item in records]
    report = dict(stage=mode,g=g,entry=pin(package),request=digest(raw),
                  result=digest(reply),rows=len(rows),heads=batch["heads"],pred=pin(predictions),
                  scores=len(choices)*len(rows),macs=batch["macs"],encoder=batch["encoder"])
    if mode=="select":
        y = load(folder,name+"_labels")
        losses = [sum((r[j]-t*Q)**2 for r,t in zip(predictions,y,strict=True)) for j in range(len(choices))]
        choice = int(len(choices)==2 and losses[1]<losses[0])
        verdict = ("FailedNoCandidate" if candidate is None else "Adopt" if choice else "NoUpdate")
        report.update(loss_q48=losses,decision=verdict,chosen=choice,selected=choices[choice],
                      selected_head=batch["heads"][choice],parent=pin(parent),candidate=pin(candidate),
                      q=q,k=k,exe=package["exe"])
    else:
        check(batch["heads"]==[package["selected_head"]],"selected head readback")
        if mode=="retain":
            y = load(folder,"select1_labels")
            report["loss_q48"] = sum((p[0]-t*Q)**2 for p,t in zip(predictions,y,strict=True))
    keep(destination/"receipt.json",encode(report))
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(reader(*sys.argv[1:])))
