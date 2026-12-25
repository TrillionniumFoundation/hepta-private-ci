"""Separate exact reconstruction directly from the two public M4 Git objects."""
from fractions import Fraction as Q
from hashlib import sha1,sha256
from pathlib import Path
import csv
import json
import math
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
SOURCE="6c1067e5a57161249b17289a565178dc7a3fb3ca"
FROZEN="4a6cd74f6946dc4664dfc6160e55626959214b879aaa51737f9166906f532119"
RESULT="8634a4e67efaf4b3465731a7c9e1e6592bfe4f4732ccc562c7442103bc5dae24"
N=24000
ARMS="skip always pooled phase fixed transfer threshold strength local inherited season linear free four combined".split()
HEADS="inherited threshold strength".split()
SIZE=2050
DETAIL=struct.Struct("<iiBH")
FIT=struct.Struct("<5I4B")


def need(x):
    if not x:
        raise ValueError("quarterly independent reconstruction")


def digest(b):
    return sha256(b).hexdigest()


def raw(repo,split,obj):
    cmd=["git","-C",str(repo)]
    file=SOURCE+":Dataset/"+split+"/Quarterly-"+split.lower()+".csv"
    need(subprocess.check_output(cmd+["rev-parse",file]).decode().strip()==obj)
    size=int(subprocess.check_output(cmd+["cat-file","-s",obj]))
    checksum=sha1(f"blob {size}\0".encode())
    def feed(source):
        for line in source:
            checksum.update(line)
            yield line.decode("utf-8-sig")
    count=0
    with subprocess.Popen([*cmd,"show",file],stdout=subprocess.PIPE) as proc:
        reader=csv.reader(feed(proc.stdout))
        next(reader)
        for count,row in enumerate(reader,1):
            need(row[0]==f"Q{count}")
            fields=[item for item in row[1:] if item]
            take=min(64,len(fields)-len(fields)%16) if split=="Train" else 8
            need(0<take<=len(fields))
            yield tuple(round(Q(k)*10**6) for k in fields[-take:])
    need(count==N and proc.returncode==0 and checksum.hexdigest()==obj)


def moments(credits):
    full=sum(map(sum,credits))
    n=sum(map(len,credits))
    mean=Q(full,n)
    states=[full+n*1088]
    scores=[]
    for sample in credits:
        states.append(sum(sample)+len(sample)*1088)
        scores.append([Q(sum(sample)+k*mean,len(sample)+k) for k in (0,1,2,4,8,16,32,64)]+[mean])
    need(len(credits)==4 and all(4*len(v)==n for v in credits))
    return [128*v+(n if j==0 else n//4) for j,v in enumerate(states)],scores


def decisions(q,active):
    def ordered(pair):
        strength,bar=pair
        return 3*int(q[strength]>bar)
    return [0,3,ordered((8,0)),ordered((0,0)),ordered((3,0)),3*int(q[8]>-Q(1096,21)),
            ordered(active[1]),ordered(active[2]),ordered(active[0])]


def winner(values):
    return values.index(max(values))


def step(totals,heads):
    result=[]
    for before,indices in zip(heads,[range(9*SIZE),range(8*SIZE,9*SIZE),range(1089,9*SIZE,SIZE)],strict=True):
        idx=SIZE*before[0]+before[1]+1089
        alt=max(indices,key=totals.__getitem__)
        if totals[idx]<totals[alt]:
            idx=alt
        a,b=divmod(idx,SIZE)
        result.append([a,b-1089])
    return result


def rebuild(repo,folder,trials,synthetic):
    lock=(ROOT/"quarter_lock.json").read_bytes()
    report=(ROOT/"quarter_score.json").read_bytes()
    need(digest(lock)==FROZEN and digest(report)==RESULT)
    lock,report=json.loads(lock),json.loads(report)
    fixed=(folder/"heads.bin").read_bytes()
    need(digest(fixed)==lock["records"] and len(fixed)==FIT.size*N)
    tables=[]
    for base,record in [(trials,report),(synthetic,json.loads((ROOT/"quarter_synthetic.json").read_bytes()))]:
        rows=[(base/(name+".bin")).read_bytes() for name in ARMS]
        for name,blob in zip(ARMS,rows,strict=True):
            need(len(blob)==N*DETAIL.size and digest(blob)==record["records"][name])
        tables.append(rows)
    active=[[3,0],[8,0],[3,0]]
    overall=[0]*(9*SIZE)
    before=raw(repo,"Train","94ce474ab74463e3db3edb616b5948be6af5079c")
    after=raw(repo,"Test","841cd91e32a95756e1d8a639997eafa448de9150")
    sums=[[0,0,0] for _ in ARMS]
    proof=sha256()
    orders=sha256()
    na=nb=changes=0
    marks=sha256()
    for i,(train,tail) in enumerate(zip(before,after,strict=True)):
        if i%3000==0:
            block=lock["groups"][i//3000]
            need([block["current"][z] for z in HEADS]==active)
            bins=[[0]*SIZE for _ in range(9)]
            all_b=[0]*len(ARMS)
        n=len(train)
        d=n//4
        values=train+tail
        scale=sum((values[k+1]-values[k])**2 for k in range(d)) or d*10**12
        def forecast(series,t,action):
            if action==2:
                return series[t-1]+2*(series[t-1]-series[t-2])
            return series[t+{0:-1,1:-3,3:0}[action]]
        def error(series,t,action):
            residual=forecast(series,t,action)-series[t+1]
            return min(residual**2*256*d//scale,1024)
        def gain(t,action):
            return error(values,t,0)-error(values,t,action)-64*(action==3)
        first=3*d-2
        credits=[[] for _ in range(4)]
        for t in range(d+1,first-1):
            credits[t%4].append(gain(t,3))
            na+=1
        _,q=moments(credits)
        scored=[0]*9
        alt=[0,0,0,0]
        for r,cuts in enumerate(q):
            acts=decisions(cuts,active)
            prices=0
            for t in range(first,n-2):
                if t%4!=r:
                    continue
                nb+=1
                prices+=gain(t,3)
                credits[r].append(gain(t,3))
                for j,a in enumerate(acts):
                    scored[j]+=gain(t,a)
                for j in range(4):
                    alt[j]+=gain(t,j)
            bounds=[math.ceil(v)+1088 for v in cuts]
            marks.update(struct.pack("<9Hi9B",*bounds,prices,*(int(z==3) for z in acts)))
            for j,z in enumerate(bounds):
                bins[j][0]+=prices
                bins[j][1+z]-=prices
        individual=winner(scored[:5])
        keep=winner(alt[:3])
        four=winner(alt)
        adopt=int(scored[8]>alt[keep])
        target=scored[:8]+[scored[individual],scored[8],alt[1],alt[2],alt[keep],alt[four],max(alt[keep],scored[8])]
        all_b=[v+w for v,w in zip(all_b,target,strict=True)]
        state,cq=moments(credits)
        model=FIT.pack(*state,individual,keep,four,adopt)
        need(fixed[i*FIT.size:(i+1)*FIT.size]==model)
        sequences=[[] for _ in ARMS]
        for t in range(n-1,n+7):
            act=decisions(cq[t%4],active)
            routes=act[:8]+[act[individual],act[8],1,2,keep,four,act[8] if adopt else keep]
            for seq,a in zip(sequences,routes,strict=True):
                seq.append(a)
        synthetic_row=train+tuple((-1)**j*(i*8+j+1)*10**6 for j in range(8))
        changes+=int(sequences[4]!=sequences[9])
        for j,seq in enumerate(sequences):
            order=seq.count(3)
            bitmap=sum(v*4**k for k,v in enumerate(seq))
            orders.update(bytes(seq))
            for case,series in enumerate((values,synthetic_row)):
                actual=baseline=0
                for t,action in enumerate(seq,n-1):
                    baseline+=error(series,t,0)
                    actual+=error(series,t,action)
                record=(baseline-actual-64*order,actual,order,bitmap)
                need(DETAIL.unpack_from(tables[case][j],i*DETAIL.size)==record)
                proof.update(DETAIL.pack(*record))
                if not case:
                    for u,v in enumerate(record[:3]):
                        sums[j][u]+=v
        if (i+1)%3000==0:
            need(dict(zip(ARMS,all_b,strict=True))==block["validation"])
            grid=[]
            for line in bins:
                cur=0
                for gain_value in line:
                    cur+=gain_value
                    grid.append(cur)
                need(cur==0)
            need(digest(struct.pack("<18450i",*grid))==block["grid"])
            overall=[x+y for x,y in zip(overall,grid,strict=True)]
            active=step(overall,active)
            need([block["following"][z] for z in HEADS]==active)
    for name,stats in zip(ARMS,sums,strict=True):
        need(stats==[report["arms"][name][k] for k in ("net","errors","orders")])
    need(marks.hexdigest()==lock["marks"] and changes==report["primary"]["fixed"]["changed"])
    return dict(complete=True,fit=na,validation=nb,heads=N,groups=8,policies=len(ARMS),changed=changes,
                evaluated=N*8*len(ARMS),synthetic=N*8*len(ARMS),details=proof.hexdigest(),routes=orders.hexdigest(),
                training=marks.hexdigest(),primary=RESULT,source=digest(Path(__file__).read_bytes()))


if __name__=="__main__":
    print(json.dumps(rebuild(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
