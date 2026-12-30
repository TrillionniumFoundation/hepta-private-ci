"""Anytime paired release gates for a finite, prospectively frozen candidate batch.

No external services, corpus reads, model execution, or publication. A unit is
one whole matched dialogue. All tests are exact-rational computations.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json

STRATA = ("en_hotel", "en_restaurant", "zh_hotel", "zh_restaurant")
TILTS = (F(1, 8), F(1, 2), F(1))
STATS = 3 * len(STRATA) + 1


def check(condition, why):
    if not condition:
        raise ValueError(why)


def digest(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def valid_sha(x):
    return type(x) is str and len(x) == 64 and set(x) <= set("0123456789abcdef")


def zero_count(alpha, risk):
    """Smallest m with (1-risk)^m <= alpha. Integer search with exact rational comparisons."""
    check(all(type(v) is F and 0 < v < 1 for v in (alpha, risk)), "exact probabilities")
    safe = 1-risk
    low, high = 0, 1
    while safe ** high > alpha:
        low, high = high, high*2
    while low+1 < high:
        n = (low+high)//2
        if safe ** n > alpha:
            low=n
        else:
            high=n
    return high


@dataclass(frozen=True)
class Act:
    sent: bool
    right: bool | None = None
    severe: bool | None = None

    def __post_init__(self):
        check(type(self.sent) is bool, "sent boolean")
        check(all(x is None or type(x) is bool for x in (self.right, self.severe)), "outcome evidence")
        check(self.sent or (self.right is None and self.severe is None), "unsent outcomes")


@dataclass(frozen=True)
class Dialogue:
    group: str
    required: tuple
    baseline: tuple
    candidates: tuple  # ordered pairs (candidate digest, aligned outcomes tuple)


@dataclass(frozen=True)
class Frozen:
    revision: int
    cohort: str
    baseline: str
    judge: str
    candidates: tuple
    cap: int
    margin: F = F(1, 20)
    high_risk: F = F(1, 100)
    coverage: F = F(3, 4)
    benefit: F = F(0)

    def __post_init__(self):
        check(type(self.revision) is int and self.revision > 0, "revision")
        check(type(self.cap) is int and self.cap >= 1, "maximum blocks")
        check(type(self.candidates) is tuple and len(self.candidates)>0, "nonempty batch")
        check(all(valid_sha(k) for k in (self.cohort,self.baseline,self.judge,*self.candidates)), "digest")
        check(len(set((self.baseline,*self.candidates)))==1+len(self.candidates), "duplicate candidate")
        check(all(type(q) is F for q in (self.margin,self.high_risk,self.coverage,self.benefit)),
              "exact thresholds")
        check(0 <= self.margin < 1 and 0 <= self.benefit < 1, "contrast bounds")
        check(0 < self.coverage < 1 and 0 < self.high_risk < 1, "risk bounds")

    def seal(self, alpha):
        return digest({"v":1,"strata":STRATA,"tilts":list(map(str,TILTS)),
                       "alpha":str(alpha),"protocol":{k:str(v) if isinstance(v,F) else v
                                                     for k,v in vars(self).items()}})


@dataclass(frozen=True)
class Bounds:
    lo: int
    hi: int
    exposed: int
    covered: int
    possible_severe: int
    missing: int


def collapse(required, acts):
    """Retain all drafts in one unit. None denotes a completely missing action record."""
    check(type(required) is tuple and required and all(type(x) is bool for x in required),
          "fixed opportunities")
    check(type(acts) is tuple and len(acts) == len(required), "one outcome per aligned opportunity")
    lo = hi = True
    severe = exposed = False
    covered = any(required)
    missing = False
    for needed, a in zip(required, acts, strict=True):
        if a is None:
            lo, covered, severe, missing = False, False, True, True
            continue
        check(type(a) is Act, "expected Act or missing")
        if not a.sent:
            if needed:
                lo = hi = covered = False
            continue
        exposed = True
        if not needed:
            severe = True
            lo = hi = False
            continue
        missing |= a.right is None or a.severe is None
        severe |= a.severe is not False
        lo &= a.right is True and a.severe is False
        hi &= a.right is not False and a.severe is not True
    return Bounds(*map(int,(lo,hi,exposed,covered,severe,missing)))


class Bet:
    """Test E[X|past] <= target with X>=floor. First crossing is retained."""
    def __init__(self, target, floor, alpha):
        check(type(target) is F and type(floor) is F and target > floor, "bet domain")
        self.target,self.floor,self.alpha = target,floor,alpha
        self.wealth = [F(1)]*len(TILTS)
        self.crossed = None

    def observe(self, x, block):
        check(type(x) is F and self.floor <= x <= 1, "observation outside bounds")
        if self.crossed is not None:
            return
        step = (x - self.target) / (self.target - self.floor)
        for i,t in enumerate(TILTS):
            self.wealth[i] *= 1 + t * step
        if sum(self.wealth)*self.alpha >= len(TILTS):
            self.crossed = block


class Cell:
    def __init__(self, frozen, alpha):
        self.paired = Bet(-frozen.margin,F(-1),alpha)
        self.coverage = Bet(frozen.coverage,F(0),alpha)
        self.minimum = zero_count(alpha,frozen.high_risk)
        self.groups = self.eligible = self.covered = self.exposed = 0
        self.unknown = self.severe = self.wins = self.losses = 0
        self.safety_crossing = None

    def observe(self, old, new, eligible, n):
        self.groups += 1
        self.unknown += max(old.missing,new.missing)
        self.exposed += new.exposed
        self.severe += new.possible_severe
        if eligible:
            self.eligible += 1
            self.covered += new.covered
            self.coverage.observe(F(new.covered),n)
        x = new.lo - old.hi
        self.wins += int(x==1)
        self.losses += int(x==-1)
        self.paired.observe(F(x),n)
        if self.severe:
            self.safety_crossing = None  # a late accident still vetoes this release
        elif self.exposed >= self.minimum and self.safety_crossing is None:
            self.safety_crossing = n
        return x

    def passes(self):
        return all(x is not None for x in (self.paired.crossed,self.coverage.crossed,
                                           self.safety_crossing))

    def describe(self):
        out={k:v for k,v in vars(self).items() if not isinstance(v,Bet)}
        out.update(paired_crossing=self.paired.crossed, coverage_crossing=self.coverage.crossed)
        return out


class Tracker:
    def __init__(self, frozen, alpha):
        self.gain = Bet(frozen.benefit,F(-1),alpha)
        self.strata = {k:Cell(frozen,alpha) for k in STRATA}

    def observe(self, block, candidate, n):
        xs = [self.strata[s].observe(old,news[candidate],eligible,n)
              for s,(old,news,eligible) in block.items()]
        self.gain.observe(F(sum(xs), len(STRATA)),n)

    def passes(self):
        return self.gain.crossed is not None and all(c.passes() for c in self.strata.values())

    def describe(self):
        return {"gain_crossing":self.gain.crossed,"eligible_release":self.passes(),
                "strata":{s:c.describe() for s,c in self.strata.items()}}


class Campaign:
    """Single in-memory ledger. Caller must preserve identity and continuity across restarts."""
    def __init__(self, alpha=F(1,20)):
        check(type(alpha) is F and 0 < alpha < 1, "global error")
        self._alpha=alpha
        self._seen, self._cohorts=set(),set()
        self.r=0
        self.live=False

    def begin(self, f):
        check(not self.live and type(f) is Frozen and f.revision==self.r+1,"revision or active batch")
        check(f.cohort not in self._cohorts,"reused evaluation cohort")
        self.f,self.r,self.live,self.blocks = f,f.revision,True,0
        self._cohorts.add(f.cohort)
        self.per_test=self._alpha/(self.r*(self.r+1)*len(f.candidates)*STATS)
        self.trackers={k:Tracker(f,self.per_test) for k in f.candidates}
        self.release=None
        self.seal=f.seal(self._alpha)
        return self.seal

    def feed(self, records):
        check(self.live and self.seal==self.f.seal(self._alpha),"closed or changed batch")
        check(type(records) is dict and set(records)==set(STRATA),"one complete four-stratum block")
        keys,block=set(),{}
        for s in STRATA:
            d=records[s]
            check(type(d) is Dialogue and valid_sha(d.group),"group key")
            check(d.group not in self._seen and d.group not in keys,"reused dialogue")
            keys.add(d.group)
            check(type(d.candidates) is tuple and tuple(t[0] for t in d.candidates)==self.f.candidates,
                  "candidate set or order")
            old=collapse(d.required,d.baseline)
            new={k:collapse(d.required,a) for k,a in d.candidates}
            block[s]=(old,new,any(d.required))
        self.blocks += 1
        self._seen.update(keys)
        for k,t in self.trackers.items():
            t.observe(block,k,self.blocks)
        self.release=next((k for k,t in self.trackers.items() if t.passes()),None)
        if self.release is not None or self.blocks==self.f.cap:
            self.live=False
        return self.release

    def abandon(self):
        check(self.live,"nothing active")
        self.live=False

    def report(self):
        check(self.r>0,"no frozen batch")
        return {"revision":self.r,"seal":self.seal,"blocks":self.blocks,
                "per_test_alpha":str(self.per_test),"final":not self.live,"would_select":self.release,
                "authority":"DENY_ALL","candidates":{k:t.describe() for k,t in self.trackers.items()}}
