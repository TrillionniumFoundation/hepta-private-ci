"""Finite role addresses. Decode to a numeric role index only. No dispatch or authorization."""
import json
from itertools import combinations
from pathlib import Path


def address(tag):
    if type(tag) is not int or not (0 <= tag < 11):
        raise ValueError('invalid tag')
    return sum((((tag+1) & k).bit_count() & 1) << i for i,k in enumerate(range(4,16)))


def read_index(word):
    if type(word) is not int or not (0 <= word < (1<<12)):
        return None
    hits = [tag for tag in range(11) if (address(tag) ^ word).bit_count() <= 2]
    return hits[0] if len(hits)==1 else None


def check(condition):
    if not condition:
        raise ValueError('address certificate')


def test():
    d=json.loads(Path(__file__).with_name('history_address.json').read_bytes())
    check(d['numeric_banks']==1 and d['differences']==15 and d['codes'][5]['columns']==list(range(4,16)))
    for k,p in enumerate(d['codes'],1):
        cols=p['columns']
        check(k==p['distance'] and len(cols)==len(set(cols))==sum((k+(1<<i)-1)>>i for i in range(4)))
        check(all(0<=x<32 for x in cols))
        distances=[sum((a&x).bit_count()&1 for x in cols) for a in range(1,16)]
        check(min(distances)==k)
    out=[]
    check(all(read_index(i) is None for i in (None,False,True,'010',-1,4096,0.0)))
    for errors in range(5):
        ok=wrong=reject=0
        for tag in range(11):
            for flips in combinations(range(12),errors):
                pred=read_index(address(tag)^sum(1<<k for k in flips))
                if pred is None:
                    reject+=1
                elif pred==tag:
                    ok+=1
                else:
                    wrong+=1
        if errors<=2:
            check(not reject and not wrong)
        elif errors==3:
            check(not ok and not wrong)
        out.append(dict(flips=errors,correct=ok,reject=reject,wrong=wrong))
    check(out[4]['wrong']>0)
    return out


if __name__=='__main__':
    print(json.dumps(test(),sort_keys=True))
