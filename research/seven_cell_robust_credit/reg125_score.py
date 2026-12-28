"""Open the C partitions only after all 8 actual selections and their cold replay."""
import sys
from lineage_source import check,wire,digest
from reg124_freeze import ids,data,rows,GEN
from reg125_cold import restore,consume,PATHS,materialize,hit


def evaluate():
    v=rows()
    s=data("reg125_selection")
    cold=data("reg125_cold")
    check(consume(None,v)==cold)
    actions,proof,pins=restore(None,v)
    c=data("reg125_c")
    check(c["input"]==digest(v) and c["positions"]==digest([ids(g,"c") for g in GEN]))
    check(c["frozen"]==digest([pins,s,cold]) and len(c["labels"])==8)
    check(all(len(z)==520 and set(z)<={"0","1"} for z in c["labels"]))
    scores={}
    selected={}
    right={}
    for method in PATHS:
        key={"direct":"carry","frozen":"old_lr"}.get(method,method)
        versions=[d[method] for d in cold["versions"]]
        wins=set()
        route=set()
        by=[]
        retained=[]
        gaps=[]
        takes=0
        keep=tie=take=0
        for g in GEN:
            t=g-1
            truth=c["labels"][t]
            version=versions[t]
            check(0<=version<=g)
            def form(k):
                return materialize(v,actions[k][key],g,"c")
            bits,guess=form(version)
            check(cold["consumed"][t][method]==digest([version,(bits,guess)]))
            for j,(b,p,y) in enumerate(zip(bits,guess,truth,strict=True)):
                if b=="1":
                    route.add((g,j))
                if p==y:
                    wins.add((g,j))
            by.append(hit(guess,truth))
            if g<8:
                retained.append(hit(form(versions[-1])[1],truth))
            if method not in ("direct","frozen"):
                parent,old,new,chosen,claim=s["path"][t][method]
                check(chosen==version)
                takes+=int(version==g)
                gap=hit(form(g)[1],truth)-hit(form(parent)[1],truth)
                gaps.append(gap)
                if gap==0:
                    tie+=1
                elif gap>0 and version==g:
                    take+=1
                elif gap<0 and version!=g:
                    keep+=1
        check(len(wins)==sum(by))
        delta=[r-b for r,b in zip(retained,by[:7],strict=True)]
        scores[method]=dict(total=len(wins),by=by,final_on_past=retained,retention=sum(retained),
                            retained_delta=sum(delta),worst_delta=min(delta),versions=versions)
        if gaps:
            scores[method].update(adopted=takes,candidate_advantage=gaps,
                                  helpful_adopt=take,helpful_hold=keep,indifferent=tie,
                                  harmful=8-take-keep-tie)
        selected[method]=route
        right[method]=wins
    comparisons={}
    for k in PATHS:
        n=len(selected["carry"]^selected[k])
        won=right["carry"]-right[k]
        lost=right[k]-right["carry"]
        check(n==len(won)+len(lost))
        comparisons[k]=[n,len(won),len(lost),len(won)-len(lost)]
    ref=max(r["total"] for k,r in scores.items() if k!="carry")
    top=[k for k,r in scores.items() if k!="carry" and r["total"]==ref]
    actual=scores["carry"]
    keep=actual["retention"]
    criteria=dict(best=actual["total"]>ref,both=0<actual["adopted"]<8,
                  own_retention=actual["retained_delta"]>=0,reset_rate=keep>=scores["reset_rate"]["retention"],
                  reset_both=keep>=scores["reset_both"]["retention"])
    diffs=sum(v[i][0]!=v[i][2] for g in GEN for i in ids(g,"c"))
    return dict(n=4160,different=diffs,best=top,delta=actual["total"]-ref,criteria=criteria,
                passed=all(criteria.values()),scores=scores,comparisons=comparisons,proof=proof)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(evaluate()))
