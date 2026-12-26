"""Independent monthly reconstruction from raw public objects, with no fitted code imports."""
from collections import defaultdict
from fractions import Fraction as Q
from hashlib import sha1,sha256
from pathlib import Path
import csv
import json
import struct
import subprocess
import sys

SOURCE="6c1067e5a57161249b17289a565178dc7a3fb3ca"
FIT="64211b766cf2b85da47c915b4343d8da77d6c7e98b4c3229cce3796fc3f118dc"
SCORE="f51a48117bcb58fca1a2dfbcb03bc0927dfbec7d1507248d997c1593581ae96f"
N=48000
HERE=Path(__file__).resolve().parent
ARMS="before after half paid always skip season linear free four phase pooled".split()
REC=struct.Struct("<iIBQ")
HEAD=struct.Struct("<4B3HBii")


def require(x):
    if not x:
        raise ValueError("monthly replay")


def pin(b):
    return sha256(b).hexdigest()


def source(repo,part,key):
    base=["git","-C",str(repo)]
    name=SOURCE+":Dataset/"+part+"/Monthly-"+part.lower()+".csv"
    require(subprocess.check_output([*base,"rev-parse",name]).decode().strip()==key)
    size=int(subprocess.check_output([*base,"cat-file","-s",key]))
    proof=sha1(f"blob {size}\0".encode())
    def lines(stream):
        for line in stream:
            proof.update(line)
            yield line.decode("utf-8-sig")
    count=0
    with subprocess.Popen([*base,"show",name],stdout=subprocess.PIPE) as git:
        raw=csv.reader(lines(git.stdout))
        next(raw)
        for count,record in enumerate(raw,1):
            require(record[0]==f"M{count}")
            fields=[v for v in record[1:] if v]
            if part=="Train":
                width=max(k for k in range(40,161,12) if k<=len(fields))
            else:
                width=18
                require(len(fields)==width)
            yield tuple(round(Q(v)*10**6) for v in fields[-width:])
    require(git.returncode==0 and count==N and proof.hexdigest()==key)


def route(labels,t):
    span=sum(map(len,labels))
    section=labels[t%12]
    overall=sum(map(sum,labels))
    # Compare numerator with -36 * (m+4) after clearing the global denominator.
    return (3*int((sum(section)+36*(len(section)+4))*span+4*overall>0),
            3*int(overall>0),3*int(sum(section)>0))


def best(loss):
    return loss.index(min(loss))


def risks(x,t,den):
    y=x[t+1]
    linear=x[t-1]+2*(x[t-1]-x[t-2])
    return tuple(min(1024,256*12*(s-y)**2//den) for s in (x[t-1],x[t-11],linear,x[t]))


def recover(history):
    n=len(history)
    c=(n-16)//12
    years=max(1,c//3)
    cut=n-2-years*12
    scale=sum((history[i+1]-history[i])**2 for i in range(12)) or 12*10**12
    # The last train value is never an input to this function's loss terms.
    credit=[[] for _ in range(12)]
    for t in range(13,cut-1):
        old,_,_,bought=risks(history,t,scale)
        credit[t%12].append(old-bought-64)
    freeze=[route(credit,r)[0] for r in range(12)]
    costs=[]
    for i in range(years):
        values=[0]*5
        for t in range(cut+12*i,cut+12*i+12):
            loss=risks(history,t,scale)
            credit[t%12].append(loss[0]-loss[3]-64)
            for r in range(4):
                values[r]+=loss[r]+64*int(r==3)
            chosen=freeze[t%12]
            values[4]+=loss[chosen]+64*int(chosen==3)
        costs.append(values)
    total=list(map(sum,zip(*costs)))
    # Work entirely in positive costs. No use of any HIA selection field.
    cheap=best(total[:3])
    combined=best(total[:4])
    hold=total[cheap]
    withheld=0
    for piece in costs:
        alt=best([total[j]-piece[j] for j in range(3)])
        require(piece[alt]>=piece[cheap])
        withheld+=piece[alt]
    chosen=total[4]
    mask=int(chosen<hold)+2*int(chosen*2<hold+withheld)+4*int(chosen<withheld)
    signals=[route(credit,t) for t in range(n-1,n+11)]
    bits=[sum((a>0)<<j for j,a in enumerate(path)) for path in zip(*signals)]
    amount=sum(int(item[0]>0) for item in signals+signals[:6])
    fields=(years,cheap,combined,mask,*bits,amount,hold-chosen,withheld-hold)
    state=[(sum(s)+1088*c)*128+c for s in credit]
    return fields,signals+signals[:6],scale,state


def annotate(series,scale,decisions,head):
    n=len(series)-18
    losses=[0]*len(ARMS)
    codes=[0]*len(ARMS)
    purchases=[0]*len(ARMS)
    cheap,four,mask=head[1:4]
    for j,(take,global_only,local_only) in enumerate(decisions):
        loss=risks(series,n-1+j,scale)
        paths=(take if mask&1 else cheap,take if mask&4 else cheap,take if mask&2 else cheap,
               take,3,0,1,2,cheap,four,local_only,global_only)
        for a,r in enumerate(paths):
            losses[a]+=loss[r]
            codes[a]+=r<<(j*2)
            purchases[a]+=int(r==3)
    return [REC.pack(losses[5]-v-64*p,v,p,k) for v,p,k in zip(losses,purchases,codes,strict=True)]


def extract(file,key):
    raw=file.read_bytes()
    require(pin(raw)==key)
    return raw


def audit(repo,work,score,fake):
    lock=json.loads(extract(HERE/"month_lock.json",FIT))
    report=json.loads(extract(HERE/"month_score.json",SCORE))
    substitute=json.loads((HERE/"month_synthetic.json").read_bytes())
    heads=extract(work/"heads.bin",lock["models"])
    states=extract(work/"states.bin",lock["states"])
    quotas=extract(work/"controls.bin",lock["weights"])
    blocks=[]
    for path,ref in ((score,report),(fake,substitute)):
        files=[extract(path/(a+".bin"),ref["arms"][a]["details"]) for a in ARMS]
        require(all(len(v)==REC.size*N for v in files))
        blocks.append(files)
    train=source(repo,"Train","d956904cd5991422f70598453571572f5e6ba7f3")
    truth=source(repo,"Test","c27ca44ca20b15a40da9e96ca1867f1fff7aeecb")
    proof=sha256()
    strata=defaultdict(list)
    unique=set()
    dedup=bytearray()
    for i,(history,future) in enumerate(zip(train,truth,strict=True)):
        whole=history+future
        key=pin(struct.pack(f"<{len(whole)}q",*whole))
        dedup.append(int(key not in unique))
        unique.add(key)
        fields,paths,scale,memory=recover(history)
        require(fields==HEAD.unpack_from(heads,i*HEAD.size))
        require(tuple(memory)==struct.unpack_from("<12I",states,i*48))
        synthetic=tuple((1-2*(j%2))*(18*i+j+1)*10**6 for j in range(18))
        for data,reference in ((whole,blocks[0]),(history+synthetic,blocks[1])):
            records=annotate(data,scale,paths,fields)
            for stamp,control in zip(records,reference,strict=True):
                require(control[i*REC.size:(i+1)*REC.size]==stamp)
                proof.update(stamp)
        if fields[3]&1:
            require(quotas[i*16:(i+1)*16]==bytes(16))
        else:
            strata[fields[0],fields[7]].append((fields[8],i,fields[3]>=4))
    require(pin(dedup)==report["kept"])
    for items in strata.values():
        n=len(items)
        size=sum(row[2] for row in items)
        levels=sorted(d for d,_,_ in items)
        if size:
            threshold=levels[-size]
            ties=levels.count(threshold)
            partial=Q(size-sum(d>threshold for d in levels),ties)
        for d,i,_ in items:
            u,v,t,w=struct.unpack_from("<4I",quotas,i*16)
            expected=Q(0) if not size or d<threshold else Q(1) if d>threshold else partial
            require(Q(u,v)==Q(size,n) and Q(t,w)==expected)
    return dict(matched=True,records=N,positions=N*18,real=N*18*len(ARMS),synthetic=N*18*len(ARMS),
                distinct=len(unique),strata=len(strata),training=FIT,score=SCORE,proof=proof.hexdigest(),
                source=pin(Path(__file__).read_bytes()))


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
