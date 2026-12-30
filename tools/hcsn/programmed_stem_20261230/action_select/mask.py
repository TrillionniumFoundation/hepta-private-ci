"""Exclusion masks are used after predictions. No routing by metadata."""
from collections import Counter
from pathlib import Path
import json,sys,re,unicodedata
from fetch import sha,check,HERE
from decode import prefixes,episode,records,text

def words(s):
    clean=unicodedata.normalize("NFKC",s).casefold()
    return tuple(re.findall(r"\w+",clean))

def ident(n,goal):
    return n,sha(goal.encode("utf-8")),sha(" ".join(words(goal)).encode("utf-8"))

def current(ep):
    return ident(ep[b"episode_id"],text(ep[b"goal"][0]))

def phrase(s):
    return sha(" ".join(words(s)).encode("utf-8"))

class Seen:
    def __init__(self):
        self.ids=set()
        self.exact=set()
        self.tokens=set()
        self.low=set()

    def add(self,t):
        self.ids.add(t[0])
        self.exact.add(t[1])
        self.tokens.add(t[2])

    def reasons(self,t):
        return (t[0] in self.ids,t[1] in self.exact,t[2] in self.tokens)

    def counts(self):
        return dict(ids=len(self.ids),goals=len(self.exact),norm_goals=len(self.tokens),low=len(self.low))


def history(root):
    sys.path.insert(0,str(HERE.parent/"action_recover"))
    from holdout import source,query
    seen=Seen()
    for i,n in enumerate((8417,12624)):
        j=0
        for r in source(Path(root)/(".prev"+str(i)),i==1):
            seen.add(ident(r["episode_id"],query(r)))
            j+=1
        check(j==n,"old partition")
    return seen


def with_dev(root,old):
    for path,meta in prefixes(root,"dev"):
        for raw in records(path,meta):
            ep=episode(raw)
            old.add(current(ep))
            for cmd in ep[b"step_instructions"]:
                old.low.add(phrase(text(cmd)))
    return old


if __name__=="__main__":
    root=Path(sys.argv[1])
    seen=history(root)
    print(seen.counts())
    print(with_dev(root,seen).counts())
