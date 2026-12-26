from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_regret.run import HERE as SOURCE,lock as prior_lock,DATA,ROLES,KEYS,receipt_lock
from ..direct_flight_regret.eval import save
from ..direct_flight_regret.game import LAWS
from .score import score,FIELDS
from .bounds import Unresolved

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","bounds.py","wire.py","score.py","test_patch.py",
         "../direct_flight_availability/results.json","../direct_flight_regret/results.json",
         "../direct_flight_regret/source.json","../direct_flight_regret/run.py",
         "../direct_flight_regret/game.py","../direct_flight_regret/eval.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,prior = [json.loads((d/"results.json").read_bytes()) for d in (DATA,SOURCE)]
    check(data["source"]==receipt_lock() and prior["source"]==prior_lock(),"archives")
    out = dict(source=source,prior=digest(prior),fields=FIELDS,laws=LAWS,
               setup=["fresh_bytes","fresh_tables","reused_bytes","changes","empty_resets"])
    for role in (ROLES if order=="0" else ROLES[::-1]):
        for key in (KEYS if order=="0" else KEYS[::-1]):
            old,*fresh = [p["methods"][key]["rows"] for p in data[role]["observed"]["panels"]]
            check(len(fresh)==16,"same order")
            for clock,view in ((False,"sizes"),(True,"clock")):
                dest = out.setdefault(role,{}).setdefault(key,{})[view] = {}
                for cut in (12,15):
                    ref = prior[role][key][view][str(cut)]
                    try:
                        panels = dict(fit=score([fresh],[fresh],clock,cut),
                                      old=score([[old]],[fresh],clock,cut),
                                      held=score([[x] for x in fresh],
                                                 [fresh[:j]+fresh[j+1:] for j in range(len(fresh))],clock,cut))
                    except Unresolved as exc:
                        dest[str(cut)] = dict(unresolved=str(exc))
                        continue
                    check(panels["fit"]["upper"]==list(map(F,ref["certificate"]["opt"])),"previous optimum")
                    for part,item in panels.items():
                        check(item["vectors"][0]["values"][0]==tuple(map(F,ref[part]["double"][0])),"filter")
                    dest[str(cut)] = save(panels)
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
