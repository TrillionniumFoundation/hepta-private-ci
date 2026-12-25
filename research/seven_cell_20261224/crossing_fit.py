"""Freeze next-hour forecasts without scoring. No features from a different station."""
from bisect import bisect_right
import csv
from datetime import datetime
import io
from pathlib import Path
import struct
import sys

from crossing_native import Crossing
from lag_data import BEGIN,H,TRAIN,SIZE,unwrap,value
from lag_native import NA,MASK,P
from lag_predict import S,L
from room_data import check,digest,encode
from site_data import HERE,read,write

ARMS=("crossing","direction","clock","resolution","latest","coarse",
      "persistence","half","extrapolate")
TARGETS=(("PM2.5",1),("PM10",2))
WORDS=7+28+4*112
STRIDE=4*len(ARMS)


def data(source):
    frozen=read(HERE/"lag_freeze.json")
    archive=Path(source).read_bytes()
    check(digest(archive)==frozen["source"],"same archive")
    seen=set()
    for raw in unwrap(archive):
        values=[[],[]]
        for i,line in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))):
            if i==0:
                name=line["station"]
                check(name in frozen["records"] and name not in seen and
                      digest(raw)==frozen["records"][name]["signature"],"same station")
            now=datetime(*(int(line[k]) for k in ("year","month","day","hour")))
            check(line["station"]==name and now==BEGIN+i*H and int(line["No"])==i+1,"calendar")
            for j,(column,_) in enumerate(TARGETS):
                values[j].append(value(line[column]))
        check(len(values[0])==len(values[1])==SIZE,"no truncation")
        seen.add(name)
        for (_,scale),v in zip(TARGETS,values,strict=True):
            yield name,scale,v
    check(seen==set(frozen["records"]),"station panel")


def keys(last,now,i,scale,api):
    if now==NA:
        coarse,b,sub=6,27,0
    else:
        levels=tuple(x*scale for x in L)
        coarse=bisect_right(tuple(x*scale for x in S),now)
        b=bisect_right(levels,now)
        lo=((0,)+levels)[b]
        hi=(levels+(600000*scale,))[b]
        sub=min(3,4*(now-lo)//(hi-lo))
    j=35+4*b
    return (coarse,7+b,j+api.group(last,now,75000*scale),
            112+j+api.call("lag_code",last,now),224+j+i%24//6,336+j+sub)


def fit(values,scale,api):
    state=[0]*WORDS
    observed=0
    for i in range(len(values)-1):
        if values[i+1]==NA:
            continue
        observed+=1
        answer=1+int(values[i+1]>=75000*scale)
        for key in keys(values[i-1] if i else NA,values[i],i,scale,api):
            state[key]=api.call("niche_word",state[key],answer)&MASK
    for start,end in [(0,7),(7,35)]+[(35+112*j,147+112*j) for j in range(4)]:
        check(sum(x&65535 for x in state[start:end])==observed,"training denominator")
    return struct.pack("<%dI"%WORDS,*state),observed


def forecast(state,last,v,start,scale,api):
    words=struct.unpack("<%dI"%WORDS,state)
    result=bytearray()
    legacy=bytearray()
    for i,x in enumerate(v,start):
        c,b,*children=keys(last,x,i,scale,api)
        parent=api.call("niche_word",words[b],0)>>32
        coarse=api.call("niche_word",words[c],0)>>32
        probs=tuple(api.call("lag_shrink",words[j],parent) for j in children)
        persist=P//2 if x==NA else int(x>=75000*scale)*P
        extrapolate=persist if last==NA or x==NA else int(2*x-last>=75000*scale)*P
        row=(*probs,parent,coarse,persist,P//2,extrapolate)
        legacy.extend(struct.pack("<7I",*row[1:8]))
        result.extend(struct.pack("<9I",*row))
        last=x
    return bytes(result),digest(legacy)


def run(source,word,lag,crossing,dest):
    dest=Path(dest)
    dest.mkdir()
    records={}
    original=read(HERE/"lag_freeze.json")
    for name,scale,values in data(source):
        label=f"{name}_{scale}"
        api=Crossing(word,lag,crossing)
        state,n=fit(values[:TRAIN],scale,api)
        w=dest/(label+".state")
        with w.open("xb") as f:
            f.write(state)
        outputs,prior=forecast(w.read_bytes(),values[TRAIN-1],values[TRAIN:-1],TRAIN,scale,api)
        check(w.read_bytes()==state and len(outputs)==(SIZE-TRAIN-1)*STRIDE,"frozen counts")
        if scale==1:
            check(prior==original["records"][name]["outputs"],"legacy probabilities")
        with (dest/(label+".bin")).open("xb") as f:
            f.write(outputs)
        records[label]=dict(train=n,state=digest(state),outputs=digest(outputs),native=api.report())
    record=dict(source=original["source"],records=records,arms=ARMS,
                targets=TARGETS,starts=SIZE-TRAIN-1,table_bytes=4*WORDS,
                per_specialist_with_parent_bytes=4*(28+112))
    write(dest/"crossing_freeze.json",record)
    return record


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*sys.argv[1:])))
