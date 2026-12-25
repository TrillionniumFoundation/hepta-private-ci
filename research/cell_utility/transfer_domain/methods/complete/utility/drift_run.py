"""Local aggregate-only replay. Compare the same frozen dialogues without updating any model."""
import argparse
import json
from pathlib import Path
from time import monotonic_ns,process_time_ns

from . import drift_replay as replay,drift_bounds as bounds
from .aggregate import require,digest,HERE

REPAIR = "94c5653e0149f8570be35aee0bf15413a8f45d017752abafaa98d8d3eb04bafe"


def pins():
    sources = {**replay.locks(),**{f:digest(HERE/f) for f in ("drift_bounds.py","drift_run.py")}}
    require(digest(HERE.parent/"repair.json")==REPAIR,"changed historical outcome")
    return {**sources,"../repair.json":REPAIR}


def now():
    return process_time_ns(),monotonic_ns()


def interval(begin,end):
    return dict(analyst_cpu_ns=end[0]-begin[0],wall_ns=end[1]-begin[1])


def study(archive,engine):
    lock = pins()
    model = bounds.load(engine)
    start = now()
    groups = replay.measure(archive,REPAIR)
    middle = now()
    answer = bounds.analyze(groups,model)
    end = now()
    require(pins()==lock and bounds.digest(engine)==bounds.ENGINE,"changed program")
    return dict(schema="private-service-drift-v1",plan=replay.PLAN,
                generic_engine=bounds.ENGINE,pins=lock,**answer,
                frozen_aggregates_reproduced=True,new_independent_groups=0,
                benefit=None,cost=None,net_benefit=None,
                execution=False,statistical_authority=False,reward=False),dict(
                    replay=interval(start,middle),extrema_and_checks=interval(middle,end))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("archive","engine","times"):
        parser.add_argument(item,type=Path)
    args = parser.parse_args()
    doc,costs = study(args.archive,args.engine)
    args.times.write_text(json.dumps(costs,indent=2,sort_keys=True)+"\n")
    print(json.dumps(doc,indent=2,sort_keys=True,allow_nan=False))
