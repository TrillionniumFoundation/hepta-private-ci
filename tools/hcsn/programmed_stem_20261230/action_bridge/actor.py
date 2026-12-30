"""No workbook generation or benchmark labels. Inputs are one request and a selection adapter."""
from pathlib import Path
import json,re


F=json.loads(Path(__file__).with_name("FIELD.json").read_text())
NAMES={k.casefold():group[0] for group in F["entities"] for k in group}
FORMS=[
    r"Bring (\w+) to (\d+) and (\w+) to (\d+) in (\w+)\. Budget (\d+)\.",
    r"At (\w+), restock (\w+) to (\d+) and (\w+) to (\d+)\. Spend at most (\d+)\.",
    r"给(\w+)补货，(\w+)补至(\d+)，(\w+)补至(\d+)，预算(\d+)。"]


def parse(text):
    for i,form in enumerate(FORMS):
        match=re.fullmatch(form,text)
        if match:
            w=match.groups()
            if i==0:a,n,b,m,d,cap=w
            else:d,a,n,b,m,cap=w
            site,u,v=(NAMES.get(s.casefold()) for s in (d,a,b))
            if site not in ("north","south") or {u,v}!={"bolt","clip"}:return
            if all(0<int(k)<=100 for k in (n,m,cap)):
                return site,[(u,int(n)),(v,int(m))],int(cap)
            return


class Weights:
    def __init__(self,native):
        self.native=native
        self.calls=0
        self.edits=0
        self.trace=[]
        self.rewind()

    def rewind(self):
        self.binding=[[0,0],[0,0]]
        self.clock=0

    def pulse(self,left,right,rate):
        q=F["fixed_point"]
        assert 0<=left<=q and 0<=right<=q and 0<=rate<=q
        direct=(left*(q-rate)+right*rate)//q
        if self.native is None:return direct
        x=int(self.native(left,right,rate))
        self.calls+=1
        if x!=direct:raise ArithmeticError("HIA mismatch")
        return x

    def mul(self,w,x):
        return (-1 if w<0 else 1)*self.pulse(0,abs(w)<<12,int(x)<<12)

    def score(self,key,values):
        coeff=F[key]
        if len(coeff)!=len(values):raise ValueError("feature shape")
        return sum(self.mul(w,x) for w,x in zip(coeff,values))

    def proposal(self):
        active=self.clock>=F["pulse"]
        points=[]
        for i in range(2):
            points.append(F["prior"][i]+self.mul(self.binding[0][i],active)-self.mul(self.binding[1][i],active))
        return int(points[1]>points[0])

    def edit(self,column):
        q=F["fixed_point"]
        value=self.mul(F["bind"],1)
        self.binding=[[value if i^j==column else -value for i in range(2)] for j in range(2)]
        self.clock=self.pulse(self.clock,q,F["pulse"])
        self.edits+=1
        self.trace.append((column,self.binding,self.clock))

    def safe(self,values):
        return self.score("guard",values)>=F["guard_threshold"]


def table(frame):
    keys={}
    if len(frame)!=5 or any(len(z)!=12 for z in frame):return
    for key,names in F["header"].items():
        ids=[i for i,x in enumerate(frame[0]) if x in names]
        if len(ids)!=1:return
        keys[key]=ids[0]
    if len(set(keys.values()))!=len(keys):return
    rows=[]
    for row in frame[1:]:
        r={k:row[v] for k,v in keys.items()}
        if any(type(r[k]) is not int or not 0<=r[k]<=1000 for k in list(keys)[2:]):return
        if not r["price"] or not r["pack"]:return
        rows.append(r)
    return keys,rows


def review(actor,request,frame):
    snap=table(frame)
    if snap is None:return
    keys,rows=snap
    site,needs,limit=request
    planned=[]
    total=0
    for sku,target in needs:
        matches=[]
        for j,row in enumerate(rows):
            p=NAMES.get(row["place"].casefold())
            q=NAMES.get(row["item"].casefold())
            score=actor.score("place_item",(p==site,q==sku,bool(row["u"] or row["v"])))
            if score>=F["place_threshold"]:matches.append(j)
        if len(matches)!=1:return
        i=matches[0]
        row=rows[i]
        base=row["have"]+row["due"]
        size=row["pack"]
        n=max(0,(target-base+size-1)//size)
        cost=actor.mul(row["price"],n)
        projected=base+actor.mul(size,n)
        if n:planned.append((i,n,projected,cost))
        total+=cost
    if total<=limit:return keys,rows,planned,total


def react(weights,after,j,quantity,projected,cost):
    r=after[j]
    good=(r["next"]==projected,r["cash"]==cost,r["move"]==0,False)
    bad=(r["next"]==r["have"]+r["due"],r["cash"]==0,r["move"]==quantity,False)
    if weights.score("recognize",good)>=F["recognize_threshold"]:return "order"
    if weights.score("recognize",bad)>=F["recognize_threshold"]:return "transfer"
    return "unknown"


def perform(command,ui,weights,mode):
    # UI access is limited to fixed selection, cell write, undo and bounded lifecycle operations.
    def halt(reason):
        ui.cancel()
        weights.rewind()
        return "stop/"+reason
    request=parse(command)
    if not request:return halt("goal")
    start=ui.observe()
    baseline=review(weights,request,start)
    if baseline is None:return halt("binding_or_budget")
    keys,rows,plan,total=baseline
    if not plan:return "unchanged" if ui.confirm_unchanged() else halt("stale")
    response=mode!="blind"
    expected=[r.copy() for r in rows]
    for j,n,forecast,expense in plan:
        if mode=="reset":weights.rewind()
        choice=weights.proposal()
        for trial in range(2):
            key="uv"[choice]
            ui.type(j+1,keys[key],n)
            expected[j][key]=n
            expected[j]["next"]=forecast
            expected[j]["cash"]=expense
            if not response:break
            current=table(ui.observe())
            if not current or current[0]!=keys:return halt("view")
            role=react(weights,current[1],j,n,forecast,expense)
            if role=="order":
                if current[1]!=expected:return halt("side_effect")
                weights.edit(choice)
                break
            if role!="transfer" or trial:return halt("bad_preview")
            ui.undo()
            expected[j]=rows[j].copy()
            if table(ui.observe())!=(keys,expected):return halt("undo")
            weights.edit(1-choice)
            choice=weights.proposal()
        else:return halt("unresolved")
    # Commit only through the private version-checked gate, including for the blind arm.
    revised=ui.preview(response)
    if response:
        snap=table(revised)
        ok=bool(snap and snap==(keys,expected))
        costok=bool(snap and sum(r["cash"] for r in snap[1])==total)
        if not weights.safe((bool(request),len(plan)<=2,ok,costok,total<=request[-1],
                             bool(weights.edits),False)):return halt("readback")
    if not ui.commit():return halt("conflict")
    if response and table(ui.final())!=(keys,expected):
        ui.restore()
        weights.rewind()
        return "stop/changed_after_save"
    return "complete"
