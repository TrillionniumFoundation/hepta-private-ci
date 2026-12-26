"""Offline scoring of prior committed answers. Standard library only, no text inference."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys
from trace_source import HERE,check,digest,dump,rows

BASE=("free","full","margin","instant","last","slow","dual","wide")
EXTRA=("chosen","Bmargin")


def tally(guess,truth,b,length):
    miss=bool(set(guess)-set(truth))
    wrong=any(s.startswith("book_") and s not in truth for s in guess)
    hit=int(guess==truth)
    return dict(n=1,correct=hit,orders=b,bytes=length,net=32*hit-b,booking_error=int(wrong),extra=int(miss))


def load_panel(root,dest,bundle,phase):
    lock=json.loads(bundle.read_bytes())
    check(digest(dest/"issue")==lock["issue"],"order header")
    issue=json.loads((dest/"issue").read_bytes())
    check(digest(root/"free"/"turns")==issue["free"] and digest(dest/"orders"/"base")==issue["base"],"visible")
    methods=BASE+(EXTRA if phase=="C" else ())
    check(set(methods)==set(lock["arms"])==set(issue["orders"]),"method universe")
    check((phase=="B")==bool(issue["selection"] is None),"switch")
    history=digest(root/"memory"/"turns")
    views={}
    for name in methods:
        slot=dest/name
        header=lock["arms"][name]
        bill=dest/(name+".bill")
        result=dest/(name+".result")
        path=dest/"orders"/(name+".bin")
        check(digest(bill)==header["bill"] and digest(result)==header["receipt"],"evidence chain")
        invoice=json.loads(bill.read_bytes())
        final=json.loads(result.read_bytes())
        check(invoice["arm"]==name==final["arm"] and invoice["history"]==history,"request arm")
        check(invoice["ticket"]==lock["issue"] and final["delivery"]==header["bill"],"issuer")
        check(invoice["payload"]==digest(slot/"packets") and final["answers"]==digest(slot/"answers"),"arm bytes")
        check(issue["orders"][name]==digest(path),"purchase order")
        actions=list(rows(slot/"answers"))
        packets=(slot/"packets").read_bytes().splitlines(True)
        vector=path.read_bytes()
        check(len(vector)==len(actions)==final["positions"],"indices")
        check(len(packets)==invoice["orders"]==sum(vector) and set(vector)<={0,1},"ticket count")
        check(sum(map(len,packets))==invoice["bytes"],"billed bytes")
        views[name]=vector,actions,iter(packets)
    return issue,views


def run(root,dest,bundle,phase):
    check(phase in ("B","C"),"phase")
    issue,methods=load_panel(root,dest,bundle,phase)
    aggregate={g:{name:Counter() for name in methods} for g in ("overall","multi","single","empty")}
    breakdown={name:defaultdict(Counter) for name in methods}
    margins=Counter()
    counts=Counter()
    groups=Counter()
    changes=Counter()
    pairs={name:Counter() for name in methods}
    files={name:Counter() for name in methods}
    diff={name:Counter() for name in methods}
    ceiling=0
    seen=0
    data=[rows(root/p/"turns") for p in ("free","memory","judge")]
    data.append(rows(dest/"orders"/"base"))
    for row,(_,past),(_,truth),(_,free,margin) in zip(*data,strict=True):
        i,file,subject,age,_,_=row
        check(len(past)==min(3,age*2),"history window")
        packet=dump(past)
        full=methods["full"][1][i][1]
        check((age>0 or full==free) and methods["free"][1][i][1]==free,"readout consistency")
        delta=32*(int(full==truth)-int(free==truth))-1
        ceiling+=32*int(free==truth)+int(age>0)*max(0,delta)
        if age:
            margins[margin]+=delta
            counts[margin]+=1
            changes[delta]+=1
        mode=("empty","single","multi")[min(2,len(truth))]
        main=methods["dual"][0][i]
        for k,(order,answers,packets) in methods.items():
            b=order[i]
            guess=answers[i][1]
            check(not b or age>0,"first turn")
            check((k!="free" or not b) and (k!="full" or b==int(age>0)),"controls")
            check(guess==(full if b else free),"billed decision")
            if b:
                check(next(packets)==packet,"actual history")
            if k=="chosen":
                check(b==methods[issue["selection"]["pick"]][0][i],"B switch")
            if k=="Bmargin":
                check(b==int(age>0 and margin<=issue["selection"]["cut"]),"B threshold")
            stat=tally(guess,truth,b,b*len(packet))
            aggregate["overall"][k].update(stat)
            aggregate[mode][k].update(stat)
            for act in set(truth)|set(guess):
                key="hit" if act in truth and act in guess else "miss" if act in truth else "extra"
                breakdown[k][act][key]+=1
            d=(main-b)*delta
            pairs[k][subject]+=d
            files[k][file]+=d
            if b!=main:
                prefix="extra" if main else "omitted"
                diff[k][prefix+"_net"]+=d
                diff[k][prefix+{31:"_fix",-33:"_harm",-1:"_same"}[delta]]+=1
        groups[subject]+=1
        seen+=1
    check(all(len(a[0])==seen and next(a[2],None) is None for a in methods.values()),"full denominator")
    total=aggregate["overall"]
    main=total["dual"]["net"]
    for name,data in pairs.items():
        check(sum(data.values())==sum(files[name].values())==main-total[name]["net"],"paired net")
        check(diff[name]["extra_net"]+diff[name]["omitted_net"]==sum(data.values()),"disagreements")
    baseline=total["free"]["net"]
    expected=baseline+Fraction(total["dual"]["orders"]*(total["full"]["net"]-baseline),total["full"]["orders"])
    summary={k:dict(win=sum(v>0 for v in a.values()),loss=sum(v<0 for v in a.values()),
                    tie=sum(v==0 for v in a.values()),worst=min(a.values()),best=max(a.values()),net=sum(a.values()))
             for k,a in pairs.items()}
    output=dict(summary=aggregate,pairs=summary,by_file=files,attribution=diff,by_intent=breakdown,phases=changes,
                oracle=ceiling,random=str(expected),subjects=len(groups),phase=phase,truth=digest(root/"judge"/"turns"),
                prior=digest(bundle),source=digest(Path(__file__)),reader=issue["state"],numeric=issue["diagnostics"])
    if phase=="B":
        cut=-1
        now=best=0
        for width in sorted(margins):
            now+=margins[width]
            if now>best:
                cut,best=width,now
        output["decision"]=dict(pick="dual" if main>total["instant"]["net"] else "instant",cut=cut,
                                margin_net=baseline+best,orders=sum(v for k,v in counts.items() if k<=cut))
    else:
        gates={name:main>total[name]["net"] for name in (*BASE,"Bmargin") if name!="dual"}
        gates["booking"]=total["dual"]["booking_error"]<=total["full"]["booking_error"]
        gates["random"]=main>expected
        output.update(selection=issue["selection"],gates=gates,passed=all(gates.values()))
    return output


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=2))
