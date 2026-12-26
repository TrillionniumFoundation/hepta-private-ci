"""Paired checks and break-even prices for precisely the same successful answers."""
from collections import Counter
import json
from pathlib import Path

from stream_owner import require
from .randomization import review
from .summary import summary


def account(data):
    scores = summary(data)
    fees = scores["fees"]
    rates = {
        "ticket":fees["transfer"],
        "reader":fees["transfer"]+fees["reader"],
        "both":fees["transfer"]+fees["reader"]+fees["writer"],
        "paid_training":fees["transfer"]+fees["reader"]+fees["writer"]+
                        fees["teaching"]+fees["training_activation"],
    }
    stats = scores["stats"]
    table = {}
    for comparison in ("fixed","oracle_fixed","SS","DD","hand","opposite","swapped","counter","withdrawal"):
        baseline,student = stats[comparison],stats["student"]
        saved = baseline["requests"]-student["requests"]
        require(saved == student["early"]-baseline["early"], "answer within two")
        require(baseline["found"] == student["found"] and baseline["no_match"] == student["no_match"],
                "no lost terminal")
        require(105*saved == baseline["bytes"]-student["bytes"], "measured bytes")
        table[comparison] = {key:dict(minimum_price=fee//saved+1 if saved>0 else None,
                                      net=105*saved-fee,short_net=5*saved-fee,
                                      runs=fee//(105*saved)+1 if saved>0 else None)
                             for key,fee in rates.items()}
    swaps = Counter()
    for fold in data["folds"]:
        client = fold["service"]
        require(client["audit"]["all_options"] == 1260,"complete candidates")
        require(fold["training_audit"]["all_options"] == 840,"complete teaching candidates")
        require(client["results"]["student"]["usage"]["selected"]==
                client["results"]["withdraw"]["usage"]["fallback"], "withdrawal")
        for label,policy in (("fixed",fold["training"]["fixed"]),("hand","DS")):
            for pattern,n in client["audit"]["opportunities"].items():
                if pattern == "first":
                    continue
                i = "EP".index(pattern[0])
                actual = client["choice"][i]
                counter = policy[i]
                m = pattern[1:]
                swaps.update({label+"_changed":n*int(counter != actual),
                              label+"_better":n*int(actual in m and counter not in m),
                              label+"_worse":n*int(counter in m and actual not in m)})
    require(swaps["fixed_better"]-swaps["fixed_worse"]==scores["requests_saved"],"paired outcome")
    return dict(prices=table,paired=swaps,fees=rates,
                json_total=sum(f["reader_pipe"]["json_bytes"] for f in data["folds"]),
                sensitivity=review(data))


if __name__=="__main__":
    print(json.dumps(account(json.loads((Path(__file__).parent/"cross.json").read_text())),
                     indent=2,sort_keys=True))
