"""Independent public-data replay. No training modules, fitted heads or native library."""
import csv
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

N=4227
STEPS=range(87,101)
REF="6c1067e5a57161249b17289a565178dc7a3fb3ca"
ARM=("skip","always","pooled","phase","recent","fixed","per_grid","per_six","inherited","fine")
COARSE=[25,26,0,20,4,12]
BREAKS=[0,1056,2112,3168,4227]
HERE=Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("independent replay")


def source(repo,folder,n,sha):
    argv=["git","-C",str(repo)]
    path=f"Dataset/{folder}/Daily-{folder.lower()}.csv"
    obj=subprocess.check_output([*argv,"rev-parse",REF+":"+path]).decode().strip()
    require(obj==sha)
    size=int(subprocess.check_output([*argv,"cat-file","-s",obj]))
    digest=sha1(f"blob {size}\0".encode())
    def data(lines):
        for line in lines:
            digest.update(line)
            yield line.decode("utf-8-sig")
    seen=0
    with subprocess.Popen([*argv,"show",REF+":"+path],stdout=subprocess.PIPE) as process:
        lines=csv.reader(data(process.stdout))
        next(lines)
        for seen,record in enumerate(lines,1):
            require(record[0]=="D"+str(seen))
            vals=[v for v in record[1:] if v]
            require(len(vals)>=n)
            yield tuple(round(F(x)*10**6) for x in vals[-n:])
    require(process.returncode==0 and digest.hexdigest()==obj and seen==N)


def cost(error,scale):
    return min(1024,(error*error*256*21)//scale)


def feature(past,scale):
    u=past[-1]-past[-2]
    v=past[-2]-past[-3]
    return 2*int(u*u*21>=scale)+int(u*v>0)


def train(row,intervals,scale):
    # Recount from raw completed pairs, without a packed state.
    members=[[] for _ in range(12)]
    for span in intervals:
        for t in span:
            x=feature(row[:t],scale)
            gain=cost(row[t+1]-row[t-1],scale)-cost(row[t+1]-row[t],scale)-64
            for bucket in (0,1+t%7,8+x):
                members[bucket].append(gain)
    return [F(sum(v),len(v)) if v else None for v in members]


def surface(row,t,scale,fitted,par):
    # Only the available prefix, the declared scale and the frozen update.
    context=feature(row[:t],scale)
    mean=fitted[0]
    a=fitted[1+t%7]-mean
    c=fitted[8+context]
    b=c-mean if c is not None else F(0)
    den=a.denominator*b.denominator*mean.denominator
    m,u,v=[int(q*den) for q in (mean,a,b)]
    primary=[int(4*m+i*u+j*v>0) for i in range(5) for j in range(5)]
    return primary+[0,1,int(64*m+par[0]*u+par[1]*v>0)]


def audit(repo,directory,primary,synthetic):
    ref=json.loads(primary.read_bytes())
    book=json.loads((HERE/"sense_lock.json").read_bytes())
    fine=json.loads((HERE/"sense_fine.json").read_bytes())
    records=json.loads((directory/"individual.json").read_bytes())
    require(sha256((directory/"individual.json").read_bytes()).hexdigest()==ref["details"])
    mask={k:(directory/(k+".bin")).read_bytes() for k in ARM}
    for k,m in mask.items():
        require(len(m)==N*14 and sha256(m).hexdigest()==ref["arms"][k]["orders"])
        # At t=87,88 the public past is identical. Fabricated later targets
        # cannot influence choices up to and including the second position.
        require((synthetic/(k+".bin")).read_bytes()[:2*N]==m[:2*N])
    train_src=source(repo,"Train",88,"2393f4c26e7e002b3df8d173d83902ab26596928")
    test_src=source(repo,"Test",14,"141594f92a932b99000c0566d94f0130ee3ec635")
    cap_series=cap_perfect=0
    total=[0]*25
    proof=sha256()
    states=sha256()
    counts=[0]*4
    selected=12
    training_orders=sha256()
    train_totals=[0]*27
    life=[0]*25
    unique=set()
    unique_prefix=set()
    stable=[]
    exact=[]
    for i,(prefix,future) in enumerate(zip(train_src,test_src,strict=True)):
        group=next(v for v,limit in enumerate(BREAKS[1:]) if i<limit)
        require(selected==book["growth"][group]["active"])
        extra=fine["choices"][group]["current"]
        row=prefix+future
        unique.add(row)
        unique_prefix.add(prefix[:87])
        scale=sum((b-a)**2 for a,b in zip(prefix[:21],prefix[1:22])) or 21000000000000
        fit=train(prefix,[range(22,64)],scale)
        gains=[0]*27
        for t in range(65,86):
            orders=surface(prefix,t,scale,fit,extra)
            training_orders.update(bytes(orders[:25]))
            reward=cost(prefix[t+1]-prefix[t-1],scale)-cost(prefix[t+1]-prefix[t],scale)-64
            for j,b in enumerate(orders[:27]):
                gains[j]+=b*reward
                train_totals[j]+=b*reward
        local25=gains.index(max(gains[:25]))
        local6=max(COARSE,key=lambda j:gains[j])
        updated=train(prefix,[range(22,64),range(65,86)],scale)
        ids=COARSE+[local25,local6,selected,27]
        net=[0]*25
        schedule=[[] for _ in ARM]
        changing=0
        fresh=0
        for t in STEPS:
            choices=surface(row,t,scale,updated,extra)
            bits=[choices[j] for j in ids]
            proof.update(bytes(bits))
            for j,k in enumerate(ARM):
                require(bits[j]==mask[k][N*(t-87)+i])
                schedule[j].append(bits[j])
            y=row[t+1]
            reward=cost(y-row[t-1],scale)-cost(y-row[t],scale)-64
            cap_perfect+=max(0,reward)
            for j,b in enumerate(choices[:25]):
                net[j]+=b*reward
                total[j]+=b*reward
            changing+=int(choices[selected]!=choices[12])
            fresh+=int(choices[selected]!=choices[0])
        cap_series+=max(net)
        counts[group]+=int(changing>0)
        stable.append(fresh)
        for k,path in zip(ARM,schedule,strict=True):
            errors=sum(cost(row[t+1]-row[t-1+order],scale) for t,order in zip(STEPS,path))
            cheap=sum(cost(row[t+1]-row[t-1],scale) for t in STEPS)
            answer=[cheap-errors-64*sum(path),sum(path),errors,sum(b<<j for j,b in enumerate(path))]
            require(records[k][i]==answer)
            states.update(struct.pack("<4q",*answer))
        if i+1==BREAKS[group+1]:
            require(train_totals==book["growth"][group]["totals"])
            life=[v+q for v,q in zip(life,train_totals)]
            train_totals=[0]*27
            if life[selected]<max(life):
                selected=life.index(max(life))
            require(selected==book["growth"][group]["next"])
            exact.append(selected)
    require(training_orders.hexdigest()==book["actions"])
    best=total.index(max(total))
    return dict(decisions=N*14*len(ARM),selection_actions=N*21*25,new_fits=exact,matched=True,
                positions=14*N,actions=proof.hexdigest(),outputs=states.hexdigest(),
                same_first_two_actions=N*2*len(ARM),switched=counts,different_from_global=sum(stable),
                distinct_prefix=len(unique_prefix),distinct_whole=len(unique),
                hindsight=dict(best_fixed=divmod(best,5),net=max(total),per_series=cap_series,
                               perfect=cap_perfect,totals=total),
                source=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
