"""Read-only account queries plus a single, simulated device check in a private copy."""
from collections import Counter
from itertools import product
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from tele_read import (DETAIL,HERE,LOOKUP,Panel,SIM,Simulator,USAGE,check,digest,digits,
                       disclosed,dump,json,load,pin)

PLAN = "5fb84b134c8afea3b82e9538526c9d75ec60aab032def0f8d12fe858db4b2d0e"
LOCK = "7a0df225220b0140cdf6ea73eed8f9e5aaa5baee7767fd6ca80ce025da2338d8"
BAD = 2**64-1
RESET = "reseat_sim_card"
REQUEST = {32:"line",33:"sim",34:"recheck"}
NAMES = ["enable_roaming","refuel_data","resume_line","send_payment_request","transfer_to_human_agents"]
CARD = {"Your SIM card is active and working.":1,"No SIM card detected in the phone.":3,
        "The SIM card is locked with a PIN code.":2,"The SIM card is locked with a PUK code.":2}


def reference(route,line,card):
    if line==3 or card==2:
        return 16
    if route==0 and not line:
        return 32
    if not card:
        return 33
    if card==3 and (route==1 or line):
        return 34
    if not line:
        return 32
    return 12 if line==2 else 0


class Ops:
    def __init__(self,folder):
        check(digest(HERE/"TELE_PLAN.md")==PLAN,"design")
        self.fds = []
        try:
            ops = mapped(folder,LOCK,"tele",self.fds)
            self.next = ops["tele_next"]
            self.data = ops["tele_data"]
            self.order = ops["tele_order"]
        except BaseException:
            self.close()
            raise

    def choose(self,sums,n):
        check(len(sums)==3 and all(-10000*n<=x<=10000*n for x in sums),"sums")
        index = self.order(*(x+10000*n for x in sums),n)
        check(index==sums.index(max(sums)),"selection")
        return index

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


class Ticket:
    """Only this adapter sees the upstream tool object. All queries use the upstream dispatch."""
    def __init__(self,session):
        self.session = session
        self.prior = None
        self.moved = False

    def invoke(self,name,**kwargs):
        s = self.session
        check(len(s.audit)<10,"call budget")
        if name==RESET:
            check(not kwargs and self.prior==3 and not self.moved and SIM in s.audit and s.stamp()==s.initial,"missing SIM")
            obj = s.user_tools
            op = obj.tools[RESET]
            check(op.__tool_type__.value=="write" and op.__mutates_state__ is True,"mock-only write")
            before = s.tools.db.model_copy(deep=True)
            initial_user = obj.db.model_copy(deep=True)
            check(obj.device.sim_card_missing,"expected absence")
            result = obj.use_tool(RESET)
            s.sync_tools()
            check(result.startswith("SIM card re-seated successfully.") and not obj.device.sim_card_missing,
                  "simulated user effect")
            check(before==s.tools.db and initial_user.device.sim_card_status==obj.device.sim_card_status
                  and initial_user.surroundings==obj.db.surroundings,"other effects")
            now = s.stamp()
            check(now!=s.initial,"device changed")
            s.initial = now
            s.audit.append(RESET)
            self.moved = True
            self.prior = None
            return None
        side = "user" if name==SIM else "assistant"
        answer = s.read(side,name,**kwargs)
        if name==SIM:
            self.prior = CARD[answer]
            check(not self.moved or self.prior!=3,"readback")
            return self.prior
        return answer


class Reader:
    """One case. No reference action, initialization command or task key enters the policy."""
    def __init__(self,invoke,number):
        self.call = invoke
        self.number = number
        self.customer = invoke(LOOKUP,phone_number=number)
        self.line = self.card = self.original = 0
        self.usage = self.roam = self.expired = self.suspended = None
        self.device_effects = 0

    def account(self):
        from datetime import date
        check(not self.line,"one line request")
        for key in self.customer.line_ids:
            row = self.call(DETAIL,id=key)
            if digits(row.phone_number)==digits(self.number):
                check(key==row.line_id,"line")
                self.lid = key
                break
        else:
            raise ValueError("no matching line")
        self.expired = int(row.contract_end_date is not None and row.contract_end_date<date(2025,2,25))
        self.suspended = int(row.status.value=="Suspended")
        self.roam = int(row.roaming_enabled)
        self.line = 1+self.suspended*(1+self.expired)

    def volume(self):
        check(self.line and self.usage is None,"line required")
        data = self.call(USAGE,customer_id=self.customer.customer_id,line_id=self.lid)
        check(data["line_id"]==self.lid,"usage")
        self.usage = int(data["data_used_gb"]>=data["data_limit_gb"]+data["data_refueling_gb"])

    def status(self):
        check(not self.card,"first check")
        self.card = self.original = self.call(SIM)

    def recheck(self):
        check(self.card==3 and not self.device_effects,"missing card")
        self.call(RESET)
        self.device_effects += 1
        self.card = self.call(SIM)
        check(self.card in {1,2},"card response")

    def all(self):
        self.account()
        self.volume()
        self.status()
        if self.card==3:
            self.recheck()
        return (self.suspended,self.roam,self.expired,self.usage,self.original,self.card)


def decide(api,reader,service,away,route):
    if not service:
        reader.account()
        reader.volume()
        answer = api.data(away,reader.roam,reader.usage)
        check(answer==2*reader.usage+int(away and not reader.roam),"data")
        return answer
    for _ in range(4):
        choice = api.next(route,reader.line,reader.card)
        check(choice==reference(route,reader.line,reader.card),"order semantics")
        if choice not in REQUEST:
            return choice
        {32:reader.account,33:reader.status,34:reader.recheck}[choice]()
    raise ValueError("nonterminal route")


def direct(service,away,line,card,roam,usage):
    if service:
        return 16 if card==2 or line==3 else (12 if line==2 else 0)
    return int(away and not roam)+2*usage


def fixed(reader,service,away,full):
    if full:
        reader.all()
    else:
        reader.account()
        if service:
            reader.status()
        else:
            reader.volume()
    return direct(service,away,reader.line,reader.card,reader.roam,reader.usage)


def verify(api):
    for route,line,card in product(range(3),range(4),range(4)):
        check(api.next(route,line,card)==reference(route,line,card),"state")
    for a,b,c in product(range(2),repeat=3):
        check(api.data(a,b,c)==2*c+a*(1-b),"readout")
    for n in (1,55,543,1628,4096):
        for vals in product((-10000*n,-1,0,1,10000*n),repeat=3):
            api.choose(list(vals),n)
    outs = (api.order(0,0,0,0),api.order(0,0,0,4097),api.order(20001,0,0,1),
            api.order(0,20001,0,1),api.order(0,0,20001,1),api.next(3,0,0),api.next(0,4,0),
            api.next(0,0,4),api.data(2,0,0),api.data(0,2,0),api.data(0,0,2))
    check(all(x==BAD for x in outs),"domain")
    counts = Counter()
    for line,first,last in product((1,2,3),(1,2,3),(1,2)):
        if first!=3 and first!=last:
            continue
        for route in range(3):
            x = y = used = 0
            while True:
                cmd = api.next(route,x,y)
                if cmd not in REQUEST:
                    break
                used += 1
                check(used<=3,"termination")
                if cmd==32:
                    check(not x,"repeated line")
                    x = line
                elif cmd==33:
                    check(not y,"repeated observation")
                    y = first
                else:
                    check(y==3,"unexpected write")
                    y = last
            check(cmd==direct(True,0,line,last,0,0),"same observable answer")
            counts[used] += 1
    return dict(states=48,readouts=8,selections=625,rejected=len(outs),complete=dict(counts))


def exercise(repo,folder):
    ops = Ops(folder)
    try:
        checks = verify(ops)
        tasks,parts = load(repo,"telecom")
        model = Simulator(repo)
        check(model.snapshot.names==json.loads((HERE/"tele_read.json").read_bytes())["origins"],"simulator")
        counters = Counter()
        repeats = deferred = 0
        for key in parts["A"]:
            task = tasks[key]
            number,away,reason = disclosed(task)
            case = model.open(task["initial_state"])
            client = Ticket(case)
            user = Reader(client.invoke,number)
            user.all()
            counters.update(case.audit)
            if client.moved:
                try:
                    client.invoke(RESET)
                except ValueError as e:
                    check(str(e)=="missing SIM","expected rejection")
                    repeats += 1
                else:
                    raise AssertionError("duplicate effect")
            replay = model.open(task["initial_state"])
            alt = Panel(replay.read,number)
            line = alt.buy("line")
            check(line==(user.suspended,user.roam,user.expired),"observation")
            check(alt.buy("usage")==user.usage and alt.buy("sim")==int(user.original==2),"initial card")
            check(replay.initial==replay.stamp(),"separate session")
            if user.original==3:
                extra = model.open(task["initial_state"])
                other = Reader(Ticket(extra).invoke,number)
                other.status()
                other.account()
                other.recheck()
                check(other.card==user.card and extra.stamp()==case.stamp(),"delayed second inspection")
                deferred += 1
        return dict(checks=checks,bindings=model.snapshot.names,calls=dict(counters),duplicates=repeats,delayed=deferred,
                    code={k:digest(HERE/k) for k in ("tele_policy.py","tele_read.json","tele_read.py",
                                                   "tele_cells.hepta","tele_kernel.json","TELE_PLAN.md")})
    finally:
        ops.close()


if __name__=="__main__":
    print(json.dumps(exercise(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
