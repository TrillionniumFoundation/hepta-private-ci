"""Post-hoc minimum number of station-period choices from outside the accepted list."""
import json
from season_summary import selection,final
from season_run import file
from season_market import ALL,POLICY,check

EXCEPTION = (4,"4qej-qvrz")
NAMES = ALL+POLICY


def minimum(rows,width,protected):
    entries = []
    for w in rows:
        ids = selection(w)
        for key,tab in sorted(w["table"].items()):
            available = w["choice"]["log"]["accepted"]
            check(all(0<=k<width for k in available))
            def best(seq):
                return min(seq,key=lambda k:(tab[k][1],k))
            old = best(available)
            new = best(range(width))
            gain = tab[old][1]-tab[new][1]
            if protected and (w["index"],key)==EXCEPTION:
                gain,new = 0,old
            check(gain>=0 and (not gain or new not in available))
            entries.append((tab,ids,old,new,gain,w["index"],key))
    check(len(entries)==38)
    gap = {n:sum(t[o][1]-t[ids[n]][1] for t,ids,o,*_ in entries) for n in NAMES}
    debt = max(gap.values())+1
    ranked = sorted(range(len(entries)),key=lambda i:-entries[i][4])
    path = [r[2] for r in entries]
    prefix = [0]
    changes = []
    for i in ranked:
        if prefix[-1]>=debt:
            break
        t,ids,old,new,amount,period,key = entries[i]
        check(amount>0)
        prefix.append(prefix[-1]+amount)
        changes.append([period,key,old,new,amount])
        path[i] = new
    check(0<=prefix[-2]<debt<=prefix[-1])
    def audit(k):
        savings = hits = wins = 0
        for action,(table,ids,*_) in zip(path,entries,strict=True):
            h,c,p = table[action]
            r,d,q = table[ids[k]]
            check(p==q)
            savings += d-c
            hits += h-r
            wins += int(d>c)
        check(savings==prefix[-1]-gap[k] and savings>0 and hits>=0 and 2*wins>=len(entries))
        return [savings,hits,wins]
    return dict(menu=width,protect=protected,deficit=gap,needed=debt,cumulative=prefix,
                minimum=len(changes),changed=changes,actions=path,comparisons={k:audit(k) for k in NAMES})


if __name__=="__main__":
    check(final()["counts_match"])
    rows = [file(f"season_score_{i}") for i in range(5)]
    out = [minimum(rows,m,fixed) for m in (6,9) for fixed in (False,True)]
    print(json.dumps(dict(cases=out,posthoc=True,new_observations=0),indent=2,sort_keys=True))
