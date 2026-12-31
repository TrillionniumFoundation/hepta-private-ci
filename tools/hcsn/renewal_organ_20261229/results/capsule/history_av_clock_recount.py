"""Independent sign recount and identification bounds from five-person aggregates."""
from pathlib import Path
import hashlib,json,sys,itertools,math
from fractions import Fraction as F

def need(x):
    if not x:raise ValueError("inconsistent anonymous totals")

def sha(b):return hashlib.sha256(b).hexdigest()
def units(x):
    v=round(20*x)
    need(abs(20*x-v)<1.e-10)
    return v

def increments():
    for a,b,c,d in itertools.product(range(3),repeat=4):
        # Scores per recording pair are zero, one half and one, encoded by 0,1,2.
        key=(int(a==2)+int(b==2),int(a==1)+int(b==1),c+d,int(a+b>c+d),int(a+b<c+d))
        win=int(a>c)+int(b>d)
        loss=int(a<c)+int(b<d)
        yield key,(win+loss,win,loss)

OPTIONS=set(increments())

def projection(z,k):
    # Sharp coordinatewise bounds given these main totals, comparator mean and participant signs.
    a,_,c=z["main_wlt"]
    v=z["tests"][k]["accuracy"]
    goal=(a,c,units(z["rates"][k]["accuracy"]),v["up"],v["down"])
    available={(0,0,0,0,0):((0,0,0),(0,0,0))}
    for i in range(5):
        next_states={}
        for prev,(low,high) in available.items():
            for add,delta in OPTIONS:
                key=tuple(u+v for u,v in zip(prev,add))
                if any(u>v for u,v in zip(key,goal)):continue
                remaining=4-i
                if any(v-u>d*remaining for u,v,d in zip(key,goal,(2,2,4,1,1))):continue
                if key[3]+key[4]+remaining<goal[3]+goal[4]:continue
                lo,hi=next_states.get(key,((99,99,99),(-1,-1,-1)))
                next_states[key]=(tuple(min(x,y+z) for x,y,z in zip(lo,low,delta)),
                                  tuple(max(x,y+z) for x,y,z in zip(hi,high,delta)))
        available=next_states
    need(goal in available)
    return available[goal]

def recount(root,report):
    r=json.loads(report.read_bytes())
    rows=[]
    for j in range(4):
        p=root/("history_av_clock_%d.json"%j)
        b=p.read_bytes()
        need(sha(b)==r["pins"][p.name])
        data=json.loads(b)
        need(data["block"]==j)
        rows.append(data["summary"])
    need(r["run"]["wins_losses_ties"]==list(map(sum,zip(*(q["main_wlt"] for q in rows)))))
    for k,arms in r["rates"].items():
        for measure,rate in arms.items():
            for side,part in (("first",rows[:2]),("second",rows[2:]),("all",rows)):
                avg=sum(F(str(w["rates"][k][measure])) for w in part)/len(part)
                need(abs(float(avg)-rate[side])<1.e-12)
    comparisons={}
    for k,ref in (("chance","accuracy"),("reset","margin"),("ewma","margin"),("prior","margin")):
        q=r["comparisons"][k]
        checks={}
        for measure in ("accuracy","margin"):
            v=q[measure]
            t=[s["tests"][k][measure] for s in rows]
            a,b,j=(sum(z[k] for z in t) for k in ("up","down","flat"))
            need(a+b+j==20 and [a,b,j]==[v["up"],v["down"],v["tie"]])
            total=1<<(20-j)
            count=sum(1 for mask in range(total) if mask.bit_count()<=b)
            need(F(count,total)==F(v["p"]) and F(1,total)==F(v["minimum_possible_p"]))
            need(v["primary"]==(ref==measure))
            for side in ("first","second","all"):
                base=(.5 if measure=="accuracy" else 0.) if k=="chance" else r["rates"][k][measure][side]
                need(abs(v["gain"][side]-(r["rates"]["main"][measure][side]-base))<1.e-12)
            if measure==ref:need(q["passed"]==(80*count<=total and min(v["gain"]["first"],v["gain"]["second"])>1.e-12))
            checks[measure]=dict(total=total,tail=count)
        if k!="chance":
            bounds=[projection(z,k) for z in rows]
            checks["binary_pair_bounds"]={label:[sum(x[s][j] for x in bounds) for s in (0,1)]
                   for j,label in enumerate(("differ","main_higher","main_lower"))}
        comparisons[k]=checks
    need(r["joint"]==all(s["passed"] for s in r["comparisons"].values()))
    return dict(scope="Independent audit of grouped receipts. Comparator bounds condition only on reported binary summaries, per comparison, not underlying predictions.",matched=True,checks=comparisons,
                report=sha(report.read_bytes()))

if __name__=="__main__":
    raw=(json.dumps(recount(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1)+"\n").encode()
    Path(sys.argv[3]).open("xb").write(raw)
    print(sha(raw))
