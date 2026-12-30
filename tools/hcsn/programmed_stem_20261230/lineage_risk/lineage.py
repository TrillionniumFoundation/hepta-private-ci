"""Paired, time-uniform qualification of changed drafts only. No model or I/O operations."""
from dataclasses import asdict, dataclass
from fractions import Fraction as F
from hashlib import sha256
import json

REFUSE="__REFUSE__"
ASSUMPTIONS=(
    "locked_candidate_and_parent",
    "all_changed_drafts_issued_in_order",
    "unique_fresh_cases_after_registration",
    "iid_paired_labels_conditional_on_registration",
    "action_independent_common_outcome",
    "trusted_clock_receipts_and_durable_journal",
    "same_deployment_distribution",
)
TESTS=("gain_above","error_below","gain_below","error_above")
STAKES=(F(1),F(1,2),F(1,4),F(1,8))
S=1<<80


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def name(x):
    return type(x) is str and 0<len(x)<=256 and x.strip()==x


def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False)


@dataclass(frozen=True)
class Contract:
    context:str
    validator:str
    mode:str="known"  # known, synthetic, fresh
    family:F=F(1,20)
    error_cap:F=F(1,20)
    gain_floor:F=F(0)
    attested:tuple=()

    def __post_init__(self):
        check(name(self.context) and name(self.validator),"missing coverage or verifier")
        check(self.mode in ("known","synthetic","fresh"),"unknown evidence")
        for x in (self.family,self.error_cap,self.gain_floor):
            check(type(x) is F and x.denominator<=10**8,"exact rational required")
        check(0<self.family<1 and 0<self.error_cap<1 and -1<self.gain_floor<1,"boundary")
        check(type(self.attested) is tuple and
              self.attested==(ASSUMPTIONS if self.mode=="fresh" else ()),"undeclared prerequisites")

    def record(self):
        d=asdict(self)
        for k in ("family","error_cap","gain_floor"):
            d[k]=str(d[k])
        return d


@dataclass(frozen=True)
class Ticket:
    generation:int
    at:int
    case:str
    parent:str
    child:str
    old:str
    new:str


@dataclass(frozen=True)
class Receipt:
    generation:int
    at:int
    case:str
    receipt_id:str
    validator:str
    mode:str
    acceptable:tuple


class Evidence:
    """Sixteen capped, downward-rounded nonnegative wealths."""
    def __init__(self,config,generation):
        self.budget=config.family/(generation*(generation+1))
        self.critical=4/self.budget
        units=self.critical*S*len(STAKES)
        self.line=-(-units.numerator//units.denominator)
        self.cap=self.line*1024
        self.accounts=[[S]*len(STAKES) for _ in TESTS]
        self.factors={}
        d,e=config.gain_floor,config.error_cap
        null=((1+d)/2,1-e,(1-d)/2,e)
        for old in (0,1):
            for new in (0,1):
                gain=new-old
                values=(F(1+gain,2),F(new),F(1-gain,2),F(1-new))
                self.factors[old,new]=tuple(tuple((r.numerator,r.denominator)
                    for r in (1+c*(x/p-1) for c in STAKES))
                    for x,p in zip(values,null,strict=True))

    def update(self,old,new):
        for row,factors in zip(self.accounts,self.factors[old,new],strict=True):
            for j,(n,d) in enumerate(factors):
                row[j]=min(self.cap,row[j]*n//d)
        return self.crossings()

    def crossings(self):
        return tuple(sum(q)>=self.line for q in self.accounts)

    def report(self):
        return dict(alpha=str(self.budget),critical=str(self.critical),
                    sums_in_units_of_2_pow_minus_80={k:sum(r) for k,r in zip(TESTS,self.accounts)},
                    crossed=dict(zip(TESTS,self.crossings())))


class Branch:
    def __init__(self,g,parent,version,config):
        self.g=g
        self.parent=parent
        self.version=version
        self.stage="open"
        self.cases=[]
        self.pending={}
        self.used=0
        self.counts=[0,0,0,0]  # old wrong/new wrong, -/+, +/-, +/+
        self.process=Evidence(config,g)
        self.veto_at=None
        self.mode=config.mode

    def arrive(self,ticket,result):
        self.pending[ticket.case]=(int(ticket.old in result.acceptable),
                                   int(ticket.new in result.acceptable))
        while self.used<len(self.cases):
            key=self.cases[self.used]
            if key not in self.pending:
                break
            old,new=self.pending.pop(key)
            self.counts[2*old+new]+=1
            self.used+=1
            if self.mode!="known":
                crossed=self.process.update(old,new)
                if any(crossed[2:]) and self.veto_at is None:
                    self.veto_at=self.used

    def qualifies(self):
        return (self.mode!="known" and self.stage=="open" and self.veto_at is None
                and 0<self.used==len(self.cases) and all(self.process.crossings()[:2]))


class Lineage:
    """Single-writer event machine. A head is an identifier, never an actuator."""
    def __init__(self,ancestor,contract,verify=None):
        check(name(ancestor) and type(contract) is Contract,"missing ancestor or contract")
        check(contract.mode!="fresh" or callable(verify),"trusted receipt verifier required")
        self.root=ancestor
        self.contract=contract
        self.verify=verify
        self.head=0
        self.clock=-1
        self.branches={}
        self.versions={ancestor}
        self.issued={}
        self.receipts={}
        self.receipt_ids=set()
        self.retracted=set()
        self.events=[]

    def _point(self,at):
        check(type(at) is int and self.clock<at<2**63,"stale or invalid tick")

    def _branch(self,g):
        check(type(g) is int and g in self.branches,"unknown generation")
        return self.branches[g]

    def _append(self,event):
        self.events.append(event)
        self.clock=event["at"]

    def _ancestor_of(self,g,k):
        while k>g:
            k=self.branches[k].parent
        return g==k

    @property
    def working_head(self):
        return self.branches[self.head].version if self.head else self.root

    @property
    def qualified_head(self):
        return self.working_head if self.contract.mode=="fresh" else self.root

    def register(self,at,expected_parent,child):
        self._point(at)
        check(expected_parent==self.working_head and name(child) and child!=expected_parent,
              "stale parent or null proposal")
        check(child not in self.versions,"duplicate proposal identifier")
        g=len(self.branches)+1
        self.branches[g]=Branch(g,self.head,child,self.contract)
        self.versions.add(child)
        self._append(dict(kind="register",at=at,expected_parent=expected_parent,child=child))
        return g

    def issue(self,at,g,case,old,new):
        self._point(at)
        b=self._branch(g)
        check(b.stage=="open" and self.head==b.parent and b.veto_at is None,"closed branch")
        check(name(case) and case not in self.issued,"duplicate case")
        check(name(old) and name(new) and old!=new and new!=REFUSE,"need a changed draft")
        t=Ticket(g,at,case,self.working_head,b.version,old,new)
        self.issued[case]=t
        b.cases.append(case)
        self._append(dict(kind="issue",at=at,g=g,case=case,old=old,new=new))
        return t

    def receive(self,receipt):
        check(type(receipt) is Receipt,"receipt type")
        self._point(receipt.at)
        b=self._branch(receipt.generation)
        check(b.stage=="open" and b.parent==self.head,"closed branch")
        case=receipt.case
        check(name(case) and case in self.issued and case not in self.receipts,"unissued or reused case")
        t=self.issued[case]
        check(t.generation==b.g and t.at<receipt.at,"wrong branch or early result")
        check(name(receipt.receipt_id) and receipt.receipt_id not in self.receipt_ids,"duplicate receipt")
        check(receipt.validator==self.contract.validator and receipt.mode==self.contract.mode,
              "wrong validator or evidence class")
        y=receipt.acceptable
        check(type(y) is tuple and 0<len(y)<=64 and all(name(z) for z in y)
              and len(set(y))==len(y),"need common reference outcomes")
        if self.contract.mode=="fresh":
            check(self.verify(self.contract,t,receipt) is True,"verification failed")
        self.receipts[case]=receipt
        self.receipt_ids.add(receipt.receipt_id)
        b.arrive(t,receipt)
        self._append(dict(kind="receive",**asdict(receipt)))

    def status(self,g):
        b=self._branch(g)
        ok=b.parent==self.head and b.qualifies()
        n00,n01,n10,n11=b.counts
        return dict(id=g,mode=b.mode,version=b.version,parent=b.parent,stage=b.stage,
                    issued=len(b.cases),prefix=b.used,buffered=len(b.pending),
                    missing=len(b.cases)-b.used-len(b.pending),veto_at=b.veto_at,
                    gains=n01,losses=n10,both_wrong=n00,both_correct=n11,child_errors=n00+n10,
                    may_record_promotion=ok,may_qualify=ok and b.mode=="fresh",
                    certificate=b.process.report())

    def promote(self,at,g):
        self._point(at)
        b=self._branch(g)
        check(self.status(g)["may_record_promotion"],"parent retained")
        for sibling in self.branches.values():
            if sibling.stage=="open" and sibling.parent==self.head:
                sibling.stage="superseded"
        b.stage="promoted"
        self.head=g
        self._append(dict(kind="promote",at=at,g=g))
        return self.qualified_head

    def _void(self,b,why):
        if self._ancestor_of(b.g,self.head):
            self.head=b.parent
        dead={b.g}
        for k,c in self.branches.items():
            if k==b.g or c.parent in dead:
                dead.add(k)
                c.stage=why if c.g==b.g else "invalid_ancestor"

    def withdraw(self,at,g):
        self._point(at)
        b=self._branch(g)
        check(b.stage in ("open","promoted"),"already closed")
        self._void(b,"withdrawn")
        self._append(dict(kind="withdraw",at=at,g=g))

    def retract(self,at,case):
        self._point(at)
        check(name(case) and case in self.receipts and case not in self.retracted,
              "unknown or already revoked")
        b=self._branch(self.issued[case].generation)
        self.retracted.add(case)
        self._void(b,"revoked")
        self._append(dict(kind="retract",at=at,case=case))

    def allocated(self):
        n=len(self.branches)
        return self.contract.family*n/(n+1)

    def dump(self):
        return canonical(dict(schema=1,root=self.root,contract=self.contract.record(),events=self.events))

    def anchor(self):
        # Consistency stamp only. Storage and authorization must be external.
        return sha256(self.dump().encode()).hexdigest()

    @classmethod
    def restore(cls,ancestor,contract,log,expected_anchor,verify=None):
        check(type(log) is str and sha256(log.encode()).hexdigest()==expected_anchor,
              "mismatched external journal anchor")
        doc=json.loads(log)
        gate=cls(ancestor,contract,verify)
        for event in doc["events"]:
            kind=event.pop("kind")
            if kind=="receive":
                event["acceptable"]=tuple(event["acceptable"])
                gate.receive(Receipt(**event))
            else:
                check(kind in ("register","issue","promote","withdraw","retract"),"bad event")
                getattr(gate,kind)(**event)
        check(gate.dump()==log,"unknown contract or replay mismatch")
        return gate
