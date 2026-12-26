"""After each decision, update a local state from visible simulated tool events only."""
from collections import Counter
from dataclasses import dataclass
import json
import re

import numpy as np

from ...data import require
from ..parallel import schema

DETAIL = "get_details_by_id"
PHONE = "get_customer_by_phone"
RETURNS = ("none","account","line","bill","device","plan","list","other")
POSITIONS = 16
MISSING = POSITIONS


def one(j,n):
    return tuple(int(i==j) for i in range(n))


def bounded(n):
    return one(max(0,min(6,n)),7)


def inspect(content):
    try:
        obj = json.loads(content)
    except (ValueError,TypeError):
        return "other",{}
    if isinstance(obj,list):
        return "list",{}
    if not isinstance(obj,dict):
        return "other",{}
    if "line_ids" in obj or "bill_ids" in obj:
        return "account",obj
    for key,kind in (("line_id","line"),("bill_id","bill"),("device_id","device"),
                     ("plan_id","plan")):
        if key in obj:
            return kind,obj
    return "other",{}


def token(x):
    return x if isinstance(x,str) and x else None


def digits(x):
    return token(re.sub("[^0-9]","",token(x) or ""))


def relation(left,right):
    return 0 if left is None or right is None else 1+int(left==right)


@dataclass(frozen=True,repr=False)
class Position:
    shape: tuple
    lengths: tuple
    references: tuple
    possible: tuple
    default: int
    label: int
    last: str
    same: int


class State:
    def __init__(self,reads):
        self.reads = reads
        self.clear_account()
        self.last = "none"
        self.history = Counter()
        self.streak = 0
        self.pending = []
        self.phone = None
        self.source = MISSING+1

    def clear_account(self):
        self.line_ids,self.bill_ids = [],[]
        self.used = set()
        self.account = {}
        self.current = {}
        self.line_count,self.bill_count = 0,0
        self.matched = set()

    def candidates(self):
        def six(slots):
            return [token(v) for v in slots[:6]]+[None]*max(0,6-len(slots))
        ids = six(self.line_ids)+six(self.bill_ids)+[
            token(self.account.get("customer_id")),token(self.current.get("device_id")),
            token(self.current.get("plan_id")),token(self.current.get("line_id"))]
        return [v if v not in ids[:i] else None for i,v in enumerate(ids)]

    def before(self):
        shape = one(RETURNS.index(self.last),len(RETURNS))+bounded(self.streak)
        for tag in RETURNS[1:]:
            shape += bounded(self.history[tag])
        n,m = len(self.line_ids),len(self.bill_ids)
        lengths = bounded(n)+bounded(m)+bounded(n-self.line_count)+bounded(m-self.bill_count)
        candidates = self.candidates()
        possible = tuple(bool(v) for v in candidates)
        lines = relation(self.phone,digits(self.current.get("phone_number")))
        accounts = relation(self.phone,digits(self.account.get("phone_number")))
        references = one(lines,3)+one(accounts,3)+one(self.source,POSITIONS+2)
        references += tuple(int(i in self.used) for i in range(12))
        references += tuple(int(i in self.matched) for i in range(6))
        default = next((j for j in range(6) if possible[j] and j not in self.used),
                       next((j for j,x in enumerate(possible) if x),MISSING))
        return shape,lengths,references,possible,default,self.last,lines

    def observe_action(self,calls):
        self.pending = [(c.get("id"),c["name"]) for c in calls]
        self.streak = self.streak+1 if calls and all(c["name"] in self.reads for c in calls) else 0
        label = MISSING
        for c in calls:
            args = c.get("arguments")
            args = args if isinstance(args,dict) else {}
            if c["name"]==PHONE:
                self.phone = digits(args.get("phone_number"))
            if c["name"]==DETAIL:
                key = token(args.get("id")) if set(args)=={"id"} else None
                choices = self.candidates()
                self.source = choices.index(key) if key is not None and key in choices else MISSING
                if self.source<12:
                    self.used.add(self.source)
                if len(calls)==1:
                    label = self.source
        return label

    def observe_result(self,m):
        if m.get("requestor")!="assistant" or not self.pending:
            return
        key = m.get("tool_call_id")
        selected = next((i for i,(k,_) in enumerate(self.pending) if key is not None and k==key),None)
        if selected is None:
            if len(self.pending)!=1 or (key is not None and self.pending[0][0] is not None):
                return
            selected = 0
        _,name = self.pending.pop(selected)
        if name not in self.reads:
            return
        tag,obj = inspect(m.get("content"))
        self.last = tag
        self.history[tag] += 1
        if tag=="account":
            self.clear_account()
            self.line_ids = obj["line_ids"] if isinstance(obj.get("line_ids"),list) else []
            self.bill_ids = obj["bill_ids"] if isinstance(obj.get("bill_ids"),list) else []
            self.account = {k:obj.get(k) for k in ("customer_id","phone_number")}
        elif tag=="line":
            self.line_count += 1
            self.current = {k:obj.get(k) for k in ("line_id","phone_number","plan_id","device_id")}
            key = token(self.current["line_id"])
            if key is not None and key in self.line_ids[:6] and relation(
                    self.phone,digits(self.current["phone_number"]))==2:
                self.matched.add(self.line_ids[:6].index(key))
        elif tag=="bill":
            self.bill_count += 1


def trace(messages,reads):
    state = State(reads)
    prev = None
    for m in messages:
        role = m["role"]
        if role=="assistant":
            saved = state.before()
            label = state.observe_action(m.get("tool_calls") or ())
            if prev in ("user","tool"):
                yield Position(*saved[:5],label,*saved[5:])
        elif role=="tool":
            state.observe_result(m)
        elif role=="user":
            require(not m.get("tool_calls"),"private user event")
        else:
            raise ValueError("role")
        prev = role


class Panel:
    def __init__(self,items,mapping,definitions):
        rows = schema.records(items,mapping,definitions)
        states = [p for e in items for p in trace(e.messages,definitions.reads)]
        require(len(states)==len(rows)>0,"aligned decisions")
        self.schema = definitions
        self.task = np.array([r.task for r in rows])
        self.trial = np.array([r.trial for r in rows])
        self.teacher = np.array([r.owner for r in rows])
        self.ordinal = np.arange(len(rows))-np.repeat(
            np.unique(self.trial,return_index=True)[1],np.bincount(self.trial))
        history = np.array([r.x for r in rows],np.float32)
        shape = np.column_stack((history,[p.shape for p in states])).astype(np.float32)
        lengths = np.column_stack((shape,[p.lengths for p in states])).astype(np.float32)
        visible = np.column_stack((lengths,[p.references for p in states])).astype(np.float32)
        self.x = dict(old=history[:,:320],history=history,shape=shape,length=lengths,full=visible)
        self.possible = np.array([p.possible for p in states],bool)
        self.default = np.array([p.default for p in states])
        self.pointer = np.array([p.label for p in states])
        self.kind = np.array([p.last for p in states])
        self.same = np.array([p.same for p in states])
        self.y = np.array([0 if not r.target else
                           1+definitions.names.index(r.target[0])
                           if len(r.target)==1 and r.target[0] in definitions.names else -1 for r in rows])
        self.detail = 1+definitions.names.index(DETAIL)
        self.phone = 1+definitions.names.index(PHONE)
        self.after_tool = history[:,0].astype(bool)
        ok = self.pointer<MISSING
        require(np.all(self.y[ok]==self.detail) and
                np.all(self.possible[np.flatnonzero(ok),self.pointer[ok]]),"unavailable reference")

    def counts(self):
        detail = self.y==self.detail
        return dict(steps=len(self.task),tasks=len(np.unique(self.task)),trials=len(np.unique(self.trial)),
                    unsupported=int((self.y<0).sum()),calls=int((self.y!=0).sum()),
                    after_tool=int(self.after_tool.sum()),details=int(detail.sum()),
                    supported_details=int((detail&(self.pointer<MISSING)).sum()),
                    widths={k:int(v.shape[1]) for k,v in self.x.items()})
