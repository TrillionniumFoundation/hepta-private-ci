"""Draw a new population without loading any protected or paraphrased text."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from ..scope.convert import FILES,identity,readback,require
from ..scope.registry import Request,MANIFEST,unique,occurrences,words,scope_table
from ..scope.train import args
from ..source import load
from ..replay import save,timed
from .policy import SIZE,WIDTH,EPOCHS

HERE = Path(__file__).parent
SOURCE = ("PLAN.md","train.py","policy.py","run.py","measure.py","test_partners.py",
          "../scope/convert.py","../scope/registry.py","../scope/gates.py","../scope/train.py",
          "../scope/evaluate.py","../context/boundary.py","../context/route.py",
          "../directory/population.py","../directory/routing.py","../ceil/direct.py",
          "../source.py","../joint/bank.py","../solve.py","../replay.py","../locality/project.py")


def fetch(folder,columns):
    code = ("from convert import read,compact;from pathlib import Path;import sys;"
            "sys.stdout.buffer.write(compact(read(Path(sys.argv[1]),1,sys.argv[2:])))")
    data = subprocess.check_output([os.environ["PYARROW_PYTHON"],"-B","-c",code,
                                    str(folder.resolve()),*columns],cwd=HERE.parent/"scope")
    rows = json.loads(data)
    require(len(set(x["case_id"] for x in rows))==len(rows)==19728)
    return rows


def eligible(rows,exclude,tok):
    for x in rows:
        r = x["requested_rewrite"]
        title,pattern = r["subject"],r["prompt"]
        key = words(title)
        if not key or key in exclude or pattern.count("{}")!=1:
            continue
        text = pattern.replace("{}",title)
        if len(occurrences(words(text),key))!=1:
            continue
        a,b = (tok(" "+r[k]["str"],add_special_tokens=False)["input_ids"]
               for k in ("target_new","target_true"))
        if len(a)==len(b)==1 and a!=b:
            yield Request(x["case_id"],text,pattern,title,r["relation_id"],a[0],b[0])


def register(folder,tok,seed):
    require(len(seed)==32 and len(bytes.fromhex(seed))==16)
    old = readback(folder,"registry",MANIFEST)
    exclude = {words(x["requested_rewrite"]["subject"]) for x in old["cases"]}
    rows = fetch(folder,["case_id","requested_rewrite"])
    pool = list(eligible(rows,exclude,tok))
    ordered = list(unique(pool,seed))
    chosen = ordered[:EPOCHS*SIZE*WIDTH]
    subjects = [words(q.subject) for q in chosen]
    require(len(set(subjects))==len(chosen)==EPOCHS*SIZE*WIDTH and not exclude.intersection(subjects))
    counts = dict(old_rows=len(old["cases"]),old_subjects=len(exclude),old_subject_overlap=0,
                  eligible=len(pool),unique=len(ordered),chosen=len(chosen),inputs=len(rows),
                  target_tokens=len(set(c.new for c in chosen)),relations=len(set(c.relation for c in chosen)),
                  subjects=identity(subjects),assigned=identity([vars(c) for c in chosen]))
    return chosen,scope_table(old["patterns"]),counts


def train(folder,model,repo):
    seed = (HERE/"seed.txt").read_text().strip()
    net,tok,_,_,spec = load(model,repo)
    chosen,table,counts = register(folder,tok,seed)
    lock = dict(seed=seed,registration=counts,model=spec["model"],revision=spec["revision"],
                files=FILES,sources={p:sha256((HERE/p).read_bytes()).hexdigest() for p in SOURCE},
                epochs=EPOCHS,size=SIZE,width=WIDTH,challenge_rows_read=0)
    return lock,(chosen,table,net,tok)


if __name__=="__main__":
    f,m,r,o = args()
    (lock,_),cost = timed(lambda:train(f,m,r))
    save(o/"sealed.json",lock)
    save(o/"fit_time.json",cost)
    print(lock["registration"])
