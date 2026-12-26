"""Finite memory proposals through the published GEPA engine. No LLM or remote calls."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from meter_source import check,packed
from retention_bound import LEVELS,choose

WHEEL = "gepa-0.1.4-py3-none-any.whl"
IMAGE = "12b971039599625c156d2231f6d72a29c31a22e9c237689459b5f1a3c353f532"
ORDER = ("old","mixed","wrong_day","slow","median","flat")
FULL = 2**20


def engine(folder):
    archive = folder/WHEEL
    site = folder/"0.1.4"
    check(sha256(archive.read_bytes()).hexdigest()==IMAGE,"GEPA version")
    with ZipFile(archive) as bundle:
        files = {n for n in bundle.namelist() if n.startswith("gepa/") and n.endswith(".py")}
        observed = {str(p.relative_to(site)) for p in (site/"gepa").rglob("*") if p.is_file()}
        check(files==observed,"GEPA module set")
        for name in files:
            target = site/name
            check(target.resolve().is_relative_to(site.resolve()) and
                  target.read_bytes()==bundle.read(name),"GEPA source")
    sys.path.insert(0,str(site.resolve()))
    import gepa
    check(Path(gepa.__file__).resolve()==(site/"gepa/__init__.py").resolve(),"GEPA import")
    return gepa


class Replay:
    def __init__(self,gepa,measure):
        self.gepa = gepa
        self.measure = measure
        self.visited = {"old"}
        self.evaluated = []
        self.seen = {}
        self.proposals = []
        self.records = sha256()

    def evaluate(self,batch,candidate,capture_traces=False):
        name = candidate["memory"]
        check(name in self.visited and len(candidate)==1,"unannounced method")
        first = len(batch)==74
        indices = list(range(74)) if first else list(range(74,111))
        check(sorted(batch)==indices,"batch")
        raw = [self.measure(name,i) for i in batch]
        check(all(type(x)==int and 0<=x<=10**6 for x in raw),"utility")
        ordered = [x for _,x in sorted(zip(batch,raw,strict=True))]
        check(self.seen.setdefault((name,first),ordered)==ordered,"repeat")
        self.evaluated.append([name,len(batch),sum(raw)])
        self.records.update(packed([name,batch,raw]))
        return self.gepa.EvaluationBatch(outputs=raw,scores=[1-x/FULL for x in raw],
                                         trajectories=list(zip(batch,raw,strict=True))
                                         if capture_traces else None)

    def make_reflective_dataset(self,candidate,eval_batch,components_to_update):
        check(components_to_update==["memory"] and len(eval_batch.trajectories)==74,"reflection")
        return {"memory":[{"week":i//37,"loss":x} for i,x in eval_batch.trajectories]}

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        parent = candidate["memory"]
        examples = reflective_dataset["memory"]
        weeks = [sum(d["loss"] for d in examples if d["week"]==w) for w in range(2)]
        step = -1 if weeks[1]>weeks[0] else 1
        for j in range(1,len(ORDER)):
            key = ORDER[(ORDER.index(parent)+step*j)%len(ORDER)]
            if key not in self.visited:
                self.visited.add(key)
                self.proposals.append([parent,key])
                return {"memory":key}
        raise ValueError("extra proposal")


def optimize(gepa,measure,g):
    a = Replay(gepa,measure)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf):
        result = gepa.optimize(seed_candidate={"memory":"old"},trainset=list(range(74)),
                               valset=list(range(74,111)),adapter=a,reflection_minibatch_size=74,
                               skip_perfect_score=False,stop_callbacks=lambda state:len(a.proposals)>=5,
                               max_metric_calls=962,display_progress_bar=False,
                               track_best_outputs=False,seed=71+g)
    chosen = result.best_candidate["memory"]
    accepted = [entry["memory"] for entry in result.candidates]
    expected = ["old"]
    log = iter(a.evaluated)
    def confirm(name,size):
        value = sum(a.seen[name,size==74])
        check(next(log,None)==[name,size,value],"accounting")
        return value
    confirm("old",37)
    for p,q in a.proposals:
        check(p in expected and q not in expected,"mutation")
        baseline = confirm(p,74)
        proposed = confirm(q,74)
        if proposed<baseline:
            confirm(q,37)
            expected.append(q)
        else:
            check((q,False) not in a.seen,"unaccepted validation")
    check(expected==accepted and next(log,None) is None,"frontier")
    count = sum(n for _,n,_ in a.evaluated)
    check(a.visited==set(ORDER) and result.total_metric_calls==count==740+37*len(accepted),"budget")
    check(chosen==min(accepted,key=lambda s:sum(a.seen[s,False])),"validation")
    panel = {}
    for name in accepted:
        all_weeks = a.seen[name,True]+a.seen[name,False]
        panel[name] = [sum(all_weeks[i::37]) for i in range(37)]
    info = dict(gepa=chosen,accepted=accepted,proposals=a.proposals,calls=count,
                trace=a.records.hexdigest(),evaluated=a.evaluated)
    return panel,info


def judges(panel,gepa_winner,native):
    picks = {origin:[choose(panel,name,k,native) for k in LEVELS]
             for origin,name in (("D","old"),("G",gepa_winner))}
    return dict(P=picks["D"][0],H=picks["D"][1],choices=picks)


def selftest(folder):
    module = engine(folder)
    points = []
    for seed in range(10):
        def read(name,index):
            i = ORDER.index(name)
            if seed==0:
                return 0
            if seed==1:
                return 10**6
            if seed==2:
                return (5-i)*1000 if index<74 else i*1000
            return (7193*(seed+i+1)*(index+1)+i)%1000001
        panel,info = optimize(module,read,seed)
        points.append([info["calls"],info["gepa"],len(panel),info["trace"]])
    check(points[0][0]==points[1][0]==777 and points[2][0]>=814,"test")
    return dict(results=points,archive=IMAGE)


if __name__=="__main__":
    print(json.dumps(selftest(Path(sys.argv[1])),sort_keys=True,indent=2))
