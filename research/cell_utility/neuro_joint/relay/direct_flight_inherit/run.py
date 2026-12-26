from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_coupled.run import HERE as BASIS,lock as prior_lock,DATA,receipt_lock,reduce_rows
from .history import METHODS,POINTS,distribution,upper,transfer,summarize
from .replay import repeated

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","history.py","replay.py","test_history.py",
         "../direct_flight_availability/source.json","../direct_flight_availability/results.json",
         "../direct_flight_availability/run.py","../direct_flight_coupled/source.json",
         "../direct_flight_coupled/results.json","../direct_flight_coupled/run.py",
         "../direct_flight_coupled/loss.py","../direct_flight/simulator.py")
ORDER = ("observed","reverse","uniform","min","max")
TRANSFER = ("states","bits","bytes","attached","standalone","paired_labels")


def save(x):
    if isinstance(x,F):
        return str(x)
    if isinstance(x,dict):
        return {str(k):save(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):
        return [save(v) for v in x]
    return x


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def compare(tapes,copies,reverse):
    x = [t[0][1] for t in tapes if t]*copies
    original = tuple(t[1][1] for t in tapes if len(t)==2)
    y = original*copies
    m = len(tapes)*copies
    k = len(y)
    check(all(21<=v<=30 for v in x) and all(12<=v<=15 for v in y),"payoff support")
    gas = 2*m
    base = F(sum(x),2)-11*len(x)
    clairvoyant = F(sum(y)-11*k,4)
    optimal = upper(k,0,F(sum(y),k) if y else F(0))
    check(0<=optimal<=clairvoyant,"known mechanism")
    rows = {}
    for method in (METHODS[::-1] if reverse else METHODS):
        record = distribution(y,method)
        check(record["mixed"]["net"][2]<=optimal,"uniform reference")
        record["transfer"] = transfer(method,k,m)
        record["replayed"] = {law:repeated(original,method,law=="persistent")[copies]
                              for law in ("iid","persistent")}
        for law in ("iid","persistent"):
            rep = record["replayed"][law]
            check(rep[2]<=min(F(len(original),2),rep[1]),"distinct paid observations")
            if copies==1:
                check(rep[:2]==[record[law]["net"][0],record[law]["stats"][0]],"independent equality")
        rows[method] = record
    check(rows["edit"]==rows["bp"] and rows["reset"]==rows["reset_bp"],"readout agreement")
    # Prefixes count eligible positions before the random double gate.
    prefixes = {}
    if copies==1:
        for method in METHODS:
            prefixes[method] = {law:[summarize(y[:j],method,law)["net"][0] for j in range(k+1)]
                                for law in ("iid","persistent")}
    return save(dict(deployments=m,triggers=len(x),first_gross=sum(x),eligible=k,second_gross=sum(y),
                     setup=gas,gate_net=base,mixed_information_bound=optimal,
                     mixed_known_law=clairvoyant,strategies=rows,prefix=prefixes))


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,prior = [json.loads((d/"results.json").read_bytes()) for d in (DATA,BASIS)]
    check(data["source"]==receipt_lock() and prior["source"]==prior_lock() and
          prior["archive"]==digest(data),"archives")
    out = dict(source=source,previous=digest(prior),metrics=POINTS,order=ORDER,
               carry=TRANSFER,repeat=("net","purchases","distinct_purchases"))
    rev = order=="1"
    for role in (("exchanged","original") if rev else ("original","exchanged")):
        for key in ("matched","gate","local"):
            old,*fresh = [reduce_rows(p["methods"][key]["rows"]) for p in data[role]["observed"]["panels"]]
            check(len(fresh)==16,"deployment set")
            group = out.setdefault(role,{})[key] = {}
            for name,panels in (("old",[old]),("fresh",fresh)):
                # Compute identical tape combinations only once in the output.
                values = {}
                for n in ((8,4,2,1) if rev else (1,2,4,8)):
                    record = compare(panels,n,rev)
                    k = digest(record)
                    values[str(n)] = k
                    out.setdefault("tables",{})[k] = record
                group[name] = values
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
