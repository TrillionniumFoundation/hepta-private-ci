"""Recompute aggregate identities, language spellings and two-mode arithmetic, with no GUI actions."""
from replay import locks,HERE,ARMS,MODES,Arithmetic,W,Q,digest,check,json
from phrases import languages,surfaces,recognize
import itertools

def arithmetic():
    f=Arithmetic()
    n=0
    for kind in ("launch","tap"):
        for bits in itertools.product(range(2),repeat=len(W[kind])):
            check(f.vote(kind,bits,True)==f.vote(kind,bits,False),"mask")
            n+=1
    updates=0
    for impulses in itertools.product(range(2),repeat=9):
        x=y=(0,0)
        for v in impulses:
            x=f.update(x,v,True)
            y=f.update(y,v,False)
            check(x==y and all(0<=z<=Q for z in x),"state")
            updates+=1
    for line in ("Open the sample app","View history in the sample app",
                 "Open sample app and then check language"):
        g=languages(line)[0]["en"]
        p=surfaces(g)
        check(len(p)==2 and recognize(p[0])==recognize(p[1]) and recognize(p[1],True).risk,"form")
    return n,updates

def counts(c):
    check(c["rows"]==c["hit"]+c["error"]+c["pause"],"steps")
    check(c["tasks"]==sum(c[t] for t in ("all_recorded","first_pause","first_error","gap")),"termination")
    check(c["net"]==c["hit"]-4*c["error"] and c["net10"]==c["hit"]-10*c["error"],"payoff")
    check(c["task_utility"]==c["all_recorded"]-4*c["first_error"],"task")
    check(c["task_pause_cost"]==c["task_utility"]-c["first_pause"],"pause")
    check(c["any_step"]>=c["reached1"]>=c["reached2"]>=c["reached3"],"prefix")
    check(c["hit"]==c["prefix_hits"]+c["off_prefix_hits"],"decomposition")

def inspect():
    raw=(HERE/"RESULTS.json").read_bytes()
    main=json.loads(raw)
    other=json.loads((HERE/"PHRASES.json").read_bytes())
    check(locks()==main["lock"] and digest(raw)==other["primary"],"receipts")
    for name in ("PHRASE_LOCK.json","FOLLOW_LOCK.json","FINISH_LOCK.json"):
        for f,h in json.loads((HERE/name).read_bytes()).items():check(digest((HERE/f).read_bytes())==h,"lock")
    check(sum(main["labels"].values())==main["counts"]["read_steps"],"all labels")
    check(main["native"]["roundtrip_differences"]==0,"bilingual bridge")
    for g,group in main["groups"].items():
        for mode in MODES:
            check(group[mode]["hia"]==group[mode]["integer"],"direct")
            for arm in ARMS:
                c=group[mode][arm]
                counts(c)
                check(c["tasks"]==main["structure"][g]["n"],"group")
                if g.endswith("_multi"):check(c["all_recorded"]<=c["reached2"],"multistep")
    for group in other["groups"].values():
        for c in group.values():counts(c)
    terminal=json.loads((HERE/"TERMINAL.json").read_bytes())
    f=terminal["fresh"]
    check(f["terminal_rows"]==f["successful"]==main["structure"]["fresh"]["terminal_actions"],"terminal rows")
    check(sum(f[k] for k in ("none","gap_or_late_start","only_marker","verified"))==f["n"],"classification")
    for lang in ("en","concept"):
        for policy,item in terminal["groups"]["fresh"][lang].items():
            check(item["tasks"]==f["n"],"terminal denominator")
            if policy=="silent":
                check(item["net"]==main["groups"]["fresh"][lang]["hia"]["net"],"task replay")
            verified=terminal["groups"]["confirmed_marker"][lang][policy]
            check(verified["tasks"]==f["verified"],"with status")
            aa=terminal["groups"]["one_operation"][lang][policy]
            bb=terminal["groups"]["multi_operation"][lang][policy]
            check(all(verified[k]==aa[k]+bb[k] for k in verified),"terminal group sums")
            check(verified["declared_complete"]<=verified["all_operations"]<=verified["tasks"],"prefix")
    print(json.dumps(dict(masks_and_event_updates=arithmetic(),rows=main["counts"]["read_steps"],
                           tasks=main["counts"]["tasks"],paired=True),sort_keys=True))

if __name__=="__main__":inspect()
