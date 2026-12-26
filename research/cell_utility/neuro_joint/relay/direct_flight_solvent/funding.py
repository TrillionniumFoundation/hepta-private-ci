"""Exact largest pre-disbursement balance shortfall for binary routes."""
from itertools import product
from ..direct_flight.simulator import check
from ..direct_flight_regret.game import symbol
from .wire import WIDTH,Ledger,encode

FIELDS = ("gain","asks","denied","failures","credits","held","fees","minimum","end",
          "missed","missed_gain","difference")
RICH = 100000


def play(rows,mask,clock,policy,ledger):
    history = ()
    prev = 0
    gross = missed = missing = 0
    skipped = []
    for j,(t,size,reply,full) in enumerate(rows):
        check(reply==2 and 0<=full<=6*size,"width")
        history += (symbol(t,size,reply,prev,clock),)
        if policy in ("double","continue"):
            yes = size==6 or policy=="continue" and prev==2
        else:
            yes = history in policy
        prev = 0
        if not yes or not ledger.reserve(t,size):
            skipped.append(j)
            continue
        bit = (mask>>j)&1
        amount = full*bit
        message = encode(ledger.contract,t,bit,amount)
        # No next response can be offered before this barrier.
        prev = 1+ledger.settle(t+1,message)
        gross += amount
    ledger.restart()
    for j in skipped:
        value = max(0,((mask>>j)&1)*rows[j][3]-10-WIDTH[ledger.contract])
        missing += value>0
        missed += value
    return gross,missing,missed


def exercise(trials,order,masks,clock,schedule,contract,capital):
    ledger = Ledger(contract,capital)
    gross = missing = missed = 0
    for i,bits,policy in zip(order,masks,schedule,strict=True):
        a,b,c = play(trials[i],bits,clock,policy,ledger)
        gross += a
        missing += b
        missed += c
    total = ledger.attempts*(10+WIDTH[contract])
    check(ledger.balance==capital+ledger.credits-total and ledger.minimum>=0,"cash")
    check(ledger.credits==(gross if contract!="status" else 0),"released")
    return [gross-total,ledger.attempts,ledger.rejects,ledger.attempts-ledger.confirmed,
            ledger.credits,gross-ledger.credits,total,ledger.minimum,ledger.balance,missing,missed]


def exposure(rows,clock,policy,contract):
    peak = end = (0,0)
    for mask in range(1<<len(rows)):
        l = Ledger(contract,RICH)
        play(rows,mask,clock,policy,l)
        check(not l.rejects,"sufficient")
        peak = max(peak,(RICH-l.minimum,mask))
        end = max(end,(RICH-l.balance,mask))
    check(peak[0]>=end[0]>=0,"terminal debt")
    return peak,end


def capacities(grid,avoid):
    # Payload (amount, chosen route-0 rows, chosen route-1 rows).
    states = {(0,0):(0,(),())}
    for i,choices in enumerate(grid):
        if i==avoid:
            continue
        advance = states.copy()
        for (a,b),(amt,x,y) in states.items():
            for k in (0,1):
                left,right = (x+(i,),y) if not k else (x,y+(i,))
                slot = (len(left),len(right))
                candidate = amt+choices[k][1][0],left,right
                if slot not in advance or candidate>advance[slot]:
                    advance[slot] = candidate
        states = advance
    return states


def table(trials,clock,bank,contract):
    grid = [[exposure(r,clock,k,contract) for k in bank] for r in trials]
    return grid,[capacities(grid,i) for i in range(len(grid))]


def requirement(precomputed,order,arrangement,flex):
    grid,prefix = precomputed
    n = len(order)
    optimum = (-1,(),())
    cost = 0
    for j,kind in enumerate(arrangement):
        if flex:
            a = arrangement[:j].count(0)
            for i in range(n):
                amt,x,y = prefix[i][a,j-a]
                seq = (iter(x),iter(y))
                before = tuple(next(seq[q]) for q in arrangement[:j])
                after = tuple(h for h in range(n) if h!=i and h not in before)
                optimum = max(optimum,(amt+grid[i][kind][0][0],before+(i,)+after,(j,)))
        else:
            i = order[j]
            optimum = max(optimum,(cost+grid[i][kind][0][0],tuple(order),(j,)))
            cost += grid[i][kind][1][0]
    limit,indices,(j,) = optimum
    masks = [grid[i][arrangement[k]][int(k<j)][1] if k<=j else 0
             for k,i in enumerate(indices)]
    check(sorted(indices)==list(range(n)),"all placements")
    return limit,indices,masks


def boundary(precomputed,trials,clock,bank,layout,contract,flex):
    bound = requirement(precomputed,range(len(trials)),layout,flex)
    capital,indices,masks = bound
    schedule = [bank[i] for i in layout]
    def run(amount):
        return exercise(trials,indices,masks,clock,schedule,contract,amount)
    actual = run(capital)
    check(not actual[2] and actual[7]==0,"fully allocated")
    if capital:
        check(run(capital-1)[2]>0,"sharp witness")
    return bound
