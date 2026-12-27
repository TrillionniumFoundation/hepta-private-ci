"""Join the precommitted C forecasts and the sensor policy with original outcomes."""
from pathlib import Path
import json
import sys
from room_data import check,digest,encode
from site_data import HERE, FRONTIER, N, label, raw, read
from site_native import Q
from site_score_pairs import grade


def score(archive,c0,c1,purchases):
    pin = read(HERE/"site_pin.json")
    for k,h in pin["files"].items():
        check(digest((HERE/k).read_bytes())==h,"source gate")
    predictions = (c0/"predictions.json").read_bytes()
    check(predictions==(c1/"predictions.json").read_bytes(),"same cold forecast bytes")
    checks = read(HERE/"site_cold.json")
    check(len(checks)==2,"restart")
    for folder,r in zip((c0,c1),checks,strict=True):
        check(digest(predictions)==r["forecasts"] and
              r["training"]==digest((HERE/"site_training.json").read_bytes()) and
              r["pin"]==digest((HERE/"site_pin.json").read_bytes()),"frozen")
        reader = r["native"]["readers"][0]
        for k in ("request","result"):
            check(digest((folder/"c"/(k+".json")).read_bytes())==reader[k],"reader bytes")
    check(checks[0]["native"]["readers"]==checks[1]["native"]["readers"],"cold receipts")
    a = grade(archive,purchases)
    rows = raw(archive)
    actual = [[i+1,label(rows[i+16])] for i in range(FRONTIER,N-16,17)]
    records = json.loads(predictions)
    check([r[0] for r in records]==[a[0] for a in actual],"alignment")
    check(len(actual)==211 and all(r[3]==Q//2 for r in records),"control and sample")
    scores = {}
    for j,k in enumerate(("gradient","box","half","frequency"),1):
        losses = [(x[j]-Q*y)**2 for x,(_,y) in zip(records,actual,strict=True)]
        correct = sum((x[j]*2>=Q)==bool(y) for x,(_,y) in zip(records,actual,strict=True))
        scores[k] = dict(sum_q48=sum(losses),brier=sum(losses)/(Q*Q*len(actual)),
                         correct=correct,losses=digest(encode(losses)))
    floor = min(scores[k]["sum_q48"] for k in ("half","frequency"))
    ok = [k for k in ("gradient","box") if scores[k]["sum_q48"]<floor]
    return dict(purchases=a,reader=dict(n=len(actual),positive=sum(y for _,y in actual),
                labels=digest(encode(actual)),forecasts=digest(predictions),scores=scores,
                beats_both=ok,box_minus_gradient=scores["box"]["sum_q48"]-scores["gradient"]["sum_q48"]),
                cold=digest((HERE/"site_cold.json").read_bytes()))


if __name__=="__main__":
    print(json.dumps(score(*(Path(a) for a in sys.argv[1:])),indent=2,sort_keys=True))
