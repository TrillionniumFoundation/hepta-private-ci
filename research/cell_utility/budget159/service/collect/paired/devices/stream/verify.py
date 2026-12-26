"""Compare every emitted byte against the reference experiment and rebuild storage costs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from .stream import (ALL,USE,check,request,step,saved,decode,encode,device,prefix,
                     body,state_bytes)

HERE=Path(__file__).resolve().parent


def verify():
    previous=[]
    baseline=HERE.parent
    seeds=[(baseline/(s+".txt")).read_text().strip() for s in ("source","future")]
    training=json.loads((baseline/"training.json").read_text())["waves"]
    uses=json.loads((baseline/"receipts.json").read_text())
    prior=sum(sum(side) for round_ in uses["sizes"] for side in round_)
    rows=json.loads((HERE/"exchange.json").read_text())
    check(len(rows)==6 and len(training)==5)
    result=[]
    total=raw=storage=peak=0
    states=[None]*5
    with TemporaryDirectory() as folder:
        roots=[Path(folder)/str(i) for i in ALL]
        for i,p in enumerate(roots):
            p.mkdir(mode=0o700)
            (p/"owner").write_text("paired-v1-"+str(i))
        for t,row in enumerate(rows):
            n_in=n_out=binary=rd=wr=0
            check(len(row["in"])==len(row["out"])==5)
            for i in ALL:
                msg=(request(t,i,seed=seeds[int(t==5)]) if t in (0,5) else request(t,i,previous))
                check(msg==row["in"][i])
                if t:
                    rd+=len(saved(states[i]))
                    check(saved(states[i])==(roots[i]/str(t)).read_bytes())
                reply,states[i]=step(msg,i,t,states[i])
                check(device(roots[i],i,t,msg)==reply==row["out"][i])
                if t<5:
                    n=len(saved(states[i]))
                    peak=max(peak,n)
                    wr+=n
                    value=training[t][i]
                    expect=prefix(t,i)+state_bytes(value["state"])
                    if t<4:
                        expect+=body(value["packet"][3],True)
                    else:
                        d=(i+1)%5
                        history=states[i][3]
                        check(len(history)==4 and all(
                            [r[2] for r in packets]==[k for k in ALL if k!=d]
                            for packets in history))
                else:
                    value=uses["receipts"][i]
                    check(value["without"]==(i+1)%5 and not roots[i].exists())
                    expect=prefix(t,i)+bytes([value["without"]])+b"".join(
                        USE.pack(*decision) for decision in value["decisions"])
                check(encode(expect)==reply)
                n_in+=len(msg)
                n_out+=len(reply)+1
                binary+=len(decode(msg))+len(decode(reply))
            result.append(dict(inputs=n_in,outputs=n_out,read=rd,write=wr,
                               binary=binary,controller_ms=row["ms"]))
            total+=n_in+n_out
            storage+=rd+wr
            raw+=binary
            previous=row["out"]
    check(sum(r["read"] for r in result)==sum(r["write"] for r in result))
    return dict(rounds=result,old_bytes=prior,current_bytes=total,saved=prior-total,
                binary_bytes=raw,checkpoint_io=storage,largest_checkpoint=peak)


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,indent=2))
