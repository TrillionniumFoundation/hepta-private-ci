"""Post-run counts for the recent-request branch. No task, user text or sequence is exported."""
from collections import Counter
from pathlib import Path
import sys

from batch_fit import COPY
from intent_fit import candidates,data,Pair,DOMAINS
from room_data import check,encode
from site_data import read,HERE


def run(folder,lib):
    lock=read(HERE/"intent_lock.json")
    scores=read(HERE/"intent_scores.json")
    api=Pair(lib)
    result={}
    for d,name in enumerate(DOMAINS):
        train,tx,_=data(folder,d,True)
        held,hx,_=data(folder,d,False)
        options=candidates(d,train,held,tx["L"],hx["L"],api,False)[0]
        cutoff=lock["domains"][name]["views"]["L"]["cut"]
        counter=Counter()
        positive=set()
        precise=set()
        for row,(score,template) in zip(held,options,strict=True):
            if score<=cutoff:
                continue
            positive.add(row.task)
            match=(d+5,)*row.n
            chosen=match if template==COPY else template
            true=row.y
            exact=chosen==true
            if exact:
                precise.add(row.task)
            counter.update(dict(exact=int(exact),declared=1,detected=int(len(true)>1),
                       first_needed=int(not row.prior),used_copy=int(template==COPY),
                       repeat_truth=int(len(set(true))==1),repeat_guess=int(len(set(chosen))==1),
                       wrong_length=int(len(chosen)!=len(true)),
                       length_alone=int(not exact and len(set(chosen)|set(true))==1),
                       first_method=int(true[:1]==chosen[:1]),same_methods=int(set(chosen)==set(true)),
                       visible_list=int(2<=row.n<=12),
                       list_alone=int(2<=row.n<=12 and match==true),
                       visible_resolves_miss=int(not exact and 2<=row.n<=12 and match==true)))
        row=scores["domains"][name]["views"]["L"]["arms"]["strict"]
        check(counter["exact"]==row["complete"] and counter["declared"]==row["declared"]
              and counter["detected"]==row["detected"],"same proposals")
        result[name]=dict(**counter,distinct_tasks=len(positive),correct_tasks=len(precise))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
