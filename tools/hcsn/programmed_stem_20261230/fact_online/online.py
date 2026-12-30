"""Finite event-driven evidence cell. Standard library, integer state only."""
from collections import deque,Counter
import heapq

DIRECTIONS='nesw'
DELTA=((0,1),(1,0),(0,-1),(-1,0))
LIMIT=2**62
POLICIES=('local','local_rebuild','global','global_skip')


class Rejected(ValueError):pass


def need(condition,code='invalid'):
    if not condition:raise Rejected(code)


def number(x,high):
    return type(x) is int and 0<=x<high


def canonical(n,u,d,v):
    need(number(u,n) and number(v,n) and u!=v and number(d,4))
    return (u,d,v) if u<v else (v,(d+2)%4,u)


def column(neighbors,t):
    """Reverse breadth-first scan with multiplicity saturated at two."""
    q=[t]
    tab={t:(0,1,None)}
    for u in q:
        length,paths,_=tab[u]
        for d,v in neighbors[u]:
            if v not in tab:
                first=((d+2)%4,u) if paths==1 else None
                tab[v]=(length+1,paths,first)
                q.append(v)
            elif tab[v][0]==length+1:
                tab[v]=(length+1,2,None)
    return tab


class Block:
    """Never changed after initialization. No references to mutable adjacency."""
    __slots__=('positions','bad','target')
    def __init__(self,adj,start):
        self.positions=pos={start:(0,0)}
        queue=[start]
        self.bad=False
        for u in queue:
            a,b=pos[u]
            for d,v in adj[u]:
                x,y=DELTA[d]
                candidate=(a+x,b+y)
                if v not in pos:
                    pos[v]=candidate
                    queue.append(v)
                elif pos[v]!=candidate:
                    self.bad=True
        self.target={} if self.bad else {t:column(adj,t) for t in queue}


class Cell:
    """Single owner. Events and reads serialized. Caller treats internal state as private."""
    def __init__(self,n,policy='local',depth=8):
        need(type(n) is int and 1<=n<=256 and type(depth) is int and 1<=depth<=32)
        need(policy in POLICIES)
        self.n=n
        self.policy=policy
        self.epoch=self.clock=0
        self.active={}
        self.expirations=[]
        self.support={}
        self.adj=[set() for _ in range(n)]
        self.owner=[None]*n
        self.stack=deque(maxlen=depth)
        self.metrics=Counter()
        self._rebuild(range(n))
        self.metrics.clear()

    def _rebuild(self,vertices):
        pending=set(vertices)
        self.metrics['rebuilt_nodes']+=len(pending)
        while pending:
            block=Block(self.adj,next(iter(pending)))
            n=len(block.positions)
            self.metrics['rebuilt_blocks']+=1
            self.metrics['route_entries']+=0 if block.bad else n*n
            for u in block.positions:
                pending.remove(u)
                self.owner[u]=block

    def _schedule(self,token,draft):
        if draft is None:
            self.active.pop(token,None)
        else:
            edge,end=draft
            self.active[token]=(edge,end,self.epoch)
            if end is not None:
                heapq.heappush(self.expirations,(end,self.epoch,token))

    def _compact(self):
        if len(self.expirations)>2*len(self.active)+64:
            self.expirations=[(end,rev,k) for k,(_,end,rev) in self.active.items()
                if end is not None]
            heapq.heapify(self.expirations)
            self.metrics['heap_rebuilds']+=1

    def _raw(self,edge,count):
        u,d,v=edge
        inv=(d+2)%4
        if count:
            self.support[edge]=count
            self.adj[u].add((d,v))
            self.adj[v].add((inv,u))
        else:
            del self.support[edge]
            self.adj[u].remove((d,v))
            self.adj[v].remove((inv,u))

    def _transition(self,edits,restore):
        # The effective support change is batched before touching an edge.
        delta=Counter()
        for k,after in edits:
            if k in self.active:delta[self.active[k][0]]-=1
            if after is not None:delta[after[0]]+=1
        touched=set()
        for e,d in delta.items():
            if d==0:continue
            before=self.support.get(e,0)
            after=before+d
            if bool(before)!=bool(after):
                touched.add(self.owner[e[0]])
                touched.add(self.owner[e[2]])
                self.metrics['binary_changes']+=1
            if self.policy in ('local','local_rebuild'):
                self._raw(e,after)
        for k,draft in edits:self._schedule(k,draft)
        self._compact()
        if not touched:
            self.metrics['unchanged_graph']+=1
        if self.policy=='global' or (self.policy=='global_skip' and touched):
            self.support={}
            self.adj=[set() for _ in range(self.n)]
            for edge,c in Counter(v[0] for v in self.active.values()).items():
                self._raw(edge,c)
            self._rebuild(range(self.n))
        elif self.policy=='global_skip':
            # Active edge set unchanged. Counts are still needed at the next step.
            for edge,change in delta.items():
                if change:self.support[edge]+=change
        elif restore is not None:
            for old in restore:
                for u in old.positions:self.owner[u]=old
                self.metrics['restored_nodes']+=len(old.positions)
            self.metrics['fast_undos']+=1
        elif touched:
            self._rebuild(u for obj in touched for u in obj.positions)
        return tuple(touched) if self.policy=='local' else ()

    def submit(self,expected,event):
        """Tick is monotone. A stack entry is one mutation, never the clock."""
        need(type(expected) is int and self.epoch==expected,'stale')
        need(type(event) is tuple and len(event)>0 and type(event[0]) is str)
        op=event[0]
        restore=None
        if op=='tick':
            need(len(event)==2 and number(event[1],LIMIT) and self.clock<event[1],'clock')
            self.clock=event[1]
            edits=[]
            while self.expirations and self.expirations[0][0]<=self.clock:
                end,rev,k=heapq.heappop(self.expirations)
                live=self.active.get(k)
                if live is not None and live[1:]==(end,rev):
                    edits.append((k,None))
                else:self.metrics['stale_timers']+=1
            self.metrics['expired']+=len(edits)
        elif op=='undo':
            need(len(event)==1 and bool(self.stack),'no_undo')
            k,previous,when,snapshots=self.stack.pop()
            if previous is not None and previous[1] is not None and previous[1]<=self.clock:
                previous=None
            if self.policy=='local' and self.clock==when:restore=snapshots
            edits=[(k,previous)]
        else:
            need(op in ('put','fix','drop') and len(event)==(2 if op=='drop' else 6))
            k=event[1]
            need(number(k,2**31))
            need((k in self.active)==(op!='put'),'source')
            need(len(self.active)<65536 or op!='put','capacity')
            previous=self.active[k][:2] if k in self.active else None
            if op=='drop':
                draft=None
            else:
                edge=canonical(self.n,*event[2:5])
                until=event[5]
                need(until is None or (number(until,LIMIT) and until>self.clock),'expired')
                draft=(edge,until)
            edits=[(k,draft)]
        self.epoch+=1
        snapshots=self._transition(edits,restore)
        if op not in ('undo','tick'):
            self.stack.append((k,previous,self.clock,snapshots))
        return self.epoch

    def read(self,s,t):
        need(number(s,self.n) and number(t,self.n))
        block=self.owner[s]
        if block is not self.owner[t]:return 'disconnected',None,None,None
        if block.bad:return 'conflict',None,None,None
        p=block.positions
        z=(p[t][0]-p[s][0],p[t][1]-p[s][1])
        col=block.target[t]
        length,multi,_=col[s]
        if multi>1:return 'ambiguous',z,length,None
        word=[]
        u=s
        while u!=t:
            d,u=col[u][2]
            word.append(DIRECTIONS[d])
        return 'unique',z,length,''.join(word)
