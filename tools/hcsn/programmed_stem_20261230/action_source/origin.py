"""Closed synthetic clock. Only the issuer sees a plan. Readers see bounded witnesses."""
import json,hashlib
from pathlib import Path
from dataclasses import dataclass

HERE=Path(__file__).resolve().parent
SCENES=("clean","twin","move","late","plus1","plus2","plus3","plus4","minus3","alias","upstream",
        "lost","changed","stale","foreign","sticky","event_only","ui_only","no_read","no_calc",
        "no_publish","no_repair","revoke","post_damage","render_damage","late_damage","undo","wrong_target")
ARMS=("stop","copy","one","two","full","repair","direct","unguarded","no_preview","source")
EPOCH=12


def ensure(b):
    if not b:raise ValueError("inconsistent private trial")


def pack(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def fingerprint(b):return hashlib.sha256(b).hexdigest()


@dataclass(frozen=True)
class Order:
    q:int
    who:int
    tab:str
    title:str
    idx:int
    read:bool
    export:bool
    publish:bool
    repair:bool


def issue(root):
    jobs=json.loads((HERE/"ORDERS.json").read_bytes())
    ensure(len(jobs)==8 and len({r[0] for r in jobs})==len({r[1] for r in jobs})==8)
    proof=[]
    public={}
    for k in SCENES:
        trials=[]
        for i,(q,p,tab,name,a,pause,b) in enumerate(jobs):
            order=Order(q,p,tab,name,i,k!="no_read",k!="no_calc",k!="no_publish",k!="no_repair")
            # The executor writes its actual active tick ordinals, independently of interval arithmetic.
            ticks=[]
            now=0
            for active,n in ((True,a),(False,pause),(True,b+3*int(k=="twin"))):
                for _ in range(n):
                    now+=1
                    if active:ticks.append(now)
            proof.append([k,q,p,name,ticks])
            # Recorder uses the interval endpoints. One experiment alters the signal BEFORE this boundary.
            end=now+3*int(k=="upstream")
            raw=[q,p+int(k=="foreign"),EPOCH-int(k=="stale"),0,a,a+pause,end]
            data=pack(raw)
            seal=fingerprint(data)
            path=root/(k+"-"+str(q)+".json")
            if k!="lost":
                if k=="changed":raw[-1]+=3
                with path.open("xb") as out:out.write(pack(raw))
                path.chmod(0o400)
            # The downstream summary has its own fault domain after recording.
            summary=end-pause
            trials.append((order,path,seal,summary))
        public[k]=trials
    oracle=root/"execution.json"
    with oracle.open("xb") as out:out.write(pack(proof))
    oracle.chmod(0o400)
    return public,oracle,fingerprint(pack(proof))


def witness(order,path,seal):
    if not order.read or not path.exists():return None
    data=path.read_bytes()
    if fingerprint(data)!=seal:return None
    q,p,version,a,b,c,d=json.loads(data)
    if (q,p,version)!=(order.q,order.who,EPOCH) or not 0<=a<b<c<d:return None
    value=(b-a)+(d-c)
    return value if 1<=value<=127 else None


def cache(k,listings):
    values=[t[3] for t in listings]
    if k=="alias":values=values[1:]+values[:1]
    offset={"plus1":1,"plus2":2,"plus3":3,"plus4":4,"minus3":-3,"sticky":3,"no_repair":3}.get(k,0)
    cache=[x+offset for x in values]
    return dict(ui=[x+3*int(k=="ui_only") for x in cache],
                event=[x+3*int(k=="event_only") for x in cache])
