"""Independent statistical reconstruction. Does not run a planner or HIA compiler."""
import argparse
from fractions import Fraction as F
from itertools import permutations
import json

import ledger
import sensitivity

if not __debug__:
    raise RuntimeError('enable assertions')


def envelopes():
    a=[F(-1,8),F(1,16),F(-1,10)]
    b=[F(0),F(9,10),F(7,8)]
    envelope=sensitivity.robust(a,b,controls=True)
    k=0
    for weight in (F(0),F(1,4),F(1,2),F(1)):
        for h in (F(0),F(1,5),F(1,2)):
            lower,upper=envelope(weight,h)
            for x in permutations(a):
                for y in permutations(b):
                    path=[(1-weight)*l+weight*r for l,r in zip(x,y)]
                    w,*_=ledger.capital(path,h)
                    assert lower<=w<=upper
                    k+=1
    return k


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--hepta')
    parser.add_argument('--chain')
    parser.add_argument('--emit',action='store_true')
    args=parser.parse_args()
    rows,truth=ledger.read()
    if args.hepta:
        ledger.check_git(args.hepta)
    backend=ledger.upstream(args.chain) if args.chain else None
    values=[(l['g']+r['g'])/2 for l,r in zip(rows[::2],rows[1::2],strict=True)]
    analysis=sensitivity.report(rows)
    assert analysis['breakdown']['stratum'][5]['failures']==0
    assert analysis['breakdown']['stratum'][14]['failures']==124
    assert truth['raw']=={'5':[128,128],'14':[4,128]}
    analysis.update(accounting=ledger.verify(values,truth,backend),
                    tests=dict(forests=sensitivity.verify_counts(),pairings=envelopes()))
    raw=json.dumps(analysis,sort_keys=True,indent=2)+'\n'
    if args.emit:
        print(raw,end='')
    else:
        assert raw==(ledger.HERE/'results.json').read_text()
        if args.chain:
            print('Original Chain V2 terms and all eight accounts match at every update.')
        if args.hepta:
            print('Seed commit contains the frozen design and script. No results in that subtree.')
        print('256 task hashes, 128 grouped gains, three V2 observations and thresholds match.')
        print('25181 initial forests and target orders, 432 pairing checks passed. No planners run.')


if __name__=='__main__':
    main()
