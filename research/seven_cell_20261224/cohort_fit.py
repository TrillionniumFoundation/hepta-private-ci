"""Leave-one-site-out donor tables and frozen predictions on four prespecified targets."""
import csv
from datetime import datetime
from decimal import Decimal,ROUND_FLOOR
import io
from pathlib import Path
import struct
import sys

from cohort_native import Rate
from crossing_native import Crossing
from crossing_fit import keys
from lag_data import BEGIN,H,TRAIN,SIZE,unwrap
from lag_native import P,MASK,NA
from room_data import check,digest,encode
from site_data import HERE,read,write

TARGETS={"SO2":50,"NO2":75,"CO":1000,"O3":100}
ARMS=("outside","direction","resolution","outside_parent","local","local_parent",
      "joint","outside32","one","persistence")
SIDE=112
SIZE_ROW=4*len(ARMS)


def unit(v,threshold):
    if v.strip() in ("","NA","NaN"):
        return NA
    x=Decimal(v)*75000/threshold
    check(x.is_finite() and 0<=x<NA,"normalized input")
    return int(x.to_integral_value(rounding=ROUND_FLOOR))


def panel(path):
    archive=path.read_bytes()
    fixed=read(HERE/"lag_freeze.json")
    check(digest(archive)==fixed["source"],"archive")
    stations={}
    for raw in unwrap(archive):
        series={target:[] for target in TARGETS}
        for j,r in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))):
            if not j:
                key=r["station"]
                check(key not in stations and key in fixed["records"] and
                      digest(raw)==fixed["records"][key]["signature"],"station")
            dt=datetime(*(int(r[z]) for z in ("year","month","day","hour")))
            check(dt==BEGIN+j*H and int(r["No"])==j+1 and r["station"]==key,"chronology")
            for target,t in TARGETS.items():
                series[target].append(unit(r[target],t))
        check(all(len(v)==SIZE for v in series.values()),"time range")
        stations[key]=series
    check(set(stations)==set(fixed["records"]),"sites")
    return stations


def bins(previous,current,i,native):
    _,_,turn,change,_,sub=keys(previous,current,i,1,native)
    return turn-35,change-147,sub-371


def train(v,native):
    counts=[0]*(3*SIDE)
    n=0
    for i,target in enumerate(v[1:],1):
        if target==NA:
            continue
        n+=1
        z=bins(v[i-2] if i>1 else NA,v[i-1],i-1,native)
        for j,g in enumerate(z):
            idx=SIDE*j+g
            counts[idx]=native.call("niche_word",counts[idx],1+int(target>=75000))&MASK
    for j in range(3):
        check(sum(x&65535 for x in counts[112*j:112*(j+1)])==n,"ledger")
    return struct.pack("<336I",*counts),n


def parents(counts,bits):
    mask=(1<<bits)-1
    row=[]
    for j in range(0,112,4):
        u=sum(counts[j:j+4])
        check(u==sum(counts[112+j:116+j])==sum(counts[224+j:228+j])
              and (u>>bits)<=(u&mask),"parent conservation")
        row.append(u)
    return row


def promote(z):
    return (z&65535)+((z>>16)<<32)


def save(path,payload):
    with path.open("xb") as f:
        f.write(payload)
    check(path.read_bytes()==payload,"readback")


def aggregate(folder,names,pins):
    counts=[]
    for name in names:
        raw=(folder/(name+".words")).read_bytes()
        check(digest(raw)==pins[name]["training_counts"],"pinned source")
        counts.append(struct.unpack("<336I",raw))
    total=[sum(promote(x) for x in col) for col in zip(*counts,strict=True)]
    parents(total,32)
    payload=struct.pack("<336Q",*total)
    save(folder/"aggregate.bin",payload)
    return digest(payload)


def classify(local,totals,single,api,rate):
    l=parents(local,16)
    a=parents(totals,32)
    o=parents(single,16)
    # In one station each parent has <=24863 eligible rows, hence no 16-bit carry.
    own=[api.call("niche_word",x,0)>>32 for x in l]
    other=[rate.call(t,w) for t,w in zip(a,l,strict=True)]
    joint=[rate.call(t,0) for t in a]
    one=[rate.call(promote(t),0) for t in o]
    exterior=[]
    for j,(t,w) in enumerate(zip(totals,local,strict=True)):
        p=rate.call(t,w)
        exterior.append(p if (t&MASK)>(w&65535) else other[(j%112)//4])
    cross=[]
    for j in range(SIDE):
        x,y=local[j],totals[j]
        u=single[j]
        f=j//4
        cross.append((exterior[j],other[f],api.call("lag_shrink",x,own[f]),own[f],
                      rate.call(y,0) if y&MASK else joint[f],
                      api.call("lag_shrink",x,exterior[j]),
                      rate.call(promote(u),0) if u&65535 else one[f]))
    return cross,exterior


def forecast(v,last,api,lookup):
    cross,other=lookup
    raw=bytearray()
    for i,x in enumerate(v,TRAIN):
        a,b,c=bins(last,x,i,api)
        h,*r=cross[a]
        keep=P//2 if x==NA else P*int(x>=75000)
        raw.extend(struct.pack("<10I",h,other[112+b],other[224+c],*r,keep))
        last=x
    return bytes(raw)


def run(source,word,lag,cross,cohort,dest):
    series=panel(source)
    names=sorted(series)
    dest.mkdir()
    rate=Rate(cohort)
    api=Crossing(word,lag,cross)
    records={}
    for target in TARGETS:
        folder=dest/target
        folder.mkdir()
        stats={}
        for name in names:
            raw,n=train(series[name][target][:TRAIN],api)
            save(folder/(name+".words"),raw)
            stats[name]=dict(training_counts=digest(raw),n=n)
        joint=aggregate(folder,names,stats)
        for j,name in enumerate(names):
            def words(key):
                data=(folder/(key+".words")).read_bytes()
                check(digest(data)==stats[key]["training_counts"],"training identity")
                return struct.unpack("<336I",data)
            merged=(folder/"aggregate.bin").read_bytes()
            check(digest(merged)==joint,"aggregation")
            lookup=classify(words(name),struct.unpack("<336Q",merged),
                            words(names[(j+1)%12]),api,rate)
            values=series[name][target]
            raw=forecast(values[TRAIN:-1],values[TRAIN-1],api,lookup)
            check(len(raw)==SIZE_ROW*(SIZE-TRAIN-1),"all starting hours")
            save(folder/(name+".bin"),raw)
            stats[name]["forecast"]=digest(raw)
        records[target]=dict(records=stats,aggregate=joint)
    results=dict(source=digest(source.read_bytes()),thresholds=TARGETS,arms=ARMS,records=records,
                 native=api.report(),cohort=rate.report(),rows=48*(SIZE-TRAIN-1))
    write(dest/"cohort_freeze.json",results)
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
