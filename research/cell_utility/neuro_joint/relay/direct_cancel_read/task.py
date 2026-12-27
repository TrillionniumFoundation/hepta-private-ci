"""Three advisory outcomes only. Never call a tool that changes state."""
from dataclasses import dataclass
from datetime import datetime,date,timedelta
from hashlib import sha256
from fractions import Fraction
from ..direct_repeated.study import check

CLOCK = datetime(2024,5,15,15)
REASONS = ("change","health","weather","other")
METHODS = ("full","original","reverse","date","shuffle","fitted")
FLYING = {"flying","landed"}
VALID = FLYING|{"cancelled","on time","delayed","available"}
UNSUPPORTED = "abstain"


def digest(s):
    return sha256(s.encode("utf-8")).digest()


def account_split(accounts):
    keys = sorted(accounts,key=lambda k:(digest("cancel-account-v1/"+k),k))
    return set(keys[:333]),set(keys[333:])


def reason(k):
    return REASONS[digest("cancel-reason-v1/"+k)[0]%4]


@dataclass(frozen=True)
class Case:
    keys: tuple
    legs: int
    recent: bool
    business: bool
    insured_reason: bool

    @property
    def base(self):
        return self.recent or self.business or self.insured_reason


def acquire(tools,user,k,why):
    try:
        row = tools.get_reservation_details(k)
    except ValueError:
        return None,"missing_record"
    if row.user_id!=user or row.reservation_id!=k:
        return None,"mismatch"
    if not row.flights or row.status is not None or why not in REASONS:
        return None,"record"
    try:
        created = datetime.fromisoformat(row.created_at)
        if created.tzinfo is not None or created>CLOCK:
            return None,"clock"
        raw = tuple((f.flight_number,f.date) for f in row.flights)
        if not all(number and date.fromisoformat(day).isoformat()==day for number,day in raw):
            return None,"itinerary"
    except (ValueError,TypeError):
        return None,"format"
    keys = tuple(dict.fromkeys(raw))
    return Case(keys,len(raw),CLOCK-created<=timedelta(days=1),row.cabin=="business",
                row.insurance=="yes" and why in ("health","weather")),None


def query(tools,key):
    try:
        status = tools.get_flight_status(*key)
    except ValueError:
        return None
    return status if status in VALID else None


def order(keys,method,rates):
    if method in ("original","full"):
        return keys
    if method=="reverse":
        return keys[::-1]
    if method=="date":
        return tuple(sorted(keys,key=lambda p:p[1]))
    if method=="shuffle":
        return tuple(sorted(keys,key=lambda p:digest("cancel-shuffle-v1/"+"/".join(p))))
    check(method=="fitted","ordering")
    def score(key):
        hits,count = rates.get(key[1],(0,0))
        return -Fraction(hits+1,count+2)
    return tuple(sorted(keys,key=score))


def decide(base,keys,fetch,complete=False):
    departed = cancelled = failed = False
    events = []
    for key in keys:
        status = fetch(key)
        events.append((key,status))
        if status not in VALID:
            failed = True
            if not complete:
                break
        if status in FLYING:
            departed = True
            if not complete:
                break
        if status=="cancelled":
            cancelled = True
    answer = UNSUPPORTED if failed else "refer" if departed else "confirm" if base or cancelled else "decline"
    return answer,events


def play(tools,user,k,why,method,rates):
    case,problem = acquire(tools,user,k,why)
    if problem:
        return UNSUPPORTED,[]
    keys = order(case.keys,method,rates)
    return decide(case.base,keys,lambda leg:query(tools,leg),method=="full")


def truth(base,values):
    if any(v not in VALID for v in values):
        return UNSUPPORTED
    if any(v in ("landed","flying") for v in values):
        return "refer"
    if "cancelled" in values or base:
        return "confirm"
    return "decline"


def floor(values):
    check(values and all(v in VALID for v in values),"known statuses")
    return 1 if any(v in FLYING for v in values) else len(values)
