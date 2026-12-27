"""Per-event coalition outcomes for optional pair information, keeping base counts fixed."""
from collections import Counter
from pathlib import Path
import json
import sys

import order_pair as p
from order_repeat import check,ask,NAMES

METHODS = (p.FIXED,(2,1))


def outcome(train,h,test):
    owners = [v for i,v in enumerate(NAMES) if i!=h]
    banks = [p.bank(rows) for i,rows in enumerate(train) if i!=h]
    extras = [Counter({k:v for k,v in c.items() if isinstance(k[0],tuple)}) for c in banks]
    base = sum((c-e for c,e in zip(banks,extras)),Counter())
    check(all(isinstance(k[0],int) for k in base))
    bits = {p.label(u):[0 for _ in test] for u in METHODS}
    for mask in range(8):
        combined = base.copy()
        for j,c in enumerate(extras):
            if mask>>j&1:
                combined.update(c)
        predict,_ = p.behavior(combined)
        for u in METHODS:
            for i,seq in enumerate(test):
                actual = p.rollout(predict,ask(seq),u)[0]
                if actual==seq:
                    bits[p.label(u)][i] |= 1<<mask
        if mask==7:
            check(combined==sum(banks,Counter()))
    # One entry for each nonempty unordered context. Both directions are fields of that entry.
    keys = {p.label(u):[len({k for k,y in c if k[0]>=u[0]}) for c in extras] for u in METHODS}
    return dict(owners=owners,keys=keys,success={k:bytes(v).hex() for k,v in bits.items()})


def report(folder,tel):
    folds = {name:outcome(train,h,y) for name,train,dev,h,y in p.s.panels(folder,tel)}
    previous = json.loads(Path(__file__).with_name("order_pair.json").read_bytes())["folds"]
    for k,fold in folds.items():
        for method,bits in fold["success"].items():
            actual = bytes.fromhex(bits)
            base = previous[k]["results"][p.label(p.PRIOR)]
            check([len(actual),sum(n&1 for n in actual)]==base[:2])
            check(sum(n>>7 for n in actual)==previous[k]["results"][method][1])
    return dict(folds=folds,external=False,baseline="all_transition_counts")


if __name__=="__main__":
    print(p.s.tele.wire(report(*map(Path,sys.argv[1:]))),end="")
