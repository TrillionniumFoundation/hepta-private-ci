"""Fit the tables once and publish label-free forecasts before scoring UCI 501."""
from bisect import bisect_right
from pathlib import Path
import struct
import sys

from room_data import check,digest,encode
from site_data import write
from lag_data import TRAIN,SIZE,stations
from lag_native import Native,P,MASK,NA

SHORT=(25,50,75,100,150)
FULL=(5,10,15,25,32,38,44,50,56,62,69,75,81,87,94,100,110,122,136,150,170,195,225,260,310,400)
S=tuple(1000*x for x in SHORT)
L=tuple(1000*x for x in FULL)
ARMS=("direction","clock","resolution","latest","coarse","persistence","half")
STATE=7+28+3*112


def selectors(previous,current,hour,native):
    lag=native.call("lag_code",previous,current)
    if current==NA:
        c,b,r=6,27,0
    else:
        c,b=bisect_right(S,current),bisect_right(L,current)
        low=0 if not b else L[b-1]
        high=L[b] if b<len(L) else 600000
        r=min(3,4*(current-low)//(high-low))
    return c,7+b,35+b*4+lag,147+b*4+hour//6,259+b*4+r


def words(state):
    return struct.pack("<"+"I"*STATE,*state)


def fit(values,native):
    state=[0]*STATE
    count=0
    last=NA
    for i in range(TRAIN-1):
        now=values[i]
        if values[i+1]!=NA:
            event=1+int(values[i+1]>=75000)
            keys=selectors(last,now,i%24,native)
            for key in keys:
                state[key]=native.call("niche_word",state[key],event)&MASK
            count+=1
        last=now
    for lo,hi in [(0,7),(7,35),(35,147),(147,259),(259,STATE)]:
        check(sum(w&65535 for w in state[lo:hi])==count,"count partition")
    return words(state),count


def forecast(state,last,now,hour,native):
    coarse,parent,*children=selectors(last,now,hour,native)
    def get(key):
        return struct.unpack_from("<I",state,4*key)[0]
    c=native.call("niche_word",get(coarse),0)>>32
    p=native.call("niche_word",get(parent),0)>>32
    estimates=[native.call("lag_shrink",get(k),p) for k in children]
    persistence=P//2 if now==NA else int(now>=75000)*P
    return (*estimates,p,c,persistence,P//2)


def predict(state,first,offset,observations,native):
    buf=bytearray()
    last=first
    for k,x in enumerate(observations):
        answers=forecast(state,last,x,(offset+k)%24,native)
        buf.extend(struct.pack("<7I",*answers))
        last=x
    return bytes(buf),last


def run(source,word,lag,dest):
    dest=Path(dest)
    dest.mkdir()
    records={}
    for name,signature,v in stations(source):
        native=Native(word,lag)
        state,count=fit(v[:TRAIN],native)
        f=dest/(name+".state")
        with f.open("xb") as out:
            out.write(state)
        check(len(state)==4*STATE,"layout")
        results,last=predict(f.read_bytes(),v[TRAIN-1],TRAIN,v[TRAIN:-1],native)
        check(len(results)==28*(SIZE-TRAIN-1) and f.read_bytes()==state,"frozen")
        with (dest/(name+".bin")).open("xb") as out:
            out.write(results)
        records[name]=dict(signature=signature,train=count,state=digest(state),
                           outputs=digest(results),native=native.report())
    record=dict(source=digest(Path(source).read_bytes()),arms=ARMS,records=records,
                starts=SIZE-TRAIN-1,train_hours=TRAIN,table_bytes=4*STATE)
    write(dest/"freeze.json",record)
    return record


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*sys.argv[1:])))
