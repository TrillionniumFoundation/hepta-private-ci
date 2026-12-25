"""Fixed panel and fee binding. Forecasts and evaluations live in separate processes."""
from hashlib import sha256
from pathlib import Path
from struct import Struct
import json

N=96
PUBLIC=Struct("<4B3f")
PRIVATE=Struct("<Q3f")
STEPS=("capture-first","a-abstain","b-proposal","b-parent","c-next-use","b2-proposal","b2-parent","c2-next")


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def frozen(path,data):
    with path.open("xb") as f:
        f.write(data)


def load(path,expected):
    data=path.read_bytes()
    check(sha256(data).hexdigest()==expected,"wrong bytes")
    return data


class Case:
    def __init__(self,folder,name,act):
        self.out=Path(folder).resolve()
        self.inputs=self.out.parent
        self.manifest=json.loads((self.inputs/"manifest80.json").read_bytes())
        step=STEPS.index(name)
        schedule=int((self.out/"schedule").read_text())
        check(schedule in (0,1) and act in ("read","abstain"),"schedule")
        self.panel=(0,0,1,1,2,3,3,4)[step]
        self.start=self.panel*N
        self.action=int(act=="read")
        self.fee=0 if step<2 else int((step>=5)^bool(schedule))*256
        self.meta=[self.panel,act,self.fee]
        self.tag=name
        self.prediction=self.out/(name+".pred")
        self.score=self.out/(name+".score")

    def data(self,key,form):
        raw=load(self.inputs/key,self.manifest["files"][key])
        check(len(raw)==5*N*form.size,"rows")
        return list(form.iter_unpack(raw))[self.start:self.start+N]

    def public(self):
        return self.data("states.bin",PUBLIC)
