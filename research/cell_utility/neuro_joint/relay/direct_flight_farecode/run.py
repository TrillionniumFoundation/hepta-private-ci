from hashlib import sha256
from pathlib import Path
import json
import sys

from ..direct_flight.run import elapsed,tick
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_prior.run import HERE as PRIOR,lock as old_lock
from ..direct_flight_prior.stream import lock as stream_lock,replay
from ..direct_flight_prior.learning import RULES,TRAINED,fit,project
from .codec import NAMES,CODES
from .service import measure,FIELDS

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","codec.py","service.py","run.py",
         "test_fares.py","../direct_flight_prior/source.json","../direct_flight_prior/results.json",
         "../direct_flight_prior/stream.json","../direct_flight_meter/pool.py",
         "../direct_flight_meter/counter.py","../direct_flight_meter/study.py",
         "../direct_flight_carry/codec.py","../direct_flight_meter/codec.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo,order,clock_path):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"program")
    old = json.loads((PRIOR/"results.json").read_bytes())
    freeze = json.loads((PRIOR/"stream.json").read_bytes())
    check(old_lock()==old["source"] and freeze["source"]==stream_lock()
          and digest(freeze)==old["previous"],"stream source")
    results = dict(source=source,previous=digest(old),rules=list(RULES),codes=list(NAMES),fields=list(FIELDS))

    def score(name,i,days,requests,outcomes,reverse,clocks):
        reference = old[name][i]
        comparison = {}
        for rule in reversed(RULES) if reverse else RULES:
            empty = [[{} for _ in range(8)] for _ in days]
            forecasts = empty
            if rule in TRAINED:
                forecasts,learning = fit(rule,days,{})
                check(learning==reference["learning"][rule],"daily state")
            frames,extra = project(rule,days,forecasts)
            base = reference["profiles"][rule]
            check(digest(frames)==base["candidates"] and extra==base["extra"],"forecast receipts")
            items = {}
            previous = None
            for label in ("legacy",*(reversed(NAMES[1:]) if reverse else NAMES[1:])):
                t = tick()
                row,trace = measure(frames,requests,outcomes,CODES.get(label),reverse,
                                    base if label=="legacy" else previous)
                if label=="legacy":
                    previous = trace
                clocks.setdefault("market",{}).setdefault(label,[]).append(elapsed(t))
                items[label] = row
            comparison[rule] = items
        check(comparison["mean"]==comparison["normalized"],"unchanged equivalence")
        results.setdefault(name,[]).append(comparison)

    check(replay(repo,order,clock_path,score,freeze)==freeze,"original paid stream")
    return results


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
