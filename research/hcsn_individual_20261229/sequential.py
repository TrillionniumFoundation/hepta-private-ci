"""Chronological CPU execution. Submit answers before asking for a success bit."""
from hashlib import sha256
from dataclasses import dataclass,field
from collections import Counter
import numpy as np

from workers import COSTS,NAMES
from ledger import summary,canonical
from bank import EMPTY,Q,SUCCESS,FAIL,MISSING,choice,column,table


def submit(workers,seq,catalog,stage,prior):
    assert len(prior)==stage
    if stage==0:
        ranks = workers._name_order([seq],catalog)[0]
    elif stage==1:
        ranks = workers._physical('0.1B',[seq])[0]
    elif stage==2:
        lexical = workers._name_order([seq],catalog)[0]
        gated = workers._physical('0.5B',[seq])[0]
        a,b = [1+(x[None,:]>x[:,None]).sum(axis=1) for x in (lexical,gated)]
        numerator,denominator = a+b,a*b
        ranks = numerator/denominator
    else:
        variants = [seq]+[seq[:j]+seq[j+1:] for j in range(len(seq))]
        ranks = workers._physical('1B',variants).mean(axis=0)
    assert ranks.shape==(77,) and np.isfinite(ranks).all()
    ranks[list(prior)] = -np.inf
    first,second = map(int,np.argsort(-ranks,kind='stable')[:2])
    assert first not in prior and second not in prior
    uncertain = ranks[first]==ranks[second]
    if stage==1:
        uncertain = ranks[first]<=1.e-4 or ranks[first]-ranks[second]<=1.e-4
    if stage==2:
        exact = numerator[first]*denominator[second]==numerator[second]*denominator[first]
        assert uncertain==exact
    return first,int(uncertain)


def collapse(bank):
    return tuple(tuple(sum(column(bank,4*stage+j)[i] for j in range(4)) for i in range(4))
                 for stage in range(3))


@dataclass
class Task:
    actions:list=field(default_factory=list)
    operations:list=field(default_factory=list)
    queries:dict=field(default_factory=dict)

    def done(self):
        return self.actions[-1][1]

    def expense(self):
        return sum(COSTS[:len(self.actions)])


def project(native,stage,offer,counts):
    def active(x):
        return tuple(x if i==stage else 0 for i in range(4))
    d,s,f,u = counts
    assert 0<=s<=d and d==s+f+u
    spent = sum(COSTS[:stage])
    maximum = int(spent+COSTS[stage]+1<=13)
    memory = tuple(Q*int(i<stage) for i in range(4))
    command = active(Q)+memory+active(s*Q//d if d else 0)+active((13-spent)*Q//16)
    command += active(Q if maximum else -Q)+active(Q if offer else -Q)+(0,)*4
    command += tuple(c*Q//16 for c in COSTS)+active(1)
    decision = native.roles([command])[0][16]
    assert decision==(stage+1 if offer and maximum else 0)
    return decision


class Run:
    def __init__(self,policy,initial,scope):
        self.policy = policy
        self.initial = self.state = initial
        self.chain = sha256(canonical([policy,scope])+initial).digest()
        self.rows = []
        self.control = Counter()

    def seal(self,*parts):
        self.chain = sha256(self.chain+canonical(parts)).digest()

    def execute(self,inc,native,workers,catalog,streams,judge,items):
        pooled = collapse(self.initial)
        for i in items:
            seq = streams[i]
            few = int(workers.field.encode([seq])[0].sum()<2)
            t = Task()
            for stage in range(4):
                counts = (0,0,0,0)
                code = offer = 1
                if stage:
                    assert len(t.actions)==stage and not t.done()
                    k = (stage-1)*4+2*few+uncertain
                    if self.policy in ('dynamic','frozen','aggregate'):
                        code,col = inc.query(self.state,k)
                        counts = col[:4] if self.policy!='aggregate' else pooled[stage-1]
                        if counts[0]:
                            tail = (sum(COSTS[:stage]),COSTS[stage],13,1,1,1,1,1,1)
                            compare = native.ordered([counts+tail])[0]
                            if self.policy=='aggregate':
                                code = compare[0]
                            else:
                                assert compare[0]==code and compare[2:]==col[4:]
                            offer = compare[1]
                            self.control['ordered_calls']+=1
                        else:
                            assert code==-3
                            offer = 0
                        assert offer==int(code==1)
                        t.queries[k] = (code,counts)
                        self.control['individual_reads' if self.policy!='aggregate' else 'pooled_reads']+=1
                    self.seal('query',i,k,counts,code,offer)
                decision = project(native,stage,offer,counts)
                self.control['role_calls']+=1
                if not decision:
                    t.operations.append((k,MISSING))
                    break
                assert decision==stage+1
                pred,uncertain = submit(workers,seq,catalog,decision-1,[p for p,_ in t.actions])
                proof = sha256(canonical([[i],[pred]])).digest()
                self.seal('submit',i,stage,proof.hex(),uncertain)
                outcome = judge.check([i],[pred],proof)[0]
                self.seal('result',i,stage,outcome)
                t.actions.append((pred,outcome))
                if stage:
                    t.operations.append((k,SUCCESS if outcome else FAIL))
                if outcome:
                    break
            assert 1<=len(t.actions)<=4 and t.expense()+1<=13
            if self.policy in ('dynamic','history'):
                self.state = inc.commit(self.state,t.operations)
                self.control['transactions']+=int(bool(t.operations))
                self.control['written_columns']+=len(t.operations)
            self.seal('end',i,t.operations,t.expense(),sha256(self.state).hexdigest())
            self.rows.append(t)
        assert len(self.rows)==len(items)
        if self.policy not in ('dynamic','history'):
            assert self.state==self.initial
        return self

    def describe(self):
        return dict(aggregate(self.rows),chain=self.chain.hex(),initial=sha256(self.initial).hexdigest(),
                    final=sha256(self.state).hexdigest(),native=dict(self.control))


def prefix(rows,n):
    return [Task(t.actions[:n]) for t in rows]


def aggregate(rows):
    results = [t.done() for t in rows]
    paid = [t.expense() for t in rows]
    detail = {}
    for j,name in enumerate(NAMES):
        hits=[t.actions[j][1] for t in rows if j<len(t.actions)]
        detail[name]=dict(entered=len(hits),success=sum(hits),failed=len(hits)-sum(hits))
    return dict(**summary(results,paid),steps=detail,calls=sum(len(t.actions) for t in rows))


def contrast(left,right):
    good = bad = extra = saved = identical = 0
    for x,y in zip(left,right,strict=True):
        n = min(len(x.actions),len(y.actions))
        assert x.actions[:n]==y.actions[:n]
        good += int(x.done()>y.done())
        bad += int(x.done()<y.done())
        extra += max(0,x.expense()-y.expense())
        saved += max(0,y.expense()-x.expense())
        identical += int(x.actions==y.actions)
    return dict(only_left=good,only_right=bad,tick_increase=extra,tick_saving=saved,
                changed_paths=len(left)-identical)
