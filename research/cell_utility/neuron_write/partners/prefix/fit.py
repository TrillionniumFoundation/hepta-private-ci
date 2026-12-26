"""Exclude old subjects and seal the program before reading new paraphrases and neighbors."""
from hashlib import sha256
import json
from pathlib import Path
from ..policy import SIZE,WIDTH,EPOCHS
from ..train import HERE as PRIOR,train,fetch,identity,eligible,args
from ...scope.registry import MANIFEST,readback,words,unique
from ...replay import save,timed
from ...solve import need

HERE = Path(__file__).parent
SOURCE = ("PLAN.md","fit.py","gate.py","run.py","test_gate.py","../run.py","../train.py")


def fit(folder,model,repo):
    seed = (HERE/"seed.txt").read_text().strip()
    need(len(bytes.fromhex(seed))==16 and len(seed)==32)
    prior,(chosen,table,net,tok) = train(folder,model,repo)
    need(prior==json.loads((PRIOR/"sealed.json").read_bytes()))
    previous = {words(r.subject) for r in chosen}
    exclude = {words(x["requested_rewrite"]["subject"])
               for x in readback(folder,"registry",MANIFEST)["cases"]}|previous
    inputs = fetch(folder,["case_id","requested_rewrite"])
    bank = list(unique(eligible(inputs,exclude,tok),seed))
    draw = bank[:SIZE*WIDTH*EPOCHS]
    names = [words(x.subject) for x in draw]
    need(len(set(names))==len(draw)==3072 and not exclude.intersection(names))
    lock = dict(source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCE},
                seed=seed,prior=identity(prior),available=len(bank),excluded=len(exclude),
                chosen=len(draw),subjects=identity(names),assignments=identity([vars(x) for x in draw]),
                templates=len(set(x.template for x in draw)),relations=len(set(x.relation for x in draw)),
                targets=len(set(x.new for x in draw)),new_challenge_fields_used=0)
    return lock,(chosen,draw,table,net,tok)


if __name__=="__main__":
    f,m,r,o = args()
    (data,_),clock = timed(lambda:fit(f,m,r))
    save(o/"sealed.json",data)
    save(o/"fit_time.json",clock)
    print(data["chosen"],data["assignments"])
