"""Test HIA boundaries and the exact upstream adapter on synthetic records before release."""
from itertools import product
import json
from pathlib import Path
from random import Random
import sys

from gepa_native import BAD,Machine,check,verify_gepa
from gepa_search import METHODS,Search,call,utility


def probes(machine,framework):
    ranks = 0
    picks = 0
    for n,s,g in product((1,4,17,128),(0,1,10000,1279999,1280000),range(-128,129)):
        code = machine.rank(s,n,g)
        check(code==(s*n+10000*(g+128))*2097152+s,"primary key")
        ranks += 1
    for n in range(1,129):
        for a,d,h,k in product((0,5000*n,9900*n),(-1,0,1),(0,1,n),(0,1,n)):
            b = a+100*n+d
            if b>10000*n:
                continue
            check(machine.accept(a,b,n,h,k)==int(d>=0 and h>=k),"gate tie")
            picks += 1
    invalid = (machine.key(1280001,1,128),machine.key(0,0,0),machine.key(0,129,1),
               machine.key(0,1,257),machine.choose(0,0,0,0,0),machine.choose(0,0,129,0,0),
               machine.choose(10001,0,1,0,0),machine.choose(0,10001,1,0,0),
               machine.choose(0,0,1,2,0),machine.choose(0,0,1,0,2))
    check(all(v==BAD for v in invalid),"invalid bounds")
    rng = Random(2)
    rows = [[[rng.randrange(17) for _ in range(10)],rng.randrange(1024),0] for _ in range(26)]
    test = Search(rows,1,machine,framework)
    trials = 0
    for _ in range(40):
        parent = bytes(rng.randrange(18) for j in range(10))
        test.evaluate(list(range(len(rows))),{"thresholds":parent.hex()})
        candidate,gain = test.edit(parent)
        before = sum((call(row[0],parent)^row[1]).bit_count() for row in rows)
        after = sum((call(row[0],candidate)^row[1]).bit_count() for row in rows)
        check(before-after==gain,"changed tool decisions")
        trials += 1
        test.pending.clear()
    check(utility(0,0)==10000 and utility(5,4)==6666 and utility(0,4)==0,"f1")
    sample = {k:Search(rows,1,machine,framework).fit(k) for k in METHODS}
    check({v["cost"]["predictions"] for v in sample.values()}=={650},"unique calls")
    return dict(ranks=ranks,decisions=picks,invalid=len(invalid),edits=trials,sample=sample)


if __name__=="__main__":
    framework,_ = verify_gepa(Path(sys.argv[1]))
    machine = Machine(Path(sys.argv[2]))
    try:
        print(json.dumps(probes(machine,framework),sort_keys=True,indent=2))
    finally:
        machine.close()
