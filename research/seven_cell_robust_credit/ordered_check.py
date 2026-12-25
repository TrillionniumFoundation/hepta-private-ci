"""Pure stdlib verification, including the integer separation and last-byte lower bound."""
from collections import Counter
from itertools import combinations,product
import json
from pathlib import Path
import sys

from stream_verify import HERE, classify, digest, pair_valid, proven, read, require


def code(items):
    return ",".join(map(str,sorted(items)))


def verify_dual(bank,query,answer,tree,counters):
    n=len(bank)
    winner={i for i,(_,v) in enumerate(bank) if v==answer}
    rivals=set(range(n))-winner
    require(len({v for _,v in bank})==2 and winner and rivals)
    bases=[n*sum(abs(u-v) for u,v in zip(query,x))+i for i,(x,v) in enumerate(bank)]
    rest=[x[len(query):] for x,_ in bank]
    d=len(rest[0])
    def visit(part,ranges):
        counters["boxes"]+=1
        if "axis" in part:
            require(set(part)=={"axis","mid","a","b"})
            axis,mid=part["axis"],part["mid"]
            require(type(axis) is int and type(mid) is int and 0<=axis<d)
            lo,hi=ranges[axis]
            require(lo<=mid<hi)
            for letter,interval in (("a",(lo,mid)),("b",(mid+1,hi))):
                refined=ranges.copy()
                refined[axis]=interval
                visit(part[letter],refined)
            return
        require(set(part)=={"rules"})
        forced={}
        for r in sorted(rivals):
            best=[min(hi,max(lo,z)) for (lo,hi),z in zip(ranges,rest[r],strict=True)]
            cost=[base+n*sum(abs(a-b) for a,b in zip(row,best,strict=True))
                  for base,row in zip(bases,rest,strict=True)]
            earlier={j for j,v in enumerate(cost) if v<cost[r]}
            if len(earlier)<7 and len(earlier&winner)<=3:
                forced[r]=earlier&winner
        need=set()
        for group in combinations(forced,4):
            forced_ids=set.union(*(forced[i] for i in group))
            if len(forced_ids)>=4:
                continue
            counters["quartets"]+=1
            tag=code(group)
            need.add(tag)
            require(tag in part["rules"])
            clauses=part["rules"][tag]
            checked=set()
            def examine(exc):
                item=code(exc)
                if item in checked:
                    return
                require(item in clauses)
                weights={int(i):w for i,w in clauses[item].items()}
                require(weights and len(weights)==len(clauses[item]))
                require(all(type(w) is int and w!=0 for w in weights.values()))
                pos={k for k,w in weights.items() if w>0}
                neg={k for k,w in weights.items() if w<0}
                require(pos and neg and pos.issubset(group) and neg.issubset(winner-exc))
                require(sum(weights.values())==0)
                mass=sum(weights[i] for i in pos)
                gap=mass+sum(w*bases[i] for i,w in weights.items())
                # All discrete coordinate choices, independent of any LP or knot selection.
                for j,(lo,hi) in enumerate(ranges):
                    gap+=n*min(sum(w*abs(value-rest[i][j]) for i,w in weights.items())
                               for value in range(lo,hi+1))
                require(gap>0)
                checked.add(item)
                counters["integers"]+=1
                if len(exc)<3:
                    for i in neg:
                        examine(exc|{i})
            examine(forced_ids)
            require(checked==set(clauses))
        require(need==set(part["rules"]))
    visit(tree,[(0,255)]*d)


def verify_grid(bank,query,out):
    d=len(bank[0][0])-len(query)
    require(0<d<=2)
    p=[sum(abs(u-v) for u,v in zip(query,x)) for x,y in bank]
    for suffix in product(range(256),repeat=d):
        if d==2:
            a,b=suffix
            obs=[(v+abs(a-x[-2])+abs(b-x[-1]),j,y) for j,((x,y),v) in enumerate(zip(bank,p))]
        else:
            obs=[(v+abs(suffix[0]-x[-1]),j,y) for j,((x,y),v) in enumerate(zip(bank,p))]
        counts=Counter(y for _,_,y in sorted(obs)[:7])
        require(min(counts,key=lambda k:(-counts[k],k))==out)
    return 256**d


def run(directory,proof,expected):
    def path(key):
        return directory/(key+".json")
    meta=read(HERE/"seven_live_predictions.json")
    for k in ("visible","orders","provided","predictions"):
        require(digest(path(k))==meta[k])
    require(digest(proof)==expected)
    visible,orders,delivery,pred=map(lambda k:read(path(k)),("visible","orders","provided","predictions"))
    records=read(proof)
    require(set(records)==set(visible))
    counts=Counter()
    totals={}
    for name,items in records.items():
        src=visible[name]
        bank=src["bank"]
        require(len(items)==len(orders[name])==len(pred[name])==42)
        out=Counter()
        for i,(item,entry) in enumerate(zip(items,orders[name],strict=True)):
            index,group,cheap,size=entry
            decision=item["proof"]
            answer=decision["pred"]
            used=item["used"]
            require(index==i and answer==pred[name][i] and type(used) is int)
            q=src["c"][i]
            require(classify(bank,q)==cheap)
            counts["equal_predictions"]+=1
            if size==0:
                require(used==0 and decision["stop"]=="parent" and answer==cheap)
                continue
            paid=delivery[name][str(i)]
            require(size==len(paid) and 1<=used<=size)
            current=q+paid[:used]
            require(classify(bank,q+paid)==answer)
            pair_valid(bank,current[:-1],item["last"]["pair"])
            counts["last_byte_necessary"]+=1
            out["original_bytes"]+=size
            out["lower_bound"]+=used
            if decision["stop"]=="rank":
                require(proven(bank,current,answer))
                counts["rank"]+=1
            elif decision["stop"]=="grid":
                counts["grid_points"]+=verify_grid(bank,current,answer)
            else:
                require(decision["stop"]=="separation")
                verify_dual(bank,current,answer,decision["tree"],counts)
                counts["dual"]+=1
            out["sufficient"]+=used
            out["early"]+=int(used<size)
        totals[name]=dict(out)
    return dict(totals=totals,counters=dict(counts),proof=expected,
                verifier=digest(Path(__file__)),common=digest(HERE/"stream_verify.py"))


if __name__=="__main__":
    result=run(Path(sys.argv[1]),Path(sys.argv[2]),read(HERE/"ordered_lock.json")["digest"])
    print(json.dumps(result,indent=2,sort_keys=True))
