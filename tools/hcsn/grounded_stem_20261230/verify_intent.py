"""Public consistency check. No private predictions, speech, models, or NumPy required."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import json,struct,re
HERE=Path(__file__).resolve().parent
DOMAINS=("banking","credit_cards","kitchen_and_dining","home","auto_and_commute","travel",
         "utility","work","small_talk","meta")


def require(ok,note):
    if not ok:
        raise ValueError(note)


def coefficients():
    items={}
    decisions=[]
    for j,line in enumerate((HERE/"intent_weights.txt").read_text().splitlines()):
        _,tail=line.split(" ",1)
        for block in re.split(r" (?=-?\d+@)",tail):
            val,words=block.split("@")
            for w in words.split("|"):
                i=items.setdefault(w,len(items))
                decisions.append((i,j,int(val)))
    tab=bytearray(8*150*len(items))
    for i,j,v in decisions:
        struct.pack_into("<q",tab,(150*i+j)*8,v)
    require(len(items)==1005 and len(decisions)==1018,"coefficient count")
    return sha256(tab).hexdigest()


def verify(d=None):
    if d is None:
        d=json.loads((HERE/"intent_results.json").read_bytes())
    require(d["admission"] is False and d["device_actions"]==0 and d["primary"]=="5_2","authority")
    require(d["frozen"]==sha256((HERE/"INTENT_FROZEN.sha256").read_bytes()).hexdigest(),"lock")
    ph=d["physical"]
    require(ph==json.loads((HERE/"intent_readback.json").read_bytes()) and
            ph["blank"]==ph["undone"]["physical"] and ph["installed"]==ph["replay"] and
            ph["installed"]["decoded"]==coefficients() and ph["installed"]["error"]<.25 and
            ph["installed"]["changed"]==1018 and ph["ACT"]["events"]==129,"physical child")
    seal=d["seal"]
    require(sum(seal["event_counts"].values())==5500,"event count")
    require(seal["differences"]==dict(attention=0,symbolic=0),"arithmetic")
    for dic,first in (("scores","hcsn"),("predictions","5_2")):
        require(seal[dic][first]==seal[dic]["attention"]==seal[dic]["symbolic"],"controls")
    mat=[[0]*151 for _ in range(151)]
    for i,j,count in d["main_confusion"]:
        require(0<=i<=150 and 0<=j<=150 and type(count)==int and count>0 and not mat[i][j],"confusion")
        mat[i][j]=count
    require(list(map(sum,mat))==[30]*150+[1000],"target counts")
    panels=d["panels"]
    p=panels["5_2"]
    require(set(panels)==set(d["paired"])==set(seal["predictions"])=={
        "reject","label","closed","label_closed","5_2","3_1","1_1","7_3","9_4","attention","symbolic"},
        "versions")
    require(p==panels["symbolic"]==panels["attention"],"score equivalence")
    require(sum(mat[150][:150])==p["oos_false"],"outside")
    require(sum(mat[i][i]==0 for i in range(150))==p["zero_class"] and
            sum(mat[i][i]==30 for i in range(150))==p["perfect_class"],"classes")
    for a,domain in enumerate(DOMAINS):
        ids=range(a*15,(a+1)*15)
        right=sum(mat[i][i] for i in ids)
        reject=sum(mat[i][150] for i in ids)
        require(p["by_domain"][domain]==[right,450-right-reject,reject],"domain")
    for method,m in panels.items():
        require(len(m["by_domain"])==10 and all(sum(z)==450 and min(z)>=0 for z in m["by_domain"].values()),
                "domain count")
        require([sum(t) for t in zip(*m["by_domain"].values())]==[m["correct"],m["wrong"],m["miss"]],
                "inside totals")
        require(m["correct_over_all_emitted"]==[m["correct"],4500-m["miss"]+m["oos_false"]],"precision")
        a=d["paired"][method]
        require(a["inside_gain"]-a["inside_loss"]==p["correct"]-m["correct"] and
                a["outside_gain"]-a["outside_loss"]==m["oos_false"]-p["oos_false"],"paired")
    for low,high in zip(("1_1","3_1","5_2","7_3"),("3_1","5_2","7_3","9_4")):
        for k in ("correct","wrong","oos_false"):
            require(panels[low][k]>=panels[high][k],"abstention monotonicity")
    require(d["gates"]==dict(inside=p["correct"]>=2700,outside=p["oos_false"]<=50,
            floor=min(x[0] for x in p["by_domain"].values())>=180,
            same_knowledge=True,restored=True,preserved=True),"gate")
    return p["correct"],p["wrong"],p["miss"],p["oos_false"]


def negative_controls():
    raw=json.loads((HERE/"intent_results.json").read_bytes())
    for i in range(6):
        d=deepcopy(raw)
        if i==0:
            d["admission"]=True
        elif i==1:
            d["main_confusion"][1][2]+=1
        elif i==2:
            d["seal"]["scores"]["attention"]="0"*64
        elif i==3:
            d["physical"]["installed"]["error"]=1
        elif i==4:
            d["panels"]["label"]["miss"]-=1
        else:
            d["gates"]["outside"]=not d["gates"]["outside"]
        try:
            verify(d)
        except ValueError:
            continue
        raise ValueError("accepted negative control")
    return 6


if __name__=="__main__":
    print(verify(),negative_controls())
