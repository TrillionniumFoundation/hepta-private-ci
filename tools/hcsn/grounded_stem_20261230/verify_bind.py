"""Check field arithmetic, publication scope, per-class domains and predeclared predicates."""
from pathlib import Path
from hashlib import sha256
import json
HERE=Path(__file__).resolve().parent
TASKS=("alarm","calendar","lists")
FIELDS=("miss","wrong","correct")


def ok(condition,what):
    if not condition:
        raise ValueError(what)


def load(name):
    return json.loads((HERE/name).read_bytes())


def gain(d):
    return d["correct"]-6*d["wrong"]


def flow(old,new,m):
    for i,k in enumerate(FIELDS):
        ok(len(m[i])==3 and min(m[i])>=0 and sum(m[i])==old[k] and sum(t[i] for t in m)==new[k],"transition")


def reselect(arm):
    def eligible(row,base):
        return row[0]>base[0] and row[1]<=base[1] and row[2]<=base[2]
    for tag,d in arm.items():
        values=[]
        for u in d.get("log",[]):
            p,a=u["proposal"],u["audit"]
            for v in (p,a):
                ok(len(v)==13 and all(s==c-6*w and min(w,f,c)>=0 for s,w,f,c in v),"payoff")
            i=min((i for i in range(13) if eligible(p[i],p[0])),key=lambda i:(-p[i][0],p[i][1],i),default=0)
            j=i if tag=="loose" or eligible(a[i],a[0]) else 0
            ok(u["use"]==j and u["suggest"]==i,"selection")
            values.append(j)
        manual={"parent":[0]*3,"hand":[6]*3,"strong":[12]*3}
        ok(d["alpha"]==manual.get(tag,values) and len(d["alpha"])==3,"published vector")


def verify(d=None,q=None):
    d=load("bind_results.json") if d is None else d
    q=load("bind_plan.json") if q is None else q
    ok(not (d["production"] or q["production"] or d["device_actions"] or q["device_actions"]),"scope")
    ok(sha256((HERE/"BIND_FROZEN.sha256").read_bytes()).hexdigest()==d["frozen"],"lock")
    reselect(q["settings"])
    for name,arm in q["settings"].items():
        ok(arm["alpha"]==d["seals"][name]["alpha"],"wrong arm")
    w=q["writes"]
    old=w["origin"]
    ok(w["parent_table"]==d["seals"]["parent"]["table"],"parent")
    alpha=q["settings"]["main"]["alpha"]
    for i,x in enumerate(w["steps"]):
        ok(x["changed"]==(36 if alpha[i]>1 else 12 if alpha[i]==1 else 0),"support")
        ok(old==x["before"]==x["back"] and x["after"]==x["replay"] and (old==x["after"])==(alpha[i]==0),"undo")
        ok(0<=x["max_error"]<.25 and x["act"]["count"]==129 and x["prefix"]==alpha[:i+1]+[0]*(2-i),"physics")
        ok(d["seals"]["step"+str(i)]["table"]==x["logical"],"scores")
        old=x["after"]
    ok(len(w["steps"])==3 and d["seals"]["step2"]==d["seals"]["main"],"end")
    count=d["all"]["total"]
    ok(count==sum(d["hits"])==46056 and len(d["hits"])==37,"input")
    ok(all(s["positions"]==count*60 for s in d["seals"].values()),"classes")
    for v in (d["all"],d["fresh"]):
        rows,folds=v["scores"],v["folds"]
        base,main=rows["parent"],rows["main"]
        other=sum(base["outside"].values())
        n=v["total"]
        ok(n==other+sum(folds[k][k]["count"] for k in TASKS),"denominator")
        for key,x in rows.items():
            ok(set(x["per"])=={"en","zh","es","fr"} and sum(x["outside"].values())==other,"languages")
            ok(all(sum(rec.values())*4==n and min(rec.values())>=0 for rec in x["per"].values()),"size")
            ok(0<=x["joint"]<=min(y["correct"] for y in x["per"].values()),"joint")
            flow(base["total"],x["total"],x["flow"])
            for field in FIELDS:
                ok(sum(y[field] for y in x["per"].values())==x["total"][field],"sum")
                if key in ("main","parent","hand","strong","feedback"):
                    ok(sum(folds[k][key]["tally"][field] for k in TASKS)+x["outside"][field]==x["total"][field],"partition")
        for key,domain in folds.items():
            for name,cell in domain.items():
                ok(sum(cell["tally"].values())==cell["count"],"fold")
                flow(domain["parent"]["tally"],cell["tally"],cell["flow"])
        for i in range(3):
            for j in range(3):
                ok(sum(rows["op"+str(z)]["flow"][i][j] for z in range(3))==
                   main["flow"][i][j]+2*base["flow"][i][j],"additivity")
        a,o=main["total"],base["total"]
        gates=dict(changes=all(alpha),correct=a["correct"]>o["correct"],wrong=a["wrong"]<=o["wrong"],
          each=all(main["per"][k]["correct"]>=base["per"][k]["correct"] for k in base["per"]),
          joint=main["joint"]>base["joint"],other=main["outside"]["wrong"]<=base["outside"]["wrong"],
          controls=all(gain(a)>gain(rows[k]["total"]) for k in ("hand","strong","loose","rotated")),
          folds=all(gain(folds[k][k]["tally"])>gain(folds[k]["parent"]["tally"]) and
                    rows[k]["outside"]["wrong"]<=base["outside"]["wrong"] for k in TASKS))
        ok(gates==v["gates"] and all(gates.values())==v["pass_all"],"selection")
    return [alpha,count,d["all"]["pass_all"],d["fresh"]["pass_all"]]


def negative():
    for i in range(8):
        d,q=load("bind_results.json"),load("bind_plan.json")
        if i==0: q["writes"]["steps"][1]["changed"]=36
        if i==1: q["settings"]["main"]["log"][1]["use"]=1
        if i==2: d["seals"]["main"]["table"]="0"*64
        if i==3: d["all"]["pass_all"]=True
        if i==4: d["fresh"]["scores"]["main"]["per"]["fr"]["correct"]+=1
        if i==5: d["all"]["folds"]["alarm"]["alarm"]["flow"][1][2]+=1
        if i==6: d["production"]=True
        if i==7: d["hits"][3]-=1
        try:
            verify(d,q)
        except ValueError:
            continue
        raise ValueError("accepted altered data")
    return 8


if __name__=="__main__":
    print(verify(),negative())
