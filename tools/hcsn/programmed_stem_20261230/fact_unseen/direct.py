"""Dictionary/graph comparison. Shared parser, independent inference, no HCSN keys."""
from collections import defaultdict
from algebra import WORDS,PRIOR,DIR,Reject


def one(values):
    if len(values)!=1:
        raise Reject('ambiguous' if values else 'missing')
    return WORDS[next(iter(values))]


class Direct:
    def __init__(self):
        self.r=defaultdict(lambda:defaultdict(set))
        self.state={}
        self.at_event={}
        for r,a,b in PRIOR:
            self.r[r][WORDS.index(a)].add(WORDS.index(b))

    def update(self,e):
        op=e[0]
        if op=='add':
            _,r,x,y=e
            self.r[r][x].add(y)
            if r in DIR:
                self.r[DIR[DIR.index(r)^1]][y].add(x)
            return
        x,y=e[1:3]
        if op=='mood':
            self.state[x]=y
        if op in ('move','either'):
            self.r['possible'][x]=set(e[2:])
        if op in ('move','acquire'):
            self.at_event[x,y]=self.state.get(x)
            if op=='move' and x in self.state:
                self.r['seen'][self.state[x]].add(y)

    def reach(self,start,end):
        pending=list(self.r['greater'][start])
        reached=set()
        while pending:
            i=pending.pop()
            if i==end:
                return True
            if i not in reached:
                reached.add(i)
                pending.extend(self.r['greater'][i])
        return False

    def query(self,q):
        op,x,*rest=q
        r=self.r
        if op=='direction':
            d,reverse=rest
            edges=r[DIR[d]]
            return one({i for i,v in edges.items() if x in v} if reverse else edges[x])
        if op=='possible':
            opts=r['possible'][x]
            if not opts:
                raise Reject('missing')
            if rest[0] not in opts:
                return 'no'
            return 'maybe' if len(opts)>1 else 'yes'
        if op=='fear':
            return one({j for c in r['kind'][x] for j in r['fears'][c]})
        if op=='shade':
            if r['color'][x]:
                return one(r['color'][x])
            kinds=r['kind'][x]
            peers={j for j,v in r['kind'].items() if kinds & v}
            return one({c for j in peers for c in r['color'][j]})
        if op=='size':
            y=rest[0]
            p,m=self.reach(x,y),self.reach(y,x)
            if p and m:
                raise Reject('ambiguous')
            if p or m:
                return 'yes' if p else 'no'
            raise Reject('missing')
        if op=='why':
            prior=self.at_event.get((x,rest[0]))
            if prior is None:
                raise Reject('missing')
            return WORDS[prior]
        if op=='future':
            st=self.state.get(x)
            if r['seen'][st]:
                return one(r['seen'][st])
            return one({j for i in r['goal'][st] for j in r['stored'][i]})
        raise Reject('syntax')
