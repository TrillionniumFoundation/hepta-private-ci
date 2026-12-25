"""Separate integer replay of bounds, witnesses, delivered orders and byte counts."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def require(b):
    if not b:
        raise ValueError("stream proof replay")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def classify(bank,x):
    votes=Counter()
    ranking=sorted((sum(abs(a-b) for a,b in zip(row,x)),i,y)
                   for i,(row,y) in enumerate(bank))
    for d,i,y in ranking[:7]:
        votes[y]+=1
    return min(votes,key=lambda y:(-votes[y],y))


def proven(bank,x,answer):
    n=len(bank)
    y=[c for r,c in bank]
    start=len(x)
    prefix=[sum(abs(a-b) for a,b in zip(row,x)) for row,c in bank]
    possible=[]
    for i,(row,c) in enumerate(bank):
        own=(prefix[i],i)
        ahead=[]
        for j,(other,v) in enumerate(bank):
            if (prefix[j],j)>=own:
                continue
            # At i's very best suffix, the cost of i is its known prefix cost.
            if (prefix[j]+sum(abs(a-b) for a,b in zip(row[start:],other[start:],strict=True)),j)<own:
                ahead.append(v)
                if len(ahead)==7:
                    break
        if len(ahead)<7:
            possible.append((c,ahead))
    def capacity(group):
        limits=sorted([7-sum(v not in group for v in earlier)
                       for c,earlier in possible if c in group],reverse=True)
        return max([0]+[min(i+1,limit) for i,limit in enumerate(limits)])
    lower=7-capacity(set(y)-{answer})
    for other in set(y)-{answer}:
        if capacity({other})+int(other<answer)>lower:
            return False
    return True


def arrange(bank,cut,method):
    indices=list(range(cut,len(bank[0][0])))
    def explained(j):
        col=[x[j] for x,c in bank]
        avg=F(sum(col),len(col))
        ss=sum((v-avg)**2 for v in col)
        groups={c:[x[j] for x,y in bank if y==c] for _,c in bank}
        part=sum(len(rows)*(F(sum(rows),len(rows))-avg)**2 for rows in groups.values())
        return part/ss if ss else 0
    if method=="variance":
        indices.sort(key=lambda j:(-explained(j),j))
    elif method=="reverse":
        indices.reverse()
    else:
        require(method=="forward")
    return [(x[:cut]+[x[j] for j in indices],c) for x,c in bank],[j-cut for j in indices]


def pair_valid(bank,prefix,values):
    require(len(values)==2)
    for row in values:
        require(all(type(v) is int and 0<=v<=255 for v in row))
        require(len(row)+len(prefix)==len(bank[0][0]))
    require(classify(bank,prefix+values[0])!=classify(bank,prefix+values[1]))


def run(folder):
    def f(name):
        return folder/(name+".json")
    meta=read(HERE/"seven_live_predictions.json")
    for k in ("visible","predictions","orders","provided"):
        require(digest(f(k))==meta[k])
    require(digest(f("boxes"))==read(HERE/"rank_lock.json")["proofs"])
    lock=read(HERE/"stream_lock.json")
    require(digest(f("stream"))==lock["outputs"])
    rows=read(f("stream"))
    boxes=read(f("boxes"))
    pairs=read(f("witnesses"))
    output={}
    checks=stops=adjusted=0
    for tab,src in read(f("visible")).items():
        bank=src["bank"]
        w=pairs[tab]
        pred=read(f("predictions"))[tab]
        paid=read(f("provided"))[tab]
        orders=read(f("orders"))[tab]
        require(len(orders)==len(boxes[tab])==len(w["initial"])==len(src["c"])==42)
        counts=Counter()
        for i,(q,pair,claim) in enumerate(zip(src["c"],w["initial"],boxes[tab],strict=True)):
            lite=classify(bank,q)
            require(orders[i][2]==claim["lite"]==lite and int(orders[i][3]>0)==claim["wanted"])
            last=claim["checks"][-1]
            if last["status"]=="variable":
                require(len(q)+len(last["proof"])==src["width"])
                require(all(0<=v<256 for v in last["proof"]))
                require(classify(bank,q+last["proof"])!=lite)
                counts["different_from_lite"]+=1
            else:
                require(last["status"]=="open")
            if pair:
                pair_valid(bank,q,pair)
                counts["two_outputs"]+=1
                counts["necessary_orders"]+=claim["wanted"]
            if claim["wanted"]:
                require(classify(bank,q+paid[str(i)])==pred[i])
                counts["realized_no_change"]+=int(lite==pred[i])
                counts["ordered"]+=1
            else:
                require(lite==pred[i])
        out={}
        for config,panel in rows[tab].items():
            batch=int(config[-1])
            ref,keys=arrange(bank,src["width"]//2,config[:-1])
            lower=used=rounds=earlier=tight=0
            require(len(panel)==42)
            for i,row in enumerate(panel):
                checks+=1
                require(row["pred"]==pred[i])
                a,b=row["bytes"],row["rounds"]
                if orders[i][3]==0:
                    require(a==b==0)
                    continue
                used+=a
                rounds+=b
                require(a==min(b*batch,len(keys)))
                observed=src["c"][i]+[paid[str(i)][j] for j in keys[:a]]
                require(proven(ref,observed,row["pred"]))
                if a<len(keys):
                    stops+=1
                    earlier+=1
                evidence=w["after"][config].get(str(i))
                if evidence:
                    t=evidence["seen"]
                    require(t%batch==0 and 0<=t<a)
                    prefix=src["c"][i]+[paid[str(i)][j] for j in keys[:t]]
                    pair_valid(ref,prefix,evidence["pair"])
                    least=min(len(keys),t+batch)
                    require(least<=a)
                    lower+=least
                    tight+=int(least==a)
                    adjusted+=1
            require(lock["summary"][tab][config]==dict(bytes=used,rounds=rounds,queries=earlier))
            out[config]=dict(necessary_bytes=lower,bytes=used,rounds=rounds,earlier=earlier,tight=tight)
        output[tab]=dict(summary=dict(counts),configs=out)
    return dict(results=output,predictions=checks,early_stops=stops,checked_stream_pairs=adjusted,
                witnesses=digest(f("witnesses")),scripts={k:digest(HERE/k) for k in
                ("stream_verify.py","stream_witness.py","stream_votes.py","rank_boxes.py")})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
