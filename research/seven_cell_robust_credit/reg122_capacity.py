"""Finite panel capacity. Do not select a rule on these public labels for a future test."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import combinations_with_replacement,product
from pathlib import Path
import json,sys

def require(value):
    if not value:
        raise ValueError("capacity check failed")


def take(name,expected):
    raw=Path("reg121_"+name+".json").read_bytes()
    require(sha256(raw).hexdigest()==expected)
    return json.loads(raw)


def inputs():
    labels=take("labels","5f4cf556deaf53a4344c9bdd016bee8134111787d7683c2fb582ae0489892471")["labels"]
    rows=take("frozen","f510bea510fda7c70a6fab6d885bd52be8fcec3eb77b69cbce342d545267f4b5")["results"]
    known=take("score","092361f62799722c6aa40dab00f9e30867406b586b62cc6f536b41a0e3efdb84")
    require(len(labels)==len(rows)==1296)
    groups=[]
    for domain,name in enumerate(("amazon_cells","imdb","yelp")):
        ids=range(432*domain,432*(domain+1))
        wins=[int(int(labels[i])==rows[i][1]) for i in ids if rows[i][0]!=rows[i][1]]
        require(len(wins)>=72)
        for i in range(8):
            core=wins[i*9:i*9+9]
            tail=wins[72+i::8]
            a,b,c=sum(core[:3]),sum(core[3:8]),core[8]
            n,s=len(tail),sum(tail)
            row=[name,i,a,b,int(a>=2),int(a>=2 and b>=4),c,n,s]
            require(row==known["slots"][len(groups)])
            groups.append((domain,a*6+b,c,n,s))
    return groups


def add(x,y):
    return tuple(i+j for i,j in zip(x,y,strict=True))


def gains(data):
    start=[0]*6
    table=defaultdict(lambda:[0]*6)
    for d,k,c,n,s in data:
        start[2*d]+=1-c
        start[2*d+1]+=n-s
        table[k][2*d]+=2*c-1
        table[k][2*d+1]+=2*s-n
    return tuple(start),{k:tuple(s) for k,s in sorted(table.items())}


def totals(v):
    return sum(v[::2]),sum(v[1::2])


def evaluate(start,table,act):
    v=start
    for k in act:
        v=add(v,table[k])
    return v


def arbitrary(start,table):
    states=Counter({start:1})
    for delta in table.values():
        now=states.copy()
        for v,n in states.items():
            now[add(v,delta)]+=n
        states=now
    require(sum(states.values())==2**len(table))
    return states


def isotone(start,table):
    states=Counter()
    allcuts=set()
    for c in combinations_with_replacement(range(7),4):
        # More wins in either stage may not discourage switching.
        act=tuple(k for k in table if k%6>=c[3-k//6])
        states[evaluate(start,table,act)]+=1
        allcuts.add(act)
    require(sum(states.values())==210)
    return states,len(allcuts)


def independent(data,allow):
    # A second calculation visits each action map directly, independent of the gain DP.
    keys=sorted({k for _,k,*_ in data if allow(k)})
    counts=Counter()
    ordered=Counter()
    for bits in product((0,1),repeat=len(keys)):
        acts=dict(zip(keys,bits,strict=True))
        v=[0]*6
        for d,k,c,n,s in data:
            use=acts.get(k,0)
            v[2*d]+=int(use==c)
            v[2*d+1]+=s if use else n-s
        counts[tuple(v)]+=1
        if all(acts[k]<=acts[j] for k in keys for j in keys if k//6<=j//6 and k%6<=j%6):
            ordered[tuple(v)]+=1
    return counts,ordered


def report(states):
    pairs={totals(v) for v in states}
    frontier=sorted((c,e) for c,e in pairs if not any(
        u>=c and w>=e and (c,e)!=(u,w) for u,w in pairs))
    return dict(maps=sum(states.values()),outcomes=len(states),frontier=frontier,
                best_total=max(c+e for c,e in pairs),
                beat_c=sum(n for v,n in states.items() if totals(v)[0]>15),
                beat_extension=sum(n for v,n in states.items() if totals(v)[1]>132),
                beat_both=sum(n for v,n in states.items() if totals(v)[0]>15 and totals(v)[1]>132),
                weakly_match_both=sum(n for v,n in states.items() if totals(v)[0]>=15 and totals(v)[1]>=132))


def main():
    data=inputs()
    start,table=gains(data)
    old=tuple(k for k in table if k//6>=2 and k%6>=4)
    require(totals(start)==(11,113) and totals(evaluate(start,table,old))==(10,112))
    require(totals(evaluate(start,table,table))==(13,132))
    b_route=tuple(k for k in table if k%6>=3)
    require(totals(evaluate(start,table,b_route))==(15,125))
    result=dict(base=start,entries=[[k//6,k%6,*v] for k,v in table.items()])
    for key,allow in (("any",lambda k:True),("fixed_proposals",lambda k:k>=12)):
        sub={k:v for k,v in table.items() if allow(k)}
        dp=arbitrary(start,sub)
        iso,n=isotone(start,sub)
        brute,ordered=independent(data,allow)
        require(dp==brute and set(iso)==set(ordered) and sum(ordered.values())==n)
        result[key]=dict(full=report(dp),monotone=report(ordered))
        individual={i:tuple((2*c-1 if j==2*d else 2*s-n if j==2*d+1 else 0)
                             for j in range(6)) for i,(d,k,c,n,s) in enumerate(data) if allow(k)}
        # Pareto DP projects the independent panel changes to two totals, no domain coupling.
        dp2=arbitrary(totals(start),{k:totals(v) for k,v in individual.items()})
        bound=report(dp2)
        maximum=tuple(z+sum(max(0,totals(v)[j]) for v in individual.values())
                      for j,z in enumerate(totals(start)))
        require(maximum==tuple(max(v[i] for v in dp2) for i in range(2)))
        require(bound["best_total"]==sum(start)+sum(max(0,sum(v)) for v in individual.values()))
        result[key]["panel_oracle"]=bound
    return result


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,separators=(",",":")))
