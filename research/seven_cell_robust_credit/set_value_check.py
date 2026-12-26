from collections import Counter
from hashlib import sha256
import json
import random
from set_value_math import D,MASS,Exact,check,exhaustive,solve


def trial(api):
    rng = random.Random(731)
    rows = []
    counts = Counter()
    for n in range(13):
        all_bits = (1<<n)-1
        cases = [{0:MASS},{4095:MASS},{1:MASS//2,0:MASS//2},
                 {0:MASS//3,3:MASS//3,1:MASS//3},{1:MASS//2,2:MASS//2}]
        for size in (1,2,4,6,10,18,36):
            labels = [rng.getrandbits(12)&all_bits for _ in range(size)]
            boundaries = [0,*sorted(rng.sample(range(1,MASS),size-1)),MASS]
            weights = Counter()
            for t,y in enumerate(labels):
                weights[y] += boundaries[t+1]-boundaries[t]
            cases.append(dict(weights))
        for law in cases:
            out = solve(law,n,api)
            check(out==solve(law,n,Exact()),"shared ranking")
            regret = exhaustive(law,n,out)
            counts.update(distributions=1,subsets=1<<n,rounding_nonzero=int(regret>0),
                           disagree=int(out[0]["joint"]!=out[0]["majority"]))
            rows.append([n,law,out,regret])
    example = {0:MASS*3//8,1:MASS*3//8,2:MASS//4}
    rule = solve(example,2,api)[0]
    check(rule["joint"]==3 and not rule["majority"],"decision witness")
    return dict(counts=counts,scale=D,total=MASS,example=rule,
                digest=sha256(json.dumps(rows,separators=(",",":"),sort_keys=True).encode()).hexdigest())


if __name__=="__main__":
    print(json.dumps(trial(Exact()),sort_keys=True,indent=2))
