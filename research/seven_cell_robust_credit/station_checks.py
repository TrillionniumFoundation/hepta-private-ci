"""Exhaustive short clocks and discrete boundary conditions for the HIA controller."""
from itertools import product
import json
from pathlib import Path
import sys
from sense_prepare import HERE,check,digest
from station_controller import Account,BAD,BUDGET,K,LIMIT,LOCK,Machine,Q,bounded


def exact(h):
    counts = {}
    n = 0
    for bal,b,p,u in product([0,1,959,960,961,1087,1088,1089,BUDGET,(1<<32)-1],
                             [0,1],[0,1,2047,2048,4095,4096],range(Q)):
        f = int(u<p)
        required = abs(f-b)*(960 if b else 1088)
        a = b if required>bal else f
        cost = required if a==f else 0
        check(h.reserve(bal,b,p,u)==4*(bal-cost)+2*f+a,"native liability")
        n += 1
    counts["reserve"] = n
    n = 0
    for b,a,g in product([0,1],[0,1],range(-1088,961)):
        restored = (a-b)*g+abs(a-b)*(960 if b else 1088)
        check(h.refund(17,b,a,g+1088)==17+restored,"refund")
        n += 1
    counts["refund"] = n
    n = 0
    for w,a,p,g in product([0,1,817,1<<25,LIMIT],[0,1],[0,1,2048,4095,Q],range(-1088,961)):
        value = max(0,w+(Q*a-p)*g)
        check(h.update(w,a,p,g+1088)==(value if value<=LIMIT else BAD),"boundary update")
        n += 1
    counts["update"] = n
    n = 0
    for total in range(513):
        for r in range(total+1):
            lo,rem = divmod(r*Q,total or 1)
            exact = Q if not total else lo+int(2*rem>=total)
            check(h.fraction(r,total,1)==exact,"round")
            n += 1
    counts["fraction"] = n
    invalid = [(h.reserve,(1<<32,0,Q,0)),(h.reserve,(1,2,0,0)),(h.reserve,(0,0,Q+1,0)),
               (h.reserve,(0,0,0,Q)),(h.update,(LIMIT+1,0,0,0)),(h.update,(1,2,0,0)),
               (h.update,(1,1,Q+1,0)),(h.update,(1,1,0,2049)),(h.fraction,(1,0,1)),
               (h.fraction,(0,0,2)),(h.fraction,(0,8*LIMIT+1,1)),(h.refund,(1,0,0,2049)),
               (h.refund,((1<<32)-1,0,1,1)),(h.refund,(1<<32,1,1,0)),
               (h.refund,(1,2,0,1024)),(h.refund,(1,1,2,1024))]
    check(all(fn(*args)==BAD for fn,args in invalid),"invalid input")
    check(h.fraction(8*LIMIT,8*LIMIT,0)==Q,"maximum")
    counts["reject"] = len(invalid)
    return counts


def enumerate_risk(h):
    # Outcome fixed first for enumeration only. It enters the controller exactly two ticks later.
    alphabet = list(product([0,1],[0,1],[-1088,0,960]))
    count = clipped = 0
    broken = []
    for start in (0,960,1088,2048,4096):
        for case in product(alphabet,repeat=4):
            actual = []
            exposed = []
            cash = start
            for t,(base,proposal,gain) in enumerate(case):
                if t>=2:
                    before,_,reward = case[t-2]
                    cash = h.refund(cash,before,actual[t-2],reward+1088)
                realized = start+sum(exposed[:max(0,t-1)])
                pending = (1088 if actual[-1]>case[t-1][0] else 960 if actual[-1]<case[t-1][0] else 0) if t else 0
                check(cash==realized-pending and cash>=0,"locked amount")
                amount = 1088 if proposal>base else 960 if proposal<base else 0
                decision = proposal if amount+pending<=realized else base
                packed = h.reserve(cash,base,Q*proposal,123)
                cash,flags = divmod(packed,4)
                check(flags==2*proposal+decision and cash>=0,"reserving")
                actual.append(decision)
                clipped += decision!=proposal
                exposed.append((decision-base)*gain)
                check(sum(exposed)>=-start,"path risk")
            for j in (2,3):
                cash = h.refund(cash,case[j][0],actual[j],case[j][2]+1088)
            check(cash==start+sum(exposed) and 0<=cash<=start+4*1088,"settled")
            count += 1
    # The deliberately deficient rule tests only net settled cash. Each of four
    # purchases pays -1088. It accepts the fourth while the third is still pending.
    for j in range(4):
        realized = BUDGET-max(0,j-1)*1088
        broken.append(int(realized>=1088))
    excess = sum(broken)*1088-BUDGET
    check(excess==256,"negative control")
    return dict(paths=count,overrides=clipped,unreserved_excess=excess)


def enumerate_regret(h):
    # Fixed policies include skip and always buy. Vary their other votes, parent and clock.
    menus = [(0,1,0,1,1,0,0,1),(0,1,1,0,0,1,0,0)]
    alphabet = list(product([0,1],[-1088,-1,0,1,960]))
    n = 0
    for case in product(alphabet,repeat=4):
        machine = Account(h)
        for t,(which,_) in enumerate(case):
            if t>=2:
                machine.settle(t,case[t-2][1])
            machine.issue(t,menus[which],which,(1235+147*t)%Q)
        for j in (2,3):
            machine.settle(j+2,case[j][1])
        report = machine.report()
        check(report["n"]==4 and report["actual"]>=report["parent"]-BUDGET,"prefix bound")
        n += 1
    # A duplicate result, early result, ill-timed new action and invalid values must not mutate the account.
    ledger = Account(h)
    ledger.issue(0,menus[0],1,0)
    ledger.issue(1,menus[1],1,0)
    invalid = 0
    def reject(fn,*args):
        nonlocal invalid
        try:
            fn(*args)
        except ValueError:
            invalid += 1
        else:
            raise ValueError("bad clock admitted")
    reject(ledger.settle,1,0)
    reject(ledger.settle,2,-1089)
    reject(ledger.settle,2,961)
    reject(ledger.issue,2,menus[0],1,0)
    reject(ledger.report)
    ledger.settle(2,960)
    reject(ledger.settle,2,960)
    ledger.settle(3,-1088)
    reject(ledger.settle,4,0)
    check(ledger.report()["actual"]==-128,"idempotence")
    # Check integer form at equality and a single squared unit above.
    for r in (0,3,9,64,2047):
        num = K*(Q*r+7)**2
        check(bounded(num,r*r,14) and not bounded(num+1,r*r,14),"analytic cutoff")
    return dict(paths=n,rejected=invalid)


def run(folder):
    h = Machine(folder)
    try:
        return dict(code=digest(Path(__file__)),controller=digest(HERE/"station_controller.py"),kernel=LOCK,
                    exact=exact(h),risk=enumerate_risk(h),regret=enumerate_regret(h))
    finally:
        h.close()


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
