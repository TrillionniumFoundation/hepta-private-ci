"""Bundle grouped public counts or independently verify HIA and order findings."""
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import branch_device
from branch_study import baseline, study, unpack
from writers import ensure

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def data():
    raw = (HERE/"branch_tables.json.gz").read_bytes()
    ensure(sha256(gzip.decompress(raw)).hexdigest()==read("branch_score")["tables_sha256"],"table hash")
    return raw


def pack(path):
    raw = data()
    src = (HERE/"branch_device.py").read_text()
    program = src.replace("@INPUT@",base64.b64encode(raw).decode()).replace(
        "@SHA@",sha256(gzip.decompress(raw)).hexdigest())
    with path.open("x") as out:
        out.write(program)
    print(sha256(path.read_bytes()).hexdigest())


def compare(a,b):
    a,b = dict(a),dict(b)
    for v in (a,b):
        for field in ("elapsed_ns","device","numpy"):
            v.pop(field)
    ensure(a==b,"reordering or execution environment disagreement")


def check(lib):
    a = read("branch_score")
    base = baseline()
    raw = gzip.decompress(data())
    cpu = read("branch_cpu")
    for key,rows in unpack(raw).items():
        s = study(rows,base[key],lib,True)
        ensure(s==a["panels"][key],"native replay")
        arms = cpu["teachers"][key]["arms"]
        ensure(set(arms)==set(s["scores"]),"arm roster")
        for k,v in s["scores"].items():
            ensure(abs(v["task"]-arms[k]["original_task"])<1e-14 and
                   v["step_q44"]==arms[k]["original_step_q44"],"original order")
        print("ok",key,flush=True)
    ensure(a["passed"]==all(z["passed"] for z in a["panels"].values()), "verdict")
    compare(cpu,branch_device.evaluate(raw,False))
    compare(cpu,read("branch_t4"))
    print("ok all integer task-loss hashes and paired comparisons")


if __name__=="__main__":
    {"pack":pack,"check":check}[sys.argv[1]](Path(sys.argv[2]))
