"""Replay grouped learning and sparse circuits with public numeric inputs only."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import subprocess
import sys
from menu import check,encode

HERE = Path(__file__).resolve().parent
CHAIN = {"menu_graph","menu_check","calc_graph","calc_choice"}
NAMES = ["menu","menu_budget","menu_value","menu_label","calc_peer","calc_graph","menu_check","menu_graph","calc_choice"]
TOL = {"menu_label":("max_error",),"menu_graph":("table","error"),"menu_value":("verified","max_error")}


def same(name,a,b):
    if name in TOL:
        x,y = a,b
        for k in TOL[name][:-1]:
            x,y = x[k],y[k]
        k = TOL[name][-1]
        for v in (x.pop(k),y.pop(k)):
            check(0<=v<1e-10,"numeric tolerance")
    check(encode(a)==encode(b),"selection or score: "+name)
    check(not a.get("production") and not a.get("settlement"))


def run(gsm,svamp,cog,menu,chain):
    with TemporaryDirectory(prefix="menu-replay-") as tmp:
        root = Path(tmp)
        acts,label,peers = root/"actions",root/"label",root/"peers"
        calls = dict(menu=[menu,acts],menu_budget=[menu,root/"budget"],menu_value=[menu,root/"value"],
                     menu_label=[menu,label],calc_peer=[gsm,svamp,cog,peers],calc_graph=[gsm,svamp,cog,HERE],
                     menu_check=[menu,HERE,acts],menu_graph=[menu,HERE,label,root/"graph"],
                     calc_choice=[gsm,svamp,cog,HERE,peers])
        def invoke(name):
            base = chain if name in CHAIN else HERE
            args = [sys.executable,"-B",str(base/(name+".py")),*map(str,calls[name])]
            print("Replaying "+name,file=sys.stderr,flush=True)
            env = dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
            fresh = subprocess.check_output(args,cwd=base,env=env)
            previous = (base/(name+".json")).read_bytes()
            same(name,json.loads(fresh),json.loads(previous))
            if name not in TOL:
                check(fresh==previous)
            return dict(name=name,sha256=sha256(previous).hexdigest(),byte_identical=fresh==previous,
                        numerical_tolerance=list(TOL.get(name,())))
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(invoke,NAMES[:6]))+list(pool.map(invoke,NAMES[6:]))
    return dict(files=results,verified=len(results),production=False,external_models=False,settlement=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gsm","svamp","cog","menu","chain"):
        parser.add_argument("--"+name,type=Path,required=True)
    paths = vars(parser.parse_args())
    print(encode(run(**{k:v.resolve() for k,v in paths.items()})).decode())
