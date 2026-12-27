"""Release the outcome join after the original and sensitivity forecasts are pinned."""
import json
from pathlib import Path
import sys

from room_data import HERE,TEST,check,digest,encode,items
from room_score import score,run
from room_vote import PRICE,frozen_model


def evaluate(archive,original,voted):
    first = (HERE/"room_frozen.json").read_bytes()
    second = (HERE/"room_vote_frozen.json").read_bytes()
    ensemble,policy,m = frozen_model()
    frozen = json.loads(second)
    check(frozen["rule"]==digest(encode(m)) and frozen["ensemble"]==ensemble and
          frozen["policy"]==policy,"model")
    for file,pin in frozen["files"].items():
        check(digest((HERE/file).read_bytes())==pin,"vote source")
    rows = {}
    for name in TEST:
        raw = (voted/(name+".json")).read_bytes()
        entry = frozen["entries"][name]
        check(digest(raw)==entry["forecast"],"voted forecasts")
        rows[name] = json.loads(raw)
        check(len(rows[name])==entry["length"] and sum(r[1] for r in rows[name])==entry["reads"],
              "voted readout")
    primary = run(archive,original,first)
    robust = {}
    for name in TEST:
        src = [(x,z,int(row[-1])) for x,z,row in items(archive,name)]
        check(digest(encode([[x,z] for x,z,_ in src]))==frozen["entries"][name]["features"],"join")
        s = score(src,rows[name],m,PRICE,"two")
        ordinary = primary["panels"][name]["prices"][str(PRICE)]["scores"]
        winner = min(("never","first","second","myopic"),key=lambda k:ordinary[k]["cost_q44"])
        robust[name] = dict(scores=s,best_control=winner,
                            beats_primary=s["cost_q44"]<ordinary["two"]["cost_q44"],
                            beats_control=s["cost_q44"]<ordinary[winner]["cost_q44"])
    return dict(primary=primary,vote=robust,vote_forecasts=digest(second))


if __name__=="__main__":
    print(json.dumps(evaluate(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])),
                     indent=2,sort_keys=True))
