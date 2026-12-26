"""Reachable visible histories, including all orders in which bits may be requested."""
from collections import Counter,defaultdict
from dataclasses import dataclass,replace
from fractions import Fraction as F
from functools import cached_property

from ..student_teacher_posterior import certificate as prior

p = prior.p
check = p.check
READ,QUERY = -1,-2


def item(index):
    return -3-index


def position(action):
    check(action<=-3)
    return -3-action


@dataclass(frozen=True)
class State:
    before:int
    many:int
    marks:tuple
    query:int = -1
    rows:tuple = ()

    @cached_property
    def j(self):
        return len(self.rows)

    @cached_property
    def bought(self):
        return int(self.query>=0),sum(row[-1]>=0 for row in self.rows)

    def available(self,cap,channel):
        upfront,per_item = p.CHANNELS[channel]
        if self.j<cap:
            yield READ
        if upfront and self.query<0:
            yield QUERY
        if per_item:
            for i,row in enumerate(self.rows):
                if row[-1]<0:
                    yield item(i)

    def advance(self,action,result):
        if action==READ:
            check(len(result)==6 and result[0]==self.marks[self.j])
            return replace(self,rows=(*self.rows,(*result,-1)))
        check(result in (0,1))
        if action==QUERY:
            check(self.query<0)
            return replace(self,query=result)
        i = position(action)
        row = self.rows[i]
        check(row[-1]<0)
        return replace(self,rows=(*self.rows[:i],(*row[:-1],result),*self.rows[i+1:]))


def start(world):
    before,after,many,marks,_ = world.project("base")[0]
    check(before+after==1)
    return State(before,many,marks)


def observe(world,j,action):
    if action==QUERY:
        return int(world.kind=="color")
    if action==READ:
        return world.observed[j][:6]
    i = position(action)
    check(i<j)
    return world.observed[i][-1]


@dataclass
class Node:
    state:State
    outgoing:dict
    labels:Counter
    best:int
    mass:int


def construct(worlds,cap=3):
    rows = list(worlds)
    weights = list(worlds.values())
    roots = defaultdict(list)
    for i,world in enumerate(rows):
        roots[start(world)].append(i)
    order,index,support = [],{},{}
    def visit(state,indices):
        if state in index:
            check(tuple(indices)==support[state])
            return index[state]
        outgoing = {}
        for action in state.available(cap,"both"):
            parts = defaultdict(list)
            for i in indices:
                parts[observe(rows[i],state.j,action)].append(i)
            kids = tuple(visit(state.advance(action,obs),subset) for obs,subset in parts.items())
            check(0<len(kids)==len(set(kids)))
            outgoing[action] = kids
        labels = Counter()
        for i in indices:
            labels[rows[i].truth] += weights[i]
        best = max(range(1<<state.j),key=lambda mask:(labels[mask],-mask.bit_count(),-mask))
        node = Node(state,outgoing,labels,best,labels.total())
        check(all(sum(order[k].mass for k in kids)==node.mass for kids in outgoing.values()))
        support[state] = tuple(indices)
        index[state] = len(order)
        order.append(node)
        return index[state]
    starts = tuple(visit(key,indices) for key,indices in roots.items())
    check(sum(order[k].mass for k in starts)==p.TOTAL)
    return order,starts


@dataclass(frozen=True)
class Result:
    hits:int
    reads:int
    query:int
    items:int

    @property
    def bits(self):
        return self.query+self.items

    def score(self,price):
        return (50*self.hits-self.reads)*price.denominator-50*price.numerator*self.bits

    def value(self,price):
        return F(self.score(price),50*price.denominator*p.TOTAL)

    def report(self,price):
        return dict(net=str(self.value(price)),correct=str(F(self.hits,p.TOTAL)),
                    reads=str(F(self.reads,p.TOTAL)),query=str(F(self.query,p.TOTAL)),
                    items=str(F(self.items,p.TOTAL)))


def merge(records,indices):
    h,r,q,b = 0,0,0,0
    for i in indices:
        x = records[i]
        h += x.hits
        r += x.reads
        q += x.query
        b += x.items
    return Result(h,r,q,b)


def solve(dag,cap,channel,price):
    order,starts = dag
    q,items = p.CHANNELS[channel]
    policy,values = {},[None]*len(order)
    for i,node in enumerate(order):
        s,count = node.state,node.mass
        upfront,local = s.bought
        if s.j>cap or (upfront and not q) or (local and not items):
            continue
        best = node.best
        reward = Result(node.labels[best],count*s.j,count*upfront,count*local)
        def rank(value):
            return value.score(price),-value.bits,-value.reads
        priority = rank(reward)
        for action in s.available(cap,channel):
            outcome = merge(values,node.outgoing[action])
            key = rank(outcome)
            if key>priority:
                best,reward,priority = action,outcome,key
        policy[s] = best
        values[i] = reward
    return merge(values,starts),policy


def verify(dag,cap,channel,price,policy):
    # Reconstruct the Bellman upper bound without total cost in terminal rewards.
    order,starts = dag
    upper = [None]*len(order)
    scale = price.denominator*50
    q,per_item = p.CHANNELS[channel]
    audited = 0
    for i,node in enumerate(order):
        state = node.state
        if state not in policy:
            continue
        choice = policy[state]
        values = {mask:scale*node.labels[mask] for mask in range(1<<state.j)}
        for action,kids in node.outgoing.items():
            if (action==READ and state.j==cap) or (action==QUERY and not q) or (action<=-3 and not per_item):
                continue
            cost = price.denominator if action==READ else 50*price.numerator
            values[action] = sum(upper[k] for k in kids)-node.mass*cost
        check(choice in values and values[choice]==max(values.values()))
        upper[i] = values[choice]
        audited += len(values)
    return F(sum(upper[k] for k in starts),scale*p.TOTAL),audited


def replay(worlds,cap,channel,price,act):
    hits,reads,query,items = 0,0,0,0
    calls = Counter()
    for world,w in worlds.items():
        state = start(world)
        for _ in range(2*cap+2):
            choice = act(state)
            if choice>=0:
                check(choice<1<<state.j)
                hits += w*(choice==world.truth)
                break
            check(choice in state.available(cap,channel))
            if choice==READ:
                reads += w
            elif choice==QUERY:
                query += w
                calls["query_after_"+str(state.j)] += w
            else:
                items += w
                calls["item_after_"+str(state.j)] += w
            state = state.advance(choice,observe(world,state.j,choice))
        else:
            raise AssertionError("over budget")
    result = Result(hits,reads,query,items)
    check(result.bits==sum(calls.values()))
    return result,{k:str(F(v,p.TOTAL)) for k,v in calls.items()}
