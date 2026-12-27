"""Price separation across arbitrary integer shares. Exact upper and lower certificates."""
from fractions import Fraction as F
from math import lcm
from time import process_time_ns,perf_counter_ns
import json
import sys

import numpy as np

from .score import HERE, KEYS, encode, fee_grid, COUNT, MODES, PARTS, RANK, INTENTS, require, hash_file
from ..student_teacher_crossprice.certify import solve

TRIPLE=np.flatnonzero(COUNT==3)
FEWER=np.flatnonzero(COUNT<3)
assert len(TRIPLE)==3036 and len(FEWER)==864


class Game:
    def __init__(self,table,loss):
        self.loss=loss[TRIPLE]
        self.test=table[TRIPLE]
        self.other=np.vstack((np.zeros((1,5),dtype=np.int64),table[FEWER]))
        self.free=self.test[:,0]-self.other[:,0].max()
        self.base=self.dominated()

    def dominated(self):
        # Descending rival utility. Assign a candidate only on its first qualifying rival.
        left=np.arange(len(TRIPLE))
        good=np.zeros(len(TRIPLE),dtype=np.int64)
        prices=self.test[:,1:].T.copy()
        for rival in self.other[np.argsort(-self.other[:,0],kind="stable")]:
            if rival[0]<=0 or not len(left):
                break
            i=(prices[0,left]>=rival[1])&(prices[1,left]>=rival[2])&(
              prices[2,left]>=rival[3])&(prices[3,left]>=rival[4])
            good[left[i]]=rival[0]
            left=left[~i]
        return self.test[:,0]-good


def gather():
    history=json.loads((HERE/"actions.json").read_bytes())
    score=json.loads((HERE/"ledger.json").read_bytes())["ledger"]
    panels={}
    for mode in MODES:
        for part in PARTS:
            block={}
            for direction in RANK:
                sub=[]
                for d in INTENTS:
                    q=score[mode+"/"+direction+"/"+part+"/"+d]
                    fees=fee_grid(history,mode,direction,part,d)
                    matrix=np.column_stack((q["raw"],fees[:,:4]))
                    loss=np.array(q["loss"])
                    block[direction+"/"+d]=Game(matrix,loss)
                    sub.append((matrix,loss))
                block[direction+"/all"]=Game(sum(v[0] for v in sub),sum(v[1] for v in sub))
            panels[mode+"/"+part]=block
    return panels


def integer_evaluate(rows,certificate):
    vals=list(map(F,[certificate["margin"],*certificate["price"]]))
    denom=lcm(*(f.denominator for f in vals))
    scaled=[f.numerator*(denom//f.denominator) for f in vals]
    # Reserve enough accumulator room even for sums of opposite signs.
    multipliers=[denom,*[-x for x in scaled[1:]]]
    limit=sum(int(bound)*abs(f) for bound,f in zip(np.max(abs(rows),axis=0),multipliers))
    if limit>=2**62 or max(map(abs,multipliers))>=2**62:
        raw=rows.astype(object)@np.asarray(multipliers,dtype=object)
    else:
        raw=rows@np.asarray(multipliers,dtype=np.int64)
    return raw,scaled[0]


def solve_subset(games,i):
    comparisons=np.concatenate([g.test[i]-g.other for g in games])
    pooled=set()
    # The first row per domain is silence, so the reduced problem is already bounded.
    for j,g in enumerate(games):
        lo=j*len(g.other)
        pooled.update([lo,lo+int(np.argmax(g.other[:,0]))])
    for _ in range(len(comparisons)+1):
        records={str(r):tuple(map(int,comparisons[r])) for r in sorted(pooled)}
        proof=solve(records)
        margin,goal=integer_evaluate(comparisons,proof)
        worst=int(np.argmin(margin))
        if int(margin[worst])==goal:
            return proof
        require(int(margin[worst])<goal and worst not in pooled)
        pooled.add(worst)
    raise AssertionError("row generation did not terminate")


def optimize(games):
    lower=np.minimum.reduce([g.free for g in games])
    upper=np.minimum.reduce([g.base for g in games])
    require(np.all(upper>=lower))
    clean=np.maximum.reduce([g.loss for g in games])==0
    solved={}
    result={}
    for key,ok in (("any",np.ones(len(TRIPLE),dtype=bool)),("clean",clean)):
        eligible=np.flatnonzero(ok)
        if not len(eligible):
            result[key]=None
            continue
        pick=int(eligible[np.argmax(lower[eligible])])
        best=F(int(lower[pick]))
        price=["0"]*4
        for i in eligible[np.argsort(-upper[eligible],kind="stable")]:
            if best>=int(upper[i]):
                break
            tag=str(int(TRIPLE[i]))
            if tag not in solved:
                solved[tag]=solve_subset(games,i)
            answer=solved[tag]
            rate=F(answer["margin"])
            require(int(lower[i])<=rate<=int(upper[i]))
            if rate>best:
                pick=int(i)
                price=answer["price"]
                best=rate
        result[key]=dict(index=int(TRIPLE[pick]),tag=encode(KEYS[TRIPLE[pick]]),count=len(eligible),
                    margin=str(best),price=price,zero=int(lower[eligible].max()),direct=int(upper[eligible].max()))
    result["exceptions"]=solved
    return result


def run():
    output={}
    panels=gather()
    for law,board in panels.items():
        for d in (*INTENTS,"all"):
            games=[]
            for o in RANK:
                key=o+"/"+d
                output[law+"/"+key]=optimize([board[key]])
                games.append(board[key])
            output[law+"/both/"+d]=optimize(games)
        output[law+"/both/each"]=optimize([board[o+"/"+d] for d in INTENTS for o in RANK])
    return dict(groups=output,order="intent first, then forward/reverse, then silence and all nontriple IDs",
                hashes={s:hash_file(HERE/s) for s in ("actions.json","ledger.json","PRICES.md",
                                                        "price.py","test_price.py","score.py")})


if __name__=="__main__":
    require(len(sys.argv)==2)
    start=process_time_ns(),perf_counter_ns()
    result=run()
    with open(sys.argv[1],"x") as f:
        print(json.dumps(dict(ns=[process_time_ns()-start[0],perf_counter_ns()-start[1]])),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
