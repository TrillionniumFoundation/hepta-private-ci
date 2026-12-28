"""Fixed two-menu development and test panels. Only full agreements become examples."""
from dataclasses import dataclass
import numpy as np

from clinc_observe import IMAGES,SIZE,VERSION as OBS,validate_record
from clinc_panel import CAL,IDENTITY,SIZES,TRAIN,VALID
from massive_cell import demonstrations
from massive_data import FRONT,META,N,ROOT,checked,dataset,unpack
from massive_encoder import VERSION
from massive_fifth import F,T,V
from massive_panel import digest,order,require
from massive_prior import external,matrix
from massive_sixth import G

A="374f19ca707bc93b78ebb6cb21e26b907fe159f663d6a705d9e780ef07614c38"
B="e802ac948047c2b7f3bea6adc6a0b92abbe36be04555bdc84ee27a02a57e9f27"
BLOCK="4a4fd9b13f809c35d5be4164148208ac75fa98bea944314892aaafc5f0720fe7"


@dataclass(frozen=True)
class Menu:
    name:str
    x:np.ndarray
    y:np.ndarray
    p:np.ndarray
    peers:np.ndarray
    sources:np.ndarray
    dev:np.ndarray
    truth:np.ndarray
    meta:dict

    def examples(self):
        ids=np.flatnonzero(self.sources)
        require(((self.y[ids]>=0)&(self.y[ids]<self.p.shape[1])).all() and
                np.all(self.y[self.sources==0]==-1),"only observed successes")
        return self.x[ids],self.y[ids],self.p


def first():
    task,bank=dataset()
    d=external(task)
    seen=demonstrations(task,bank)["center"]
    return Menu("A",d.x[:N],seen.actions,d.p,seen.peers,seen.supporters,
                d.x[N:FRONT],task.action[N:FRONT],dict(total=114))


def sixth():
    task,_=dataset()
    doc=checked(ROOT/"massive_h.json",A)
    sample=doc["sixth"]
    require(doc["prior"]==G and doc["encoder"]==VERSION and digest(sample)==BLOCK,"sixth")
    known={str(v[1]) for v in task.examples}
    for k,name,pin in (("v","second",V),("t","third",T),("f","fourth",F),("g","fifth",G)):
        earlier=checked(ROOT/("massive_"+k+".json"),pin)[name]["selection"]
        known.update(str(i) for i,a in earlier)
    ids=[str(i) for i,a in sample["selection"]]
    require(len(set(ids))==len(ids)==290 and sorted(ids,key=order)==ids
            and known.isdisjoint(ids),"disjoint")
    raw=unpack(ROOT,"massive_h_features",doc["features"],(2900,63),"i1",True)
    y=np.repeat([a for i,a in sample["selection"]],10)
    clean=np.array([x=="0" for x in sample["normalized"]])
    require(len(clean)==2900 and clean.sum()==2852,"A overlaps")
    return matrix(raw),y,clean


def receive(k,packet,owners):
    meta=packet["metadata"]
    source=checked(ROOT/f"massive_{k}.json",META[k])["source"]
    require(meta["schema"]==OBS and meta["panel"]==IDENTITY and meta["key"]==k
            and meta["engine"]==IMAGES["biased.so" if k=="m" else "implementation/engine.so"]
            and meta["checkpoint"]==source and meta["calibration_calls"]==11*CAL
            and [len(v) for v in meta["offsets"]]==[10]+[15]*10
            and all(group[0]==0 and all(type(w) is int for w in group)
                    for group in meta["offsets"]),"observation manifest")
    head=digest(meta)
    answers=np.full(TRAIN,-1,int)
    total=0
    for i,(events,ns) in enumerate(packet["rows"]):
        row=dict(index=i,parent=head,events=events,duration=ns)
        head=validate_record(row,i,head,owners)
        for r,s,a in events:
            answers[r]=a
        total+=ns
    require(len(packet["rows"])*SIZE==TRAIN and head==packet["head"] and
            (answers>=0).all(),"sealed")
    return answers,total


def public():
    data=checked(ROOT/"clinc_inputs.json",B)
    d=data["manifest"]
    require(data["encoder"]==VERSION and digest(d)==IDENTITY,"CLINC150")
    codes=unpack(ROOT,"clinc_x",data["features"],(sum(SIZES)+150,63),"i1",True)
    require(np.max(abs(codes.astype(int)))<=124,"CLINC coordinates")
    return d,codes


def second(pins):
    d,codes=public()
    owner=np.array(d["owners"])
    ids=np.array(d["labels"][0])
    targets=np.full(TRAIN,-1,int)
    flags=np.zeros(TRAIN,int)
    stats={}
    for j,k in enumerate("sqm"):
        packet=checked(ROOT/("clinc_"+k+".json"),pins[k])
        a,ns=receive(k,packet,d["owners"])
        complete=a==ids
        prefix=owner[a]==owner[ids]
        require(not np.any(complete&~prefix),"service")
        new=complete&(flags==0)
        require(np.all((targets[complete]==-1)|(targets[complete]==a[complete])),"disagreement")
        targets[complete]=a[complete]
        flags[complete]|=1<<j
        stats[k]=dict(head=packet["head"],complete=int(complete.sum()),new=int(new.sum()),
                      prefix=int((prefix&~complete).sum()),reject=int((~prefix).sum()),observed_ns=ns,
                      forward=2*TRAIN,offset=11*CAL)
    names=codes[-150:].astype(float)
    norms=np.linalg.norm(names,axis=1)
    require((norms>0).all(),"action directions")
    p=np.vstack([(names/(4*norms[:,None])).T,np.zeros(150)])
    peers=1<<(np.arange(TRAIN)%4)
    return Menu("B",matrix(codes[:TRAIN]),targets,p,peers,flags,matrix(codes[TRAIN:TRAIN+VALID]),
                np.array(d["labels"][1]),dict(models=stats,total=int((flags>0).sum())))


def second_test():
    d,codes=public()
    return (matrix(codes[TRAIN+VALID:-150]),np.array(d["labels"][2]),
            np.array([s=="0" for s in d["earlier"][2]]),np.array(d["owners"]),d["domains"])
