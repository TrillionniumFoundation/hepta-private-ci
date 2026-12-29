"""Role projections, real first-failure counts and native HIA control."""
from dataclasses import dataclass
from hashlib import sha256
from ledger import Ledger,canonical
from workers import COSTS,NAMES

Q = 1<<24


@dataclass(frozen=True)
class History:
    rows: tuple
    chain: str
    scope: str
    sha: str

    @classmethod
    def freeze(cls,ledger,scope):
        assert ledger.policy=='collect' and ledger.budget==13
        rows = [(0,0,0,0)]
        for k in range(1,4):
            previous = {i for i in ledger.entered[k-1] if not ledger.events[i,k-1][1]}
            reached = ledger.entered[k]
            assert previous==reached
            d = len(previous)
            s = sum(ledger.events[i,k][1] for i in reached)
            rows.append((d,s,len(reached)-s,len(previous-reached)))
        rows = tuple(rows)
        chain = ledger.chain.hex()
        return cls(rows,chain,scope,sha256(canonical([rows,chain,scope])).hexdigest())

    def valid(self,scope):
        return (self.scope==scope and
                self.sha==sha256(canonical([self.rows,self.chain,scope])).hexdigest())


def gate(native,ledger,history,scope,k,group):
    # All members of this stage have the same public price and observed failure prefix.
    policy = ledger.policy
    fee = COSTS[k]
    first = (k==0 or policy=='B_once')
    spent = 0 if first else sum(COSTS[:k])
    assert all(ledger.paid[i]==spent and not ledger.done[i] for i in group)
    if not first:
        assert all(ledger.events[i,k-1][1]==0 and len(ledger.rejected[i])==k for i in group)
    funds = int(spent+fee+1<=ledger.budget)
    conditional = not first and policy in ('ordered','unbound','missing')
    prob = 0
    diag = None
    if conditional:
        d,s,f,u = history.rows[k]
        if policy=='missing':
            s,f,u = 0,0,d
        assert 0<=d<=3080 and min(s,f,u)>=0 and d==s+f+u
        source = int(policy!='unbound' and history.valid(scope))
        tail = (spent,fee,ledger.budget,1,1,1,1,1,source)
        actual = native.ordered([(d,s,f,u)+tail]*len(group))
        if d:
            # Same two integer dot products, no new claim about real-world marginals.
            joint = native.conditional([(Q-d,s+u,0,u)+tail]*len(group))
            assert joint==actual
            prob = Q*s//d
        assert len(set(actual))==1
        code,offer,lower,upper = actual[0]
        diag = dict(code=code,offer=offer,lower=lower,upper=upper,source=source,
                    history=[d,s,f,u],joint_equal_rows=len(group) if d else 0)
        assert not offer or (funds and code==1 and source)
        if not d:
            assert code==-4 and offer==0
    else:
        offer = funds

    def current(x):
        return tuple(x if j==k else 0 for j in range(4))

    # Explicit scheduler projection, not an inference from the original seven heads.
    # PERC identifies the requested service, MEM records previous failed stages.
    perc = current(Q)
    mem = tuple(Q if not first and j<k else 0 for j in range(4))
    pred = current(prob)
    ctrl = current((ledger.budget-spent)*Q//16)
    verify = current(Q if funds else -Q)
    action = current(Q if offer else -Q)
    learn = (0,)*4
    fees = tuple(t*Q//16 for t in COSTS)
    permit = current(1)
    raw = perc+mem+pred+ctrl+verify+action+learn+fees+permit
    result = []
    for base in range(0,len(group),2048):
        result.extend(native.roles([raw]*min(2048,len(group)-base)))
    assert len(set(result))==1
    choice = result[0][16]
    assert choice==(k+1 if offer else 0)
    assert result[0][28:32]==current(funds)
    ledger.seal(['route',k,group,diag,raw,result[0]])
    return choice,dict(stage=NAMES[k],considered=len(group),decision=choice,conditional=diag)


def run(native,workers,streams,catalog,judge,items,scope,policy,budget,history=None):
    ledger = Ledger(policy,budget,items,scope)
    group = list(items)
    schedule = (0,) if policy=='A_once' else (1,) if policy=='B_once' else range(4)
    if history is not None:
        ledger.seal(['history',history.sha])
    routing = []
    for k in schedule:
        if not group:
            break
        choice,trace = gate(native,ledger,history,scope,k,group)
        routing.append(trace)
        if not choice:
            break
        selected = choice-1
        prediction = workers.submit(selected,[streams[i] for i in group],
                                    [ledger.rejected[i] for i in group],catalog)
        group = ledger.record(selected,group,prediction,judge)
    result = ledger.output()
    result['routing'] = routing
    result['scheduled_rows'] = sum(x['considered'] for x in routing)
    result['physical_inputs'] = {
        '0.1B':len(ledger.entered[1]),'0.5B':len(ledger.entered[2]),
        '1B':sum(1+len(streams[i]) for i in ledger.entered[3])}
    return ledger,result
