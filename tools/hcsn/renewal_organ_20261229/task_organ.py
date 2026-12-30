"""Self-contained offline text -> draft -> transport. Included in task_build.
The executable has no remote endpoint or real service. Caller supplies alternating
USER, SYSTEM, USER... strings. The example calendar takes an explicit local date.
"""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import warnings

import argument_field as field
import argument_state
import confirm_read
import task_frames as frame
import role_stream as rs

check=frame.check
ROOT=Path(__file__).resolve().parent
EXAMPLE=[
    "What is the weather tomorrow?", "Which city?", "Denver.",
    "Which city?", "Actually, change the city to Miami.",
    "Anything else?", "Book a table at Pine Cafe in Seattle at 7 pm.",
    "Shall I book a table at Pine Cafe in Seattle at 7 pm for 3?", "Yes, please.",
    "Anything else?", "Play the song Glass Moon.",
    "Shall I play the song Glass Moon in the Kitchen?", "Yes.",
    "Shall I play the song Glass Moon in the Kitchen?", "Yes.",
    "Shall I play the song Glass Moon in the Kitchen?", "No."]


def transmit(engine,records,start):
    check(0<len(records)<=96,"transport batch")
    order=[]
    wires=[]
    for i,obj in enumerate(records,start):
        rows=frame.frames(i,obj)
        order.append((i,len(rows),sha256(frame.encode(obj)).digest()))
        wires.extend(rows)
    check(len(wires)<=192,"frame budget")
    data,proof=rs.transfer(engine,wires)
    check(len(data)==proof["resumed"]==len(wires),"carrier size")
    out=[]
    cursor=0
    for i,n,digest in order:
        out.append(frame.restore(i,data[cursor:cursor+n],digest))
        cursor+=n
    check(bytes.fromhex(proof["latent_symbols"]) and cursor==len(data),"frame schedule")
    return out,proof


def process(engine,dialogue,anchor):
    check(type(dialogue)==list and len(dialogue)%2==1 and 1<=len(dialogue)<=31 and
          all(type(m)==str and 0<len(m)<=220 and m.strip() and m.isprintable() for m in dialogue),
          "supply one to sixteen printable user strings alternating with system messages")
    events=[dict(service="Local",method="SYSTEM" if i%2 else "USER",parameters={"text":s})
            for i,s in enumerate(dialogue)]
    recovered,rx=transmit(engine,events,1)
    # The rest of the computation only receives decoded records, not input strings.
    return infer(engine,recovered,anchor,rx)


def infer(engine,events,anchor,rx):
    check(type(anchor)==date,"explicit calendar required")
    for i,event in enumerate(events):
        check(event['service']=='Local' and event['method']==('USER' if i%2==0 else 'SYSTEM')
              and set(event["parameters"])=={"text"},"role order")
    text=[v["parameters"]["text"] for v in events]
    lexical,names,priority=rs.project(engine,text[::2])
    latent,hidden=rs.transfer(engine,lexical)
    check(len(latent)==len(text[::2]) and hidden["resumed"]==len(latent),"partial state")
    labels=rs.read(engine,latent,priority)
    st=argument_state.DraftState(engine)
    notes=[]
    outbound=[]
    seen=set()
    for i,(_,pred) in enumerate(labels):
        line,prev=text[2*i],text[2*i-1] if i else ""
        item=st.step(line,pred[2],prev)
        source="memory"
        phase=st.status
        if item is None:
            source="confirmation"
            item=confirm_read.propose(prev,line,engine)
        adjusted=field.apply(item,engine,0,True,anchor)
        entry=dict(turn=i+1,role=rs.NARROW[pred[2]],phase=phase,permission=False)
        if adjusted:
            key=sha256(frame.encode(adjusted)).digest()
            if key in seen:
                entry["result"]="duplicate"
            else:
                seen.add(key)
                outbound.append(adjusted)
                entry.update(result="draft",source=source,index=len(outbound)-1)
        else:
            entry["result"]="abstain"
        notes.append(entry)
    check(len(notes)==len(text[::2]),"partial coverage")
    if outbound:
        recovered,tx=transmit(engine,outbound,1024)
    else:
        recovered,tx=[],None
    return dict(calendar=anchor.isoformat(),engine=engine.backend,steps=engine.calls,turns=notes,
                drafts=recovered,proof=dict(input=rx,role=hidden,output=tx),
                actions=0,production_admission=False)


def main():
    p=argparse.ArgumentParser(description="Offline local drafts. Supply English test dialogue in alternating turns.")
    p.add_argument("line",nargs="*")
    p.add_argument("--date",type=date.fromisoformat)
    args=p.parse_args()
    if args.line and args.date is None:
        p.error("custom dialogue requires --date YYYY-MM-DD")
    warnings.simplefilter("error",RuntimeWarning)
    rs.verify()
    print(json.dumps(process(rs.cell.h.CarryAssembly(),args.line or EXAMPLE,args.date or date(2026,12,30)),
                     indent=2,sort_keys=True,ensure_ascii=False))

if __name__=="__main__":
    main()
