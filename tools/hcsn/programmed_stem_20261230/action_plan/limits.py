"""Post-hoc sample ceiling on each information set. Never used for proposals."""
from compare import stamp
from clock import SELECT
from mask import history,current,with_dev
from decode import prefixes,records,window,inside,observation,label
from empty import canonical
from fetch import sha,check
from collections import defaultdict,Counter
from pathlib import Path
import json,sys


class Bound:
    def __init__(self):
        self.groups=defaultdict(list)

    def add(self,key,acceptable):
        self.groups[key].append(acceptable)

    def report(self):
        out=Counter()
        for group in self.groups.values():
            n=len(group)
            count=Counter(j for items in group for j in items)
            high=max(count.values(),default=0)
            reachable=sum(bool(items) for items in group)
            utility=max(0,5*high-4*n)
            out.update(groups=1,rows=n,repeated_groups=int(n>1),repeated_rows=n*int(n>1),
                       mixed=int(high>0 and high<n),reachable=reachable,upper=utility,
                       gap=reachable-utility,conflict_hits=reachable-high)
        return dict(out)


def limits(root):
    fingerprint=stamp()
    result={}
    for split in ("dev","hold"):
        seen=history(root)
        if split=="hold":
            with_dev(root,seen)
        ans={group:{k:Bound() for k in ("view","view_and_low","prefix")} for group in ("all","strict")}
        for path,meta in prefixes(root,split):
            for raw in records(path,meta):
                ep=canonical(raw,True)
                strict=not any(seen.reasons(current(ep)))
                prefix=()
                for i in range(len(ep[b"actions"])):
                    goal,cmd,tree=observation(ep,i)
                    f,boxes=window(tree)
                    # Compare immutable Python values themselves. Do not treat map hash as identity.
                    view=(goal,f,tuple(boxes))
                    prefix=prefix+(view,)
                    p=label(ep,i)
                    acceptable=tuple(j for j,b in enumerate(boxes) if p is not None and inside(b.rect,p))
                    for group in (("all","strict") if strict else ("all",)):
                        for k,key in (("view",view),("view_and_low",(view,cmd)),("prefix",prefix)):
                            ans[group][k].add(key,acceptable)
        summaries={g:{k:v.report() for k,v in tab.items()} for g,tab in ans.items()}
        for values in summaries.values():
            for k in ("view_and_low","prefix"):
                check(values["view"]["upper"]<=values[k]["upper"]<=values["view"]["reachable"],"information")
        result[split]=summaries
    return dict(lock=fingerprint,posthoc=True,bounds=result)


if __name__=="__main__":
    print(json.dumps(limits(Path(sys.argv[1])),indent=2))
