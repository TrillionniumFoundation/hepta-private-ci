"""Check the acknowledged portfolio, deliver on demand, predict, then separately score."""
from collections import Counter
import json
from pathlib import Path
import sys

from seven_roles import check,encode,names,neighbors,pin,put

HERE=Path(__file__).resolve().parent
LOCK=json.loads((HERE/"seven_live_lock.json").read_bytes())


def load(path):
    return json.loads(path.read_bytes())


def inspect(visible,orders,expected):
    check(pin(orders.read_bytes())==expected,"unconfirmed orders")
    check(pin(visible.read_bytes())==LOCK["visible"],"visibility input")
    entries=load(orders)
    src=load(visible)
    check(sorted(entries)==sorted(src)==sorted(names),"sources")
    for name,rows in entries.items():
        contract=LOCK["policy"][name]
        check(len(rows)==42,"count")
        for i,(j,group,lite,amount) in enumerate(rows):
            pred,vote,same,radius=neighbors(src[name]["bank"],src[name]["c"][i])
            g=4*vote+2*same+(radius>contract["median"])
            check(i==j and group==g and pred==lite,"same query")
            check(amount==contract["paid_width"]*((contract["chosen"]>>g)&1),"exact amount")
    return src,entries


def deliver(visible,orders,expected,store,dest):
    _,entries=inspect(visible,orders,expected)
    data=load(store)
    answer={}
    for name,rows in entries.items():
        check(len(data[name])==len(rows),"available")
        answer[name]={}
        for i,g,y,amount in rows:
            if amount:
                row=data[name][i]
                check(len(row)==amount and all(type(v) is int and 0<=v<256 for v in row),"paid row")
                answer[name][str(i)]=row
    put(dest,answer)


def predict(visible,orders,expected,provided,dest):
    src,entries=inspect(visible,orders,expected)
    data=load(provided)
    check(sorted(data)==sorted(entries),"providers")
    result={}
    for name,rows in entries.items():
        future=src[name]["c"]
        check(set(data[name])=={str(i) for i,_,_,a in rows if a},"only ordered")
        guesses=[]
        for i,g,y,amount in rows:
            paid=data[name].get(str(i),[])
            check(len(paid)==amount and all(type(v) is int and 0<=v<256 for v in paid),"row delivery")
            guesses.append(neighbors(src[name]["bank"],future[i]+paid)[0] if amount else y)
        result[name]=guesses
    put(dest,result)


def reference(bank,x):
    ranks=[(sum(abs(u-v) for u,v in zip(x,y)),i,c) for i,(y,c) in enumerate(bank)]
    ranks.sort()
    votes=Counter(c for _,_,c in ranks[:7])
    winner=max(votes,key=lambda c:(votes[c],-c))
    return winner,votes[winner],int(ranks[0][2]==winner),ranks[6][0]


def verify_model(src,contract):
    # Independent integer calculation without the HIA counters, packed memory or selector.
    bank=src["bank"]
    cut=src["width"]//2
    def features(x):
        return reference(bank,x[:cut])
    med=sorted(features(x)[3] for x,_ in src["a"])[(len(src["a"])-1)//2]
    check(med==contract["median"],"threshold")
    def paid_delta(pairs):
        scores=[0]*32
        for x,y in pairs:
            pred,n,agrees,r=features(x)
            group=4*n+2*agrees+int(r>med)
            scores[group]+=16*((reference(bank,x)[0]==y)-(pred==y))-1
        return scores
    a=paid_delta(src["a"])
    b=paid_delta(src["b"])
    level=max(range(8),key=lambda i:sum(a[:4*i+4]))
    parent=sum(1<<j for j in range(32) if j//4<=level)
    child=sum(1<<j for j in range(32) if a[j]>0 or (a[j]==0 and j//4<=level))
    score=lambda m:sum(v for j,v in enumerate(b) if (m>>j)&1)
    chosen=max((parent,child),key=score)
    check([level,parent,child,chosen,score(parent),score(child)]==
          [contract[k] for k in ("level","parent","proposal","chosen")]+contract["scores_B"],"frozen choices")


def score(visible,orders,expected,store,labels,predictions,expected_pred):
    check(pin(predictions.read_bytes())==expected_pred,"frozen forecasts")
    src,entries=inspect(visible,orders,expected)
    paid,targets,guesses=map(load,(store,labels,predictions))
    scores={}
    for name,rows in entries.items():
        policy=LOCK["policy"][name]
        verify_model(src[name],policy)
        bank=src[name]["bank"]
        check(len(targets[name])==len(paid[name])==len(guesses[name])==42,"future units")
        ref={"never":0,"always":2**32-1,"parent":policy["parent"],"chosen":policy["chosen"]}
        arms={}
        for key,mask in ref.items():
            correct=reads=0
            for i,(_,g,lite,n) in enumerate(rows):
                x=src[name]["c"][i]
                y,v,s,r=reference(bank,x)
                check(g==4*v+2*s+(r>policy["median"]) and y==lite,"independent group")
                buy=(mask>>g)&1
                pred=reference(bank,x+paid[name][i])[0] if buy else y
                if key=="chosen":
                    check(pred==guesses[name][i] and n==buy*policy["paid_width"],"actual prediction")
                correct+=int(pred==targets[name][i])
                reads+=buy
            arms[key]=dict(correct=correct,reads=reads,bytes=reads*policy["paid_width"],net=16*correct-reads)
        scores[name]=arms
    return dict(scores=scores,orders=expected,predictions=expected_pred,
                store=pin(store.read_bytes()),labels=pin(labels.read_bytes()),code=pin(Path(__file__).read_bytes()))


if __name__=="__main__":
    action=sys.argv[1]
    paths=list(map(Path,sys.argv[2:]))
    paths[2]=sys.argv[4]
    if action=="score":
        paths[-1]=sys.argv[-1]
        print(encode(score(*paths)).decode(),end="")
    else:
        {"deliver":deliver,"predict":predict}[action](*paths)
