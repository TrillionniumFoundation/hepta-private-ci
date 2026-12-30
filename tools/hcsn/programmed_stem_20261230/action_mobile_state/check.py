"""Locked receipt checks. Does not replace a complete replay."""
import json
from collections import Counter
from exercise import HERE,lock,digest,observe,check,pack,CONDITIONS,ARMS,oracle,truth
from votes import DOMAIN,signature,strip,split_view,stamps,decode,W


def census():
    masks=0
    for n in (None,*range(129)):
        for m in (None,*range(129)):
            for u,v in ((True,True),(True,False),(False,True),(False,False)):
                word=signature(0,1,(n,u),(m,v))
                val=sum(w for i,w in enumerate(W["weights"]) if word&(1<<i))
                check((val>=W["threshold"])==(u and v and n==m and n is not None and 1<=n<=127),"vote")
                masks+=1
    image_count=0
    for name in DOMAIN:
        for n in range(1,128):
            row="1"+format(ord(name[0].upper()),"07b")+"0"+"1"*n+"0"*(127-n)
            check(strip(row*2,name)==(n,True),"strip code")
            check(strip(row+"?"+row[1:],name)==(None,False),"damage")
            for wrong in DOMAIN:
                if wrong!=name:check(strip(row*2,wrong)==(n,False),"identity")
            image_count+=1
    return masks,image_count


def verify(path):
    seal,head=lock()
    r=json.loads(path.read_bytes())
    check(seal==r["lock"] and head==r["head"],"receipt")
    check(r["records"]==3556 and not r["differences"],"scope")
    n=0
    for a in ARMS:
        totals=Counter()
        for k in (*CONDITIONS,"outside"):
            d=r["suite"][k][a]
            check(d["back"]==d["n"]==(4 if k=="outside" else 24),"scope")
            check(sum(d[x] for x in ("correct","refused","wrong"))==d["n"],"missed")
            check(d["utility"]==d["correct"]-4*d["wrong"],"utility")
            totals.update(d)
            n+=d["n"]
        check(dict(totals)==r["totals"][a],"totals")
        for key in ("correct","refused","wrong"):
            check(sum(r["by_batch"][str(b)][a].get(key,0) for b in range(3))==totals[key],"batch")
    check(n==r["records"],"denominator")
    check(sum(t[0]=="strict" for t in r["indistinguishable"])==8,"paired strict twins")
    check(len(r["indistinguishable"])==56,"paired twins")
    ex=r["examples"]
    # exercise.one packs in insertion order before pretty-printing the receipt with sorted keys.
    order="condition i batch arm result why events retries moves calls products views channel_values".split()
    strict={t:ex["twin_strict"][t] for t in order}
    base=oracle()
    check(strict["result"]==truth(strict,base)+3,"wrong shared source")
    check(["strict",0,strict["result"],base[0],digest(pack(observe(strict)))] in r["indistinguishable"],"twin")
    for key,item in ex.items():
        views=item["views"]
        check(views[0]==views[-1] and "Time tools" in views[0],"home restored")
        d=next(v for v in views if "Timer detail" in v)
        s=next(v for v in views if "Timer journal" in v) if any("Timer journal" in v for v in views) else None
        raw,pixels=split_view(d)
        panel=item["channel_values"][0]
        check(list(strip(pixels,"birch"))==panel[1],"panel image")
        if s:
            check(list(stamps(decode(s),"Timer","birch"))==panel[2],"journal")
        check(("Seconds "+str(panel[0][0])+",") in raw,"text")
    print(json.dumps(dict(records=n,twin_pairs=len(r["indistinguishable"]),
                          tested_predicates_and_images=census()),sort_keys=True))


if __name__=="__main__":
    import sys
    from pathlib import Path
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"RESULTS.json")
