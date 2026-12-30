"""Standard-library reconstruction of the 946 association block and four-language counts."""
from pathlib import Path
from hashlib import sha256
import re,json,struct
HERE=Path(__file__).resolve().parent


def require(ok,note):
    if not ok:
        raise ValueError(note)


def load(name):
    return json.loads((HERE/name).read_bytes())


def rebuild():
    h=sha256()
    names=[]
    rows=0
    for lang,count in (("en",230),("zh",253),("es",228),("fr",235)):
        lines=(HERE/("massive_"+lang+".txt")).read_text().splitlines()
        if not names:
            names=[row.split()[0] for row in lines]
        require([v.split()[0] for v in lines]==names and len(set(names))==len(names)==60,"intent names")
        before=rows
        for j,v in enumerate(lines):
            for part in re.split(r" (?=-?\d+@)",v.split(" ",1)[1]):
                val,expr=part.split("@")
                row=[0]*60
                row[j]=int(val)
                for _ in expr.split("|"):
                    h.update(struct.pack("<60q",*row))
                    rows+=1
        require(rows-before==count,"locale")
    return h.hexdigest(),names


def verify(d=None):
    if d is None:
        d=load("massive_results.json")
    require(d["frozen"]==sha256((HERE/"MASSIVE_FROZEN.sha256").read_bytes()).hexdigest(),"lock")
    require(d["device_actions"]==0 and d["production"] is False and d["calls"]>0,"scope")
    found,names=rebuild()
    prior=load("role_intent_readback.json")
    proof=load("massive_readback.json")
    for scale,width,layers in (("0.1B",1024,24),("0.5B",2048,30),("1B",2560,38)):
        p=proof[scale]
        older=width>1024
        require(p["width"]==width and p["layers"]==layers and p["new"]==946 and
                p["events"]==946+1017*older and p["actions"]["count"]==129 and
                p["actions"]["integer"]==prior["ACT"]["decoded"],"host")
        require(p["block"]==found and p["max_error"]<.25 and max(p["check_errors"])<.25 and
                p["positions"]==p["events"]*(60+150*older) and
                p["origin"]==p["restored"]!=p["edited"]==p["replayed"] and not p["cross_nonzero"]
                and p["cross_positions"]==202920*older,"transfer")
        require(p["prior"]==(prior["original"]["decoded"] if older else None),"previous task")
    n=d["aligned"]
    require(n==sum(d["per_class"])==sum(d["correct_languages"]) and len(d["per_class"])==60,"subject")
    require(d["unanimous_wrong"]+d["all_missed"]<=d["correct_languages"][0],"all-incorrect")
    def count(x,detail):
        require(x["correct"]+x["wrong"]+x["miss"]==n and min(x[k] for k in ("correct","wrong","miss"))>=0,"count")
        if detail:
            require(sum(x["correct_per_class"])==x["correct"] and
                    sum(x["emitted_per_class"])==n-x["miss"] and all(0<=a<=b<=c for a,b,c in zip(
                    x["correct_per_class"],x["emitted_per_class"],d["per_class"],strict=True)),"by intent")
    vote=d["vote"]
    count(vote,True)
    require(vote["correct"]>=d["correct_languages"][4]+d["correct_languages"][3] and
            vote["wrong"]>=d["unanimous_wrong"] and vote["miss"]>=d["all_missed"],"votes")
    scores=[]
    for lang in ("en","zh","es","fr"):
        p=d["panels"][lang]
        for k in ("main","symbolic","attention","short","forced"):
            count(p[k],k=="main")
        seal=d["sealed"][lang]
        require(sum(seal["events"].values())==n and not p["forced"]["miss"],"inputs")
        require({k:p["main"][k] for k in ("correct","wrong","miss")}==p["symbolic"]==p["attention"],"summary")
        for section in (seal["outputs"],seal["scores"]):
            require(section["main"]==section["symbolic"]==section["attention"],"mismatch")
        a=p["main"]["correct"]
        scores.append(a)
        pair=d["vote_pairs"][lang]
        require(pair["gain"]-pair["loss"]==vote["correct"]-a and
                min(pair.values())>=0 and pair["loss"]<=a and pair["gain"]<=n-a,"paired")
    require(sum(scores)==sum(i*v for i,v in enumerate(d["correct_languages"])),"alignment")
    require(d["gates"]==dict(every_language=min(scores)*5>=3*n,all_four_30=d["correct_languages"][4]*10>=3*n),
            "gates")
    return dict(n=n,main=scores,vote=vote["correct"],all_four=d["correct_languages"][4],
                absent=[name for name,u in zip(names,d["per_class"],strict=True) if u==0])


def negative():
    for i in range(6):
        x=load("massive_results.json")
        if i==0:
            x["aligned"]-=1
        elif i==1:
            x["correct_languages"][0]+=1
        elif i==2:
            x["sealed"]["es"]["outputs"]["attention"]="0"*64
        elif i==3:
            x["vote_pairs"]["fr"]["loss"]+=1
        elif i==4:
            x["panels"]["en"]["main"]["correct_per_class"][1]+=1
        else:
            x["production"]=True
        try:
            verify(x)
        except ValueError:
            continue
        raise ValueError("missed mutation")
    return 6


if __name__=="__main__":
    print(verify(),negative())
