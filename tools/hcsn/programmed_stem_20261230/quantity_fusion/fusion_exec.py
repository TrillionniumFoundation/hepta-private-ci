"""Private worker, started in an isolated Python interpreter by batch.py."""
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
import hashlib,json,sys
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(D))
from policy import ARMS,PRIMARY,canonical,classify,routes
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check_sources():
    lock=(D/"DEPENDENCIES.sha256").read_bytes()
    if sha(lock)!="c638b3c79efd9d99b28a419246a45328701fbc6b0ff9f9c94bd2a15d8cbc9d45":
        raise ValueError("dependency lock")
    for line in lock.decode().splitlines():
        pin,name=line.split()
        source=D/name
        if sha(source.read_bytes())!=pin:raise ValueError("dependency version")
        if source.name=="MODEL.sha256":
            for row in source.read_text().splitlines():
                h,py=row.split()
                if sha((source.parent/py).read_bytes())!=h:raise ValueError("source version")
check_sources()
sys.path.insert(0,str(E/"quantity_language"))
import batch as legacy
sys.path.insert(0,str(E/"quantity_algebra"))
import program as algebra
sys.path.insert(0,str(E/"quantity_entity"))
from machine import Read,Bank,EntityBank,Ledger,LinearCell,from_layers
for name,f in (("batch","quantity_language"),("program","quantity_algebra"),("machine","quantity_entity"),
               ("observe","quantity_binding"),("role_logic","quantity_roles")):
    if Path(sys.modules[name].__file__).resolve().parent!=E/f:raise ValueError("module origin")

IMAGE="94a2a33a87c8054a5abaf275fe1793935839efa4fcc9cebb9159bcf575f500cc"
BASE="725637b59183b91aa7f13065451cd893519759732b976aea7415caf97cce88f6"
def model(w):
    packet=(w/"binding/algebra_image.u8").read_bytes()
    if sha(packet)!=IMAGE:raise ValueError("combined image")
    matrix=np.frombuffer(packet,"u1").reshape(38,2560,28)
    if not np.array_equal(matrix[34],algebra.field()):raise ValueError("algebra image")
    prior=legacy.image(w,"10")
    if sha(prior.tobytes())!=BASE or not np.array_equal(matrix[:34],prior[:34]):
        raise ValueError("reference prefix")
    for i,name in enumerate(("algebra","entities","roles","relations"),34):
        if matrix[i].tobytes()!=(w/"binding"/(name+".u8")).read_bytes():
            raise ValueError("supplementary layer")
    return matrix

def entity_reader(m,mode):
    return (Read(m,mode,m[37].ravel()),Bank(m[36].ravel(),mode),EntityBank(m[35].ravel(),mode))

def predict(w,questions):
    clocks=Counter()
    started=perf_counter_ns()
    t=started
    m=model(w)
    weighted=entity_reader(m,"primary")
    rules=entity_reader(m,"direct")
    reader=algebra.Reader(m[34])
    clocks["image_and_readers"]=perf_counter_ns()-t
    t=perf_counter_ns()
    previous,meta=legacy.assess(w,questions,"10","primary")
    if meta["image"]!=BASE:raise ValueError("reference")
    clocks["T10_previous"]=perf_counter_ns()-t
    t=perf_counter_ns()
    out={k:[] for k in ARMS}
    gate=Counter()
    clashes=Counter()
    with LinearCell(w/"deps",*from_layers(m),checkpoint=w/"tiers/1B") as h:
        clocks["one_billion_and_hia_setup"]=perf_counter_ns()-t
        if h.identity["number"]["kind"]!="1B":raise ValueError("physical digit plane")
        for s,old in zip(questions,previous,strict=True):
            t=perf_counter_ns()
            p=Ledger(*weighted)
            v=p.answer(s,h)
            kind=classify(p)
            clocks["entity"]=clocks["entity"]+perf_counter_ns()-t
            t=perf_counter_ns()
            a=reader.answer(s)
            clocks["algebra"]=clocks["algebra"]+perf_counter_ns()-t
            t=perf_counter_ns()
            d=Ledger(*rules)
            u=d.answer(s,h)
            direct_kind=classify(d)
            direct_answer=algebra.direct(s)
            clocks["direct_candidates"]=clocks["direct_candidates"]+perf_counter_ns()-t
            t=perf_counter_ns()
            row,conflict=routes(s,old,v,kind,a,u,direct_kind,direct_answer,algebra.observe,algebra.CHARS)
            if (kind,canonical(v),canonical(a))!=(direct_kind,canonical(u),canonical(direct_answer)) or row[PRIMARY]!=row["direct"]:
                raise ValueError("unequal direct policy")
            for arm in ARMS:out[arm].append(row[arm])
            gate[kind]+=1
            clashes[kind]+=int(conflict)
            clocks["policy_and_checks"]=clocks["policy_and_checks"]+perf_counter_ns()-t
        digits=h.identity["number"]["model"]
    clocks["worker"]=perf_counter_ns()-started
    return dict(answers=out,summary=dict(gates=dict(gate),conflicts=dict(clashes),
                image=IMAGE,base=BASE,number=digits,direct_checked=len(questions)),time_ns=dict(clocks))

if __name__=="__main__":
    if not __debug__:raise RuntimeError("checks required")
    requests=json.loads(sys.stdin.buffer.read().decode("utf8"))
    if type(requests) is not list or any(type(s) is not str for s in requests):
        raise ValueError("raw questions only")
    payload=predict(Path(sys.argv[1]),requests)
    sys.stdout.buffer.write(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode())
