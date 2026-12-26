"""Read-only audit of two public branches. No execution of code from the compared commits."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys

TEACHER = "323504fc2885824434992043ca70601e23221ff1"
CIRCUIT = "59eb3fff3c1d2102860a2ea7f1972f4c9ca1752e"
TRIAL = "research/cell_utility/neuro_joint/student_teacher_anytime/"
ROUTE = "research/cell_utility/circuit_transfer/request_result.json"


def check(ok):
    if not ok:
        raise ValueError("peer snapshot mismatch")


def probe(trees,objects):
    files = {}
    def load(rev,name):
        oid = subprocess.check_output(["git","-C",trees,"--no-lazy-fetch","rev-parse",rev+":"+name]).strip()
        raw = subprocess.check_output(["git","-C",objects,"--no-lazy-fetch","cat-file","blob",oid])
        check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest().encode()==oid)
        files[name] = dict(blob=oid.decode(),digest=sha256(raw).hexdigest())
        return json.loads(raw)
    trial = load(TEACHER,TRIAL+"results.json")
    decisions = load(TEACHER,TRIAL+"selection.json")
    check(trial["passed"] and trial["training"]==files[TRIAL+"selection.json"]["digest"])
    summaries = {}
    for group in ("standard","varied"):
        panels = decisions["panels"][group]
        meter = decisions["meter"][group]
        check(len(panels)==16 and meter["events"]==16*48*512)
        names = ("fixed","cycle","uniform","reactive")
        sources = {name:[] for name in names}
        differences = Counter()
        for p in panels:
            for name in names:
                r = p["choices"][name]["trajectory"]
                check(len(r)==48)
                sources[name].extend(r)
            for f,a in zip(sources["fixed"][-48:],sources["reactive"][-48:],strict=True):
                differences["both" if f[0] and a[0] else "fixed" if f[0] else
                            "reactive" if a[0] else "neither"] += 1
        arms = {}
        for name,rows in sources.items():
            bill = meter["bills"][name]
            receipts = 100*bill["correct"]-2*bill["reads"]-bill["color"]-bill["joint"]
            cost = F(receipts,100*meter["events"])
            check(receipts==bill["points"] and cost==F(trial["billing"][group][name]["net"]))
            check(sum(meter["counts"][name])==meter["events"])
            for index,n in enumerate((128,512)):
                key = f"{name}/trajectory/{n}/"
                ever = trial["results"][group][key+"ever"]
                end = trial["results"][group][key+"terminal"]
                at = sum((bits>>index)&1 for _,bits,_ in rows)
                used = [t for t,_,_ in rows if 0<t<=n]
                check(len(used)==ever["adopted"] and at==end["adopted"])
                check(ever["times"]["reverted"]==len(used)-at and
                      ever["times"]["unused"]==sum(n-t for t in used))
                check(F(ever["net"])-F(ever["base"])==F(ever["delta"])==F(ever["future_2048"])/2048)
            arms[name] = dict(first=len(used),terminal=at,reads=bill["reads"],correct=bill["correct"],
                              billed=str(cost),reported_expected=ever["delta"],
                              teachers=sum(z>0 for z in meter["counts"][name]))
        contrast = {k:str(F(arms["reactive"][k])-F(arms["fixed"][k])) for k in ("reported_expected","billed")}
        summaries[group] = dict(arms=arms,paired=differences,contrast=contrast,events=meter["events"])
    route = load(CIRCUIT,ROUTE)
    choice = F(route["selected"])
    ridge = F(route["reference"]["ridge"]["macro"])
    check(not route["installed"] and route["exposed"] and F(route["priced"])<choice<ridge)
    return dict(code=sha256(Path(__file__).read_bytes()).hexdigest(),objects=files,teacher=TEACHER,
                circuit=CIRCUIT,panels=summaries,
                route=dict(delta=str(choice-ridge),after_price=str(F(route["priced"])-ridge),
                           changed=route["changed"],improved=route["improved"],lost=route["lost"]))


if __name__=="__main__":
    print(json.dumps(probe(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
