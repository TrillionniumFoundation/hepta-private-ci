"""Carry the predicted intent across USER turns with positive affine HIA neurons.

Inputs are text, the dialogue-start bit and an already sealed prediction stream.
No service, hidden state label or system response is used during prediction.
"""
from pathlib import Path
import re
import json
import argparse
from hashlib import sha256
import hia_q38 as h

Q,S=h.Q,h.S
ZERO=(0,)*20
WIDTHS=(7,64)
# Rows are (u,v,1-u-v,w,1-w) in thirty-seconds. u retains the previous boundary;
# v couples that boundary to the previous ready variable, w retains readiness.
TRANSFERS={"start":(0,0,32,0,32),"signal":(4,4,24,8,24),
           "request":(6,4,22,10,22),"weak":(28,3,1,28,4)}
REQUEST=re.compile(r"\b(?:i(?: d| would)? (?:need|want|like|wish|am looking)|i m looking|"
                   r"can you|could you|will you|help me|please find|please get|please book|"
                   r"how about|what about|check for|find me|show me|"
                   r"book me|set (?:an|a)|make (?:a|an)|reserve (?:a|an)|are there any)\b")
DOMAINS=re.compile(r"\b(?:alarms?|trains?|buses|bus|weather|temperature|restaurants?|"
                   r"tables?|flights?|hotels?|taxis?|cabs?|rides?|cars?|attractions?|"
                   r"events?|concerts?|movies?|films?|shows?|songs?|music|tickets?|"
                   r"appointment|apartment|balance|rental|place to eat)\b")
NEWWAY=re.compile(r"\b(?:instead|different|change|another|now|also|next|else)\b")
VETO=re.compile(r"\b(?:same|that|those|this|it|one of them|that one)\b")
ARMS=("current","previous","initial","strong_latch","request_latch","uncoupled","coupled")


def check(ok,key):
    if not ok:
        raise ValueError(key)


def request(line):
    s=' '.join(re.findall(r"[a-z0-9]+",line.lower()))
    return bool(DOMAINS.search(s) and (REQUEST.search(s) or NEWWAY.search(s)) and not VETO.search(s))


def step(engine,old,indices,modes,decouple=False):
    # In the uncoupled control v is transferred to u (same total prior mass).
    hot={indices[0],7+indices[1]}
    output=[]
    for pos in range(0,71,10):
        previous=old[pos//10] if old else ((0,)*20,ZERO)
        block=[]
        for j in range(pos,pos+10):
            u,v,t,w,z=TRANSFERS[modes[int(j>=7)]]
            if decouple:
                u,v=u+v,0
            check(u+v+t==w+z==32 and min(u,v,t,w,z)>=0,"time coefficients")
            i=j-pos
            gain=S//32
            block.append((i,i+10,u*gain,v*gain,t*gain if j in hot else 0))
        for j in range(pos,pos+10):
            _,_,_,w,z=TRANSFERS[modes[int(j>=7)]]
            i=j-pos
            block.append((i+10,i+10,w*gain,0,z*gain if j in hot else 0))
        x,r=previous
        y,c=engine.step(x+(0,)*12,block,r)
        check(all(y[k]*S+c[k]==a*x[i]+b*x[j]+d*Q+r[k]
                  for k,(i,j,a,b,d) in enumerate(block)),"HIA identity")
        output.append((y,c))
    scores=[v for y,_ in output for v in y[:10]][:71]
    return output,(max(range(7),key=scores.__getitem__),
                   max(range(64),key=lambda i:scores[7+i]))


def run(engine,observations):
    old=control=None
    initial=previous=strong_latch=request_latch=None
    for first,line,row in observations:
        check(len(row)==10 and all(isinstance(x,int) for x in row),"frozen predictions")
        current=(row[2],row[9])
        strong=(row[3]==1,row[7]==1 and row[6]==row[9])
        if first:
            old=control=None
            initial=previous=strong_latch=request_latch=current
        check(previous is not None,"missing first")
        ask=request(line)
        mode=tuple("start" if first else "signal" if good else "request" if ask else "weak"
                   for good in strong)
        last=tuple(v if good else p for v,p,good in zip(current,previous,strong))
        strong_latch=tuple(v if good else p for v,p,good in zip(current,strong_latch,strong))
        request_latch=tuple(v if good or ask else p for v,p,good in zip(current,request_latch,strong))
        old,choice=step(engine,old,current,mode)
        control,alt=step(engine,control,current,mode,True)
        if first:
            check(current==choice==alt,"state leakage")
        result=(current,last,initial,strong_latch,request_latch,alt,choice)
        previous=current
        yield tuple(o for pair in result for o in pair)


def main(data,seal,output):
    import dialogue_dev_score as api
    raw=(seal/"predictions.json").read_bytes()
    predictions=api.predictions(raw,json.loads((seal/"seal.json").read_text()),
                                ["%03d"%i for i in range(1,21)])
    listing=api.metadata()[1]
    e=h.CarryNative()
    receipt={}
    for path,oid,size in api.plan(listing):
        k=Path(path).stem[-3:]
        digest,words=predictions[k]
        events=list(api.input_stream((data/path).read_bytes(),(path,oid,size),listing))
        check(sha256("".join(x for x,_,_ in events).encode()).hexdigest()==digest and
              len(words)==10*len(events),"order")
        cases=((first,text,words[i*10:(i+1)*10]) for i,(_,first,text) in enumerate(events))
        stream=bytes(x for row in run(e,cases) for x in row)
        receipt[k]={"uids":digest,"rows":stream.hex()}
    output.mkdir()
    encoded=(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
    (output/"predictions.json").write_bytes(encoded)
    summary=dict(arms=ARMS,digest=sha256(encoded).hexdigest(),sha256=sha256(encoded).hexdigest(),
        files=len(receipt),rows=e.calls//16,authority=False,base=sha256(raw).hexdigest(),
        transfer=TRANSFERS,calls=e.calls,source=sha256(Path(__file__).read_bytes()).hexdigest(),
        service_execution=False)
    (output/"seal.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("corpus",type=Path)
    ap.add_argument("seal",type=Path)
    ap.add_argument("output",type=Path)
    a=ap.parse_args()
    main(a.corpus,a.seal,a.output)
