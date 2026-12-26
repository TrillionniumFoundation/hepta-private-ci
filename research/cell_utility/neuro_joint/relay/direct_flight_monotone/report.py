from pathlib import Path
import json
from ..direct_flight_cooperate.report import stats
from ..direct_flight_cooperate.game import score

HERE = Path(__file__).resolve().parent


def compare(panels,baseline,key):
    total = [0]*7
    full = [0]*7
    for panel,old in zip(panels,baseline,strict=True):
        for m,(a,b) in enumerate(zip(panel["methods"][key]["records"],
                                     old["methods"]["learn2"]["records"],strict=True)):
            delta = [int(bool(b[0]&~a[0])),(b[0]&~a[0]).bit_count(),(a[0]&~b[0]).bit_count(),
                     a[1]-b[1],a[2]-b[2],score(a)[1]-score(b)[1],score(a)[3]-score(b)[3]]
            total = [x+y for x,y in zip(total,delta,strict=True)]
            if m==255:
                full = [x+y for x,y in zip(full,delta,strict=True)]
    return total,full


def report():
    data = json.loads((HERE/"results.json").read_bytes())
    base = json.loads((HERE/"../direct_flight_cooperate/results.json").read_bytes())
    for role in ("original","exchanged"):
        for start,end in ((0,1),(1,17)):
            panels = data[role]["observed"]["panels"][start:end]
            old = base[role]["observed"]["panels"][start:end]
            for key in ("local","matched"):
                summary = stats(panels,key)
                print(role,start,key,"synergy",sum(p["methods"][key]["synergy"] for p in panels))
                print("levels",summary["levels"])
                print("guard",summary["positive"])
                print("games",summary["games"])
                print("contrast",compare(panels,old,key))


if __name__=="__main__":
    report()
