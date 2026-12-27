"""24 authorized events at a time. No task, trial or target-teacher argument to a prediction."""
from struct import pack,unpack_from
from collections import Counter
from time import process_time_ns,perf_counter_ns
from ..student_teacher_crossfields.reader import require

LEVELS=("H","R")
MASKS=tuple(range(1,8))


def clock():
    return process_time_ns(),perf_counter_ns()


def stop(timing,stage,before):
    cpu,wall=clock()
    timing[stage+"_cpu"]+=cpu-before[0]
    timing[stage+"_wall"]+=wall-before[1]


def select(history,k):
    size=len(history)
    require(size>=k>0)
    return [history[(2*j+1)*size//(2*k)] for j in range(k)]


def schedule(available,mask):
    require(mask in MASKS)
    if min(map(len,available))<24:
        return []
    picked=[]
    for t,events in enumerate(available):
        if mask>>t&1:
            picked.extend(select(events,24//mask.bit_count()))
    require(len(picked)==len(set(picked))==24)
    return sorted(picked)


def encode(level,rows):
    require(level in LEVELS and len(rows) in (0,24))
    out=bytearray([len(rows)])
    for serial,(key,bit) in sorted(rows.items()):
        require(0<=serial<65536 and bit in (0,1))
        if level=="H":
            require(type(key) is int and 0<=key<1440)
            out.extend(pack("<HBH",serial,bit,key))
        else:
            require(type(key) is bytes and 0<len(key)<65536)
            out.extend(pack("<HBH",serial,bit,len(key)))
            out.extend(key)
    return bytes(out)


def decode(level,packet):
    require(level in LEVELS and len(packet)>0 and packet[0] in (0,24))
    pos=1
    out={}
    for _ in range(packet[0]):
        require(pos+5<=len(packet))
        serial,bit,key=unpack_from("<HBH",packet,pos)
        pos+=5
        require(bit in (0,1) and serial not in out)
        if level=="H":
            require(key<1440)
        else:
            require(key>0 and pos+key<=len(packet))
            key=packet[pos:pos+key]
            pos+=len(key)
        out[serial]=(key,bit)
    require(pos==len(packet))
    return out


def apply(tally,row,amount):
    key,positive=row
    previous=tally.get(key,(0,0))
    a=previous[0]+amount*positive
    b=previous[1]+amount*(1-positive)
    require(a>=0 and b>=0)
    if a+b:
        tally[key]=(a,b)
    else:
        del tally[key]


def from_scratch(rows):
    table={}
    for row in rows:
        apply(table,row,1)
    return table


def decision(table,key):
    yes,no=table.get(key,(0,0))
    return int(yes>0 and not no)+2*int(4*yes>no),int(yes+no>0)


class State:
    def __init__(self):
        self.data={}
        self.table={}
        self.cost=Counter()
        self.timing=Counter()
        self.audited=set()   # measurement only, never given to decision()

    def update(self,level,payload):
        start=clock()
        rows=decode(level,payload)
        stop(self.timing,"parse",start)
        start=clock()
        fresh=from_scratch(rows.values())
        stop(self.timing,"cold",start)
        start=clock()
        gone=self.data.keys()-rows.keys()
        new=rows.keys()-self.data.keys()
        for key in self.data.keys() & rows.keys():
            require(self.data[key]==rows[key])
        for item in gone:
            apply(self.table,self.data[item],-1)
        for item in new:
            apply(self.table,rows[item],1)
        self.data=rows
        stop(self.timing,"patch",start)
        require(self.table==fresh==from_scratch(reversed(rows.values())))
        self.audited.update(rows)
        self.cost.update(read=len(rows),snapshots=1,active=int(bool(rows)),added=len(new),removed=len(gone),
                         unchanged=len(rows)-len(new),body=len(payload))
        self.cost["unique"]=len(self.audited)
        self.cost["max_keys"]=max(len(fresh),self.cost["max_keys"])
        self.cost["max_body"]=max(len(payload),self.cost["max_body"])
        return fresh


def predict(models,query):
    actions=coverage=0
    i=0
    for level,key in zip(LEVELS,query,strict=True):
        for mask in MASKS:
            bits,hits=decision(models[level,mask],key)
            actions|=bits<<(2*i)
            coverage|=hits<<i
            i+=1
    return pack("<IH",actions,coverage)
